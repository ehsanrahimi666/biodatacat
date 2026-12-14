"""Europe PMC adapter.

Three jobs:
1. Whole-journal harvest by ISSN (abstract backfill for data journals).
2. **Any-journal channel**: find papers in *regular* journals whose full text
   names a repository or carries a data-availability statement -- Europe PMC
   indexes the full text of its open-access subset, so "data deposited in Dryad"
   is searchable even when the abstract never mentions data.
3. Full-text and data-link retrieval for individual records.

Coverage caveat: Europe PMC is PubMed-based. Ecology journals that are not in
MEDLINE/PMC are only partly covered; the repository channel (Dryad/Zenodo/GBIF)
closes most of that gap because those repositories link back to the article.
"""

from __future__ import annotations

import logging
import re
from typing import Iterator
from xml.etree import ElementTree as ET

from ..config import DATA_SECTION_TITLES, DATA_SIGNAL_TERMS, EUROPEPMC_BASE
from ..net import HostUnavailable, PoliteSession
from ..records import Record, clean_text, normalise_doi

log = logging.getLogger(__name__)

# Server-side flags. If a deployment rejects them we fall back to local filtering.
DATA_FLAG_QUERY = "(HAS_DATA:y OR HAS_SUPPL:y OR HAS_LABSLINKS:y OR HAS_XREFS:y)"


def iter_results(session: PoliteSession, query: str, page_size: int = 500,
                 max_records: int | None = None, sort: str | None = None) -> Iterator[dict]:
    cursor = "*"
    seen = 0
    while True:
        params = {"query": query, "format": "json", "resultType": "core",
                  "pageSize": page_size, "cursorMark": cursor}
        if sort:
            params["sort"] = sort
        payload = session.get_json(f"{EUROPEPMC_BASE}/search", params)
        if not payload:
            return
        results = ((payload.get("resultList") or {}).get("result")) or []
        if not results:
            return
        for item in results:
            yield item
            seen += 1
            if max_records and seen >= max_records:
                return
        next_cursor = payload.get("nextCursorMark")
        if not next_cursor or next_cursor == cursor:
            return
        cursor = next_cursor


def to_paper(item: dict, source: str | None = None, kind: str = "data_paper") -> Record:
    journal = ((item.get("journalInfo") or {}).get("journal") or {}).get("title")
    mesh = [m.get("descriptorName") for m in
            ((item.get("meshHeadingList") or {}).get("meshHeading") or []) if m.get("descriptorName")]
    kws = [k for k in ((item.get("keywordList") or {}).get("keyword") or []) if k]
    year = item.get("pubYear")
    flags = {k: item.get(k) for k in ("hasData", "hasSuppl", "hasTMAccessionNumbers",
                                      "hasLabsLinks", "hasDbCrossReferences")}
    rec = Record(
        doi=normalise_doi(item.get("doi")), kind=kind, source=source,
        title=clean_text(item.get("title")), abstract=clean_text(item.get("abstractText")),
        journal=journal, publication_date=item.get("firstPublicationDate"),
        publication_year=int(year) if str(year).isdigit() else None,
        type=item.get("pubType"), pmid=item.get("pmid"), pmcid=item.get("pmcid"),
        cited_by_count=item.get("citedByCount"), mesh_terms=mesh, keywords=kws,
        sources=["europepmc"],
    )
    rec.topic_hits = {}                       # keep dataclass shape
    rec.term_hits = {f"epmc:{k}": 1 for k, v in flags.items() if str(v).upper() == "Y"}
    return rec


def harvest_journal(session: PoliteSession, issn: str, source: str | None = None,
                    from_year: int | None = None, to_year: int | None = None,
                    **kwargs) -> list[Record]:
    q = f'ISSN:"{issn}"'
    if from_year or to_year:
        q += f" AND PUB_YEAR:[{from_year or 1900} TO {to_year or 2100}]"
    return [to_paper(i, source) for i in iter_results(session, q, **kwargs)]


# --------------------------------------------------------------------------- #
# Any-journal channel
# --------------------------------------------------------------------------- #
def build_any_journal_query(terms: list[str], from_year: int, to_year: int,
                            require_data_signal: bool = True, server_flags: bool = True) -> str:
    topic = " OR ".join(terms)
    q = f"({topic}) AND PUB_YEAR:[{from_year} TO {to_year}]"
    if require_data_signal:
        q += " AND (" + " OR ".join(DATA_SIGNAL_TERMS) + ")"
    if server_flags:
        q += " AND " + DATA_FLAG_QUERY
    q += ' AND NOT (SRC:PPR)'   # exclude preprints
    return q


def search_any_journal(session: PoliteSession, terms: list[str], from_year: int,
                       to_year: int, source: str = "europepmc-any",
                       max_records: int | None = 3000) -> list[Record]:
    """Regular-journal papers with a data signal in full text or metadata."""
    for server_flags in (True, False):
        q = build_any_journal_query(terms, from_year, to_year, server_flags=server_flags)
        try:
            items = list(iter_results(session, q, max_records=max_records))
            if items or not server_flags:
                break
            log.warning("Europe PMC returned nothing with server-side data flags; retrying without them")
        except Exception as exc:  # noqa: BLE001
            log.warning("Europe PMC query rejected (%s); retrying without server flags", exc)
            items = []
    recs = []
    for item in items:
        rec = to_paper(item, source, kind="article_with_data")
        if not server_flags and not rec.term_hits:
            continue                        # local fallback filter
        recs.append(rec)
    return recs


# --------------------------------------------------------------------------- #
# Per-record retrieval
# --------------------------------------------------------------------------- #
def fetch_fulltext_xml(session: PoliteSession, pmcid: str) -> str | None:
    pmcid = pmcid.strip().upper()
    if not pmcid.startswith("PMC"):
        pmcid = f"PMC{pmcid}"
    try:
        return session.get_text(f"{EUROPEPMC_BASE}/{pmcid}/fullTextXML", max_retries=1)
    except HostUnavailable:
        raise
    except Exception as exc:  # noqa: BLE001
        log.warning("full text unavailable for %s: %s", pmcid, str(exc)[:160])
        return None


def fetch_datalinks(session: PoliteSession, pmid: str | None, pmcid: str | None = None) -> list[dict]:
    """Return ``[{url, id, scheme, provider, section}]`` from the data-links service.

    The documented form is ``MED/{pmid}/datalinks``; a PMCID is used only when
    no PMID exists. One retry only -- this runs once per record, so a slow or
    broken endpoint must fail fast (the session breaker then skips the host).
    """
    if pmid:
        src, ext = "MED", str(pmid)
    elif pmcid:
        src, ext = "PMC", str(pmcid)
    else:
        return []
    try:
        payload = session.get_json(f"{EUROPEPMC_BASE}/{src}/{ext}/datalinks", {"format": "json"},
                                   max_retries=1)
    except Exception as exc:  # noqa: BLE001
        log.debug("datalinks failed for %s/%s: %s", src, ext, exc)
        raise
    if not payload:
        return []
    links: list[dict] = []

    def walk(node, section=None, provider=None):
        if isinstance(node, dict):
            name = node.get("Name") or node.get("name")
            if "Category" in node or "Section" in node:
                section = name or section
            prov = ((node.get("LinkProvider") or node.get("Provider") or {}).get("Name")) or provider
            target = node.get("Target")
            if isinstance(target, dict):
                ident = target.get("Identifier") or {}
                links.append({"url": target.get("URL") or ident.get("URL"), "id": ident.get("ID"),
                              "scheme": ident.get("IDScheme"), "provider": prov, "section": section})
            for v in node.values():
                walk(v, section, prov)
        elif isinstance(node, list):
            for v in node:
                walk(v, section, provider)

    walk(payload)
    return [l for l in links if l.get("url") or l.get("id")]


def _element_text(node: ET.Element) -> str:
    """Join text nodes with a space so a DOI never glues onto the superscript
    reference number or word that follows it in the XML."""
    return re.sub(r"\s+", " ", " ".join(node.itertext())).strip()


def extract_data_sections(xml_text: str) -> dict[str, str]:
    if not xml_text:
        return {}
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        log.warning("unparseable full text XML: %s", exc)
        return {}
    sections: dict[str, str] = {}
    for sec in root.iter("sec"):
        title_el = sec.find("title")
        if title_el is None:
            continue
        title = _element_text(title_el).lower()
        if any(t in title for t in DATA_SECTION_TITLES):
            sections[title] = _element_text(sec)
    for tag in ("notes", "fn-group", "ack", "back"):
        for node in root.iter(tag):
            text = _element_text(node)
            if re.search(r"data (?:are|is|will be) available|available at|deposited in",
                         text, re.IGNORECASE):
                sections.setdefault(f"<{tag}>", text)
    if not sections:
        body = root.find(".//body")
        if body is not None:
            sections["<body>"] = _element_text(body)
    return sections

"""OpenAlex adapter -- primary journal harvester and DOI resolver."""

from __future__ import annotations

import logging
from typing import Iterable, Iterator

from ..config import OPENALEX_BASE
from ..net import PoliteSession
from ..records import Record, clean_text, normalise_doi, reconstruct_abstract

log = logging.getLogger(__name__)

SELECT_FIELDS = ",".join([
    "id", "doi", "display_name", "publication_year", "publication_date",
    "type", "language", "cited_by_count", "abstract_inverted_index",
    "authorships", "primary_location", "best_oa_location", "open_access",
    "topics", "ids", "keywords",
])


def resolve_source(session: PoliteSession, issn: str) -> dict:
    payload = session.get_json(f"{OPENALEX_BASE}/sources/issn:{issn}",
                               {"mailto": session.mailto})
    if not payload or "id" not in payload:
        raise LookupError(f"OpenAlex has no source for ISSN {issn}")
    return payload


def _paginate(session: PoliteSession, filters: list[str], per_page: int,
              max_records: int | None) -> Iterator[dict]:
    cursor = "*"
    seen = 0
    while cursor:
        payload = session.get_json(
            f"{OPENALEX_BASE}/works",
            {"filter": ",".join(filters), "select": SELECT_FIELDS,
             "per-page": per_page, "cursor": cursor, "mailto": session.mailto},
        )
        if not payload:
            return
        results = payload.get("results") or []
        if not results:
            return
        for work in results:
            yield work
            seen += 1
            if max_records and seen >= max_records:
                return
        cursor = (payload.get("meta") or {}).get("next_cursor")


def iter_works(session: PoliteSession, source_id: str, from_date: str | None = None,
               to_date: str | None = None, per_page: int = 200,
               max_records: int | None = None) -> Iterator[dict]:
    short_id = source_id.rstrip("/").split("/")[-1]
    filters = [f"primary_location.source.id:{short_id}"]
    if from_date:
        filters.append(f"from_publication_date:{from_date}")
    if to_date:
        filters.append(f"to_publication_date:{to_date}")
    yield from _paginate(session, filters, per_page, max_records)


def to_paper(work: dict, source: str | None = None) -> Record:
    ids = work.get("ids") or {}
    primary = work.get("primary_location") or {}
    src = primary.get("source") or {}
    best_oa = work.get("best_oa_location") or {}
    oa = work.get("open_access") or {}
    topics = work.get("topics") or []
    pmid = (ids.get("pmid") or "").rsplit("/", 1)[-1] or None
    pmcid = (ids.get("pmcid") or "").rsplit("/", 1)[-1] or None
    if pmcid and not pmcid.upper().startswith("PMC"):
        pmcid = f"PMC{pmcid}"
    return Record(
        doi=normalise_doi(work.get("doi")),
        kind="data_paper",
        source=source,
        title=clean_text(work.get("display_name")),
        abstract=reconstruct_abstract(work.get("abstract_inverted_index")),
        journal=src.get("display_name"),
        publication_date=work.get("publication_date"),
        publication_year=work.get("publication_year"),
        type=work.get("type"),
        language=work.get("language"),
        cited_by_count=work.get("cited_by_count"),
        authors=[(a.get("author") or {}).get("display_name") for a in (work.get("authorships") or [])
                 if (a.get("author") or {}).get("display_name")],
        keywords=[k.get("display_name") for k in (work.get("keywords") or []) if k.get("display_name")],
        openalex_id=work.get("id"),
        pmid=pmid, pmcid=pmcid,
        oa_url=best_oa.get("pdf_url") or oa.get("oa_url") or primary.get("landing_page_url"),
        openalex_topics=[t.get("display_name") for t in topics if t.get("display_name")],
        openalex_fields=sorted({(t.get("field") or {}).get("display_name") for t in topics
                                if (t.get("field") or {}).get("display_name")}),
        sources=["openalex"],
    )


def harvest(session: PoliteSession, issn: str, source: str | None = None,
            **kwargs) -> tuple[dict, list[Record]]:
    meta = resolve_source(session, issn)
    log.info("OpenAlex source: %s (%s works)", meta.get("display_name"), meta.get("works_count"))
    papers = [to_paper(w, source) for w in iter_works(session, meta["id"], **kwargs)]
    return meta, papers


def resolve_dois(session: PoliteSession, dois: Iterable[str], batch: int = 40) -> dict[str, Record]:
    """Look up many article DOIs at once (used to attach papers to repository datasets)."""
    dois = [d for d in {normalise_doi(d) for d in dois} if d]
    out: dict[str, Record] = {}
    for i in range(0, len(dois), batch):
        chunk = dois[i:i + batch]
        filters = ["doi:" + "|".join(chunk)]
        try:
            for work in _paginate(session, filters, per_page=200, max_records=None):
                rec = to_paper(work)
                if rec.doi:
                    out[rec.doi] = rec
        except Exception as exc:  # noqa: BLE001
            log.warning("DOI resolution batch failed: %s", exc)
    log.info("resolved %d / %d article DOIs via OpenAlex", len(out), len(dois))
    return out

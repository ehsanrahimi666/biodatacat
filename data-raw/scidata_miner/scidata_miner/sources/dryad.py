"""Dryad adapter -- the ecology repository.

Most ecology and evolution journals (Ecology, J. Ecology, Ecology Letters,
Molecular Ecology, J. Applied Ecology …) require Dryad deposits, and each Dryad
record carries ``relatedWorks`` pointing at the article. That is exactly the
"papers in regular journals that provide data" list.
"""

from __future__ import annotations

import logging
from typing import Iterator

from ..config import DRYAD_BASE
from ..net import PoliteSession
from ..records import Record, clean_text, normalise_doi

log = logging.getLogger(__name__)


def iter_datasets(session: PoliteSession, query: str, per_page: int = 100,
                  max_records: int | None = None) -> Iterator[dict]:
    page = 1
    seen = 0
    while True:
        payload = session.get_json(f"{DRYAD_BASE}/search",
                                   {"q": query, "per_page": per_page, "page": page})
        if not payload:
            return
        items = ((payload.get("_embedded") or {}).get("stash:datasets")) or []
        if not items:
            return
        for item in items:
            yield item
            seen += 1
            if max_records and seen >= max_records:
                return
        total = payload.get("total") or 0
        if page * per_page >= total:
            return
        page += 1


def to_record(item: dict, source: str = "dryad") -> Record:
    doi = normalise_doi(item.get("identifier"))
    related = [normalise_doi(w.get("identifier")) for w in (item.get("relatedWorks") or [])
               if (w.get("identifierType") or "").upper() == "DOI"]
    related = [r for r in related if r and r != doi]
    date = item.get("publicationDate")
    year = int(date[:4]) if date and date[:4].isdigit() else None
    locs = [l.get("place") for l in (item.get("locations") or []) if l.get("place")]
    lic = item.get("license")
    return Record(
        doi=doi, kind="repository_dataset", source=source,
        title=clean_text(item.get("title")), abstract=clean_text(item.get("abstract"), 4000),
        publication_date=date, publication_year=year, type="dataset",
        authors=[" ".join(filter(None, [a.get("firstName"), a.get("lastName")])).strip()
                 for a in (item.get("authors") or [])],
        keywords=[k for k in (item.get("keywords") or []) if k],
        repository="Dryad", dataset_doi=doi,
        dataset_url=f"https://doi.org/{doi}" if doi else item.get("sharingLink"),
        article_doi=related[0] if related else None,
        license=lic if isinstance(lic, str) else None,
        geo_locations=locs, sources=["dryad"],
        dataset_links=[f"https://doi.org/{doi}"] if doi else [],
        dataset_repositories=["Dryad"], linked_keys=related,
    )


def search(session: PoliteSession, terms: list[str], from_year: int, to_year: int,
           max_per_term: int | None = 1000) -> list[Record]:
    """Dryad's search has no year filter and unreliable OR handling, so run one
    query per term and filter years locally."""
    out: dict[str, Record] = {}
    for term in terms:
        try:
            for item in iter_datasets(session, term, max_records=max_per_term):
                rec = to_record(item)
                if rec.publication_year and not (from_year <= rec.publication_year <= to_year):
                    continue
                if rec.key not in out:
                    out[rec.key] = rec
        except Exception as exc:  # noqa: BLE001
            log.warning("Dryad query %r failed: %s", term, exc)
    return list(out.values())

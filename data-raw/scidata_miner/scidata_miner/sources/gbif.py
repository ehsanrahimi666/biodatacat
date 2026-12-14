"""GBIF dataset registry adapter -- occurrence, checklist and sampling-event datasets."""

from __future__ import annotations

import logging
from typing import Iterator

from ..config import GBIF_BASE
from ..net import PoliteSession
from ..records import Record, clean_text, normalise_doi

log = logging.getLogger(__name__)


def iter_datasets(session: PoliteSession, query: str, limit: int = 100,
                  max_records: int | None = None) -> Iterator[dict]:
    offset = 0
    seen = 0
    while True:
        payload = session.get_json(f"{GBIF_BASE}/dataset/search",
                                   {"q": query, "limit": limit, "offset": offset})
        if not payload:
            return
        results = payload.get("results") or []
        if not results:
            return
        for r in results:
            yield r
            seen += 1
            if max_records and seen >= max_records:
                return
        if payload.get("endOfRecords") or offset + limit >= 10000:
            return
        offset += limit


def to_record(item: dict, source: str = "gbif") -> Record:
    doi = normalise_doi(item.get("doi"))
    key = item.get("key")
    url = f"https://www.gbif.org/dataset/{key}" if key else None
    created = item.get("created") or item.get("pubDate") or ""
    year = int(created[:4]) if created[:4].isdigit() else None
    lic = item.get("license")
    return Record(
        doi=doi or (f"gbif:{key}" if key else None), kind="repository_dataset", source=source,
        title=clean_text(item.get("title")), abstract=clean_text(item.get("description"), 4000),
        publication_date=created[:10] or None, publication_year=year,
        type=(item.get("type") or "").lower() or "dataset",
        journal=item.get("publishingOrganizationTitle"),
        keywords=[k for k in (item.get("keywords") or []) if k],
        repository="GBIF", dataset_doi=doi, dataset_url=url,
        license=lic.split("/")[-2] if isinstance(lic, str) and "creativecommons" in lic else lic,
        record_count=item.get("recordCount"), sources=["gbif"],
        dataset_links=[f"https://doi.org/{doi}"] if doi else ([url] if url else []),
        dataset_repositories=["GBIF"],
    )


def search(session: PoliteSession, terms: list[str], from_year: int, to_year: int,
           max_per_term: int | None = 1000) -> list[Record]:
    """GBIF's ``q`` is free text without boolean support: one query per term."""
    out: dict[str, Record] = {}
    for term in terms:
        plain = term.replace('"', "")
        try:
            for item in iter_datasets(session, plain, max_records=max_per_term):
                rec = to_record(item)
                if rec.publication_year and not (from_year <= rec.publication_year <= to_year):
                    continue
                out.setdefault(rec.key, rec)
        except Exception as exc:  # noqa: BLE001
            log.warning("GBIF query %r failed: %s", term, exc)
    return list(out.values())

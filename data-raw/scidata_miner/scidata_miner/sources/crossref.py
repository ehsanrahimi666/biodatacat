"""Crossref adapter -- completeness cross-check and abstract backfill."""

from __future__ import annotations

import logging
from typing import Iterator

from ..config import CROSSREF_BASE
from ..net import PoliteSession
from ..records import Record, clean_text, normalise_doi

log = logging.getLogger(__name__)

SELECT_FIELDS = ",".join(["DOI", "title", "abstract", "issued", "published",
                          "container-title", "type", "subject", "author", "URL"])


def iter_works(session: PoliteSession, issn: str, from_date: str | None = None,
               to_date: str | None = None, rows: int = 500,
               max_records: int | None = None) -> Iterator[dict]:
    cursor = "*"
    seen = 0
    filters = []
    if from_date:
        filters.append(f"from-pub-date:{from_date}")
    if to_date:
        filters.append(f"until-pub-date:{to_date}")
    while cursor:
        params = {"rows": rows, "cursor": cursor, "select": SELECT_FIELDS,
                  "mailto": session.mailto}
        if filters:
            params["filter"] = ",".join(filters)
        payload = session.get_json(f"{CROSSREF_BASE}/journals/{issn}/works", params)
        if not payload:
            return
        message = payload.get("message") or {}
        items = message.get("items") or []
        if not items:
            return
        for item in items:
            yield item
            seen += 1
            if max_records and seen >= max_records:
                return
        cursor = message.get("next-cursor")


def _date_parts(item: dict) -> tuple[str | None, int | None]:
    for key in ("published", "issued", "published-online", "published-print"):
        parts = ((item.get(key) or {}).get("date-parts") or [[]])[0]
        if parts and parts[0]:
            y = int(parts[0])
            m = int(parts[1]) if len(parts) > 1 else 1
            d = int(parts[2]) if len(parts) > 2 else 1
            return f"{y:04d}-{m:02d}-{d:02d}", y
    return None, None


def to_paper(item: dict, source: str | None = None) -> Record:
    date, year = _date_parts(item)
    titles = item.get("title") or []
    containers = item.get("container-title") or []
    return Record(
        doi=normalise_doi(item.get("DOI")), kind="data_paper", source=source,
        title=clean_text(titles[0]) if titles else None,
        abstract=clean_text(item.get("abstract")),
        journal=containers[0] if containers else None,
        publication_date=date, publication_year=year, type=item.get("type"),
        authors=[" ".join(filter(None, [a.get("given"), a.get("family")])).strip()
                 for a in (item.get("author") or [])],
        sources=["crossref"],
    )


def harvest(session: PoliteSession, issn: str, source: str | None = None, **kwargs) -> list[Record]:
    return [to_paper(i, source) for i in iter_works(session, issn, **kwargs)]

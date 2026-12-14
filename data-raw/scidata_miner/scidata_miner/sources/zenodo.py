"""Zenodo adapter.

Zenodo moved to InvenioRDM in late 2023 and the legacy parameter set
(``sort=mostrecent`` etc.) is no longer reliably accepted. The exact accepted
set could not be verified offline, so this adapter tries a short ladder of
parameter variants, remembers the first one that works, and — if a combined
boolean query is rejected — falls back to one query per term. Every 400 is
logged with the server's own message so the cause is visible.
"""

from __future__ import annotations

import logging
import time
from typing import Iterator

from ..config import ZENODO_BASE
from ..net import HostUnavailable, PoliteSession
from ..records import Record, clean_text, normalise_doi

log = logging.getLogger(__name__)

# Tried in order; the first that returns 200 is reused for the rest of the run.
PAGE_SIZE_ANON = 25          # hard limit for unauthenticated requests
PAGE_SIZE_AUTH = 100         # with a personal access token (free: zenodo.org -> Applications)

PARAM_VARIANTS: list[dict] = [
    {"type": "dataset", "sort": "newest"},
    {"type": "dataset", "sort": "bestmatch"},
    {"type": "dataset"},
    {"resource_type": "dataset", "sort": "newest"},
    {},
]
_working_variant: dict | None = None


def page_size(session: PoliteSession) -> int:
    return PAGE_SIZE_AUTH if getattr(session, "host_headers", {}).get("zenodo.org") else PAGE_SIZE_ANON


def _page(session: PoliteSession, query: str, size: int, page: int, variant: dict) -> dict | None:
    params = {"q": query, "size": size, "page": page, "allversions": "false", **variant}
    return session.get_json(f"{ZENODO_BASE}/records", params, max_retries=2)


def iter_records(session: PoliteSession, query: str, size: int | None = None,
                 max_records: int | None = None) -> Iterator[dict]:
    global _working_variant
    size = size or page_size(session)
    variants = [_working_variant] if _working_variant is not None else PARAM_VARIANTS
    page = 1
    seen = 0
    while True:
        payload = None
        last_exc: Exception | None = None
        for variant in variants:
            try:
                payload = _page(session, query, size, page, variant)
                _working_variant = variant
                break
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                msg = str(exc)
                if "HTTP 400" not in msg:
                    raise
                if '"size"' in msg:            # page size, not the variant, is the problem: stop trying
                    raise RuntimeError("Zenodo rejected the page size; set ZENODO_TOKEN or lower "
                                       f"PAGE_SIZE_ANON ({msg[-160:]})") from exc
                log.warning("zenodo rejected params %s: %s", variant, msg[-200:])
        if payload is None:
            raise RuntimeError(f"all Zenodo parameter variants rejected: {last_exc}")
        hits = ((payload.get("hits") or {}).get("hits")) or []
        if not hits:
            return
        for h in hits:
            yield h
            seen += 1
            if max_records and seen >= max_records:
                return
        total = (payload.get("hits") or {}).get("total") or 0
        if isinstance(total, dict):
            total = total.get("value", 0)
        if page * size >= total or page * size >= 10000:
            return
        page += 1


def to_record(item: dict, source: str = "zenodo") -> Record:
    md = item.get("metadata") or {}
    doi = normalise_doi(item.get("doi") or md.get("doi") or item.get("conceptdoi"))
    date = md.get("publication_date")
    year = int(date[:4]) if date and date[:4].isdigit() else None
    stats = item.get("stats") or {}
    rtype = md.get("resource_type") or {}
    rtype_name = (rtype.get("type") or rtype.get("id") or "").lower()
    related = [normalise_doi(r.get("identifier")) for r in (md.get("related_identifiers") or [])
               if (r.get("scheme") or "").lower() == "doi"
               and r.get("relation") in {"isSupplementTo", "isReferencedBy", "isCitedBy",
                                         "isDocumentedBy", "isSourceOf"}]
    related = [r for r in related if r and r != doi]
    lic = md.get("license")
    lic = lic.get("id") if isinstance(lic, dict) else lic
    return Record(
        doi=doi, kind="repository_dataset", source=source,
        title=clean_text(md.get("title")), abstract=clean_text(md.get("description"), 4000),
        publication_date=date, publication_year=year, type=rtype_name or "dataset",
        authors=[c.get("name") for c in (md.get("creators") or []) if c.get("name")],
        keywords=[k for k in (md.get("keywords") or []) if isinstance(k, str)],
        repository="Zenodo", dataset_doi=doi,
        dataset_url=(item.get("links") or {}).get("self_html") or (f"https://doi.org/{doi}" if doi else None),
        article_doi=related[0] if related else None, license=lic,
        download_count=stats.get("unique_downloads") or stats.get("downloads"),
        sources=["zenodo"],
        dataset_links=[f"https://doi.org/{doi}"] if doi else [],
        dataset_repositories=["Zenodo"], linked_keys=related,
    )


def _collect(session: PoliteSession, query: str, from_year: int, to_year: int,
             max_records: int | None, out: dict[str, Record]) -> None:
    for h in iter_records(session, query, max_records=max_records):
        rec = to_record(h)
        if rec.type and "dataset" not in rec.type and _working_variant == {}:
            continue                                     # type filter fell back to client side
        if rec.publication_year and not (from_year <= rec.publication_year <= to_year):
            continue
        out.setdefault(rec.key, rec)


def search(session: PoliteSession, terms: list[str], from_year: int, to_year: int,
           max_records: int | None = 2000) -> list[Record]:
    out: dict[str, Record] = {}
    combined = "(" + " OR ".join(terms) + ")"
    try:
        _collect(session, combined, from_year, to_year, max_records, out)
        return list(out.values())
    except HostUnavailable:
        raise                                    # let the stage wait for the breaker and retry
    except Exception as exc:  # noqa: BLE001
        log.warning("zenodo combined query failed (%s); pausing 30 s, then one query per term", str(exc)[-160:])
        time.sleep(30)                           # 504s mean Zenodo is overloaded; give it a moment
    per_term = max(100, (max_records or 2000) // max(1, len(terms)))
    for term in terms:
        try:
            _collect(session, term, from_year, to_year, per_term, out)
        except HostUnavailable:
            raise
        except Exception as exc:  # noqa: BLE001
            log.warning("zenodo term %r failed: %s", term, str(exc)[-160:])
    return list(out.values())

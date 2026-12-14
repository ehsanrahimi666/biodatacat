"""DataCite adapter -- the cross-repository sweep.

DataCite holds the DOI metadata of Zenodo, Dryad, figshare, PANGAEA,
Dataverse, GBIF, 4TU, the DAACs and thousands more. Two things make it
valuable beyond search: ``relatedIdentifiers`` (dataset -> article links, so
we can find the paper behind a dataset in *any* journal) and ``geoLocations``.
"""

from __future__ import annotations

import logging
from typing import Iterator

from ..config import DATACITE_BASE, REPO_DOI_PREFIXES
from ..net import PoliteSession
from ..records import Record, clean_text, normalise_doi

log = logging.getLogger(__name__)

ARTICLE_RELATIONS = {"IsSupplementTo", "IsReferencedBy", "IsCitedBy",
                     "IsDescribedBy", "IsSourceOf", "IsDocumentedBy"}


def build_query(terms: list[str], from_year: int, to_year: int) -> str:
    topic = " OR ".join(terms)
    return f"({topic}) AND publicationYear:[{from_year} TO {to_year}]"


def iter_dois(session: PoliteSession, query: str, resource_type: str | None = "Dataset",
              page_size: int = 500, max_records: int | None = None) -> Iterator[dict]:
    params = {"query": query, "page[size]": page_size, "page[cursor]": 1}
    if resource_type:
        params["resource-type-id"] = resource_type.lower()
    url = f"{DATACITE_BASE}/dois"
    seen = 0
    while url:
        payload = session.get_json(url, params)
        params = None
        if not payload:
            return
        for item in payload.get("data") or []:
            yield item
            seen += 1
            if max_records and seen >= max_records:
                return
        url = (payload.get("links") or {}).get("next")


def _publisher_name(publisher) -> str | None:
    return publisher.get("name") if isinstance(publisher, dict) else publisher


def to_record(item: dict, source: str = "datacite") -> Record:
    attrs = item.get("attributes") or {}
    titles = attrs.get("titles") or []
    descs = attrs.get("descriptions") or []
    doi = normalise_doi(attrs.get("doi"))
    prefix = doi.split("/", 1)[0] if doi else ""
    repo = REPO_DOI_PREFIXES.get(prefix) or _publisher_name(attrs.get("publisher"))
    related = [normalise_doi(r.get("relatedIdentifier"))
               for r in (attrs.get("relatedIdentifiers") or [])
               if (r.get("relatedIdentifierType") or "").upper() == "DOI"
               and r.get("relationType") in ARTICLE_RELATIONS]
    related = [r for r in related if r and r != doi]
    geo = []
    for g in attrs.get("geoLocations") or []:
        if g.get("geoLocationPlace"):
            geo.append(g["geoLocationPlace"])
        elif g.get("geoLocationBox"):
            geo.append("bbox")
        elif g.get("geoLocationPoint"):
            geo.append("point")
    rights = attrs.get("rightsList") or [{}]
    year = attrs.get("publicationYear")
    return Record(
        doi=doi, kind="repository_dataset", source=source,
        title=clean_text(titles[0].get("title")) if titles else None,
        abstract=clean_text(descs[0].get("description"), 4000) if descs else None,
        publication_year=int(year) if str(year).isdigit() else None,
        type=(attrs.get("types") or {}).get("resourceTypeGeneral"),
        authors=[c.get("name") for c in (attrs.get("creators") or []) if c.get("name")],
        keywords=[s.get("subject") for s in (attrs.get("subjects") or []) if s.get("subject")],
        repository=repo, dataset_doi=doi, dataset_url=attrs.get("url"),
        article_doi=related[0] if related else None,
        license=rights[0].get("rightsIdentifier") or rights[0].get("rights"),
        cited_by_count=attrs.get("citationCount"),
        download_count=attrs.get("downloadCount") or attrs.get("viewCount"),
        geo_locations=geo, sources=["datacite"],
        dataset_links=[f"https://doi.org/{doi}"] if doi else [],
        dataset_repositories=[repo] if repo else [],
        linked_keys=related,
    )


def search(session: PoliteSession, terms: list[str], from_year: int, to_year: int,
           max_records: int | None = 3000) -> list[Record]:
    q = build_query(terms, from_year, to_year)
    out = []
    for i in iter_dois(session, q, max_records=max_records):
        rec = to_record(i)
        if rec.publication_year and not (from_year <= rec.publication_year <= to_year):
            continue
        out.append(rec)
    return out

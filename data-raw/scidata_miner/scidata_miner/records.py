"""Normalised record model shared by every source (journals and repositories)."""

from __future__ import annotations

import html
import re
import unicodedata
from dataclasses import asdict, dataclass, field
from typing import Any, Iterable

_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")
_JATS_LABEL_RE = re.compile(r"^\s*abstract\s*[:.]?\s*", re.IGNORECASE)


def normalise_doi(doi: str | None) -> str | None:
    """Lower-case, strip URL/`doi:` prefixes and trailing punctuation."""
    if not doi:
        return None
    doi = str(doi).strip()
    doi = re.sub(r"^(?:https?://)?(?:dx\.)?doi\.org/", "", doi, flags=re.IGNORECASE)
    doi = re.sub(r"^doi:\s*", "", doi, flags=re.IGNORECASE)
    doi = doi.rstrip(").,;")
    return doi.lower() or None


def clean_text(value: str | None, max_len: int | None = None) -> str | None:
    """Strip JATS/HTML markup, unescape entities, collapse whitespace."""
    if not value:
        return None
    text = _TAG_RE.sub(" ", str(value))
    text = html.unescape(text)
    text = unicodedata.normalize("NFKC", text)
    text = _WS_RE.sub(" ", text).strip()
    text = _JATS_LABEL_RE.sub("", text)
    if max_len and len(text) > max_len:
        text = text[:max_len].rsplit(" ", 1)[0] + " …"
    return text or None


def reconstruct_abstract(inverted_index: dict[str, list[int]] | None,
                         max_words: int = 20000) -> str | None:
    """Rebuild plain text from an OpenAlex ``abstract_inverted_index``."""
    if not inverted_index:
        return None
    positions: list[tuple[int, str]] = []
    for word, idxs in inverted_index.items():
        for i in idxs:
            positions.append((i, word))
        if len(positions) > max_words:
            break
    if not positions:
        return None
    positions.sort(key=lambda t: t[0])
    return clean_text(" ".join(word for _, word in positions))


@dataclass
class Record:
    """One dataset-bearing object: a data paper, a repository dataset, or a
    regular article that links to data."""

    # identity ------------------------------------------------------------ #
    doi: str | None = None            # primary DOI (article for papers, dataset for repositories)
    kind: str = "data_paper"          # data_paper | repository_dataset | article_with_data
    source: str | None = None         # scientific-data | dryad | zenodo | gbif | datacite | europepmc-any …
    # bibliographic ------------------------------------------------------- #
    title: str | None = None
    abstract: str | None = None
    journal: str | None = None
    publication_date: str | None = None
    publication_year: int | None = None
    type: str | None = None
    language: str | None = None
    authors: list[str] = field(default_factory=list)
    keywords: list[str] = field(default_factory=list)
    openalex_id: str | None = None
    pmid: str | None = None
    pmcid: str | None = None
    oa_url: str | None = None
    openalex_topics: list[str] = field(default_factory=list)
    openalex_fields: list[str] = field(default_factory=list)
    mesh_terms: list[str] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)
    # dataset-specific ---------------------------------------------------- #
    repository: str | None = None
    dataset_doi: str | None = None
    dataset_url: str | None = None
    article_doi: str | None = None    # for repository datasets: the paper behind them
    article_title: str | None = None
    license: str | None = None
    record_count: int | None = None   # e.g. GBIF occurrence count
    download_count: int | None = None
    cited_by_count: int | None = None
    geo_locations: list[str] = field(default_factory=list)
    # derived ------------------------------------------------------------- #
    relevance: float | None = None
    semantic_score: float | None = None
    usefulness: float | None = None
    impact: float | None = None
    matched_topics: list[str] = field(default_factory=list)
    topic_hits: dict[str, int] = field(default_factory=dict)
    term_hits: dict[str, int] = field(default_factory=dict)
    n_core_topics: int = 0
    selected: bool = False
    excluded_reason: str | None = None
    data_kind: str | None = None
    data_summary: str | None = None
    dl_ready: bool = False
    dl_score: float | None = None
    dl_modality: list[str] = field(default_factory=list)
    dl_annotation: list[str] = field(default_factory=list)
    spatial_scope: str | None = None
    dataset_links: list[str] = field(default_factory=list)
    dataset_repositories: list[str] = field(default_factory=list)
    fulltext_checked: bool = False
    linked_keys: list[str] = field(default_factory=list)

    @property
    def key(self) -> str:
        return self.doi or self.openalex_id or self.dataset_url or (self.title or "").lower()

    @property
    def dataset_key(self) -> str:
        """Identity of the *dataset* (not the paper) for unique counting."""
        return self.dataset_doi or self.doi or self.key

    @property
    def search_text(self) -> str:
        return " ".join(filter(None, [self.title, self.abstract, " ".join(self.keywords)]))

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


Paper = Record   # backwards-compatible alias

_LIST_FIELDS = ("authors", "keywords", "openalex_topics", "openalex_fields",
                "mesh_terms", "sources", "matched_topics", "dataset_links",
                "dataset_repositories", "geo_locations", "linked_keys", "dl_modality", "dl_annotation")
_SKIP_MERGE = ("topic_hits", "term_hits")


def merge(primary: Record, other: Record) -> Record:
    """Fill gaps in ``primary`` from ``other`` (primary wins on conflicts)."""
    for name, value in other.to_dict().items():
        if name in _SKIP_MERGE:
            continue
        if name in _LIST_FIELDS:
            merged = list(dict.fromkeys(getattr(primary, name) + (value or [])))
            setattr(primary, name, merged)
        elif getattr(primary, name) in (None, "", 0, False) and value not in (None, "", False):
            setattr(primary, name, value)
    return primary


def merge_all(*groups: Iterable[Record]) -> dict[str, Record]:
    """Merge several record streams into one DOI-keyed index."""
    index: dict[str, Record] = {}
    for group in groups:
        for rec in group:
            key = rec.key
            if not key:
                continue
            if key in index:
                merge(index[key], rec)
            else:
                index[key] = rec
    return index

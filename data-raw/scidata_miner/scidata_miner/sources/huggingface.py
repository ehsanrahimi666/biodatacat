"""Hugging Face Hub datasets adapter -- the main home of deep-learning datasets.

Free, no key. The search endpoint returns tags (modality, task, size, licence)
and download counts; the README (dataset card) is fetched for a capped number
of hits to obtain a description.
"""

from __future__ import annotations

import logging
import re
from typing import Iterator

from ..config import HF_SEARCH_TERMS, HUGGINGFACE_BASE
from ..net import PoliteSession
from ..records import Record, clean_text

log = logging.getLogger(__name__)

_FRONT_MATTER = re.compile(r"^---\s*\n.*?\n---\s*\n", re.DOTALL)


def iter_datasets(session: PoliteSession, query: str, limit: int = 100) -> Iterator[dict]:
    payload = session.get_json(f"{HUGGINGFACE_BASE}/api/datasets",
                               {"search": query, "limit": limit, "sort": "downloads",
                                "direction": -1, "full": "true"}, max_retries=2)
    for item in payload or []:
        if isinstance(item, dict) and item.get("id") and not item.get("private"):
            yield item


def fetch_card(session: PoliteSession, dataset_id: str, max_chars: int = 4000) -> str | None:
    try:
        text = session.get_text(f"{HUGGINGFACE_BASE}/datasets/{dataset_id}/raw/main/README.md",
                                accept="text/plain", max_retries=1)
    except Exception as exc:  # noqa: BLE001
        log.debug("no card for %s: %s", dataset_id, exc)
        return None
    if not text:
        return None
    text = _FRONT_MATTER.sub("", text)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", text)          # images
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)         # links -> text
    text = re.sub(r"[#*`>|]+", " ", text)
    return clean_text(text, max_chars)


def to_record(item: dict, source: str = "huggingface") -> Record:
    ds_id = item["id"]
    tags = [t for t in (item.get("tags") or []) if isinstance(t, str)]
    card = item.get("cardData") or {}
    lic = next((t.split(":", 1)[1] for t in tags if t.startswith("license:")), None)
    created = item.get("createdAt") or item.get("lastModified") or ""
    year = int(created[:4]) if created[:4].isdigit() else None
    title = card.get("pretty_name") or ds_id.split("/")[-1].replace("_", " ").replace("-", " ")
    return Record(
        doi=f"hf:{ds_id}", kind="repository_dataset", source=source,
        title=clean_text(title), abstract=clean_text(item.get("description")),
        publication_date=created[:10] or None, publication_year=year, type="dataset",
        authors=[item.get("author")] if item.get("author") else [],
        keywords=tags, repository="Hugging Face",
        dataset_url=f"{HUGGINGFACE_BASE}/datasets/{ds_id}", license=lic,
        download_count=item.get("downloads"), cited_by_count=item.get("likes"),
        sources=["huggingface"],
        dataset_links=[f"{HUGGINGFACE_BASE}/datasets/{ds_id}"], dataset_repositories=["Hugging Face"],
    )


def search(session: PoliteSession, terms: list[str], from_year: int, to_year: int,
           max_per_term: int = 100, card_limit: int = 300, topic: str | None = None) -> list[Record]:
    """``terms`` are ignored in favour of single-token ``HF_SEARCH_TERMS[topic]``
    when a topic is given (Hugging Face matches repository names only)."""
    tokens = HF_SEARCH_TERMS.get(topic or "", None) or [t.replace('"', "").split()[0] for t in terms]
    out: dict[str, Record] = {}
    for token in tokens:
        try:
            for item in iter_datasets(session, token, limit=max_per_term):
                rec = to_record(item)
                if rec.publication_year and not (from_year <= rec.publication_year <= to_year):
                    continue
                out.setdefault(rec.key, rec)
        except Exception as exc:  # noqa: BLE001
            log.warning("Hugging Face query %r failed: %s", token, exc)
    ranked = sorted(out.values(), key=lambda r: -(r.download_count or 0))
    for rec in ranked[:card_limit]:
        if not rec.abstract:
            rec.abstract = fetch_card(session, rec.doi[3:])
    return list(out.values())

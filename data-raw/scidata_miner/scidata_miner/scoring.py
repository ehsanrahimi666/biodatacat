"""Relevance, scope and usefulness scoring.

Evidence channels are kept separate and all exported so that the final cut is
a decision the user can see and defend:

* lexicon ``relevance`` (transparent regex, saturating);
* OpenAlex curated fields (vocabulary-drift-proof);
* optional semantic similarity;
* ``usefulness`` -- a documented composite for *ranking* inside the report.
"""

from __future__ import annotations

import logging
import math
import re
from typing import Iterable, Sequence

from .config import (CORE_TOPICS, DL_LEXICON, DL_MODALITY_LABELS, IMPACT_SATURATION, RECENCY_RANGE, SCOPE_PATTERNS,
                     SCOPE_PRIORITY, SCOPE_WEIGHT, TARGET_OPENALEX_FIELDS, TOPIC_LEXICON,
                     TOPIC_WEIGHTS, USEFULNESS_WEIGHTS)
from .describe import describe
from .records import Record

log = logging.getLogger(__name__)


def _compile(lexicon: dict[str, list[str]]) -> dict[str, re.Pattern]:
    return {topic: re.compile(r"\b(?:" + "|".join(f"(?:{f})" for f in frags) + r")\b", re.IGNORECASE)
            for topic, frags in lexicon.items()}


TOPIC_RE = _compile(TOPIC_LEXICON)
DL_RE = _compile(DL_LEXICON)
SCOPE_RE = _compile(SCOPE_PATTERNS)
TERM_RE = {topic: [(frag, re.compile(rf"\b(?:{frag})\b", re.IGNORECASE)) for frag in frags]
           for topic, frags in TOPIC_LEXICON.items()}


def score_text(text: str) -> tuple[dict[str, int], float, list[str], int]:
    """``(hits_per_topic, relevance, matched_topics, n_core_topics)``.

    ``log1p`` saturation stops a record that says "bee" forty times from
    outranking one that genuinely spans four topics.
    """
    if not text:
        return {}, 0.0, [], 0
    hits = {t: len(rx.findall(text)) for t, rx in TOPIC_RE.items()}
    hits = {t: n for t, n in hits.items() if n}
    matched = sorted(hits, key=lambda t: (-hits[t], t))
    raw = sum(TOPIC_WEIGHTS.get(t, 1.0) * math.log1p(n) for t, n in hits.items())
    ceiling = sum(TOPIC_WEIGHTS.values()) * math.log1p(5)
    relevance = min(1.0, raw / ceiling) if ceiling else 0.0
    return hits, round(relevance, 4), matched, len(set(matched) & CORE_TOPICS)


def term_hits(text: str, topics: Iterable[str]) -> dict[str, int]:
    """Which individual lexicon terms fired (feeds the per-keyword report table)."""
    out: dict[str, int] = {}
    if not text:
        return out
    for topic in topics:
        for frag, rx in TERM_RE.get(topic, []):
            n = len(rx.findall(text))
            if n:
                out[f"{topic}:{frag}"] = n
    return out


def classify_scope(text: str, title: str | None = None) -> str:
    """Coarse spatial extent. The title is decisive when it names a scope
    ("… in the Mid-Atlantic United States" beats an abstract that mentions
    "global pollinator declines"); otherwise title+abstract with priority
    global > continental > national > local."""
    for candidate in ((title or ""), text or ""):
        if not candidate:
            continue
        found = {s for s, rx in SCOPE_RE.items() if rx.search(candidate)}
        for scope in SCOPE_PRIORITY:
            if scope in found:
                return scope
    return "unknown"


def impact_score(rec: Record) -> float:
    n = max(rec.cited_by_count or 0, rec.download_count or 0)
    return round(min(1.0, math.log1p(n) / math.log1p(IMPACT_SATURATION)), 4)


def classify_dl(rec: Record) -> tuple[bool, float, list[str], list[str]]:
    """Deep-learning readiness: a data modality plus annotation or ML framing.

    Returns ``(dl_ready, dl_score, modalities, annotation_terms)``. Hugging Face
    tags (``modality:image`` …) are honoured when present.
    """
    text = rec.search_text
    hits = {k: len(rx.findall(text)) for k, rx in DL_RE.items()}
    modalities = [DL_MODALITY_LABELS[k] for k in DL_MODALITY_LABELS if hits.get(k)]
    for kw in rec.keywords:                     # Hugging Face tags
        if kw.startswith("modality:"):
            m = kw.split(":", 1)[1]
            if m not in modalities:
                modalities.append(m)
    ann = hits.get("annotation", 0)
    ml = hits.get("ml_framing", 0)
    hf = any(k.startswith("task_categories:") for k in rec.keywords)
    modal_hits = sum(hits.get(k, 0) for k in DL_MODALITY_LABELS)
    score = min(1.0, (0.7 * math.log1p(modal_hits) + 1.3 * math.log1p(ann) + 0.5 * math.log1p(ml))
                / (2.5 * math.log1p(6)))
    # A modality plus *annotation* evidence (labels, boxes, masks, splits, benchmark) -- or a
    # Hugging Face task tag. ML framing alone is not enough: a land-cover product made with a
    # classifier is an ML *output*, not a training dataset.
    ready = bool(modalities) and (ann >= 1 or hf)
    annotation_terms = []
    for frag, rx in TERM_RE_DL["annotation"]:
        if rx.search(text):
            annotation_terms.append(frag)
    return ready, round(score, 4), modalities, annotation_terms[:6]


TERM_RE_DL = {k: [(frag, re.compile(rf"\b(?:{frag})\b", re.IGNORECASE)) for frag in frags]
              for k, frags in DL_LEXICON.items()}


def usefulness_score(rec: Record) -> float:
    """Composite used only for *ranking* inside the summary tables."""
    w = USEFULNESS_WEIGHTS
    lo, hi = RECENCY_RANGE
    year = rec.publication_year or lo
    recency = min(1.0, max(0.0, (year - lo) / max(1, hi - lo)))
    has_link = 1.0 if (rec.dataset_doi or rec.dataset_links) else 0.0
    score = (w["relevance"] * (rec.relevance or 0)
             + w["scope"] * SCOPE_WEIGHT.get(rec.spatial_scope or "unknown", 0.35)
             + w["impact"] * (rec.impact or 0)
             + w["has_link"] * has_link
             + w["recency"] * recency)
    return round(score, 4)


def keep(rec: Record, min_relevance: float = 0.12, require_core: bool = True,
         use_openalex_fields: bool = True) -> bool:
    lexicon_ok = (rec.relevance or 0) >= min_relevance
    if require_core:
        lexicon_ok = lexicon_ok and rec.n_core_topics >= 1
    if lexicon_ok:
        return True
    if use_openalex_fields and set(rec.openalex_fields) & TARGET_OPENALEX_FIELDS:
        return (rec.relevance or 0) >= min_relevance * 0.6
    return False


def annotate(records: Iterable[Record], min_relevance: float = 0.12,
             require_core: bool = True) -> list[Record]:
    out = []
    for rec in records:
        text = rec.search_text
        hits, relevance, matched, n_core = score_text(text)
        rec.topic_hits = hits
        rec.relevance = relevance
        rec.matched_topics = matched
        rec.n_core_topics = n_core
        rec.term_hits = term_hits(text, matched)
        rec.spatial_scope = classify_scope(text, rec.title)
        rec.impact = impact_score(rec)
        rec.dl_ready, rec.dl_score, rec.dl_modality, rec.dl_annotation = classify_dl(rec)
        rec.usefulness = usefulness_score(rec)
        rec.selected = keep(rec, min_relevance, require_core)
        rec.data_kind, rec.data_summary = describe(rec)
        out.append(rec)
    return out


def semantic_rerank(records: Sequence[Record], queries: Sequence[str],
                    model_name: str = "sentence-transformers/allenai-specter",
                    batch_size: int = 64) -> None:
    try:
        from sentence_transformers import SentenceTransformer, util
    except ImportError:
        log.warning("sentence-transformers not installed; skipping semantic rerank")
        return
    texts = [r.search_text for r in records]
    usable = [i for i, t in enumerate(texts) if t.strip()]
    if not usable:
        return
    model = SentenceTransformer(model_name)
    q = model.encode(list(queries), convert_to_tensor=True, normalize_embeddings=True)
    d = model.encode([texts[i] for i in usable], batch_size=batch_size,
                     convert_to_tensor=True, normalize_embeddings=True, show_progress_bar=True)
    sims = util.cos_sim(d, q).max(dim=1).values.tolist()
    for idx, s in zip(usable, sims):
        records[idx].semantic_score = round(float(s), 4)

"""Hard exclusion of records that are not ecological datasets.

Two rules, both auditable:

1. **Title rule** -- one hit from a category's title list excludes
   ("Chromosome-level genome assembly of …", "MRI scans of patients …").
2. **Dominance rule** -- text hits from a category ≥ ``EXCLUSION_TEXT_MIN_HITS``
   *and* ≥ ``EXCLUSION_DOMINANCE`` × core-topic hits. A pollinator survey that
   mentions "DNA barcoding" once for species identification is kept; a paper
   whose abstract is mostly about reads, assemblies and loci is not.

Excluded records are never deleted: they go to ``out/excluded.csv`` with the
reason, so the count can be reported in a PRISMA-style flow.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Iterable, Sequence

from .config import (CORE_TOPICS, EXCLUDE_CATEGORIES, EXCLUSION_DOMINANCE, EXCLUSION_LEXICON,
                     EXCLUSION_TEXT_MIN_HITS)
from .records import Record


def _rx(frags: list[str]) -> re.Pattern:
    return re.compile(r"\b(?:" + "|".join(f"(?:{f})" for f in frags) + r")\b", re.IGNORECASE)


TITLE_RE = {cat: _rx(v["title"]) for cat, v in EXCLUSION_LEXICON.items()}
TEXT_RE = {cat: _rx(v["text"]) for cat, v in EXCLUSION_LEXICON.items()}


def exclusion_reason(rec: Record, categories: Sequence[str] = EXCLUDE_CATEGORIES) -> str | None:
    """Return ``"category:title"`` / ``"category:dominance"`` or ``None``."""
    title = rec.title or ""
    for cat in categories:
        if TITLE_RE[cat].search(title):
            return f"{cat}:title"
    text = rec.search_text
    core_hits = sum(rec.topic_hits.get(t, 0) for t in CORE_TOPICS)
    for cat in categories:
        n = len(TEXT_RE[cat].findall(text))
        if n >= EXCLUSION_TEXT_MIN_HITS and n >= EXCLUSION_DOMINANCE * max(core_hits, 1):
            return f"{cat}:dominance"
    return None


def apply_exclusions(records: Iterable[Record],
                     categories: Sequence[str] = EXCLUDE_CATEGORIES) -> tuple[list[Record], list[Record]]:
    """Split into (kept, excluded); sets ``excluded_reason`` on the latter."""
    kept, excluded = [], []
    for rec in records:
        reason = exclusion_reason(rec, categories) if categories else None
        rec.excluded_reason = reason
        if reason:
            rec.selected = False
            excluded.append(rec)
        else:
            kept.append(rec)
    return kept, excluded


def exclusion_summary(excluded: Sequence[Record]) -> Counter:
    return Counter((r.excluded_reason or "?").split(":")[0] for r in excluded)

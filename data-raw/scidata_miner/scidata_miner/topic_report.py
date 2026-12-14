"""Per-topic deliverables: one Excel (every record touching the topic, no
relevance filter) and one large Word summary (top-N tables with a one-line
"what it provides" under every title)."""

from __future__ import annotations

import datetime as dt
import logging
from collections import Counter
from pathlib import Path
from typing import Sequence

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt, RGBColor

from .config import EXCLUSION_TEXT_MIN_HITS, TOPIC_LABELS, TOPIC_LEXICON, TOPIC_REPORT_TOP_N, USEFULNESS_WEIGHTS
from .records import Record
from .report import (SOURCE_LABELS, _best_link, _clean_frag, _landscape, _para, _repo, _shade, _table, _title,
                     HEADER_FILL, ZEBRA_FILL, _set_cell, _hyperlink)

log = logging.getLogger(__name__)


def topic_members(records: Sequence[Record], topic: str) -> list[Record]:
    """Every non-excluded record that touches the topic at all: ≥1 lexicon hit
    or found by a repository query for it. No relevance threshold."""
    return [r for r in records if not r.excluded_reason
            and (r.topic_hits.get(topic, 0) >= 1 or f"query:{topic}" in r.keywords)]


# --------------------------------------------------------------------------- #
# Excel
# --------------------------------------------------------------------------- #
TOPIC_XLSX_COLUMNS = [
    "title", "data_kind", "data_summary", "publication_year", "spatial_scope", "source", "kind", "journal",
    "repository", "dataset_doi", "link", "article_doi", "usefulness", "relevance", "topic_hits_this_topic",
    "matched_terms_this_topic", "selected", "dl_ready", "dl_modality", "dl_annotation", "matched_topics",
    "license", "record_count", "cited_by_count", "download_count", "impact", "type", "authors", "keywords",
    "pmcid", "doi", "abstract",
]


def _rows_for_topic(members: Sequence[Record], topic: str, abstract_chars: int | None) -> list[dict]:
    rows = []
    for r in sorted(members, key=lambda x: -(x.usefulness or 0)):
        _, url = _best_link(r)
        terms = [k.split(":", 1)[1] for k in r.term_hits if k.startswith(topic + ":")]
        rows.append({
            "title": r.title, "data_kind": r.data_kind, "data_summary": r.data_summary,
            "publication_year": r.publication_year, "spatial_scope": r.spatial_scope, "source": r.source,
            "kind": r.kind, "journal": r.journal, "repository": _repo(r), "dataset_doi": r.dataset_doi,
            "link": url, "article_doi": r.article_doi, "usefulness": r.usefulness, "relevance": r.relevance,
            "topic_hits_this_topic": r.topic_hits.get(topic, 0),
            "matched_terms_this_topic": "; ".join(_clean_frag(t) for t in terms),
            "selected": r.selected, "dl_ready": r.dl_ready, "dl_modality": ", ".join(r.dl_modality),
            "dl_annotation": ", ".join(_clean_frag(a) for a in r.dl_annotation),
            "matched_topics": "; ".join(r.matched_topics), "license": r.license, "record_count": r.record_count,
            "cited_by_count": r.cited_by_count, "download_count": r.download_count, "impact": r.impact,
            "type": r.type, "authors": "; ".join(r.authors[:10]), "keywords": "; ".join(r.keywords),
            "pmcid": r.pmcid, "doi": r.doi,
            "abstract": (r.abstract or "")[:abstract_chars] if abstract_chars else (r.abstract or ""),
        })
    return rows


def build_topic_xlsx(records: Sequence[Record], topic: str, out_path: str | Path,
                     abstract_chars: int = 1500) -> tuple[Path, int]:
    import pandas as pd
    members = topic_members(records, topic)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    from .pipeline import excel_safe_df
    df = excel_safe_df(pd.DataFrame(_rows_for_topic(members, topic, abstract_chars), columns=TOPIC_XLSX_COLUMNS))
    full = pd.DataFrame(_rows_for_topic(members, topic, None), columns=TOPIC_XLSX_COLUMNS)
    full.to_csv(out_path.with_suffix(".csv"), index=False)
    with pd.ExcelWriter(out_path, engine="openpyxl") as xw:
        df.to_excel(xw, sheet_name="records", index=False)
        ov = []
        for scope in ("global", "continental", "national", "local", "unknown"):
            sub = [r for r in members if (r.spatial_scope or "unknown") == scope]
            ov.append({"spatial_scope": scope, "records": len(sub),
                       "with_link": sum(1 for r in sub if r.dataset_doi or r.dataset_links),
                       "dl_ready": sum(1 for r in sub if r.dl_ready)})
        pd.DataFrame(ov).to_excel(xw, sheet_name="by_scope", index=False)
        by_src = Counter(r.source for r in members)
        pd.DataFrame([{"source": SOURCE_LABELS.get(k, k), "records": v} for k, v in by_src.most_common()]
                     ).to_excel(xw, sheet_name="by_source", index=False)
        by_kind = Counter(r.data_kind for r in members)
        pd.DataFrame([{"data_kind": k, "records": v} for k, v in by_kind.most_common()]
                     ).to_excel(xw, sheet_name="by_data_kind", index=False)
        by_year = Counter(r.publication_year for r in members if r.publication_year)
        pd.DataFrame([{"year": y, "records": by_year[y]} for y in sorted(by_year)]
                     ).to_excel(xw, sheet_name="by_year", index=False)
    return out_path, len(members)


# --------------------------------------------------------------------------- #
# Word
# --------------------------------------------------------------------------- #
HEAD = ("#", "Dataset / paper — what it provides", "Year", "Scope", "Source", "Repository", "Link", "Impact", "Score")
WID = (0.3, 4.6, 0.45, 0.75, 0.9, 0.9, 1.4, 0.5, 0.5)
LINK_COL = {6: 9}


def _title_cell(cell, title: str, summary: str | None) -> None:
    """Title on the first line, the one-line description in small grey type below it."""
    cell.text = ""
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(0)
    run = p.add_run(title)
    run.font.size = Pt(8)
    run.bold = True
    if summary:
        p2 = cell.add_paragraph()
        p2.paragraph_format.space_after = Pt(0)
        r2 = p2.add_run(summary)
        r2.font.size = Pt(7)
        r2.italic = True
        r2.font.color.rgb = RGBColor(0x55, 0x55, 0x55)


def _dataset_table(doc, recs: Sequence[Record], top_n: int) -> None:
    rows = []
    for i, r in enumerate(recs[:top_n], 1):
        text, url = _best_link(r)
        rows.append((i, _title(r), r.publication_year or "", (r.spatial_scope or "?").title(),
                     SOURCE_LABELS.get(r.source or "", r.source or ""), _repo(r), text,
                     round(r.impact or 0, 2), round(r.usefulness or 0, 2), url, r.data_summary or ""))
    table = doc.add_table(rows=1, cols=len(HEAD))
    table.style = "Table Grid"
    table.autofit = False
    hdr = table.rows[0]
    from .report import _repeat_header
    _repeat_header(hdr)
    for i, h in enumerate(HEAD):
        _set_cell(hdr.cells[i], h, size=8, bold=True, color="FFFFFF")
        _shade(hdr.cells[i], HEADER_FILL)
    for r_i, row in enumerate(rows):
        cells = table.add_row().cells
        for c_i in range(len(HEAD)):
            if c_i == 1:
                _title_cell(cells[c_i], row[1], row[10])
            elif c_i == 6 and row[9]:
                _set_cell(cells[c_i], row[6], size=8, url=row[9])
            else:
                v = row[c_i]
                _set_cell(cells[c_i], v, size=8,
                          align=WD_ALIGN_PARAGRAPH.RIGHT if isinstance(v, (int, float)) else None)
            if r_i % 2 == 1:
                _shade(cells[c_i], ZEBRA_FILL)
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Inches
    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    table._tbl.tblPr.append(layout)
    for i, w in enumerate(WID):
        table.columns[i].width = Inches(w)
    for row in table.rows:
        for i, w in enumerate(WID):
            row.cells[i].width = Inches(w)
    doc.add_paragraph()


def build_topic_docx(records: Sequence[Record], topic: str, out_path: str | Path,
                     run_meta: dict | None = None, top_n: int = TOPIC_REPORT_TOP_N) -> Path:
    run_meta = run_meta or {}
    label = TOPIC_LABELS.get(topic, topic)
    members = sorted(topic_members(records, topic), key=lambda r: -(r.usefulness or 0))
    out_path = Path(out_path)
    doc = Document()
    _landscape(doc)
    doc.styles["Normal"].font.name = "Calibri"
    doc.styles["Normal"].font.size = Pt(10)

    broad = [r for r in members if r.spatial_scope in ("global", "continental")]
    narrow = [r for r in members if r.spatial_scope not in ("global", "continental")]
    dl = sorted([r for r in members if r.dl_ready], key=lambda r: -(0.5 * (r.usefulness or 0) + 0.5 * (r.dl_score or 0)))
    with_link = sum(1 for r in members if r.dataset_doi or r.dataset_links)

    doc.add_heading(f"{label}: datasets and data papers", level=0)
    _para(doc, f"Generated {dt.date.today().isoformat()} · period {run_meta.get('from_year', '?')}–"
               f"{run_meta.get('to_year', '?')} · {len(members):,} records touch this topic (all of them are in "
               f"{out_path.stem}.xlsx) · {len(broad):,} global/continental · {len(narrow):,} national/regional/unknown · "
               f"{with_link:,} with a resolvable data link · {len(dl):,} deep-learning-ready", size=10, italic=True)
    _para(doc, "How to read. Genomic, molecular and biomedical records were removed before anything else; no other "
               "filter was applied to the Excel file. This document shows the highest-ranked records only. Under "
               "each title, the grey line is a rule-based extraction of what the dataset provides: the kind of data, "
               "the abstract sentence that best describes the data, and any taxa, extent, years, resolution or size "
               "stated in the text. It is extracted, not interpreted — where the abstract is vague the line is vague.",
          size=9)

    doc.add_heading("1. Overview", level=1)
    scopes = ("global", "continental", "national", "local", "unknown")
    c = Counter(r.spatial_scope or "unknown" for r in members)
    _table(doc, ("Scope",) + tuple(s.title() for s in scopes) + ("Total",),
           [("Records",) + tuple(c.get(s, 0) for s in scopes) + (len(members),)],
           (1.2, 1.0, 1.1, 1.0, 1.0, 1.0, 1.0), font=9)
    by_src = Counter(r.source for r in members)
    _table(doc, ("Source", "Records", "With link", "Global", "DL-ready"),
           [(SOURCE_LABELS.get(s, s), n, sum(1 for r in members if r.source == s and (r.dataset_doi or r.dataset_links)),
             sum(1 for r in members if r.source == s and r.spatial_scope == "global"),
             sum(1 for r in members if r.source == s and r.dl_ready)) for s, n in by_src.most_common()],
           (2.4, 1.0, 1.0, 1.0, 1.0), font=9)
    by_kind = Counter(r.data_kind or "?" for r in members)
    _table(doc, ("Kind of data (rule-based)", "Records", "% of topic"),
           [(k, n, round(100 * n / max(1, len(members)), 1)) for k, n in by_kind.most_common(16)],
           (3.2, 1.0, 1.0), font=9)
    by_year = Counter(r.publication_year for r in members if r.publication_year)
    ys = sorted(y for y in by_year if y)
    if ys:
        _table(doc, tuple(str(y) for y in ys), [tuple(by_year[y] for y in ys)], tuple(0.75 for _ in ys), font=9)

    n = 1
    if broad:
        n += 1
        doc.add_heading(f"{n}. Global and continental datasets (top {min(top_n, len(broad))} of {len(broad)})", level=1)
        _dataset_table(doc, broad, top_n)
    if narrow:
        n += 1
        doc.add_heading(f"{n}. National and regional datasets (top {min(top_n, len(narrow))} of {len(narrow)})", level=1)
        _dataset_table(doc, narrow, top_n)
    if dl:
        n += 1
        doc.add_heading(f"{n}. Deep-learning-ready datasets in this topic (top {min(50, len(dl))} of {len(dl)})", level=1)
        _dataset_table(doc, dl, 50)

    term_counts: Counter = Counter()
    for r in members:
        for k in r.term_hits:
            tp, frag = k.split(":", 1)
            if tp == topic:
                term_counts[frag] += 1
    if term_counts:
        n += 1
        doc.add_heading(f"{n}. Which keywords are present", level=1)
        _table(doc, ("Lexicon term", "Records", "% of topic"),
               [(_clean_frag(f), cnt, round(100 * cnt / max(1, len(members)), 1)) for f, cnt in term_counts.most_common(40)],
               (3.0, 1.0, 1.0), font=8)

    n += 1
    doc.add_heading(f"{n}. Notes on method", level=1)
    w = USEFULNESS_WEIGHTS
    _para(doc, f"Membership: ≥ 1 hit from the {len(TOPIC_LEXICON.get(topic, []))}-term lexicon for this topic in the title, "
               "abstract or keywords, or found by a repository search for this topic. Ranking score = "
               f"{w['relevance']}·relevance + {w['scope']}·scope + {w['impact']}·impact + {w['has_link']}·has_link + "
               f"{w['recency']}·recency (ranking only). Exclusions: genomic/DNA/molecular, biomedical/clinical and "
               f"chemistry markers in the title, or ≥ {EXCLUSION_TEXT_MIN_HITS} such terms dominating the abstract; "
               "the removed records are in excluded.csv. 'Impact' = normalised citations or downloads. Spatial scope "
               "and the 'what it provides' line are rule-based extractions and are exported as columns so you can "
               "correct them.", size=9)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(out_path)
    return out_path


def build_all_topic_outputs(records: Sequence[Record], out_dir: str | Path, topics: Sequence[str] | None = None,
                            run_meta: dict | None = None, top_n: int = TOPIC_REPORT_TOP_N) -> list[Path]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for topic in (topics or list(TOPIC_LABELS)):
        try:
            xlsx, n = build_topic_xlsx(records, topic, out_dir / f"{topic}.xlsx")
            written.append(xlsx)
        except Exception as exc:  # noqa: BLE001 - one bad topic must not stop the others
            log.error("topic %s: Excel failed: %s", topic, str(exc)[:200])
            n = -1
        try:
            docx = build_topic_docx(records, topic, out_dir / f"{topic}.docx", run_meta=run_meta, top_n=top_n)
            written.append(docx)
        except Exception as exc:  # noqa: BLE001
            log.error("topic %s: Word failed: %s", topic, str(exc)[:200])
        log.info("topic %-16s %6d records -> done", topic, n)
    return written

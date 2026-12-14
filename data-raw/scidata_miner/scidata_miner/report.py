"""Word summaries: a reader-oriented digest of a very large catalogue.

``build_report(..., mode="all")`` -- the main catalogue (one section per topic).
``build_report(..., mode="dl")``  -- deep-learning-ready datasets only, with
modality and annotation columns.

Both open with a PRISMA-style flow (harvested -> type filter -> exclusions ->
relevant -> with link) and close with methods/provenance, so either document
can go straight into supplementary material.
"""

from __future__ import annotations

import datetime as dt
import logging
from collections import Counter, defaultdict
from pathlib import Path
from typing import Sequence

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

from .config import (CORE_TOPICS, DATA_JOURNALS, DL_ANNOTATION_LABELS, DL_SEARCH_TERMS, EXCLUDE_CATEGORIES,
                     EXCLUSION_TEXT_MIN_HITS, REPORT_TITLE_CHARS, REPORT_TOP_N, SEARCH_TERMS,
                     SEQUENCE_REPOS, TOPIC_LABELS, TOPIC_LEXICON, USEFULNESS_WEIGHTS)
from .exclusion import exclusion_summary
from .records import Record

log = logging.getLogger(__name__)

SOURCE_LABELS = {
    "scientific-data": "Sci. Data", "essd": "ESSD", "data-in-brief": "Data in Brief",
    "gigascience": "GigaScience", "biodiversity-data-journal": "Biodiv. Data J.",
    "data-mdpi": "Data (MDPI)", "geoscience-data-journal": "Geosci. Data J.",
    "gigabyte": "GigaByte", "big-earth-data": "Big Earth Data",
    "data-science-journal": "Data Sci. J.", "check-list": "Check List",
    "bmc-research-notes": "BMC Res. Notes", "environmental-data-science": "Env. Data Sci.",
    "dryad": "Dryad", "zenodo": "Zenodo", "gbif": "GBIF", "datacite": "DataCite",
    "huggingface": "Hugging Face", "europepmc-any": "Journal article",
}
KIND_LABELS = {"data_paper": "Data paper", "repository_dataset": "Repository dataset",
               "article_with_data": "Article with data"}
EXCLUSION_LABELS = {"genomics_molecular": "Genomic / DNA / molecular biology",
                    "biomedical_clinical": "Biomedical / clinical",
                    "chemistry_molecular": "Chemistry / small molecules"}
HEADER_FILL = "1F3864"
ZEBRA_FILL = "EEF2F7"


# --------------------------------------------------------------------------- #
# docx helpers
# --------------------------------------------------------------------------- #
def _shade(cell, hex_fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    tc_pr.append(shd)


def _repeat_header(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    el = OxmlElement("w:tblHeader")
    el.set(qn("w:val"), "true")
    tr_pr.append(el)


def _hyperlink(paragraph, url: str, text: str, size: int = 8) -> None:
    r_id = paragraph.part.relate_to(
        url, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink",
        is_external=True)
    link = OxmlElement("w:hyperlink")
    link.set(qn("r:id"), r_id)
    run = OxmlElement("w:r")
    r_pr = OxmlElement("w:rPr")
    for tag, val in (("w:color", "0563C1"), ("w:u", "single"), ("w:sz", str(size * 2))):
        el = OxmlElement(tag)
        el.set(qn("w:val"), val)
        r_pr.append(el)
    run.append(r_pr)
    t = OxmlElement("w:t")
    t.text = text
    t.set(qn("xml:space"), "preserve")
    run.append(t)
    link.append(run)
    paragraph._p.append(link)


def _set_cell(cell, text, size=8, bold=False, align=None, url=None, color=None) -> None:
    cell.text = ""
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.space_before = Pt(0)
    if align:
        p.alignment = align
    if url:
        _hyperlink(p, url, str(text), size)
        return
    run = p.add_run("" if text is None else str(text))
    run.font.size = Pt(size)
    run.bold = bold
    if color:
        run.font.color.rgb = RGBColor.from_string(color)


def _title_with_summary(cell, title: str, summary: str | None, size: int = 8) -> None:
    cell.text = ""
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(0)
    run = p.add_run(title)
    run.font.size = Pt(size)
    run.bold = True
    if summary:
        p2 = cell.add_paragraph()
        p2.paragraph_format.space_after = Pt(0)
        r2 = p2.add_run(summary)
        r2.font.size = Pt(max(6, size - 1))
        r2.italic = True
        r2.font.color.rgb = RGBColor(0x55, 0x55, 0x55)


def _table(doc, headers, rows, widths_in, links=None, font=8) -> None:
    """``links`` maps a displayed column index -> row index holding its URL."""
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    hdr = table.rows[0]
    _repeat_header(hdr)
    for i, h in enumerate(headers):
        _set_cell(hdr.cells[i], h, size=font, bold=True, color="FFFFFF")
        _shade(hdr.cells[i], HEADER_FILL)
    for r_i, row in enumerate(rows):
        cells = table.add_row().cells
        for c_i in range(len(headers)):
            value = row[c_i] if c_i < len(row) else ""
            url = row[links[c_i]] if links and c_i in links and links[c_i] < len(row) else None
            if isinstance(value, tuple):                      # (title, one-line description)
                _title_with_summary(cells[c_i], value[0], value[1], size=font)
            else:
                align = WD_ALIGN_PARAGRAPH.RIGHT if isinstance(value, (int, float)) else None
                _set_cell(cells[c_i], value, size=font, url=url or None, align=align)
            if r_i % 2 == 1:
                _shade(cells[c_i], ZEBRA_FILL)
    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    table._tbl.tblPr.append(layout)
    for i, w in enumerate(widths_in):
        table.columns[i].width = Inches(w)
    for row in table.rows:
        for i, w in enumerate(widths_in):
            row.cells[i].width = Inches(w)
    doc.add_paragraph()


def _para(doc, text, size=10, italic=False, bold=False):
    p = doc.add_paragraph()
    run = p.add_run(text)
    run.font.size = Pt(size)
    run.italic = italic
    run.bold = bold
    p.paragraph_format.space_after = Pt(4)
    return p


def _landscape(doc) -> None:
    sec = doc.sections[0]
    sec.orientation = WD_ORIENT.LANDSCAPE
    sec.page_width, sec.page_height = sec.page_height, sec.page_width
    for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
        setattr(sec, side, Inches(0.6))


# --------------------------------------------------------------------------- #
# record helpers
# --------------------------------------------------------------------------- #
def _best_link(r: Record) -> tuple[str, str]:
    if r.dataset_doi:
        return f"doi:{r.dataset_doi}", f"https://doi.org/{r.dataset_doi}"
    for l in r.dataset_links:
        if l.startswith("http"):
            return l.replace("https://", "").replace("http://", "")[:48], l
    if r.dataset_url:
        return r.dataset_url.replace("https://", "")[:48], r.dataset_url
    if r.doi and not r.doi.startswith(("hf:", "gbif:")):
        return f"doi:{r.doi}", f"https://doi.org/{r.doi}"
    return "", ""


def _title(r: Record) -> str:
    t = r.title or r.article_title or "(untitled)"
    return t if len(t) <= REPORT_TITLE_CHARS else t[:REPORT_TITLE_CHARS].rsplit(" ", 1)[0] + " …"


def _repo(r: Record) -> str:
    repos = [x for x in ([r.repository] + r.dataset_repositories) if x]
    repos = [x for x in dict.fromkeys(repos) if x not in SEQUENCE_REPOS] or repos
    return ", ".join(repos[:2])


def _in_topic(r: Record, topic: str) -> bool:
    hits = r.topic_hits.get(topic, 0)
    queried = f"query:{topic}" in r.keywords
    need = 1 if topic in CORE_TOPICS else 2
    return hits >= need or (queried and hits >= 1)


def _clean_frag(frag: str) -> str:
    return DL_ANNOTATION_LABELS.get(frag, frag.replace("\\w*", "").replace("\\b", "").replace("?", ""))


def _rows(recs: Sequence[Record], top_n: int, dl: bool) -> list[tuple]:
    rows = []
    for i, r in enumerate(recs[:top_n], 1):
        text, url = _best_link(r)
        base = [i, (_title(r), r.data_summary or ""), r.publication_year or "", (r.spatial_scope or "?").title()]
        if dl:
            base += [", ".join(r.dl_modality) or "?",
                     ", ".join(dict.fromkeys(_clean_frag(a) for a in r.dl_annotation[:4])) or "—"]
        base += [SOURCE_LABELS.get(r.source or "", r.source or ""), _repo(r), text,
                 round(r.impact or 0, 2), round(r.usefulness or 0, 2), url]
        rows.append(tuple(base))
    return rows


HEAD_ALL = ("#", "Dataset / paper title", "Year", "Scope", "Source", "Repository", "Link", "Impact", "Score")
WID_ALL = (0.3, 3.9, 0.45, 0.8, 1.0, 1.0, 1.55, 0.5, 0.5)
LINK_ALL = {6: 9}
HEAD_DL = ("#", "Dataset / paper title", "Year", "Scope", "Modality", "Annotation", "Source", "Repository",
           "Link", "Impact", "Score")
WID_DL = (0.3, 2.85, 0.45, 0.75, 0.85, 1.15, 0.85, 0.85, 1.3, 0.55, 0.5)
LINK_DL = {8: 11}


# --------------------------------------------------------------------------- #
# report
# --------------------------------------------------------------------------- #
def build_report(records: Sequence[Record], out_path: str | Path, run_meta: dict | None = None,
                 top_n: int = REPORT_TOP_N, topics: Sequence[str] | None = None,
                 mode: str = "all", excluded: Sequence[Record] | None = None) -> Path:
    run_meta = run_meta or {}
    excluded = list(excluded or [])
    topics = list(topics or TOPIC_LABELS)
    dl = mode == "dl"
    out_path = Path(out_path)

    doc = Document()
    _landscape(doc)
    doc.styles["Normal"].font.name = "Calibri"
    doc.styles["Normal"].font.size = Pt(10)

    sel_all = [r for r in records if r.selected]
    sel = [r for r in sel_all if r.dl_ready] if dl else sel_all
    dsets = {r.dataset_key for r in sel}
    with_link = [r for r in sel if r.dataset_doi or r.dataset_links]
    heads, wids, lnk = (HEAD_DL, WID_DL, LINK_DL) if dl else (HEAD_ALL, WID_ALL, LINK_ALL)

    if dl:
        doc.add_heading("Deep-learning-ready datasets in ecology, agroecology and Earth observation", level=0)
    else:
        doc.add_heading("Ecological, agroecological and Earth-observation datasets: a harvested catalogue", level=0)
    _para(doc, f"Generated {dt.date.today().isoformat()} · period {run_meta.get('from_year', '?')}–"
               f"{run_meta.get('to_year', '?')} · {len(records):,} records after exclusions · "
               f"{len(sel):,} {'deep-learning-ready and ' if dl else ''}relevant · {len(dsets):,} unique datasets · "
               f"{len(with_link):,} with a resolvable data link", size=10, italic=True)
    if dl:
        _para(doc, "How to read this document. A dataset is 'deep-learning-ready' when its description names a data "
                   "modality (images, video, audio, point clouds, spectral cubes) and either an annotation scheme "
                   "(labels, bounding boxes, segmentation masks, benchmark splits) or an explicit machine-learning "
                   "framing. 'Modality' and 'Annotation' are the terms detected. Sections 2 onward list, per topic, "
                   "global/continental datasets first. Scoring, links and methods are as in the main catalogue.",
              size=9)
    else:
        _para(doc, "How to read this document. Section 1 gives the shape of the catalogue, including what was "
                   "excluded and why. Sections 2 onward list, per topic, the highest-ranked global/continental "
                   "datasets first and national/regional ones second; each row links to the dataset (or the paper "
                   "when no dataset DOI could be resolved). 'Score' is a documented composite for ranking only; "
                   "'Impact' is normalised citations or downloads. The full table is in master.csv / master.xlsx; "
                   "deep-learning-ready datasets have their own document (summary_deep_learning.docx).", size=9)

    # ---------------- 1. overview ------------------------------------------ #
    doc.add_heading("1. Overview", level=1)
    doc.add_heading("1.1 Flow of records", level=2)
    n_harvested = run_meta.get("n_harvested") or (len(records) + len(excluded))
    n_types = run_meta.get("n_type_dropped", 0)
    ex_counts = exclusion_summary(excluded)
    flow = [("Records harvested (all sources, after DOI de-duplication)", n_harvested)]
    if n_types:
        flow.append(("Removed: errata, corrections, editorials, retractions", n_types))
    for cat in EXCLUDE_CATEGORIES:
        flow.append((f"Excluded: {EXCLUSION_LABELS.get(cat, cat)}", ex_counts.get(cat, 0)))
    flow += [("Records in catalogue", len(records)),
             ("Relevant (lexicon screen)", len(sel_all)),
             ("Relevant and deep-learning-ready", sum(1 for r in sel_all if r.dl_ready)),
             ("Relevant with a resolvable data link", sum(1 for r in sel_all if r.dataset_doi or r.dataset_links)),
             ("Relevant and global in scope", sum(1 for r in sel_all if r.spatial_scope == "global"))]
    _table(doc, ("Stage", "Records"), flow, (6.0, 1.2), font=9)

    doc.add_heading("1.2 Records by source", level=2)
    by_src = defaultdict(lambda: [0, 0, 0, 0, 0])
    for r in records:
        b = by_src[r.source or "?"]
        b[0] += 1
        b[1] += int(r.selected)
        b[2] += int(r.selected and r.dl_ready)
        b[3] += int(bool(r.dataset_doi or r.dataset_links))
        b[4] += int(r.selected and r.spatial_scope == "global")
    rows = [(SOURCE_LABELS.get(s, s), KIND_LABELS.get(next((r.kind for r in records if r.source == s), ""), ""),
             *v) for s, v in sorted(by_src.items(), key=lambda kv: -kv[1][0])]
    rows.append(("Total", "", len(records), len(sel_all), sum(1 for r in sel_all if r.dl_ready),
                 sum(1 for r in records if r.dataset_doi or r.dataset_links),
                 sum(1 for r in sel_all if r.spatial_scope == "global")))
    _table(doc, ("Source", "Kind", "In catalogue", "Relevant", "DL-ready", "With data link", "Relevant & global"),
           rows, (2.1, 1.5, 1.0, 0.9, 0.9, 1.1, 1.3), font=9)

    doc.add_heading("1.3 Relevant records by topic and spatial scope", level=2)
    scopes = ("global", "continental", "national", "local", "unknown")
    rows = []
    for t in topics:
        members = [r for r in sel if _in_topic(r, t)]
        c = Counter(r.spatial_scope or "unknown" for r in members)
        rows.append((TOPIC_LABELS.get(t, t), len(members), *[c.get(s, 0) for s in scopes],
                     sum(1 for r in members if r.dataset_doi or r.dataset_links)))
    _table(doc, ("Topic", "Records", "Global", "Continental", "National", "Local", "Unknown", "With link"),
           rows, (2.6, 0.9, 0.9, 1.0, 0.9, 0.8, 0.9, 0.9), font=9)
    _para(doc, "A record can belong to several topics. Core topics (pollination, insects, biodiversity, agroecology, "
               "SDM) count from one lexicon hit; peripheral topics require two.", size=8, italic=True)

    if dl:
        doc.add_heading("1.4 Deep-learning-ready records by topic and modality", level=2)
        mods = ("image", "video", "audio", "point cloud/LiDAR", "spectral")
        rows = []
        for t in topics:
            members = [r for r in sel if _in_topic(r, t)]
            rows.append((TOPIC_LABELS.get(t, t), len(members),
                         *[sum(1 for r in members if m in r.dl_modality) for m in mods]))
        _table(doc, ("Topic", "Records", "Image", "Video", "Audio", "Point cloud", "Spectral"),
               rows, (2.8, 0.9, 0.9, 0.9, 0.9, 1.0, 0.9), font=9)
    else:
        doc.add_heading("1.4 Relevant records by year", level=2)
        years = Counter(r.publication_year for r in sel if r.publication_year)
        ys = sorted(y for y in years if y)
        if ys:
            _table(doc, tuple(str(y) for y in ys), [tuple(years[y] for y in ys)], tuple(0.75 for _ in ys), font=9)

    # ---------------- topic sections --------------------------------------- #
    rank = (lambda r: -(0.5 * (r.usefulness or 0) + 0.5 * (r.dl_score or 0))) if dl else (lambda r: -(r.usefulness or 0))
    n = 1
    for t in topics:
        members = sorted((r for r in sel if _in_topic(r, t)), key=rank)
        if not members:
            continue
        n += 1
        doc.add_heading(f"{n}. {TOPIC_LABELS.get(t, t)}", level=1)
        broad = [r for r in members if r.spatial_scope in ("global", "continental")]
        narrow = [r for r in members if r.spatial_scope not in ("global", "continental")]
        _para(doc, f"{len(members):,} relevant records · {len(broad):,} global/continental · "
                   f"{len(narrow):,} national/regional/unknown · "
                   f"{sum(1 for r in members if r.dataset_doi or r.dataset_links):,} with a data link.",
              size=9, italic=True)
        if broad:
            doc.add_heading(f"{n}.1 Global and continental datasets (top {min(top_n, len(broad))})", level=2)
            _table(doc, heads, _rows(broad, top_n, dl), wids, lnk)
        if narrow:
            doc.add_heading(f"{n}.2 National and regional datasets (top {min(top_n, len(narrow))})", level=2)
            _table(doc, heads, _rows(narrow, top_n, dl), wids, lnk)
        term_counts: Counter = Counter()
        for r in members:
            for k in r.term_hits:
                tp, frag = k.split(":", 1)
                if tp == t:
                    term_counts[frag] += 1
        if term_counts and not dl:
            doc.add_heading(f"{n}.3 Which keywords are present (records containing each term)", level=2)
            rows = [(frag, cnt, round(100 * cnt / max(len(members), 1), 1))
                    for frag, cnt in term_counts.most_common(30)]
            _table(doc, ("Lexicon term (regex)", "Records", "% of topic"), rows, (3.0, 1.0, 1.0), font=8)

    # ---------------- repositories ----------------------------------------- #
    n += 1
    doc.add_heading(f"{n}. Repository landscape", level=1)
    repo_counts: Counter = Counter()
    repo_sel: Counter = Counter()
    sel_ids = {id(r) for r in sel}
    for r in records:
        for rp in set([r.repository] + r.dataset_repositories) - {None}:
            repo_counts[rp] += 1
            repo_sel[rp] += int(id(r) in sel_ids)
    rows = [(rp, c, repo_sel[rp]) for rp, c in repo_counts.most_common(30)]
    _table(doc, ("Repository", "Records", "Relevant records"), rows, (3.0, 1.2, 1.4), font=9)

    # ---------------- regular journals ------------------------------------- #
    if not dl:
        n += 1
        doc.add_heading(f"{n}. Papers in regular journals that provide data", level=1)
        arts = [r for r in sel if r.kind == "article_with_data" or (r.kind == "repository_dataset" and r.article_doi)]
        jc = Counter((r.journal or "(journal unresolved)") for r in arts)
        _para(doc, f"{len(arts):,} relevant records originate from, or link to, articles outside data journals "
                   "(repository back-links and Europe PMC full-text data signals).", size=9, italic=True)
        if jc:
            _table(doc, ("Journal", "Records"), [(j, c) for j, c in jc.most_common(40)], (5.0, 1.2), font=9)

    # ---------------- methods ---------------------------------------------- #
    n += 1
    doc.add_heading(f"{n}. Methods and provenance", level=1)
    js = run_meta.get("journals") or []
    _para(doc, "Sources", bold=True)
    _para(doc, "Data journals (whole-journal harvest; OpenAlex + Crossref + Europe PMC merged on DOI): "
               + (", ".join(f"{SOURCE_LABELS.get(j, j)} (ISSN {DATA_JOURNALS.get(j, {}).get('issn', j)})"
                            for j in js) or "none")
               + ". Repositories (topic-vocabulary search): " + (", ".join(run_meta.get("repositories") or []) or "none")
               + ". Regular journals: Europe PMC full-text search for topic vocabulary AND a data-availability signal. "
               + ("Deep-learning track: Hugging Face Hub plus the repositories, searched with a DL-specific vocabulary."
                  if dl else ""), size=9)
    _para(doc, "Exclusions", bold=True)
    _para(doc, "Records were removed when the title matched a genomic/DNA/molecular, biomedical/clinical or "
               "chemistry/small-molecule marker, or when such vocabulary dominated the abstract (≥ "
               f"{EXCLUSION_TEXT_MIN_HITS} hits and at least as many as all core-topic hits). Excluded records are "
               "listed with their reason in excluded.csv; nothing was deleted.", size=9)
    _para(doc, "Screening", bold=True)
    _para(doc, f"Every record was scored against a fixed regex lexicon of "
               f"{sum(len(v) for v in TOPIC_LEXICON.values())} terms in {len(TOPIC_LEXICON)} topics: "
               "relevance = Σ_topic w_topic·log(1 + hits)/ceiling, in [0, 1]. 'Relevant' = relevance ≥ "
               f"{run_meta.get('min_relevance', 0.12)} with ≥ 1 core topic, or OpenAlex field in Agricultural/"
               "Biological, Environmental or Earth Science with relevance ≥ 60% of the threshold.", size=9)
    if dl:
        _para(doc, "Deep-learning readiness", bold=True)
        _para(doc, "dl_ready = (≥ 1 modality term) AND (≥ 1 annotation term OR ≥ 1 ML-framing term OR a Hugging Face "
                   "task tag). dl_score = saturating count of modality, annotation and ML terms; exported for "
                   "filtering, not used for exclusion.", size=9)
    w = USEFULNESS_WEIGHTS
    _para(doc, "Ranking", bold=True)
    _para(doc, f"Score = {w['relevance']}·relevance + {w['scope']}·scope + {w['impact']}·impact + "
               f"{w['has_link']}·has_link + {w['recency']}·recency; scope ∈ {{global 1.0, continental 0.75, "
               "national 0.5, local 0.2, unknown 0.35}}; impact = log(1+max(citations, downloads))/log(201) capped "
               "at 1; recency linear over the period. The score orders rows; it is not a quality judgement.", size=9)
    _para(doc, "Search vocabulary", bold=True)
    vocab = DL_SEARCH_TERMS if dl else SEARCH_TERMS
    for t in topics:
        if vocab.get(t):
            _para(doc, f"{TOPIC_LABELS.get(t, t)}: " + "; ".join(vocab[t]), size=8)
    _para(doc, "Limitations", bold=True)
    _para(doc, "Spatial scope is inferred from title/abstract vocabulary (title first) by a small gazetteer. Topic "
               "membership and DL readiness are lexical and miss vocabulary the lexicon lacks. Europe PMC covers "
               "the PubMed subset; ecology journals outside MEDLINE/PMC are reached through repository back-links. "
               "Data links are extracted candidates: resolve and licence-check before reuse.", size=9)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(out_path)
    log.info("report written: %s", out_path)
    return out_path


def build_summary_xlsx(records: Sequence[Record], out_path: str | Path, top_n: int = 200,
                       topics: Sequence[str] | None = None, mode: str = "all") -> Path:
    """Companion workbook: one sheet per topic with the top-N ranked rows."""
    import pandas as pd
    from .pipeline import to_dataframe

    topics = list(topics or TOPIC_LABELS)
    sel = [r for r in records if r.selected and (r.dl_ready if mode == "dl" else True)]
    out_path = Path(out_path)
    with pd.ExcelWriter(out_path, engine="openpyxl") as xw:
        overview = pd.DataFrame([{
            "topic": TOPIC_LABELS.get(t, t),
            "records": sum(1 for r in sel if _in_topic(r, t)),
            "global": sum(1 for r in sel if _in_topic(r, t) and r.spatial_scope == "global"),
            "with_link": sum(1 for r in sel if _in_topic(r, t) and (r.dataset_doi or r.dataset_links)),
        } for t in topics])
        overview.to_excel(xw, sheet_name="overview", index=False)
        for t in topics:
            members = sorted((r for r in sel if _in_topic(r, t)), key=lambda r: -(r.usefulness or 0))[:top_n]
            if members:
                from .pipeline import excel_safe_df
                df = excel_safe_df(to_dataframe(members))
                for col in df.columns:
                    df[col] = df[col].map(lambda v: v[:2000] if isinstance(v, str) else v)
                df.to_excel(xw, sheet_name=t[:31], index=False)
    return out_path

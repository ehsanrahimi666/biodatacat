"""Orchestration: journals -> repositories -> any-journal -> link -> score -> export."""

from __future__ import annotations

import json
import logging
import re
import time
from collections import Counter
from dataclasses import fields as dataclass_fields
from pathlib import Path
from typing import Iterable, Sequence

from .config import (DATA_JOURNALS, DL_SEARCH_TERMS, EXCLUDED_TYPES, EXPORT_COLUMNS,
                     SEARCH_TERMS, SEMANTIC_QUERIES)
from .exclusion import apply_exclusions, exclusion_summary
from .extract import extract_dataset_links
from .net import HostUnavailable, PoliteSession
from .records import Record, merge_all, normalise_doi
from .scoring import annotate, semantic_rerank, usefulness_score
from .sources import crossref, datacite, dryad, europepmc, gbif, huggingface, openalex, zenodo

log = logging.getLogger(__name__)
_FIELD_NAMES = {f.name for f in dataclass_fields(Record)}

# Control characters Excel refuses (openpyxl raises IllegalCharacterError).
EXCEL_ILLEGAL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")

# Errata and other non-papers, recognised by title when the metadata type is missing.
NON_PAPER_TITLE_RE = re.compile(
    r"^\s*(?:(?:publisher|author)['’]?s?\s+correction|correction(?:s)?\s+to|correction:|erratum|corrigendum|"
    r"retraction(?:\s+note)?|addendum|editorial(?:\s|:|$)|expression of concern|withdrawn)\b", re.IGNORECASE)


def excel_safe(value):
    return EXCEL_ILLEGAL_RE.sub("", value) if isinstance(value, str) else value


def excel_safe_df(df):
    """Strip characters Excel cannot store and cap cell length at Excel's limit."""
    df = df.copy()
    for col in df.columns:
        df[col] = df[col].map(lambda v: EXCEL_ILLEGAL_RE.sub("", v)[:32000] if isinstance(v, str) else v)
    return df


def is_non_paper(rec: Record) -> bool:
    if (rec.type or "").lower() in EXCLUDED_TYPES:
        return True
    return bool(rec.title and NON_PAPER_TITLE_RE.search(rec.title))


# --------------------------------------------------------------------------- #
# Persistence
# --------------------------------------------------------------------------- #
def save_jsonl(records: Iterable[Record], path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        for rec in records:
            fh.write(json.dumps(rec.to_dict(), ensure_ascii=False) + "\n")
    return path


def load_jsonl(path: str | Path) -> list[Record]:
    out = []
    with Path(path).open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                row = {k: v for k, v in json.loads(line).items() if k in _FIELD_NAMES}
                out.append(Record(**row))
    return out


# --------------------------------------------------------------------------- #
# Stage 1 -- data journals (whole-journal harvest, three sources merged)
# --------------------------------------------------------------------------- #
def harvest_journal(session: PoliteSession, name: str, from_date: str | None = None,
                    to_date: str | None = None, use_crossref: bool = True,
                    use_europepmc: bool = True, max_records: int | None = None
                    ) -> tuple[dict, list[Record]]:
    cfg = DATA_JOURNALS.get(name) or {"issn": name}
    issn = cfg["issn"]
    meta, oa = openalex.harvest(session, issn, source=name, from_date=from_date,
                                to_date=to_date, max_records=max_records)
    groups: list[list[Record]] = [oa]
    if use_crossref:
        try:
            cr = crossref.harvest(session, issn, source=name, from_date=from_date,
                                  to_date=to_date, max_records=max_records)
            log.info("%s Crossref: %d (%d abstracts)", name, len(cr), sum(1 for r in cr if r.abstract))
            groups.append(cr)
        except Exception as exc:  # noqa: BLE001
            log.warning("Crossref failed for %s: %s", name, exc)
    if use_europepmc:
        try:
            fy = int(from_date[:4]) if from_date else None
            ty = int(to_date[:4]) if to_date else None
            ep = europepmc.harvest_journal(session, issn, source=name, from_year=fy,
                                           to_year=ty, max_records=max_records)
            log.info("%s Europe PMC: %d (%d abstracts)", name, len(ep), sum(1 for r in ep if r.abstract))
            groups.append(ep)
        except Exception as exc:  # noqa: BLE001
            log.warning("Europe PMC failed for %s: %s", name, exc)

    merged = list(merge_all(*groups).values())
    before = len(merged)
    merged = [r for r in merged if not is_non_paper(r)]
    for r in merged:
        r.source = r.source or name
        r.kind = "data_paper"
    n = max(1, len(merged))
    log.info("%s: %d unique records (%d errata/editorial dropped), %d with abstracts",
             name, len(merged), before - len(merged), sum(1 for r in merged if r.abstract))
    log.info("%s coverage: abstracts %.0f%% | openalex fields %.0f%% | keywords %.0f%% | pmcid %.0f%% | types %s",
             name, 100 * sum(1 for r in merged if r.abstract) / n,
             100 * sum(1 for r in merged if r.openalex_fields) / n,
             100 * sum(1 for r in merged if r.keywords) / n,
             100 * sum(1 for r in merged if r.pmcid) / n,
             dict(Counter((r.type or "?") for r in merged).most_common(4)))
    return meta, merged


# --------------------------------------------------------------------------- #
# Stage 2 -- repositories (search by topic vocabulary)
# --------------------------------------------------------------------------- #
REPO_HOSTS = {"dryad": "datadryad.org", "zenodo": "zenodo.org", "gbif": "api.gbif.org",
              "datacite": "api.datacite.org", "huggingface": "huggingface.co"}


def _call_with_breaker_wait(session, fn, repo, topic, terms, from_year, to_year, kw):
    """Run one repository query; if the host's breaker is open, wait for it to
    close and retry once instead of skipping every remaining topic."""
    for attempt in (1, 2):
        try:
            return fn(session, terms, from_year, to_year, **kw)
        except HostUnavailable as exc:
            wait = session.breaker_remaining(REPO_HOSTS.get(repo, "")) + 5
            if attempt == 1 and wait < 400:
                log.warning("%s/%s: %s -> waiting %.0f s, then retrying once", repo, topic, exc, wait)
                time.sleep(wait)
                continue
            log.warning("%s/%s skipped: %s", repo, topic, exc)
            return None
        except Exception as exc:  # noqa: BLE001
            log.warning("%s/%s failed: %s", repo, topic, str(exc)[-200:])
            return None
    return None


REPOSITORY_ADAPTERS = {
    "dryad": dryad.search, "zenodo": zenodo.search, "gbif": gbif.search,
    "datacite": datacite.search,
}


def harvest_repositories(session: PoliteSession, repositories: Sequence[str],
                         topics: Sequence[str], from_year: int, to_year: int,
                         max_records: int | None = 2000) -> list[Record]:
    out: dict[str, Record] = {}
    for repo in repositories:
        fn = REPOSITORY_ADAPTERS.get(repo)
        if fn is None:
            log.warning("unknown repository adapter %r", repo)
            continue
        for topic in topics:
            terms = SEARCH_TERMS.get(topic) or []
            if not terms:
                continue
            kw = {"max_per_term": max_records} if repo in ("dryad", "gbif") else {"max_records": max_records}
            recs = _call_with_breaker_wait(session, fn, repo, topic, terms, from_year, to_year, kw)
            if recs is None:
                continue
            new = 0
            for r in recs:
                r.keywords = list(dict.fromkeys(r.keywords + [f"query:{topic}"]))
                if r.key in out:
                    if f"query:{topic}" not in out[r.key].keywords:
                        out[r.key].keywords.append(f"query:{topic}")
                else:
                    out[r.key] = r
                    new += 1
            capped = " (CAP REACHED - raise MAX_PER_QUERY to get more)" if max_records and len(recs) >= max_records else ""
            log.info("%-9s %-16s %5d hits, %5d new%s", repo, topic, len(recs), new, capped)
    return list(out.values())


# --------------------------------------------------------------------------- #
# Stage 2b -- deep-learning datasets (Hugging Face + repositories, DL vocabulary)
# --------------------------------------------------------------------------- #
DL_ADAPTERS = {"huggingface": huggingface.search, "zenodo": zenodo.search,
               "datacite": datacite.search, "dryad": dryad.search}


def harvest_dl_datasets(session: PoliteSession, repositories: Sequence[str], topics: Sequence[str],
                        from_year: int, to_year: int, max_records: int | None = 1000) -> list[Record]:
    out: dict[str, Record] = {}
    for repo in repositories:
        fn = DL_ADAPTERS.get(repo)
        if fn is None:
            log.warning("no DL adapter for %r", repo)
            continue
        for topic in topics:
            terms = DL_SEARCH_TERMS.get(topic) or []
            if not terms:
                continue
            kw = {"max_per_term": max_records} if repo in ("dryad", "huggingface") else {"max_records": max_records}
            if repo == "huggingface":
                kw = {"max_per_term": min(100, max_records or 100), "topic": topic}
            recs = _call_with_breaker_wait(session, fn, repo, topic, terms, from_year, to_year, kw)
            if recs is None:
                continue
            new = 0
            for r in recs:
                r.keywords = list(dict.fromkeys(r.keywords + [f"query:{topic}", "query:dl"]))
                if r.key in out:
                    for k in (f"query:{topic}", "query:dl"):
                        if k not in out[r.key].keywords:
                            out[r.key].keywords.append(k)
                else:
                    out[r.key] = r
                    new += 1
            log.info("dl %-12s %-16s %5d hits, %5d new", repo, topic, len(recs), new)
    return list(out.values())


# --------------------------------------------------------------------------- #
# Stage 3 -- regular journals with a data signal (Europe PMC full text)
# --------------------------------------------------------------------------- #
def harvest_any_journal(session: PoliteSession, topics: Sequence[str], from_year: int,
                        to_year: int, max_records: int | None = 3000,
                        exclude_sources: Iterable[str] = ()) -> list[Record]:
    out: dict[str, Record] = {}
    for topic in topics:
        terms = SEARCH_TERMS.get(topic) or []
        if not terms:
            continue
        recs = europepmc.search_any_journal(session, terms, from_year, to_year,
                                            max_records=max_records)
        new = 0
        for r in recs:
            r.keywords = list(dict.fromkeys(r.keywords + [f"query:{topic}"]))
            if r.key not in out:
                out[r.key] = r
                new += 1
        capped = " (CAP REACHED)" if max_records and len(recs) >= max_records else ""
        log.info("europepmc-any %-16s %5d hits, %5d new%s", topic, len(recs), new, capped)
    return list(out.values())


# --------------------------------------------------------------------------- #
# Stage 4 -- linking and enrichment
# --------------------------------------------------------------------------- #
def attach_articles(session: PoliteSession, records: Sequence[Record]) -> int:
    """Resolve the paper behind each repository dataset via OpenAlex."""
    want = {r.article_doi for r in records if r.article_doi and not r.article_title}
    if not want:
        return 0
    found = openalex.resolve_dois(session, want)
    n = 0
    for r in records:
        art = found.get(r.article_doi or "")
        if art:
            r.article_title = art.title
            r.journal = r.journal or art.journal
            r.cited_by_count = r.cited_by_count or art.cited_by_count
            r.openalex_fields = r.openalex_fields or art.openalex_fields
            r.publication_year = r.publication_year or art.publication_year
            n += 1
    log.info("attached article metadata to %d repository datasets", n)
    return n


def cross_link(records: Sequence[Record]) -> int:
    """Connect data papers to repository records that hold the same dataset."""
    by_dataset = {r.dataset_doi: r for r in records if r.kind == "repository_dataset" and r.dataset_doi}
    by_article = {r.doi: r for r in records if r.kind != "repository_dataset" and r.doi}
    n = 0
    for r in records:
        if r.kind == "repository_dataset":
            art = by_article.get(r.article_doi or "")
            if art and r.key not in art.linked_keys:
                art.linked_keys.append(r.key)
                r.linked_keys.append(art.key)
                n += 1
        else:
            for link in r.dataset_links:
                d = normalise_doi(link)
                ds = by_dataset.get(d or "")
                if ds and ds.key not in r.linked_keys:
                    r.linked_keys.append(ds.key)
                    ds.linked_keys.append(r.key)
                    r.dataset_doi = r.dataset_doi or d
                    n += 1
    log.info("cross-linked %d paper<->dataset pairs", n)
    return n


def enrich_with_fulltext(session: PoliteSession, records: Sequence[Record],
                         limit: int | None = None, max_consecutive_failures: int = 10,
                         only_selected: bool = True, time_budget_min: float | None = None) -> int:
    """Mine Data Records / availability sections for repository DOIs.

    Fails fast: one retry per record, abort after ``max_consecutive_failures``
    or when the session breaker for the host is open, and stop at
    ``time_budget_min``. Abstract-level extraction always runs.
    """
    processed = failures = 0
    aborted = False
    started = time.monotonic()
    for rec in records:
        links, repos = extract_dataset_links(rec.search_text, exclude_dois={rec.doi or ""})
        rec.dataset_links = list(dict.fromkeys(rec.dataset_links + links))
        rec.dataset_repositories = list(dict.fromkeys(rec.dataset_repositories + repos))
        if aborted or not rec.pmcid or rec.fulltext_checked:
            continue
        if only_selected and not rec.selected:
            continue
        if limit is not None and processed >= limit:
            continue
        if time_budget_min and (time.monotonic() - started) > 60 * time_budget_min:
            log.warning("full-text stage: time budget of %.0f min reached after %d records",
                        time_budget_min, processed)
            aborted = True
            continue
        try:
            xml = europepmc.fetch_fulltext_xml(session, rec.pmcid)
        except HostUnavailable:
            log.error("full-text stage: Europe PMC unavailable, stopping after %d records", processed)
            aborted = True
            continue
        processed += 1
        rec.fulltext_checked = True
        if processed % 100 == 0:
            log.info("full text: %d fetched (%.0f min)", processed, (time.monotonic() - started) / 60)
        if not xml:
            failures += 1
            if failures >= max_consecutive_failures:
                log.error("full-text stage: %d consecutive failures, stopping", failures)
                aborted = True
            continue
        failures = 0
        sections = europepmc.extract_data_sections(xml)
        if sections:
            links, repos = extract_dataset_links(" ".join(sections.values()), exclude_dois={rec.doi or ""})
            rec.dataset_links = list(dict.fromkeys(rec.dataset_links + links))
            rec.dataset_repositories = list(dict.fromkeys(rec.dataset_repositories + repos))
        if not rec.dataset_doi:
            for link in rec.dataset_links:
                d = normalise_doi(link)
                if d and d != rec.doi and not d.startswith("10.1038/s41597"):
                    rec.dataset_doi = d
                    break
    log.info("full text checked for %d records", processed)
    return processed


def enrich_with_datalinks(session: PoliteSession, records: Sequence[Record], limit: int | None = None,
                          max_consecutive_failures: int = 10, time_budget_min: float | None = None) -> int:
    """Europe PMC data-links (Scholix + text-mined accessions), by PMID.

    Same fail-fast discipline as the full-text stage.
    """
    n = failures = 0
    started = time.monotonic()
    for rec in records:
        if rec.kind != "article_with_data" or not (rec.pmid or rec.pmcid):
            continue
        if limit is not None and n >= limit:
            break
        if time_budget_min and (time.monotonic() - started) > 60 * time_budget_min:
            log.warning("data-links stage: time budget reached after %d records", n)
            break
        try:
            links = europepmc.fetch_datalinks(session, rec.pmid, rec.pmcid)
        except HostUnavailable:
            log.error("data-links stage: Europe PMC unavailable, stopping after %d records", n)
            break
        except Exception:  # noqa: BLE001
            failures += 1
            n += 1
            if failures >= max_consecutive_failures:
                log.error("data-links stage: %d consecutive failures, stopping", failures)
                break
            continue
        failures = 0
        n += 1
        if n % 100 == 0:
            log.info("data-links: %d fetched (%.0f min)", n, (time.monotonic() - started) / 60)
        for l in links:
            scheme = (l.get("scheme") or "").lower()
            url = l.get("url") or (f"https://doi.org/{l['id']}" if scheme == "doi" and l.get("id") else l.get("id"))
            if url and url not in rec.dataset_links:
                rec.dataset_links.append(url)
                prov = l.get("provider") or l.get("section")
                if prov and prov not in rec.dataset_repositories:
                    rec.dataset_repositories.append(prov)
        if not rec.dataset_doi:
            for link in rec.dataset_links:
                d = normalise_doi(link)
                if d and d.startswith("10.") and d != rec.doi:
                    rec.dataset_doi = d
                    break
    log.info("data-links fetched for %d articles", n)
    return n


# --------------------------------------------------------------------------- #
# Scoring and export
# --------------------------------------------------------------------------- #
def score(records: Sequence[Record], min_relevance: float = 0.12, require_core: bool = True,
          semantic: bool = False, semantic_model: str = "sentence-transformers/allenai-specter",
          queries: Sequence[str] | None = None) -> list[Record]:
    annotate(records, min_relevance, require_core)
    apply_exclusions(records)          # sets excluded_reason; selected=False for excluded
    if semantic:
        sel = [r for r in records if r.selected]
        semantic_rerank(sel, queries or SEMANTIC_QUERIES, semantic_model)
    for r in records:
        r.usefulness = usefulness_score(r)
    n_ex = sum(1 for r in records if r.excluded_reason)
    log.info("scored %d records: %d excluded (%s), %d selected", len(records), n_ex,
             ", ".join(f"{k}={v}" for k, v in exclusion_summary([r for r in records if r.excluded_reason]).items()) or "-",
             sum(1 for r in records if r.selected))
    return list(records)


def to_dataframe(records: Sequence[Record]):
    import pandas as pd
    rows = []
    for r in records:
        d = r.to_dict()
        d["key"] = r.key
        d["matched_topics"] = "; ".join(r.matched_topics)
        d["openalex_fields"] = "; ".join(r.openalex_fields)
        d["keywords"] = "; ".join(r.keywords)
        d["dataset_links"] = " | ".join(r.dataset_links)
        d["dataset_repositories"] = "; ".join(r.dataset_repositories)
        d["n_dataset_links"] = len(r.dataset_links)
        for k in ("topic_hits", "term_hits", "authors", "openalex_topics", "mesh_terms",
                  "sources", "geo_locations", "linked_keys"):
            d[k] = json.dumps(d[k], ensure_ascii=False) if d.get(k) else ""
        rows.append(d)
    df = pd.DataFrame(rows)
    cols = [c for c in EXPORT_COLUMNS if c in df.columns]
    return df[cols + [c for c in df.columns if c not in cols]]


def export(records: Sequence[Record], out_dir: str | Path, stem: str, xlsx: bool = True,
           xlsx_max_rows: int = 60000) -> list[Path]:
    """CSV/JSONL hold every record; the XLSX is capped (selected records first)
    because a 100k-row workbook is unusable and slow to write."""
    import pandas as pd
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    df = to_dataframe(records)
    written = [out_dir / f"{stem}.csv"]
    df.to_csv(written[0], index=False)
    if xlsx:
        try:
            p = out_dir / f"{stem}.xlsx"
            dfx = excel_safe_df(df)
            if len(dfx) > xlsx_max_rows and "selected" in dfx:
                dfx = dfx.sort_values(["selected", "usefulness"], ascending=[False, False]).head(xlsx_max_rows)
                log.warning("%s: xlsx capped at %d rows (selected first); csv has all %d", stem, xlsx_max_rows, len(df))
            with pd.ExcelWriter(p, engine="openpyxl") as xw:   # openpyxl: no URL auto-detection
                dfx.to_excel(xw, index=False)
            written.append(p)
        except Exception as exc:  # noqa: BLE001
            log.warning("xlsx export skipped: %s", exc)
    written.append(save_jsonl(records, out_dir / f"{stem}.jsonl"))
    return written


def summarise(records: Sequence[Record]) -> str:
    if not records:
        return "no records"
    sel = [r for r in records if r.selected]
    scope = Counter(r.spatial_scope or "unknown" for r in sel)
    topics = Counter(t for r in sel for t in r.matched_topics)
    years = Counter(r.publication_year for r in sel if r.publication_year)
    kinds = Counter(r.kind for r in records)
    with_data = sum(1 for r in sel if r.dataset_doi or r.dataset_links)
    n_ex = sum(1 for r in records if r.excluded_reason)
    n_dl = sum(1 for r in sel if r.dl_ready)
    lines = [
        f"records total         : {len(records)}  ({', '.join(f'{k}={v}' for k, v in kinds.most_common())})",
        f"excluded (genomic/molecular/biomedical): {n_ex}",
        f"selected (relevant)   : {len(sel)}   of which deep-learning-ready: {n_dl}",
        f"with >=1 dataset link : {with_data} ({100 * with_data / max(len(sel), 1):.0f}% of selected)",
        "spatial scope         : " + ", ".join(f"{k}={v}" for k, v in scope.most_common()),
        "top topics            : " + ", ".join(f"{k}={v}" for k, v in topics.most_common(6)),
        "years                 : " + ", ".join(f"{k}={v}" for k, v in sorted(years.items())),
    ]
    return "\n".join(lines)


def build_master(inputs: Sequence[Path | str], min_relevance: float = 0.12,
                 require_core: bool = True) -> tuple[list[Record], list[Record]]:
    """Merge every stage file, re-score, and split into (master, excluded)."""
    groups = [load_jsonl(p) for p in inputs if Path(p).exists()]
    merged = list(merge_all(*groups).values())
    n0 = len(merged)
    merged = [r for r in merged if not (r.kind == "data_paper" and is_non_paper(r))]
    if n0 - len(merged):
        log.info("master: dropped %d errata/corrections/editorials by title or type", n0 - len(merged))
    score(merged, min_relevance, require_core)
    master = [r for r in merged if not r.excluded_reason]
    excluded = [r for r in merged if r.excluded_reason]
    cross_link(master)
    for r in master:
        r.usefulness = usefulness_score(r)
    log.info("master: %d kept, %d excluded, from %d files", len(master), len(excluded), len(groups))
    return master, excluded

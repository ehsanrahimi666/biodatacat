#!/usr/bin/env python3
"""
ONE-COMMAND RUNNER  (data journals, repositories, articles with data statements, summaries)
==========================================================================================

    python run_pipeline.py                 # everything, 2016-2026, writes out/summary_report.docx

Stages (each writes its own file in out/ and is skipped if that file exists,
so an interrupted run resumes where it stopped; delete a stage file to redo it):

    1. journals      whole-journal harvest of every data journal in JOURNALS
    2. repositories  Dryad / Zenodo / GBIF / DataCite searched with the topic vocabulary
    3. dl            deep-learning datasets: Hugging Face + repositories, DL vocabulary
    4. articles      regular-journal papers with a data-availability signal (Europe PMC)
    5. report        merge, exclude genomic/molecular/biomedical, score, cross-link, write
                     master.csv/xlsx, excluded.csv, summary_report.docx, summary_deep_learning.docx,
                     and out/topics/<topic>.xlsx + <topic>.docx for each of the 9 topics

Variants
--------
    python run_pipeline.py --self-test              # offline install check, 5 s
    python run_pipeline.py --quick                  # small caps everywhere, ~10 min
    python run_pipeline.py --stage report           # only rebuild the Word summary
    python run_pipeline.py --stage journals repositories dl
    python run_pipeline.py --redo dl repositories --stage repositories dl report   # redo two stages
    python run_pipeline.py --verify-journals        # resolve every ISSN and stop

Requirements: Python >= 3.9 · pip install requests pandas openpyxl python-docx
No API keys. Internet connection. Roughly 1.5-3 h for the full run first time.
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
import time
from pathlib import Path

# --------------------------------------------------------------------------- #
#                                   CONFIG
# --------------------------------------------------------------------------- #
MAILTO = os.environ.get("SCIDATA_MINER_MAILTO", "")   # contact e-mail address sent to the APIs (polite
                                                      # pool); set this environment variable before a run
ZENODO_TOKEN = os.environ.get("ZENODO_TOKEN")   # optional personal access token (no scopes needed): raises
                                                # Zenodo from 25 to 100 results per page and lifts the rate limit
OUT_DIR = "out"
CACHE_DIR = ".cache"

FROM_YEAR, TO_YEAR = 2016, 2026

JOURNALS = [                                   # `python run_pipeline.py --verify-journals` checks all
    "scientific-data", "essd", "data-in-brief", "gigascience",
    "biodiversity-data-journal", "data-mdpi", "geoscience-data-journal",
    "gigabyte", "big-earth-data", "data-science-journal", "check-list",
    "environmental-data-science",
    # "bmc-research-notes",   # large and biomedical-heavy; enable if you want Data Notes
]
REPOSITORIES = ["dryad", "gbif", "datacite", "zenodo"]   # zenodo last: slowest (60 req/min)
DL_SOURCES = ["huggingface", "dryad", "datacite", "zenodo"]   # deep-learning track
TOPICS = ["pollination", "insect_ecology", "biodiversity", "agroecology", "sdm",
          "remote_sensing", "climate", "gis", "ecology_general"]

MIN_RELEVANCE = 0.12
REQUIRE_CORE = True
MAX_PER_QUERY = 5000        # cap per repository query (per term for Dryad/GBIF)
MAX_DATACITE_PER_QUERY = 20000  # cap per DataCite query (DataCite supports deep paging)
MAX_PER_DL_QUERY = 3000
MAX_ARTICLES_PER_TOPIC = 10000
FULLTEXT_LIMIT_PER_JOURNAL = 1500
ARTICLE_FULLTEXT_LIMIT = 5000   # regular-journal papers: Data Availability mined from OA full text (~1 s each)
USE_DATALINKS = False           # Europe PMC data-links enrichment of articles (off by default)
DATALINKS_LIMIT = 2500
ENRICH_TIME_BUDGET_MIN = 90     # per enrichment pass; the stage file is saved before and after
REPORT_TOP_N = 25
TOPIC_REPORT_TOP_N = 100        # rows per table in each out/topics/<topic>.docx
# --------------------------------------------------------------------------- #

sys.path.insert(0, str(Path(__file__).resolve().parent))


def check_dependencies() -> None:
    missing = [pkg for mod, pkg in (("requests", "requests"), ("pandas", "pandas"),
                                    ("openpyxl", "openpyxl"), ("docx", "python-docx"))
               if not _importable(mod)]
    if missing:
        sys.exit("Missing dependencies. Run:\n    pip install " + " ".join(missing))


def _importable(mod: str) -> bool:
    try:
        __import__(mod)
        return True
    except ImportError:
        return False


def self_test() -> int:
    from scidata_miner.pipeline import cross_link, export, score, summarise
    from scidata_miner.records import Record
    from scidata_miner.report import build_report, build_summary_xlsx

    print("Running offline self-test (no network needed)...\n")
    recs = [
        Record(doi="10.1038/x1", kind="data_paper", source="scientific-data", publication_year=2024,
               title="A global dataset of wild bee occurrences and crop pollination",
               abstract="A global dataset of wild bee and hoverfly occurrences from GBIF across 48 countries, "
                        "linked to cropland maps. Deposited in Zenodo (https://doi.org/10.5281/zenodo.7654321).",
               openalex_fields=["Agricultural and Biological Sciences"], cited_by_count=40,
               dataset_links=["https://doi.org/10.5281/zenodo.7654321"], dataset_repositories=["Zenodo"]),
        Record(doi="10.5281/zenodo.7654321", kind="repository_dataset", source="zenodo", publication_year=2024,
               title="Wild bee occurrence compilation (data)", abstract="Pollinator occurrence data worldwide.",
               repository="Zenodo", dataset_doi="10.5281/zenodo.7654321", article_doi="10.1038/x1",
               download_count=300, keywords=["query:pollination"]),
        Record(doi="hf:lab/bee-detect", kind="repository_dataset", source="huggingface", publication_year=2025,
               title="Bee detection images", abstract="12,000 annotated images of honey bees and bumblebees on "
               "flowers with bounding boxes in COCO format; train/val/test splits; YOLO baseline mAP 0.81.",
               repository="Hugging Face", dataset_url="https://huggingface.co/datasets/lab/bee-detect",
               keywords=["task_categories:object-detection", "modality:image", "query:pollination", "query:dl"],
               download_count=900),
        Record(doi="10.1038/x3", kind="data_paper", source="scientific-data", publication_year=2022, type="data-paper",
               title="Chromosome-level genome assembly of the honey bee Apis mellifera",
               abstract="Reads deposited in NCBI SRA.", openalex_fields=["Agricultural and Biological Sciences"]),
        Record(doi="10.1038/x4", kind="data_paper", source="scientific-data", publication_year=2022, type="data-paper",
               title="MRI scans of the human brain in epilepsy patients", abstract="3T images from 120 patients.",
               openalex_fields=["Medicine"]),
    ]
    score(recs, MIN_RELEVANCE, REQUIRE_CORE)
    kept = [r for r in recs if not r.excluded_reason]
    excluded = [r for r in recs if r.excluded_reason]
    cross_link(kept)
    assert len(excluded) == 2, f"expected the genome and MRI records excluded, got {[r.excluded_reason for r in excluded]}"
    assert sum(r.selected for r in kept) == 3, "expected 3 relevant records"
    assert recs[2].dl_ready and "image" in recs[2].dl_modality, "expected the HF record to be DL-ready"
    assert recs[0].linked_keys and recs[1].linked_keys, "expected paper<->dataset cross-link"
    out = Path(OUT_DIR) / "_selftest"
    export(kept, out, stem="selftest")
    export(excluded, out, stem="selftest_excluded", xlsx=False)
    meta = {"from_year": 2016, "to_year": 2026, "journals": ["scientific-data"],
            "repositories": ["zenodo"], "min_relevance": MIN_RELEVANCE, "n_harvested": len(recs)}
    build_report(kept, out / "selftest_report.docx", run_meta=meta, excluded=excluded)
    build_report(kept, out / "selftest_deep_learning.docx", run_meta=meta, excluded=excluded, mode="dl")
    build_summary_xlsx(kept, out / "selftest_by_topic.xlsx")
    print(summarise(kept))
    print(f"\nWord reports written: {out / 'selftest_report.docx'}, {out / 'selftest_deep_learning.docx'}")
    print("\nSELF-TEST PASSED. Now run:  python run_pipeline.py")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--quick", action="store_true", help="small caps on every stage")
    ap.add_argument("--stage", nargs="+", choices=["journals", "repositories", "dl", "articles", "report"],
                    default=["journals", "repositories", "dl", "articles", "report"])
    ap.add_argument("--verify-journals", action="store_true")
    ap.add_argument("--redo", nargs="*", default=[],
                    help="stage names whose files are deleted first (journals repositories dl articles)")
    ap.add_argument("--out", default=OUT_DIR)
    ap.add_argument("--min-relevance", type=float, default=MIN_RELEVANCE)
    args = ap.parse_args()

    check_dependencies()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(message)s", datefmt="%H:%M:%S")
    if args.self_test:
        return self_test()

    from scidata_miner.config import DATA_JOURNALS
    from scidata_miner.net import PoliteSession
    from scidata_miner.pipeline import (attach_articles, build_master, enrich_with_datalinks,
                                        enrich_with_fulltext, export, harvest_any_journal,
                                        harvest_dl_datasets, harvest_journal, harvest_repositories,
                                        save_jsonl, score, summarise)
    from scidata_miner.report import build_report, build_summary_xlsx
    from scidata_miner.sources import openalex
    from scidata_miner.topic_report import build_all_topic_outputs

    session = None
    if args.verify_journals or set(args.stage) - {"report"}:   # every stage except report sends web requests
        session = PoliteSession(mailto=MAILTO, cache_dir=CACHE_DIR)
        session.set_token("zenodo.org", ZENODO_TOKEN)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    started = time.time()
    q = args.quick
    cap = 150 if q else MAX_PER_QUERY

    if args.verify_journals:
        for j in JOURNALS:
            cfg = DATA_JOURNALS[j]
            try:
                meta = openalex.resolve_source(session, cfg["issn"])
                print(f"{j:28s} {cfg['issn']}  ->  {meta.get('display_name')}  ({meta.get('works_count')} works)")
            except Exception as exc:  # noqa: BLE001
                print(f"{j:28s} {cfg['issn']}  ->  NOT RESOLVED ({exc})")
        return 0

    stage_files: list[Path] = []
    for name in args.redo:
        for f in {"journals": [out / f"journal_{j}.jsonl" for j in JOURNALS],
                  "repositories": [out / "repositories.jsonl"], "dl": [out / "dl_datasets.jsonl"],
                  "articles": [out / "articles_with_data.jsonl"]}.get(name, []):
            if f.exists():
                f.unlink()
                print(f"[redo] removed {f}")

    # ---- 1. journals ------------------------------------------------------ #
    if "journals" in args.stage:
        for j in JOURNALS:
            f = out / f"journal_{j}.jsonl"
            stage_files.append(f)
            if f.exists():
                print(f"[journals] {j}: exists, skipping ({f})")
                continue
            print(f"\n=== journal: {j} ===", flush=True)
            try:
                meta, recs = harvest_journal(session, j, from_date=f"{FROM_YEAR}-01-01",
                                             to_date=f"{TO_YEAR}-12-31", max_records=300 if q else None)
            except Exception as exc:  # noqa: BLE001
                print(f"[journals] {j} FAILED: {exc}")
                continue
            print(f"resolved as: {meta.get('display_name')} -> {len(recs)} records")
            score(recs, args.min_relevance, REQUIRE_CORE)
            save_jsonl(recs, f)                       # harvest is safe before enrichment starts
            enrich_with_fulltext(session, recs, limit=50 if q else FULLTEXT_LIMIT_PER_JOURNAL,
                                 time_budget_min=ENRICH_TIME_BUDGET_MIN)
            save_jsonl(recs, f)
            print(summarise(recs))
    else:
        stage_files += [out / f"journal_{j}.jsonl" for j in JOURNALS]

    # ---- 2. repositories -------------------------------------------------- #
    f = out / "repositories.jsonl"
    stage_files.append(f)
    if "repositories" in args.stage:
        if f.exists():
            print(f"[repositories] exists, skipping ({f})")
        else:
            print("\n=== repositories ===", flush=True)
            recs = harvest_repositories(session, [r for r in REPOSITORIES if r != "datacite"], TOPICS,
                                        FROM_YEAR, TO_YEAR, max_records=cap)
            if "datacite" in REPOSITORIES:
                more = harvest_repositories(session, ["datacite"], TOPICS, FROM_YEAR, TO_YEAR,
                                            max_records=150 if q else MAX_DATACITE_PER_QUERY)
                seen = {r.key for r in recs}
                recs += [r for r in more if r.key not in seen]
            attach_articles(session, recs)
            score(recs, args.min_relevance, REQUIRE_CORE)
            save_jsonl(recs, f)
            print(summarise(recs))

    # ---- 2b. deep-learning datasets --------------------------------------- #
    f = out / "dl_datasets.jsonl"
    stage_files.append(f)
    if "dl" in args.stage:
        if f.exists():
            print(f"[dl] exists, skipping ({f})")
        else:
            print("\n=== deep-learning datasets (Hugging Face + repositories) ===", flush=True)
            recs = harvest_dl_datasets(session, DL_SOURCES, TOPICS, FROM_YEAR, TO_YEAR,
                                       max_records=100 if q else MAX_PER_DL_QUERY)
            attach_articles(session, recs)
            score(recs, args.min_relevance, REQUIRE_CORE)
            save_jsonl(recs, f)
            print(summarise(recs))

    # ---- 3. regular journals ---------------------------------------------- #
    f = out / "articles_with_data.jsonl"
    stage_files.append(f)
    if "articles" in args.stage:
        if f.exists():
            print(f"[articles] exists, skipping ({f})")
        else:
            print("\n=== regular journals with data signals (Europe PMC) ===", flush=True)
            recs = harvest_any_journal(session, TOPICS, FROM_YEAR, TO_YEAR,
                                       max_records=150 if q else MAX_ARTICLES_PER_TOPIC)
            score(recs, args.min_relevance, REQUIRE_CORE)
            save_jsonl(recs, f)                       # harvest is safe before enrichment starts
            selected = sorted((r for r in recs if r.selected), key=lambda r: -(r.usefulness or 0))
            enrich_with_fulltext(session, selected, limit=50 if q else ARTICLE_FULLTEXT_LIMIT,
                                 time_budget_min=ENRICH_TIME_BUDGET_MIN)
            save_jsonl(recs, f)
            if USE_DATALINKS:
                enrich_with_datalinks(session, selected, limit=50 if q else DATALINKS_LIMIT,
                                      time_budget_min=ENRICH_TIME_BUDGET_MIN)
                save_jsonl(recs, f)
            print(summarise(recs))

    # ---- 5. report -------------------------------------------------------- #
    if "report" in args.stage:
        print("\n=== master table + Word summaries ===", flush=True)
        master, excluded = build_master(stage_files, args.min_relevance, REQUIRE_CORE)
        export(master, out, stem="master")
        export(excluded, out, stem="excluded", xlsx=False)
        meta = {"from_year": FROM_YEAR, "to_year": TO_YEAR, "min_relevance": args.min_relevance,
                "journals": [j for j in JOURNALS if (out / f"journal_{j}.jsonl").exists()],
                "repositories": REPOSITORIES + [s for s in DL_SOURCES if s not in REPOSITORIES],
                "n_harvested": len(master) + len(excluded)}
        build_report(master, out / "summary_report.docx", run_meta=meta, top_n=REPORT_TOP_N,
                     topics=TOPICS, excluded=excluded)
        build_report(master, out / "summary_deep_learning.docx", run_meta=meta, top_n=REPORT_TOP_N,
                     topics=TOPICS, excluded=excluded, mode="dl")
        build_summary_xlsx(master, out / "summary_by_topic.xlsx", topics=TOPICS)
        build_summary_xlsx(master, out / "summary_deep_learning.xlsx", topics=TOPICS, mode="dl")
        print("writing per-topic Excel + Word files ...", flush=True)
        build_all_topic_outputs(master, out / "topics", topics=TOPICS, run_meta=meta, top_n=TOPIC_REPORT_TOP_N)
        print(summarise(master))

    print(f"\ndone in {(time.time() - started) / 60:.1f} min | {session.stats() if session else 'no web requests'}")
    print(f"results in {out.resolve()}")
    print("  summary_report.docx          <- read this first")
    print("  summary_deep_learning.docx   <- deep-learning-ready datasets")
    print("  summary_by_topic.xlsx / summary_deep_learning.xlsx  <- top-200 per topic")
    print("  master.xlsx / .csv           <- every record, every column")
    print("  excluded.csv                 <- genomic/molecular/biomedical records removed, with reason")
    print("  topics/<topic>.xlsx / .csv   <- every record touching the topic, no filter; one file per topic")
    print("  topics/<topic>.docx          <- large per-topic summary with a one-line description per record")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\ninterrupted; stage files and cache are preserved, re-running resumes")
        sys.exit(130)

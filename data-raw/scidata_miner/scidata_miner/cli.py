"""Command-line interface. ``run_pipeline.py`` wraps the common path; this
exposes each stage so they can be re-run independently."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from .config import DATA_JOURNALS, SEARCH_TERMS, SEMANTIC_QUERIES
from .net import PoliteSession
from .pipeline import (attach_articles, build_master, enrich_with_datalinks,
                       enrich_with_fulltext, export, harvest_any_journal,
                       harvest_dl_datasets, harvest_journal, harvest_repositories, load_jsonl,
                       save_jsonl, score, summarise)
from .sources import openalex


def _session(args) -> PoliteSession:
    return PoliteSession(mailto=args.mailto, cache_dir=None if args.no_cache else args.cache_dir,
                         use_cache=not args.no_cache)


def cmd_journals(args) -> int:
    session = _session(args) if args.verify else None
    for name, cfg in DATA_JOURNALS.items():
        line = f"{name:28s} {cfg['issn']}  from {cfg['start']}  {'verified' if cfg['verified'] else 'UNVERIFIED'}  {cfg.get('note','')}"
        if session:
            try:
                meta = openalex.resolve_source(session, cfg["issn"])
                line += f"\n{'':28s} -> OpenAlex: {meta.get('display_name')} ({meta.get('works_count')} works)"
            except Exception as exc:  # noqa: BLE001
                line += f"\n{'':28s} -> NOT RESOLVED: {exc}"
        print(line)
    return 0


def cmd_journal(args) -> int:
    session = _session(args)
    out = Path(args.out)
    for j in args.journal:
        meta, recs = harvest_journal(session, j, from_date=args.from_date, to_date=args.to_date,
                                     max_records=args.max_records)
        print(f"{j}: resolved as {meta.get('display_name')} -> {len(recs)} records")
        score(recs, args.min_relevance, not args.no_require_core, args.semantic, queries=SEMANTIC_QUERIES)
        if not args.no_fulltext:
            enrich_with_fulltext(session, recs, limit=args.fulltext_limit)
        export(recs, out, stem=f"journal_{j}", xlsx=not args.no_xlsx)
        print(summarise(recs))
    print(session.stats())
    return 0


def cmd_repos(args) -> int:
    session = _session(args)
    recs = harvest_repositories(session, args.repository, args.topic, args.from_year, args.to_year,
                                max_records=args.max_records)
    attach_articles(session, recs)
    score(recs, args.min_relevance, not args.no_require_core)
    export(recs, args.out, stem="repositories", xlsx=not args.no_xlsx)
    print(summarise(recs))
    print(session.stats())
    return 0


def cmd_dl(args) -> int:
    session = _session(args)
    recs = harvest_dl_datasets(session, args.source, args.topic, args.from_year, args.to_year,
                               max_records=args.max_records)
    attach_articles(session, recs)
    score(recs, args.min_relevance, not args.no_require_core)
    export(recs, args.out, stem="dl_datasets", xlsx=not args.no_xlsx)
    print(summarise(recs))
    print(session.stats())
    return 0


def cmd_articles(args) -> int:
    session = _session(args)
    recs = harvest_any_journal(session, args.topic, args.from_year, args.to_year, max_records=args.max_records)
    score(recs, args.min_relevance, not args.no_require_core)
    enrich_with_datalinks(session, [r for r in recs if r.selected], limit=args.datalinks_limit)
    export(recs, args.out, stem="articles_with_data", xlsx=not args.no_xlsx)
    print(summarise(recs))
    print(session.stats())
    return 0


def cmd_inspect(args) -> int:
    """Field-coverage diagnostics for a stage file (what came back from the APIs)."""
    from collections import Counter
    from .pipeline import is_non_paper
    for path in args.inputs:
        recs = load_jsonl(path)
        n = max(1, len(recs))
        print(f"\n== {path}: {len(recs)} records")
        print(f"  abstracts        : {100*sum(1 for r in recs if r.abstract)/n:5.1f}%")
        print(f"  openalex fields  : {100*sum(1 for r in recs if r.openalex_fields)/n:5.1f}%")
        print(f"  openalex topics  : {100*sum(1 for r in recs if r.openalex_topics)/n:5.1f}%")
        print(f"  keywords         : {100*sum(1 for r in recs if r.keywords)/n:5.1f}%")
        print(f"  pmcid            : {100*sum(1 for r in recs if r.pmcid)/n:5.1f}%")
        print(f"  dataset links    : {100*sum(1 for r in recs if r.dataset_links)/n:5.1f}%")
        print(f"  selected         : {sum(1 for r in recs if r.selected)}   excluded: {sum(1 for r in recs if r.excluded_reason)}")
        print(f"  non-paper titles : {sum(1 for r in recs if is_non_paper(r))}")
        print(f"  types            : {dict(Counter((r.type or '?') for r in recs).most_common(6))}")
        print(f"  sources combos   : {dict(Counter(tuple(sorted(r.sources)) for r in recs).most_common(5))}")
        rel = sorted((r.relevance or 0) for r in recs)
        if rel:
            print(f"  relevance median : {rel[len(rel)//2]:.3f}   >=0.12: {sum(1 for x in rel if x>=0.12)}   "
                  f"0.072-0.12: {sum(1 for x in rel if 0.072<=x<0.12)}")
    return 0


def cmd_report(args) -> int:
    from .report import build_report, build_summary_xlsx
    master, excluded = build_master(args.inputs, args.min_relevance, not args.no_require_core)
    out = Path(args.out)
    export(master, out, stem="master", xlsx=not args.no_xlsx)
    export(excluded, out, stem="excluded", xlsx=False)
    meta = {"from_year": args.from_year, "to_year": args.to_year, "min_relevance": args.min_relevance,
            "journals": [p.stem.replace("journal_", "") for p in map(Path, args.inputs) if p.stem.startswith("journal_")],
            "repositories": args.repositories.split(",") if args.repositories else [],
            "n_harvested": len(master) + len(excluded)}
    build_report(master, out / "summary_report.docx", run_meta=meta, top_n=args.top_n, excluded=excluded)
    build_report(master, out / "summary_deep_learning.docx", run_meta=meta, top_n=args.top_n,
                 excluded=excluded, mode="dl")
    build_summary_xlsx(master, out / "summary_by_topic.xlsx")
    build_summary_xlsx(master, out / "summary_deep_learning.xlsx", mode="dl")
    from .topic_report import build_all_topic_outputs
    build_all_topic_outputs(master, out / "topics", run_meta=meta)
    print(summarise(master))
    print(f"reports: {out / 'summary_report.docx'}, {out / 'summary_deep_learning.docx'}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="scidata_miner", description="Mine data journals and repositories for reusable datasets.")
    p.add_argument("--mailto"); p.add_argument("--cache-dir", default=".cache")
    p.add_argument("--no-cache", action="store_true"); p.add_argument("--log", default="INFO")
    sub = p.add_subparsers(dest="command", required=True)

    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--out", default="out"); common.add_argument("--no-xlsx", action="store_true")
    common.add_argument("--min-relevance", type=float, default=0.12)
    common.add_argument("--no-require-core", action="store_true")
    years = argparse.ArgumentParser(add_help=False)
    years.add_argument("--from-year", type=int, default=2016); years.add_argument("--to-year", type=int, default=2026)
    years.add_argument("--topic", nargs="+", default=list(SEARCH_TERMS))
    years.add_argument("--max-records", type=int, default=2000)

    i = sub.add_parser("inspect", help="field-coverage diagnostics for stage files")
    i.add_argument("inputs", nargs="+"); i.set_defaults(func=cmd_inspect)
    j = sub.add_parser("journals", help="list / verify the journal registry"); j.add_argument("--verify", action="store_true"); j.set_defaults(func=cmd_journals)
    h = sub.add_parser("journal", parents=[common], help="whole-journal harvest")
    h.add_argument("--journal", nargs="+", default=["scientific-data"]); h.add_argument("--from-date", default="2016-01-01")
    h.add_argument("--to-date", default=None); h.add_argument("--max-records", type=int, default=None)
    h.add_argument("--no-fulltext", action="store_true"); h.add_argument("--fulltext-limit", type=int, default=1500)
    h.add_argument("--semantic", action="store_true"); h.set_defaults(func=cmd_journal)
    r = sub.add_parser("repos", parents=[common, years], help="repository search (dryad/zenodo/gbif/datacite)")
    r.add_argument("--repository", nargs="+", default=["dryad", "zenodo", "gbif", "datacite"]); r.set_defaults(func=cmd_repos)
    d = sub.add_parser("dl", parents=[common, years], help="deep-learning datasets (huggingface/zenodo/datacite/dryad)")
    d.add_argument("--source", nargs="+", default=["huggingface", "dryad", "datacite", "zenodo"]); d.set_defaults(func=cmd_dl)
    a = sub.add_parser("articles", parents=[common, years], help="regular-journal papers with data signals")
    a.add_argument("--datalinks-limit", type=int, default=2000); a.set_defaults(func=cmd_articles)
    rp = sub.add_parser("report", parents=[common], help="merge stage files and build the Word summary")
    rp.add_argument("inputs", nargs="+"); rp.add_argument("--from-year", type=int, default=2016)
    rp.add_argument("--to-year", type=int, default=2026); rp.add_argument("--top-n", type=int, default=25)
    rp.add_argument("--repositories", default="dryad,zenodo,gbif,datacite,huggingface"); rp.set_defaults(func=cmd_report)
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(level=getattr(logging, str(args.log).upper(), logging.INFO),
                        format="%(asctime)s %(levelname)-7s %(message)s", datefmt="%H:%M:%S")
    needs_net = args.command not in ("report", "inspect") and not (args.command == "journals" and not args.verify)
    if needs_net and not args.mailto:
        raise SystemExit("--mailto is required for network commands")
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())

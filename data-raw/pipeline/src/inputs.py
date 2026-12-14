"""Copy the inputs that live in the dataset library into data/inputs, so that the build reads only project files.

What it does
    Copies the library list (00_INDEX/dataset_catalogue.csv), with the columns the build reads, without the authors'
    own analyses and project folders, the folder of climate and land-cover layers, sentences about the library folders,
    and the prose of the access column (its links and DOIs are kept), and writes the
    scidata_miner records with the
    columns the build uses. Abstracts are left out. The miner's summary is kept for records from Zenodo, Dryad and
    DataCite (repository metadata released under CC0); for records from journals and the Hugging Face Hub only its
    data type and keyword tags are kept.
Inputs
    LIBRARY_ROOT (environment variable; default: the parent of this folder): BM["library_source"], BM["miner_source"]
Outputs
    data/inputs/library_list.csv, data/inputs/miner_records.csv.gz, data/inputs/miner_stage_files.csv (size and
    modification time of the scidata_miner output files, which date the harvest)
Run
    python src/inputs.py
"""
import datetime as dt
import gzip
import io
import os
import pathlib
import re

import pandas as pd
import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
CFG = yaml.safe_load((ROOT / "config" / "catalogue.yaml").read_text(encoding="utf-8"))
BM = CFG["benchmarks"]
LIB = pathlib.Path(os.environ.get("LIBRARY_ROOT", (ROOT / BM["library_root"]).resolve()))
LIBRARY_COLUMNS = ["topic", "dataset", "reference", "doi", "coverage", "key_variables", "where_to_get_data"]
WORKING_NOTE = re.compile(r"\b(folders?|files?|downloaded|inspected|extracted|copy obtained|your|verify|lines|rows|csv|"
                          r"header|derived \w+ tree|kept intact|working copy|not in the folder|not identified|not stated|"
                          r"not found|not confirmed|unknown)\b", re.I)
LOCATOR = re.compile(r"https?://\S+|\b10\.\d{4,9}/[^\s;,|\"'<>\]\)\u2026]+")
OWN_WORK_STATUS = {"Your own analysis workspace", "Project workspace", "Derived data (your extraction)"}
MINER_COLUMNS = ["key", "kind", "source", "type", "title", "data_kind", "data_summary", "journal", "publication_year",
                 "repository", "dataset_doi", "dataset_url", "article_doi", "dataset_links", "dataset_repositories",
                 "license", "keywords", "excluded_reason", "oa_url", "doi", "authors", "download_count",
                 "cited_by_count", "geo_locations"]


def without_notes(text: str) -> str:
    """Text without the sentences that describe the library folders or how a dataset was handled."""
    parts = re.split(r"(?<=[.;])\s+", str(text or ""))
    return " ".join(x for x in parts if not WORKING_NOTE.search(x)).strip()


def summary_without_text(summary: str, source: str) -> str:
    text = re.sub(r"\s+", " ", summary or "").strip()
    if source in BM["miner_open_metadata_sources"]:
        return text
    label = text.split(":", 1)[0].strip() if ":" in text else text
    tags = re.search(r"\[[^\[\]]*\]$", text)
    return " ".join(x for x in [label, tags.group(0) if tags else ""] if x)


def main() -> None:
    out = ROOT / "data" / "inputs"
    out.mkdir(parents=True, exist_ok=True)
    lib = pd.read_csv(LIB / BM["library_source"], dtype=str, keep_default_na=False, encoding="utf-8-sig")
    own = lib["folder"].str.contains("my_analyses", case=False) | lib["status"].isin(OWN_WORK_STATUS)
    layers = lib["topic"].isin(BM["library_topics_excluded"])
    lib = lib.loc[~own & ~layers, LIBRARY_COLUMNS].copy()
    for col in ("coverage", "key_variables"):
        lib[col] = lib[col].map(without_notes)
    for col in ("doi", "reference", "where_to_get_data"):
        lib[col] = lib[col].map(lambda t: " ".join(LOCATOR.findall(str(t))))
    lib["dataset"] = lib["dataset"].map(lambda t: re.sub(r"\s*\([^()]*\)", lambda m: "" if WORKING_NOTE.search(m.group(0))
                                                          else m.group(0), re.sub(r"\s+according to the folder name", "", t)))
    lib.to_csv(ROOT / BM["library_catalogue"], index=False, encoding="utf-8")
    m = pd.read_csv(LIB / BM["miner_source"], dtype=str, keep_default_na=False, encoding="utf-8")
    m = m[MINER_COLUMNS].copy()
    m["data_summary"] = [summary_without_text(s, src) for s, src in zip(m["data_summary"], m["source"])]
    buf = io.StringIO()
    m.to_csv(buf, index=False)
    with gzip.GzipFile(ROOT / BM["miner_master"], "wb", compresslevel=6, mtime=0) as fh:
        fh.write(buf.getvalue().encode("utf-8"))
    stage = sorted((f for f in (LIB / BM["miner_source"]).parent.iterdir() if f.suffix in (".jsonl", ".csv")),
                   key=lambda f: f.stat().st_mtime)
    pd.DataFrame([{"file": f.name, "bytes": f.stat().st_size,
                   "modified_utc": dt.datetime.fromtimestamp(f.stat().st_mtime, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
                  for f in stage]).to_csv(out / "miner_stage_files.csv", index=False)
    print(f"library list: {len(lib)} rows kept; left out: {int(own.sum())} folders of the authors' own analyses and "
          f"{int((layers & ~own).sum())} climate and land-cover layers; miner records: {len(m)}")


if __name__ == "__main__":
    main()

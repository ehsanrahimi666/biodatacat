"""Rebuild the catalogue in a new, empty folder from the saved inputs and compare the outputs.

The new folder receives copies of the scripts, the configuration and the curated tables, and links to the saved
DataCite harvest and the GBIF Backbone file; the inputs in data/inputs are copied. src/taxonomy.py,
src/build_full.py and src/validation_assess.py are run there, and every output
is compared with the outputs of this folder: CSV files byte for byte, compressed files after decompression, and the
labelling workbook by the content of its sheets (workbook files carry a creation time).
Inputs
    the project folder (src, config, data/curated, data/inputs, data/raw_full, data/external)
Outputs
    logs/reproducibility_check.csv
Run
    python src/reproduce.py /path/to/new/empty/folder
    python src/reproduce.py /path/to/rebuilt/folder --compare-only   (compare again without rebuilding)
"""
import csv
import gzip
import hashlib
import os
import pathlib
import shutil
import subprocess
import sys

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
COMPARED = ["data/derived/genus_groups.csv", "data/derived/species_groups.csv.gz", "data/derived/species_per_group.csv", "data/derived/catalogue.csv.gz",
            "data/derived/screened_out.csv.gz",
            "output/full/*.csv", "output/full/labelling_sample.xlsx"]
NOT_FROM_BUILD = {"output/full/package_example.csv"}  # written by src/package_data.py


def digest(path: pathlib.Path) -> str:
    if path.suffix == ".gz":
        with gzip.open(path, "rb") as fh:
            data = fh.read()
    elif path.suffix == ".xlsx":
        sheets = pd.read_excel(path, sheet_name=None, dtype=str)
        data = "".join(f"{k}\n{v.to_csv(index=False)}" for k, v in sheets.items()).encode("utf-8")
    else:
        data = path.read_bytes()
    return hashlib.sha256(data).hexdigest()


def rebuild(new: pathlib.Path) -> None:
    if new.exists() and any(new.iterdir()):
        raise SystemExit(f"{new} is not empty")
    for d in ["src", "config", "data/curated", "data/inputs"]:
        shutil.copytree(ROOT / d, new / d)
    (new / "data" / "derived").mkdir(parents=True)
    for d in ["output", "logs"]:
        (new / d).mkdir()
    (new / "data" / "raw_full").symlink_to(ROOT / "data" / "raw_full")
    (new / "data" / "external").symlink_to(ROOT / "data" / "external")
    for script in ["src/taxonomy.py", "src/build_full.py", "src/validation_assess.py"]:
        with open(new / "logs" / f"{pathlib.Path(script).stem}_console.txt", "w", encoding="utf-8") as log:
            subprocess.run([sys.executable, script], cwd=new, env=dict(os.environ), stdout=log, stderr=subprocess.STDOUT,
                           check=True)


def compare(new: pathlib.Path) -> None:
    rows = []
    for pattern in COMPARED:
        for a in sorted(ROOT.glob(pattern)):
            rel = a.relative_to(ROOT)
            if rel.as_posix() in NOT_FROM_BUILD:
                continue
            b = new / rel
            da, db = digest(a), (digest(b) if b.exists() else "missing")
            rows.append([str(rel), da, db, da == db])
    with open(ROOT / "logs" / "reproducibility_check.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["check", "sha256_original", "sha256_rebuild", "agree"])
        w.writerows(rows)
    for r in rows:
        print(r[0], "identical" if r[3] else "DIFFERENT")


if __name__ == "__main__":
    folder = pathlib.Path(sys.argv[1]).resolve()
    if "--compare-only" not in sys.argv:
        rebuild(folder)
    compare(folder)

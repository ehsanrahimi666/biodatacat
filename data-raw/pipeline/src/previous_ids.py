"""Identifiers of the entries of the previous release, for keeping identifiers across releases.

What it does
    Reads the catalogue file of the previous release and writes, for each entry, its entry_id, DOI, link and member
    DOIs; titles are kept only for library and web entries (matched by name when they have no DOI).
Inputs
    catalogue.csv.gz of the previous release (path given as argument; release 1.0.0 is
    https://doi.org/10.5281/zenodo.25124249)
Outputs
    data/inputs/entry_ids_previous.csv.gz
Run
    python src/previous_ids.py PATH/TO/catalogue.csv.gz
"""
from __future__ import annotations

import gzip
import io
import pathlib
import sys

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]


def main(path: str) -> None:
    prev = pd.read_csv(path, dtype=str, keep_default_na=False,
                       usecols=["entry_id", "tier", "doi", "link", "member_dois", "title"])
    prev["title"] = prev["title"].where(prev["tier"].isin(["B_web", "L_library"]), "")
    buf = io.StringIO()
    prev[["entry_id", "doi", "link", "member_dois", "title"]].to_csv(buf, index=False)
    out = ROOT / "data" / "inputs" / "entry_ids_previous.csv.gz"
    with gzip.GzipFile(out, "wb", compresslevel=9, mtime=0) as fh:
        fh.write(buf.getvalue().encode("utf-8"))
    print(f"{len(prev)} identifiers of the previous release written to {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main(sys.argv[1])

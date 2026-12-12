"""Write inst/extdata/releases.csv, the table of catalogue releases read by bd_releases() and bd_download().

Run from the package root, with the release file deposited on Zenodo:
    python data-raw/releases.py CATALOGUE_CSV_GZ VERSION DATE ZENODO_RECORD_ID
"""
import gzip
import hashlib
import sys
from pathlib import Path

import pandas as pd


def main(path: str, version: str, date: str, record: str) -> None:
    f = Path(path)
    md5 = hashlib.md5(f.read_bytes()).hexdigest()
    with gzip.open(f, "rt", encoding="utf-8") as fh:
        cat = pd.read_csv(fh, dtype=str, keep_default_na=False, usecols=["entry_id", "core"])
    row = {"version": version, "date": date, "doi": f"10.5281/zenodo.{record}",
           "url": f"https://zenodo.org/records/{record}/files/{f.name}?download=1", "file": f.name,
           "bytes": f.stat().st_size, "md5": md5, "entries": len(cat), "core_entries": int((cat["core"] == "True").sum())}
    out = Path("inst/extdata/releases.csv")
    old = pd.read_csv(out, dtype=str) if out.exists() else pd.DataFrame(columns=list(row))
    old = old[old["version"] != version]
    pd.concat([old, pd.DataFrame([row]).astype(str)]).to_csv(out, index=False)
    print(row)


if __name__ == "__main__":
    main(*sys.argv[1:5])

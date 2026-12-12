"""Summarise the labelled validation sample by stratum.

Reads the sample sheet of the labelling workbook after the labelling columns have been filled and writes, for each
stratum, the number of labelled entries, the share in scope with a Wilson 95% confidence interval, the share of
in-scope entries with correct groups, and the counts of remote-sensing entries and duplicates noticed.
Strata: core repository entries, repository entries matched through subjects only, scidata_miner entries, library
entries and web resources.
Inputs
    the labelled workbook (sheet "sample"), or a CSV exported from output/full/validation_sample.html, given as the
    first argument; for a CSV, the strata come from output/full/labelling_sample.xlsx
Outputs
    output/full/validation_precision.csv
Run
    python src/validation_summary.py [labelled_workbook.xlsx | validation_NAME_DATE.csv]
"""
import math
import pathlib
import sys

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]


def wilson(k: int, n: int, z: float = 1.959964) -> tuple[float, float]:
    if n == 0:
        return float("nan"), float("nan")
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return centre - half, centre + half


def stratum(row) -> str:
    if row["tier"] == "A_repository":
        return "repository, core set" if str(row["core"]) in ("True", "TRUE", "1") else "repository, subjects only"
    return {"A_miner": "data papers and papers with data", "L_library": "library", "B_web": "web resources"}[row["tier"]]


def yes(series: pd.Series) -> pd.Series:
    return series.astype(str).str.strip().str.upper().str.startswith("Y")


def main(path: pathlib.Path) -> None:
    if path.suffix.lower() == ".csv":
        sample = pd.read_excel(ROOT / "output" / "full" / "labelling_sample.xlsx", sheet_name="sample", dtype=str).fillna("")
        lab = pd.read_csv(path, dtype=str, encoding="utf-8-sig").fillna("")
        s = sample.drop(columns=[c for c in lab.columns if c in sample.columns and c != "entry_id"]).merge(lab, on="entry_id")
    else:
        s = pd.read_excel(path, sheet_name="sample", dtype=str).fillna("")
    s = s[s["in_scope_Y_N"].str.strip().isin(["Y", "N"])]
    if s.empty:
        raise SystemExit("no labelled rows: fill in_scope_Y_N first")
    s["stratum"] = s.apply(stratum, axis=1)
    rows = []
    for name, g in s.groupby("stratum", sort=False):
        n_lab, k = len(g), int(yes(g["in_scope_Y_N"]).sum())
        lo, hi = wilson(k, n_lab)
        ins = g[yes(g["in_scope_Y_N"])]
        groups_ok = int(yes(ins["correct_groups_Y_N"]).sum())
        rows.append({"stratum": name, "labelled": n_lab, "in_scope": k, "share_in_scope": k / n_lab,
                     "ci95_low": lo, "ci95_high": hi, "in_scope_with_correct_groups": groups_ok,
                     "share_correct_groups": groups_ok / len(ins) if len(ins) else float("nan"),
                     "remote_sensing": int(yes(g["remote_sensing_Y_N"]).sum()),
                     "duplicates_noticed": int((g["duplicate_of_entry_id"].str.strip() != "").sum())})
    out = pd.DataFrame(rows)
    out.to_csv(ROOT / "output" / "full" / "validation_precision.csv", index=False)
    print(out.to_string(index=False))


if __name__ == "__main__":
    main(pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "output" / "full" / "labelling_sample.xlsx")

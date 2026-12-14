"""Recount the harvest and the catalogue with code that shares nothing with src/build_full.py.

Checks: unique DOIs in the raw DataCite files against the harvest log and the screening table; the union of
harvested DOIs among the repository entries against the number of retained records; entries per tier against
the catalogue total; and that no DOI belongs to two entries of any tier.
Inputs
    data/raw_full/*.jsonl.gz, logs/harvest_full_log.csv, output/full/flow_table.csv, data/derived/catalogue.csv.gz
Outputs
    logs/recount.csv
Run
    python src/recount.py
"""
import ast
import csv
import gzip
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]


def main() -> None:
    dois, per_file = set(), {}
    for f in sorted((ROOT / "data" / "raw_full").glob("datacite_*.jsonl.gz")):
        n = 0
        with gzip.open(f, "rt", encoding="utf-8") as fh:
            for line in fh:
                if line.strip():
                    dois.add(json.loads(line)["doi"].lower())
                    n += 1
        per_file[f.name] = n
    log = {}
    with open(ROOT / "logs" / "harvest_full_log.csv", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            log[row["partition"]] = (int(row["records_written"]), int(row["api_total"]))
    flow = {}
    with open(ROOT / "output" / "full" / "flow_table.csv", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if row["source"] in ("DataCite", "all tiers"):
                flow[row["step"]] = row
    tiers, members, seen, dup = {}, set(), set(), 0
    with gzip.open(ROOT / "data" / "derived" / "catalogue.csv.gz", "rt", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            tiers[row["tier"]] = tiers.get(row["tier"], 0) + 1
            listed = {d.strip().lower() for d in row["member_dois"].split(";") if d.strip()}
            ds = listed | ({row["doi"].strip().lower()} if row["doi"].strip() else set())
            dup += len(ds & seen)
            seen |= ds
            if row["tier"] == "A_repository":
                members |= listed & dois
    checks = []
    for name, n in per_file.items():
        part = name.replace("datacite_", "").replace(".jsonl.gz", "")
        written, total = log.get(part, (None, None))
        checks.append((f"records in {name}", n, total, n == total))
    checks.append(("unique DOIs in raw files vs flow table 'harvested'", len(dois),
                   int(flow["harvested"]["removed"]), len(dois) == int(flow["harvested"]["removed"])))
    kept = int(flow["records about organisms after exclusions"]["out"])
    merged = flow["merge versions, copies, parts and identical titles"]
    later, later_records = 0, 0  # repository entries and their records removed after merging, from the step notes
    for step in ("remove social-science records of an archive that republishes datasets (copies of agency datasets are kept)",
                 "remove entries that share a DOI with an earlier entry", "remove entries without a title"):
        if step in flow and flow[step]["note"]:
            note = ast.literal_eval(flow[step]["note"])
            later += int(note.get("A_repository", 0))
            later_records += int(note.get("A_repository records", 0))
    checks.append(("harvested DOIs among repository entries vs retained records less those of later removed entries",
                   len(members), kept - later_records, len(members) == kept - later_records))
    checks.append(("DOIs assigned to more than one entry (all tiers)", dup, 0, dup == 0))
    expected = int(merged["out"]) - later
    checks.append(("repository entries vs merge step output minus later removals", tiers.get("A_repository", 0), expected,
                   tiers.get("A_repository", 0) == expected))
    with open(ROOT / "logs" / "recount.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["check", "recount", "expected", "agree"])
        w.writerows(checks)
    for c in checks:
        print(*c, sep=" | ")
    print("entries by tier:", tiers, "total:", sum(tiers.values()))


if __name__ == "__main__":
    main()

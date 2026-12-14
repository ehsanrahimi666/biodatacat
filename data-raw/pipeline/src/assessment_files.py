"""Files of the two independent assessments of the validation samples.

The catalogue entries of the validation sample and the removed records of the recall sample are assessed together, in
two steps. In the first step every record is shown in the same form (title, description, subject keywords,
repository, year and link; for DataCite records all fields come from the harvested record), so that the assessments
cannot tell catalogue entries from removed records, and the scope is judged. In the second step the catalogue entries
are shown with the taxon groups the rules assigned, and the groups are judged. Rows are shuffled by a hash of a fixed
seed (config: validation.assessment_seed).

Inputs
    config/catalogue.yaml                       scope definition, seeds of the samples and of the shuffle
    data/derived/catalogue.csv.gz               catalogue (draw of the validation sample)
    data/derived/screened_out.csv.gz            removed records with their rule (draw of the recall sample)
    data/raw_full/datacite_*.jsonl.gz           harvested DataCite records (fields shown for DataCite records)
    data/curated/assessment/output_*.csv        outputs of the two assessments (merge)
Outputs
    data/curated/validation_sample.csv, recall_sample.csv     the two samples (prepare)
    data/curated/assessment/brief_scope.md, brief_groups.md   instructions of the two steps (prepare)
    data/curated/assessment/input_scope.csv, input_groups.csv records shown in each step (prepare)
    data/curated/assessment_keys/key_scope.csv, key_groups.csv   row of each input file -> sampled record (prepare);
                                                                kept apart from the files given to the assessments
    data/curated/validation_assessment_{a,b}.csv, recall_assessment_{a,b}.csv   labels of each assessment (merge)
Run
    python src/assessment_files.py prepare
    python src/assessment_files.py merge
"""
import gzip
import hashlib
import json
import pathlib
import re
import sys
import textwrap

import pandas as pd
import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import build_full as BF  # noqa: E402
import validation_assess as VA  # noqa: E402

CFG = yaml.safe_load((ROOT / "config" / "catalogue.yaml").read_text(encoding="utf-8"))
CUR = ROOT / "data" / "curated"
ADIR = CUR / "assessment"
KDIR = CUR / "assessment_keys"
REASONS = ["not data", "GBIF or OBIS occurrence records", "single specimen, strain or result table",
           "remote sensing or environmental layer", "molecular", "clinical, laboratory-animal or chemistry",
           "not about organisms", "other"]
GROUPS = ["mammals", "birds", "reptiles", "amphibians", "fishes", "bees", "butterflies_moths", "beetles", "other_insects",
          "arachnids", "crustaceans", "molluscs", "cnidarians", "other_invertebrates", "vascular_plants", "bryophytes",
          "algae_protists", "fungi_lichens", "microorganisms", "pollinators", "multi_taxon"]


def scope_brief() -> str:
    scope = " ".join(CFG["scope"]["definition"].split())
    return f"""# Assessment of records about biodiversity datasets, step 1: scope

You assess each row of `input_scope.csv` (in this folder) against the scope definition below, from the fields of the
row (title, description, subject keywords, repository, year and link) and your general knowledge of the resource. Do
not open the links or search the web. Work alone: do not read any file other than the files of this folder named in
these instructions.

## Scope

{textwrap.fill(scope, 118)}

A row is IN SCOPE when it is a dataset (or a data resource such as a database, atlas or monitoring programme) that is in
scope by this definition, and OUT OF SCOPE otherwise.

## Output

Write `output_scope_X.csv` (X is the letter given to you) in this folder: UTF-8, comma-separated, quoted where needed,
one row per row of `input_scope.csv`, in the same order, with exactly these columns:

- `row_id`: copied from `input_scope.csv`.
- `in_scope`: `Y`, `N` or `U` (unsure: the fields do not allow a decision).
- `out_of_scope_reason`: only when `in_scope` is `N`, one of: {", ".join(f"`{r}`" for r in REASONS)}.
- `organisms`: the organisms the data cover, in a few words (empty when not in scope).
- `evidence`: one short sentence saying which field supports the decision (for example "Title: ...").

Check that the file has one row per input row and that every `in_scope` value is Y, N or U. Write this file before you
open the files of step 2, and do not change it afterwards.
"""


def groups_brief() -> str:
    return f"""# Assessment of records about biodiversity datasets, step 2: taxon groups

Each row of `input_groups.csv` (in this folder) is an entry of a catalogue of biodiversity datasets with the taxon
groups that the catalogue's rules assigned (column `groups`). Judge whether these groups are right, from the fields of
the row and your general knowledge of the resource. Do not open the links or search the web, and do not change the
output of step 1.

Write `output_groups_X.csv` (X is the letter given to you) in this folder: UTF-8, comma-separated, quoted where needed,
one row per row of `input_groups.csv`, in the same order, with exactly these columns:

- `row_id`: copied from `input_groups.csv`.
- `groups_check`: `Y` if `groups` lists the organism groups the dataset covers, `P` if it is partly right (a group
  missing or one too many), `N` if it is wrong, or `NA` if the record holds no data on organisms.
- `groups_should_be`: when `groups_check` is `P` or `N`, the right groups, separated by semicolons, from:
  {", ".join(GROUPS)}.
- `evidence`: one short sentence saying which field supports the decision.

Check that the file has one row per input row.
"""


def harvested(dois: set[str]) -> dict[str, dict]:
    out = {}
    for path in sorted((ROOT / "data" / "raw_full").glob("datacite_*.jsonl.gz")):
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            for line in fh:
                r = json.loads(line)
                if r["doi"] in dois and r["doi"] not in out:
                    out[r["doi"]] = r
    return out


def shown(r: dict) -> dict:
    """Fields of a harvested record as shown to the assessments."""
    return {"title": BF.plain_title(r.get("title") or ""),
            "description": " ".join(re.sub(r"<[^>]+>", " ", str(r.get("description") or "")).split())[:400],
            "subjects": "; ".join(map(str, r.get("subjects") or []))[:300], "repository": r.get("publisher") or "",
            "year": str(r.get("year") or ""), "link": f"https://doi.org/{r['doi']}"}


def shuffled(rows: list[dict], tag: str, prefix: str) -> pd.DataFrame:
    seed = CFG["validation"]["assessment_seed"]
    d = pd.DataFrame(rows)
    d["order"] = d["key"].map(lambda k: hashlib.sha256(f"{seed}|{tag}|{k}".encode("utf-8")).hexdigest())
    d = d.sort_values("order").drop(columns="order").reset_index(drop=True)
    d.insert(0, "row_id", [f"{prefix}{i + 1:03d}" for i in range(len(d))])
    return d


def prepare() -> None:
    cat = pd.read_csv(ROOT / "data" / "derived" / "catalogue.csv.gz", dtype=str, keep_default_na=False)
    draw = BF.labelling_sample(cat.assign(core=cat["core"] == "True"))
    cols = ["doi", "link", "tier", "group_basis", "core", "title", "repository", "year", "groups", "data_types",
            "realms", "description"]
    vs = cat.set_index("entry_id").loc[draw["entry_id"]].reset_index()
    vs[cols].to_csv(CUR / "validation_sample.csv", index=False)
    log = pd.read_csv(ROOT / "data" / "derived" / "screened_out.csv.gz", dtype=str, keep_default_na=False)
    rs = VA.recall_draw(log)
    rs.to_csv(CUR / "recall_sample.csv", index=False)
    members = {e: [d for d in m.split(";") if d] for e, m in zip(vs["entry_id"], vs["member_dois"])}
    raw = harvested(set(rs["doi"]) | {d for ds in members.values() for d in ds} | set(vs["doi"]))
    rows = []
    for r in vs.itertuples():
        rec = raw.get(r.doi) or next((raw[d] for d in members[r.entry_id] if d in raw), None)
        if r.tier == "A_repository" and rec:
            f = shown(rec)
        else:
            f = {"title": r.title, "description": " ".join(r.description.split())[:400], "subjects": "",
                 "repository": r.repository, "year": r.year, "link": r.link}
        rows.append({"kind": "entry", "key": r.doi or r.link, **f, "groups": r.groups})
    for r in rs.itertuples():
        rows.append({"kind": "removed", "key": r.doi, **shown(raw[r.doi]), "groups": ""})
    ADIR.mkdir(exist_ok=True)
    KDIR.mkdir(exist_ok=True)
    scope = shuffled(rows, "scope", "R")
    scope[["row_id", "kind", "key"]].to_csv(KDIR / "key_scope.csv", index=False)
    scope[["row_id", "title", "description", "subjects", "repository", "year", "link"]].to_csv(
        ADIR / "input_scope.csv", index=False)
    groups = shuffled([x for x in rows if x["kind"] == "entry"], "groups", "G")
    groups[["row_id", "key"]].to_csv(KDIR / "key_groups.csv", index=False)
    groups[["row_id", "title", "description", "subjects", "repository", "year", "groups", "link"]].to_csv(
        ADIR / "input_groups.csv", index=False)
    (ADIR / "brief_scope.md").write_text(scope_brief(), encoding="utf-8")
    (ADIR / "brief_groups.md").write_text(groups_brief(), encoding="utf-8")
    print(f"{len(vs)} entries and {len(rs)} removed records: {len(scope)} rows in step 1, {len(groups)} in step 2")


def merge() -> None:
    vs = pd.read_csv(CUR / "validation_sample.csv", dtype=str, keep_default_na=False)
    vs["key"] = vs["doi"].where(vs["doi"] != "", vs["link"])
    ks = pd.read_csv(KDIR / "key_scope.csv", dtype=str, keep_default_na=False)
    kg = pd.read_csv(KDIR / "key_groups.csv", dtype=str, keep_default_na=False)
    for r in ("a", "b"):
        sc = pd.read_csv(ADIR / f"output_scope_{r}.csv", dtype=str, keep_default_na=False)
        gr = pd.read_csv(ADIR / f"output_groups_{r}.csv", dtype=str, keep_default_na=False)
        if list(sc["row_id"]) != list(ks["row_id"]) or list(gr["row_id"]) != list(kg["row_id"]):
            raise SystemExit(f"assessment {r.upper()}: rows differ from the input files")
        if set(sc["in_scope"]) - {"Y", "N", "U"} or set(sc.loc[sc["in_scope"] == "N", "out_of_scope_reason"]) - set(REASONS):
            raise SystemExit(f"assessment {r.upper()}: invalid scope labels or reasons")
        if set(gr["groups_check"]) - {"Y", "P", "N", "NA"}:
            raise SystemExit(f"assessment {r.upper()}: invalid group checks")
        sc = sc.merge(ks, on="row_id")
        gr = gr.merge(kg, on="row_id").rename(columns={"evidence": "groups_evidence"})
        e = sc[sc["kind"] == "entry"].merge(gr[["key", "groups_check", "groups_should_be", "groups_evidence"]], on="key")
        e = e.merge(vs[["key", "doi", "link"]], on="key")
        if len(e) != len(vs):
            raise SystemExit(f"assessment {r.upper()}: {len(e)} entries for {len(vs)} sampled entries")
        # the group check counts for entries this assessment judged in scope
        not_y = e["in_scope"] != "Y"
        e.loc[not_y, ["groups_check", "groups_should_be"]] = ""
        e.loc[e["groups_check"] == "NA", ["groups_check", "groups_should_be"]] = ""
        e = e.set_index("key").loc[vs["key"]].reset_index()
        e[["doi", "link", "in_scope", "out_of_scope_reason", "organisms", "groups_check", "groups_should_be", "evidence",
           "groups_evidence"]].to_csv(CUR / f"validation_assessment_{r}.csv", index=False)
        rm = sc[sc["kind"] == "removed"].rename(columns={"key": "doi"}).sort_values("doi")
        rm[["doi", "in_scope", "out_of_scope_reason", "organisms", "evidence"]].to_csv(
            CUR / f"recall_assessment_{r}.csv", index=False)
        print(r.upper(), "entries", e["in_scope"].value_counts().to_dict(), "| removed", rm["in_scope"].value_counts().to_dict())


if __name__ == "__main__":
    if sys.argv[1:] == ["prepare"]:
        prepare()
    elif sys.argv[1:] == ["merge"]:
        merge()
    else:
        raise SystemExit(__doc__)

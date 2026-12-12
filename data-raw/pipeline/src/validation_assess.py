"""Share of catalogue entries in scope, estimated from the assessed validation sample.

Inputs
    data/derived/catalogue.csv.gz                 catalogue (entry sets, tiers)
    data/curated/validation_sample.csv        the validation sample (DOI, or link when there is no DOI)
    data/curated/validation_assessment.csv        assessment of each sampled entry from its title and description
                                                  (scope, reason, organisms, groups, evidence)
    config/catalogue.yaml                         seed of the bootstrap
Outputs
    output/full/validation_entries.csv            sampled entries with their current entry_id, entry set and assessment
    output/full/validation_estimates.csv          in-scope shares by stratum and for the core set (95% intervals)
Run
    python src/validation_assess.py

Strata follow the draw in build_full.labelling_sample(): repository entries of the core set, repository entries
matched to a group through subjects only, data papers (all entries of that tier), the library list and the web
resources. The share of the core set in scope is the stratified estimate over the core-set entries of each tier,
weighted by the size of the tier in the core set, with a 95% percentile interval from a stratified bootstrap.
Entries assessed as unsure are left out of the primary estimate and counted as in or out of scope in two bounds.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import yaml

from common import ROOT

OUT = ROOT / "output" / "full"
CFG = yaml.safe_load((ROOT / "config" / "catalogue.yaml").read_text(encoding="utf-8"))
B = 10000


def wilson(k: int, n: int, z: float = 1.959964) -> tuple[float, float]:
    if n == 0:
        return (np.nan, np.nan)
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (centre - half, centre + half)


def entry_set(cat: pd.DataFrame) -> pd.Series:
    return pd.Series(np.select([cat["record_class"] != "dataset", cat["group_basis"] == "subjects",
                                cat["supplement"].astype(str).str.lower() == "true"],
                               [cat["record_class"], "subjects only", "supplement"], "core"), index=cat.index)


def main() -> None:
    cat = pd.read_csv(ROOT / "data" / "derived" / "catalogue.csv.gz", dtype=str, keep_default_na=False,
                      usecols=["entry_id", "tier", "doi", "link", "title", "groups", "group_basis", "record_class",
                               "supplement", "core"])
    cat["set"] = entry_set(cat)
    sample = pd.read_csv(ROOT / "data" / "curated" / "validation_sample.csv", dtype=str, keep_default_na=False)
    labels = pd.read_csv(ROOT / "data" / "curated" / "validation_assessment.csv", dtype=str, keep_default_na=False)
    key = lambda d: d["doi"].where(d["doi"] != "", d["link"])
    sample["key"], labels["key"], cat["key"] = key(sample), key(labels), key(cat)
    if not (labels["key"].is_unique and set(labels["key"]) == set(sample["key"])):
        raise SystemExit("assessment and sample do not hold the same entries")
    cat_u = cat[~cat["key"].duplicated(keep=False)].set_index("key")
    missing = sorted(set(sample["key"]) - set(cat_u.index))
    if missing:
        raise SystemExit(f"{len(missing)} sampled entries are not in the catalogue, e.g. {missing[:3]}")
    s = sample[["key", "group_basis", "core"]].rename(columns={"group_basis": "group_basis_drawn", "core": "core_drawn"})
    s = s.join(cat_u[["entry_id", "tier", "title", "groups", "set", "core"]], on="key")
    s = s.merge(labels.drop(columns=["doi", "link"]), on="key", how="left")
    s["core"] = s["core"].str.lower() == "true"
    s["stratum"] = np.where(s["tier"] != "A_repository", s["tier"],
                            np.where(s["core_drawn"].str.lower() == "true", "A_repository core",
                                     np.where(s["group_basis_drawn"] == "subjects", "A_repository subjects only",
                                              "A_repository other")))
    s.drop(columns=["key", "group_basis_drawn", "core_drawn"]).to_csv(OUT / "validation_entries.csv", index=False)

    rows = []

    def share(label: str, d: pd.DataFrame, population: int | None = None) -> None:
        known = d[d["in_scope"].isin(["Y", "N"])]
        k, n = int((known["in_scope"] == "Y").sum()), len(known)
        lo, hi = wilson(k, n)
        rows.append({"estimate_of": label, "population": population, "n_sampled": len(d), "n_assessed": n,
                     "n_unsure": int((d["in_scope"] == "U").sum()), "n_in_scope": k,
                     "share": k / n if n else np.nan, "ci_low": lo, "ci_high": hi, "method": "Wilson"})

    for st, d in s.groupby("stratum"):
        share(f"in scope: {st}", d)
    core = s[s["core"]]
    pop = cat[cat["set"] == "core"].groupby("tier").size()
    for t, d in core.groupby("tier"):
        share(f"in scope: core set, {t}", d, int(pop.get(t, 0)))

    # stratified estimate for the core set: weights are the sizes of the tiers in the core set
    w = (pop / pop.sum()).reindex(sorted(core["tier"].unique())).fillna(0)
    if abs(w.sum() - 1) > 1e-9 or set(pop.index) - set(w.index):
        raise SystemExit("every tier of the core set needs sampled core entries")
    rng = np.random.default_rng(CFG["labelling_sample"]["seed"])

    def estimate(d: pd.DataFrame, unsure: str) -> tuple[float, list[float]]:
        vals = d["in_scope"].map({"Y": 1.0, "N": 0.0, "U": {"drop": np.nan, "in": 1.0, "out": 0.0}[unsure]})
        groups = {t: vals[d["tier"] == t].dropna().to_numpy() for t in w.index}
        point = sum(w[t] * groups[t].mean() for t in w.index)
        boot = np.zeros(B)
        for t in w.index:
            x = groups[t]
            boot += w[t] * x[rng.integers(0, len(x), size=(B, len(x)))].mean(axis=1)
        return point, np.percentile(boot, [2.5, 97.5]).tolist()

    for unsure, label in [("drop", "core set, unsure entries left out"), ("in", "core set, unsure entries in scope"),
                          ("out", "core set, unsure entries out of scope")]:
        p, (lo, hi) = estimate(core, unsure)
        rows.append({"estimate_of": f"in scope: {label} (stratified by tier)", "population": int(pop.sum()),
                     "n_sampled": len(core), "n_assessed": int(core["in_scope"].isin(["Y", "N"]).sum()) if unsure == "drop"
                     else len(core), "n_unsure": int((core["in_scope"] == "U").sum()), "n_in_scope": None,
                     "share": p, "ci_low": lo, "ci_high": hi, "method": f"stratified bootstrap, {B} resamples"})

    ins = core[core["in_scope"] == "Y"]
    for v in ["Y", "P", "N"]:
        k, n = int((ins["groups_check"] == v).sum()), len(ins)
        lo, hi = wilson(k, n)
        rows.append({"estimate_of": f"groups of in-scope core entries: {dict(Y='right', P='partly right', N='wrong')[v]}",
                     "population": None, "n_sampled": n, "n_assessed": n, "n_unsure": None, "n_in_scope": k,
                     "share": k / n if n else np.nan, "ci_low": lo, "ci_high": hi, "method": "Wilson, unweighted"})
    for reason, d in core[core["in_scope"] == "N"].groupby("out_of_scope_reason"):
        rows.append({"estimate_of": f"out-of-scope core entries: {reason}", "population": None, "n_sampled": len(d),
                     "n_assessed": None, "n_unsure": None, "n_in_scope": None, "share": None, "ci_low": None,
                     "ci_high": None, "method": "count"})
    out = pd.DataFrame(rows)
    out.to_csv(OUT / "validation_estimates.csv", index=False)
    with pd.option_context("display.width", 200, "display.max_colwidth", 70):
        print(out[["estimate_of", "n_sampled", "n_assessed", "n_unsure", "share", "ci_low", "ci_high"]].round(3).to_string(index=False))


if __name__ == "__main__":
    main()

"""Share of catalogue entries in scope, estimated from the validation sample assessed by two independent assessors, and
share of the records removed by the screening that were in scope, estimated from a sample of removed records assessed
by the same assessors.

Inputs
    data/derived/catalogue.csv.gz                 catalogue (entry sets, tiers)
    data/curated/validation_sample.csv            the validation sample (DOI, or link when there is no DOI)
    data/curated/validation_assessment_a.csv      assessment of each sampled entry by assessor A from its title,
                                                  description and link (scope, reason, organisms, groups, evidence)
    data/curated/validation_assessment_b.csv      the same assessment made independently by assessor B
    data/derived/screened_out.csv.gz              harvested records removed by the screening, with their rule
    data/curated/recall_sample.csv                the sample of removed records (drawn with recall_draw())
    data/curated/recall_assessment_a.csv, _b.csv  assessments of the removed records by assessors A and B
    data/curated/assessment/brief_scope.md        instructions of the scope step of both assessments, with the scope
                                                  definition of the configuration (checked to be identical); the files
                                                  of both steps are written by src/assessment_files.py
    config/catalogue.yaml                         scope definition, seeds of the samples and of the bootstrap
Outputs
    output/full/validation_check.csv              whether the saved sample equals a new draw from the catalogue
                                                  (build_full.labelling_sample() with the seed of the configuration)
    output/full/labelling_sample.xlsx             the sample with labelling instructions (for a person to label)
    output/full/validation_entries.csv            sampled entries with their current entry_id, entry set, both
                                                  assessments and the consensus labels
    output/full/validation_estimates.csv          in-scope shares by stratum and for the core set (95% intervals),
                                                  shares for each assessor, and the agreement between them
    output/full/recall_entries.csv                sampled removed records with both assessments
    output/full/recall_estimates.csv              in-scope shares of the removed records by rule, and the estimated
                                                  number of removed records in scope (95% intervals)
Run
    python src/validation_assess.py

Strata follow the draw in build_full.labelling_sample(): repository entries of the core set, repository entries
matched to a group through subjects only, data papers (all entries of that tier), the library list and the web
resources. The consensus label of an entry is the label both assessors gave; entries the assessors labelled
differently, or that either assessor marked as unsure, are unsure. The share of the core set in scope is the stratified
estimate over the core-set entries of each tier, weighted by the size of the tier in the core set, with a 95%
percentile interval from a stratified bootstrap. Unsure entries are left out of the primary estimate and counted as in
or out of scope in two bounds. Agreement is the share of entries with the same label and Cohen's kappa.

Removed records are sampled by rule (recall_sample in the configuration); rules that remove resources listed once,
specimen-level DOIs and records without a title are not sampled. The number of removed records in scope is the sum over
rules of the number of records the rule removed times the in-scope share of its sample. Its 95% interval is a
profile-likelihood interval of this weighted sum of binomial proportions, so that rules with no record in scope in
their sample still contribute their uncertainty; intervals of single rules are Jeffreys intervals. Two further
estimates count as in scope the
records that the scope excludes as copies of GBIF or OBIS occurrence records, and also single specimens, strains and
result tables.
"""
from __future__ import annotations

import hashlib

import numpy as np
import pandas as pd
import yaml

import build_full as BF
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


def profile_interval(N: np.ndarray, k: np.ndarray, n: np.ndarray, crit: float = 3.841459) -> tuple[float, float]:
    """95% profile-likelihood interval of the total sum(N * p) of stratified binomial proportions p (k of n in each
    stratum, N units per stratum). For a Lagrange multiplier c, each p maximises its likelihood with the penalty
    c * N * p; the interval holds the totals whose deviance from the maximum likelihood is at most crit. Strata with
    k = 0 contribute their uncertainty above zero."""
    def props(c: float) -> np.ndarray:
        out = np.empty(len(N))
        for i in range(len(N)):
            ci = c * N[i]
            if ci == 0:
                out[i] = k[i] / n[i]
            elif k[i] == 0:
                out[i] = 0.0 if ci > -n[i] else 1 + n[i] / ci
            elif k[i] == n[i]:
                out[i] = 1.0 if ci < n[i] else n[i] / ci
            else:  # root in (0, 1) of c p^2 - (c + n) p + k = 0
                b = ci + n[i]
                out[i] = (b - np.sqrt(b * b - 4 * ci * k[i])) / (2 * ci)
        return out

    def loglik(p: np.ndarray) -> float:
        p = np.clip(p, 1e-300, 1 - 1e-15)
        return float(np.sum(k * np.log(p) + (n - k) * np.log(1 - p)))

    best = loglik(k / n)
    dev = lambda c: 2 * (best - loglik(props(c)))
    bounds = []
    for sign in (1.0, -1.0):   # c > 0 lowers the total, c < 0 raises it
        lo, hi = 1e-12, 1.0
        while dev(sign * hi) < crit and hi < 1e6:
            hi *= 10
        if dev(sign * hi) < crit:
            bounds.append(float(N @ props(sign * hi)))
            continue
        for _ in range(200):
            mid = np.sqrt(lo * hi)
            lo, hi = (mid, hi) if dev(sign * mid) < crit else (lo, mid)
        bounds.append(float(N @ props(sign * lo)))
    return bounds[0], bounds[1]


def jeffreys(k: int, n: int, rng: np.random.Generator) -> tuple[float, float]:
    """95% Jeffreys interval of a proportion k/n (lower bound 0 when k = 0, upper bound 1 when k = n)."""
    if n == 0:
        return (np.nan, np.nan)
    lo, hi = np.percentile(rng.beta(k + 0.5, n - k + 0.5, size=B), [2.5, 97.5])
    return (0.0 if k == 0 else float(lo), 1.0 if k == n else float(hi))


def entry_set(cat: pd.DataFrame) -> pd.Series:
    return pd.Series(np.select([cat["record_class"] != "dataset", cat["group_basis"] == "subjects",
                                cat["supplement"].astype(str).str.lower() == "true"],
                               [cat["record_class"], "subjects only", "supplement"], "core"), index=cat.index)


def strata(log: pd.DataFrame) -> pd.Series:
    """Stratum of each removed record: its rule, or its rule and client for the rules sampled per client."""
    per_client = set(CFG["recall_sample"].get("client_strata", []))
    return pd.Series([f"{r} | {c}" if r in per_client else r for r, c in zip(log["reason"], log["client"])],
                     index=log.index)


def recall_draw(log: pd.DataFrame) -> pd.DataFrame:
    """Removed records of each stratum (rule, or rule and client) with the smallest SHA-256 hash of the configured
    seed and their DOI: up to n_per_stratum records of each rule and n_per_client records of each client."""
    cfg = CFG["recall_sample"]
    pool = log[~log["reason"].isin(cfg["not_sampled"])].copy()
    pool["stratum"] = strata(pool)
    pool["rank"] = pool["doi"].map(lambda d: hashlib.sha256(f"{cfg['seed']}|{d}".encode("utf-8")).hexdigest())
    size = pool["stratum"].map(lambda st: cfg["n_per_client"] if " | " in st else cfg["n_per_stratum"])
    pool = pool.sort_values("rank")
    pool["order"] = pool.groupby("stratum").cumcount()
    s = pool[pool["order"] < size.loc[pool.index]]
    return s.drop(columns=["rank", "order"]).sort_values(["stratum", "doi"]).reset_index(drop=True)


def consensus(labels: pd.DataFrame) -> pd.DataFrame:
    """Label both assessors gave (U when they differ or either is unsure), and the out-of-scope reason both gave
    ('assessors differ' when their reasons differ)."""
    labels["in_scope"] = np.where(labels["in_scope_a"] == labels["in_scope_b"], labels["in_scope_a"], "U")
    same_reason = labels["out_of_scope_reason_a"] == labels["out_of_scope_reason_b"]
    labels["out_of_scope_reason"] = np.where(labels["in_scope"] != "N", "",
                                             np.where(same_reason, labels["out_of_scope_reason_a"], "assessors differ"))
    return labels


def recall(rng: np.random.Generator) -> pd.DataFrame:
    """In-scope shares of the removed records by rule and the estimated number of removed records in scope."""
    log = pd.read_csv(ROOT / "data" / "derived" / "screened_out.csv.gz", dtype=str, keep_default_na=False)
    saved = pd.read_csv(ROOT / "data" / "curated" / "recall_sample.csv", dtype=str, keep_default_na=False)
    if set(recall_draw(log)["doi"]) != set(saved["doi"]):
        raise SystemExit("the saved sample of removed records differs from a new draw; draw it again")
    raters = {}
    for r in ("a", "b"):
        d = pd.read_csv(ROOT / "data" / "curated" / f"recall_assessment_{r}.csv", dtype=str, keep_default_na=False)
        if not (d["doi"].is_unique and set(d["doi"]) == set(saved["doi"])):
            raise SystemExit(f"recall assessment {r.upper()} and sample do not hold the same records")
        raters[r] = d.set_index("doi").add_suffix(f"_{r}")
    s = saved.join(raters["a"].join(raters["b"]), on="doi")
    s = consensus(s)
    s.to_csv(OUT / "recall_entries.csv", index=False)
    pop = log["reason"].value_counts()
    log["stratum"] = strata(log)
    pop_st = log["stratum"].value_counts()
    if "stratum" not in s.columns:
        s["stratum"] = strata(s)
    rule_strata = {r: [st for st in pop_st.index if st == r or st.startswith(r + " | ")] for r in pop.index}
    rows = []
    for reason in sorted(pop.index):
        n_pop = int(pop[reason])
        if reason in CFG["recall_sample"]["not_sampled"]:
            rows.append({"estimate_of": f"removed records in scope: {reason}", "population": n_pop, "n_sampled": 0,
                         "n_assessed": 0, "n_unsure": 0, "n_in_scope": None, "share": None, "ci_low": None,
                         "ci_high": None, "method": "not sampled (resource listed once, specimen-level DOIs, or record "
                                                     "without a title)"})
            continue
        d = s[s["reason"] == reason]
        known = d[d["in_scope"].isin(["Y", "N"])]
        k, n = int((known["in_scope"] == "Y").sum()), len(known)
        if len(rule_strata[reason]) == 1:
            lo, hi = jeffreys(k, n, rng)
            share, method = (k / n if n else np.nan), "Jeffreys"
        else:   # sampled per client: share of the rule weighted by the records of each client
            Ns, ks, ns = [], [], []
            for st in rule_strata[reason]:
                kn = known[known["stratum"] == st]
                if len(kn):
                    Ns.append(float(pop_st[st])), ks.append(float((kn["in_scope"] == "Y").sum())), ns.append(float(len(kn)))
            Ns, ks, ns = map(np.array, (Ns, ks, ns))
            share = float(Ns @ (ks / ns)) / float(Ns.sum())
            lo, hi = (x / float(Ns.sum()) for x in profile_interval(Ns, ks, ns))
            method = "per client, weighted by the records of each client; 95% profile-likelihood interval"
        rows.append({"estimate_of": f"removed records in scope: {reason}", "population": n_pop, "n_sampled": len(d),
                     "n_assessed": n, "n_unsure": int((d["in_scope"] == "U").sum()), "n_in_scope": k,
                     "share": share, "ci_low": lo, "ci_high": hi, "method": method})
    sampled = [x for x in pop.index if x not in CFG["recall_sample"]["not_sampled"]]
    total = int(pop[sampled].sum())
    sampled_strata = [st for r in sampled for st in rule_strata[r]]

    def number(col: str, unsure: str) -> tuple[float, list[float]]:
        Ns, ks, ns = [], [], []
        for st in sampled_strata:
            vals = s.loc[s["stratum"] == st, col].map(
                {"Y": 1.0, "N": 0.0, "U": {"drop": np.nan, "in": 1.0, "out": 0.0}[unsure]}).dropna().to_numpy()
            if len(vals) == 0:
                continue
            Ns.append(float(pop_st[st])), ks.append(float(vals.sum())), ns.append(float(len(vals)))
        Ns, ks, ns = map(np.array, (Ns, ks, ns))
        return float(Ns @ (ks / ns)), list(profile_interval(Ns, ks, ns))

    # counting as in scope the records that the scope excludes as copies of GBIF or OBIS records (and single specimens)
    copies = (s["in_scope"] == "N") & (s["out_of_scope_reason"] == "GBIF or OBIS occurrence records")
    specimens = (s["in_scope"] == "N") & (s["out_of_scope_reason"] == "single specimen, strain or result table")
    s["in_scope_with_copies"] = s["in_scope"].mask(copies, "Y")
    s["in_scope_with_copies_and_specimens"] = s["in_scope"].mask(copies | specimens, "Y")
    for col, unsure, label in [("in_scope", "drop", "unsure records left out"), ("in_scope", "in", "unsure records in scope"),
                               ("in_scope", "out", "unsure records out of scope"),
                               ("in_scope_a", "drop", "assessor A alone"), ("in_scope_b", "drop", "assessor B alone"),
                               ("in_scope_with_copies", "drop", "copies of GBIF or OBIS records counted as in scope"),
                               ("in_scope_with_copies_and_specimens", "drop",
                                "copies of GBIF or OBIS records and single specimens, strains or result tables counted "
                                "as in scope")]:
        x, (lo, hi) = number(col, unsure)
        rows.append({"estimate_of": f"removed records in scope, all sampled rules, {label} (number of records)",
                     "population": total, "n_sampled": len(s), "n_assessed": int(s[col].isin(["Y", "N"]).sum()),
                     "n_unsure": int((s[col] == "U").sum()), "n_in_scope": None, "share": x, "ci_low": lo,
                     "ci_high": hi, "method": "sum over rules of records removed x in-scope share; 95% "
                                              "profile-likelihood interval"})
        rows.append({"estimate_of": f"removed records in scope, all sampled rules, {label} (share of the records these rules removed)",
                     "population": total, "n_sampled": len(s), "n_assessed": int(s[col].isin(["Y", "N"]).sum()),
                     "n_unsure": int((s[col] == "U").sum()), "n_in_scope": None, "share": x / total, "ci_low": lo / total,
                     "ci_high": hi / total, "method": "the number above divided by the records these rules removed"})
    x, y = s["in_scope_a"], s["in_scope_b"]
    po = float((x == y).mean())
    pe = sum((x == c).mean() * (y == c).mean() for c in sorted(set(x) | set(y)))
    rows.append({"estimate_of": "agreement of the assessors: removed records in scope (Y, N or unsure)", "population": None,
                 "n_sampled": len(s), "n_assessed": len(s), "n_unsure": None, "n_in_scope": int((x == y).sum()),
                 "share": po, "ci_low": None, "ci_high": None,
                 "method": f"observed agreement; Cohen's kappa {((po - pe) / (1 - pe)) if pe < 1 else np.nan:.3f}"})
    out = pd.DataFrame(rows)
    out.to_csv(OUT / "recall_estimates.csv", index=False)
    return out


def main() -> None:
    cat = pd.read_csv(ROOT / "data" / "derived" / "catalogue.csv.gz", dtype=str, keep_default_na=False,
                      usecols=["entry_id", "tier", "doi", "link", "title", "groups", "group_basis", "record_class",
                               "supplement", "core", "repository", "year", "data_types", "realms", "description"])
    brief = " ".join((ROOT / "data" / "curated" / "assessment" / "brief_scope.md").read_text(encoding="utf-8").split())
    if " ".join(CFG["scope"]["definition"].split()) not in brief:
        raise SystemExit("the instructions of the assessments do not contain the scope definition of the configuration")
    draw_from = cat.assign(core=cat["core"] == "True")
    saved = BF.validation_sample(draw_from)
    matches = int(set(BF.labelling_sample(draw_from)["entry_id"]) == set(saved["entry_id"]))
    pd.DataFrame([{"measure": "validation_sample_matches_draw", "value": matches}]).to_csv(OUT / "validation_check.csv",
                                                                                         index=False)
    guide = pd.DataFrame({"instruction": [
        "Label each row from its title, description and, when needed, its link.",
        "in_scope_Y_N: Y if the entry is in scope by the scope definition in the next line; N if it is not.",
        "Scope: " + " ".join(CFG["scope"]["definition"].split()),
        "correct_groups_Y_N: Y if the groups column lists the organism groups the dataset covers; otherwise N and write "
        "the right groups in correct_group_if_wrong.",
        "main_data_type: traits, interactions, distribution_ranges, abundance_monitoring, movement_tracking, "
        "images_sound, genetic, phylogeny, physiology_behaviour, pathogens_parasites, checklists_taxonomy, or other.",
        "remote_sensing_Y_N: Y if the dataset is mainly satellite, airborne, drone or environmental-layer data.",
        "duplicate_of_entry_id: the entry_id of another catalogue entry that is the same dataset, if you notice one.",
    ]})
    with pd.ExcelWriter(OUT / "labelling_sample.xlsx", engine="openpyxl") as xw:
        guide.to_excel(xw, sheet_name="instructions", index=False)
        saved.to_excel(xw, sheet_name="sample", index=False)
    if not matches:
        raise SystemExit("the saved validation sample differs from a new draw from the catalogue; draw it again")
    cat["set"] = entry_set(cat)
    sample = pd.read_csv(ROOT / "data" / "curated" / "validation_sample.csv", dtype=str, keep_default_na=False)
    key = lambda d: d["doi"].where(d["doi"] != "", d["link"])
    sample["key"], cat["key"] = key(sample), key(cat)
    raters = {}
    for r in ("a", "b"):
        d = pd.read_csv(ROOT / "data" / "curated" / f"validation_assessment_{r}.csv", dtype=str, keep_default_na=False)
        d["key"] = key(d)
        if not (d["key"].is_unique and set(d["key"]) == set(sample["key"])):
            raise SystemExit(f"assessment {r.upper()} and sample do not hold the same entries")
        raters[r] = d.drop(columns=["doi", "link"]).set_index("key").add_suffix(f"_{r}")
    labels = consensus(raters["a"].join(raters["b"]).reset_index())
    agree_groups = labels["groups_check_a"] == labels["groups_check_b"]
    labels["groups_check"] = np.where(agree_groups, labels["groups_check_a"], "D")
    cat_u = cat[~cat["key"].duplicated(keep=False)].set_index("key")
    missing = sorted(set(sample["key"]) - set(cat_u.index))
    if missing:
        raise SystemExit(f"{len(missing)} sampled entries are not in the catalogue, e.g. {missing[:3]}")
    s = sample[["key", "group_basis", "core"]].rename(columns={"group_basis": "group_basis_drawn", "core": "core_drawn"})
    s = s.join(cat_u[["entry_id", "tier", "title", "groups", "set", "core"]], on="key")
    s = s.merge(labels, on="key", how="left")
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
    # core-set entries by assigned group (an entry counts for each of its groups; groups with at least 10 entries)
    by_group = core.assign(group=core["groups"].str.split(";")).explode("group")
    for g, d in sorted(by_group.groupby("group"), key=lambda x: -len(x[1])):
        if d["in_scope"].isin(["Y", "N"]).sum() >= 10:
            share(f"in scope by assigned group, core set: {g}", d)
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

    # each assessor alone (unsure entries left out), and the agreement between the assessors
    for r in ("a", "b"):
        p, (lo, hi) = estimate(core.assign(in_scope=core[f"in_scope_{r}"]), "drop")
        rows.append({"estimate_of": f"in scope: core set, assessor {r.upper()} alone, unsure entries left out (stratified by tier)",
                     "population": int(pop.sum()), "n_sampled": len(core),
                     "n_assessed": int(core[f"in_scope_{r}"].isin(["Y", "N"]).sum()),
                     "n_unsure": int((core[f"in_scope_{r}"] == "U").sum()), "n_in_scope": None,
                     "share": p, "ci_low": lo, "ci_high": hi, "method": f"stratified bootstrap, {B} resamples"})
    for label, x, y in [("in scope (Y, N or unsure), all sampled entries", s["in_scope_a"], s["in_scope_b"]),
                        ("groups (right, partly right or wrong), entries both assessors judged in scope",
                         s.loc[(s["in_scope_a"] == "Y") & (s["in_scope_b"] == "Y"), "groups_check_a"],
                         s.loc[(s["in_scope_a"] == "Y") & (s["in_scope_b"] == "Y"), "groups_check_b"])]:
        n = len(x)
        po = float((x.to_numpy() == y.to_numpy()).mean()) if n else np.nan
        cats = sorted(set(x) | set(y))
        pe = sum((x == c).mean() * (y == c).mean() for c in cats) if n else np.nan
        rows.append({"estimate_of": f"agreement of the assessors: {label}", "population": None, "n_sampled": n,
                     "n_assessed": n, "n_unsure": None, "n_in_scope": int((x.to_numpy() == y.to_numpy()).sum()),
                     "share": po, "ci_low": None, "ci_high": None,
                     "method": f"observed agreement; Cohen's kappa {((po - pe) / (1 - pe)) if pe < 1 else np.nan:.3f}"})

    ins = core[core["in_scope"] == "Y"]
    for v in ["Y", "P", "N", "D"]:
        k, n = int((ins["groups_check"] == v).sum()), len(ins)
        lo, hi = wilson(k, n)
        rows.append({"estimate_of": f"groups of in-scope core entries: {dict(Y='right', P='partly right', N='wrong', D='assessors differ')[v]}",
                     "population": None, "n_sampled": n, "n_assessed": n, "n_unsure": None, "n_in_scope": k,
                     "share": k / n if n else np.nan, "ci_low": lo, "ci_high": hi, "method": "Wilson, unweighted"})
    for reason, d in core[core["in_scope"] == "N"].groupby("out_of_scope_reason"):
        rows.append({"estimate_of": f"out-of-scope core entries: {reason}", "population": None, "n_sampled": len(d),
                     "n_assessed": None, "n_unsure": None, "n_in_scope": None, "share": None, "ci_low": None,
                     "ci_high": None, "method": "count"})
    out = pd.DataFrame(rows)
    out.to_csv(OUT / "validation_estimates.csv", index=False)
    rec = recall(rng)
    with pd.option_context("display.width", 200, "display.max_colwidth", 70):
        for o in (out, rec):
            print(o[["estimate_of", "n_sampled", "n_assessed", "n_unsure", "share", "ci_low", "ci_high"]].round(3).to_string(index=False))


if __name__ == "__main__":
    main()

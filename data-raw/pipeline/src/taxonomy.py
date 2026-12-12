"""Build the taxon dictionaries used to recognise organism names, and species counts per group.

What it does
    Streams the GBIF Backbone "simple" file, resolves the kingdom, phylum, class, order and family names
    of every genus and species, and assigns each to the catalogue groups defined in config/catalogue.yaml
    (backbone_groups; bee families for bees). Taxa of kingdoms and phyla outside the groups (bacteria,
    archaea, viruses and others) are kept as "none", so that names shared with them count as ambiguous.
    Species names (genus and epithet, accepted names and synonyms) are written with their group when the
    name belongs to one group only; titles are matched against these binomials. Genera are written with
    their groups for names followed by "sp." or "spp.". Accepted species per group are the denominators
    of the gap analysis.
Inputs
    config/catalogue.yaml; data/external/backbone_simple.txt.gz (GBIF Backbone Taxonomy of 2023-08-28,
    https://doi.org/10.15468/39omei; downloaded from the dated URL in the configuration if missing, and
    checked against data/external/backbone_simple.sha256)
Outputs
    data/derived/genus_groups.csv          genus, groups, ambiguous (used in more than one group or outside them)
    data/derived/species_groups.csv.gz     binomial, group (names that belong to one group only)
    data/derived/species_per_group.csv     accepted species in the backbone per group
Run
    python src/taxonomy.py
"""
from __future__ import annotations

import collections
import csv
import gzip
import hashlib
import io
import pathlib
import urllib.request

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
CFG = yaml.safe_load((ROOT / "config" / "catalogue.yaml").read_text(encoding="utf-8"))
TX = CFG["taxonomy"]
CL = CFG["classification"]
RANKS = {"KINGDOM": "kingdom", "PHYLUM": "phylum", "CLASS": "class", "ORDER": "order", "FAMILY": "family"}
# Columns of the backbone simple file (no header row)
COL = {"id": 0, "status": 4, "rank": 5, "kingdom": 10, "phylum": 11, "class": 12, "order": 13, "family": 14,
       "canonical": 19}
# Order in which groups are tested: the most specific definition wins.
GROUP_ORDER = ["bees", "butterflies_moths", "beetles", "other_insects", "mammals", "birds", "reptiles", "amphibians",
               "fishes", "arachnids", "crustaceans", "molluscs", "cnidarians", "other_invertebrates", "vascular_plants",
               "bryophytes", "algae_protists", "fungi_lichens"]


def rows(path: pathlib.Path):
    with gzip.open(path, "rt", encoding="utf-8", newline="") as fh:
        for line in fh:
            yield line.rstrip("\n").split("\t")


def group_of(names: dict[str, str]) -> str | None:
    """Return the catalogue group of a taxon given its higher-taxon names, or None."""
    for g in GROUP_ORDER:
        if g == "bees":
            if names.get("family") in CL["bee_families"]:
                return g
            continue
        if (g == "fishes" and CL.get("fish_rule_no_class_chordata") and names.get("phylum") == "Chordata"
                and not names.get("class") and str(names.get("order") or "").endswith("iformes")):
            return g
        if (g == "other_invertebrates" and names.get("phylum") == "Chordata"
                and names.get("class") not in CL["invertebrate_chordate_classes"]):
            continue
        for rank, allowed in CL["backbone_groups"][g].items():
            if names.get(rank) in allowed:
                return g
    return None


def sha256(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def main() -> None:
    path = ROOT / TX["backbone_local"]
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(TX["backbone_url"], path)
    expected = (ROOT / TX["backbone_sha256"]).read_text(encoding="utf-8").split()[0]
    if sha256(path) != expected:
        raise SystemExit(f"{path} does not match the SHA-256 in {TX['backbone_sha256']}")
    names: dict[str, str] = {}
    for r in rows(path):
        if r[COL["rank"]] in RANKS and r[COL["status"]] == "ACCEPTED":
            names[r[COL["id"]]] = r[COL["canonical"]]
    genus_groups: dict[str, set] = collections.defaultdict(set)
    species_counts: collections.Counter = collections.Counter()
    binomial: dict[str, str] = {}
    ambiguous: set[str] = set()
    for r in rows(path):
        rank, status, canonical = r[COL["rank"]], r[COL["status"]], r[COL["canonical"]]
        if rank not in ("GENUS", "SPECIES"):
            continue
        hi = {k: names.get(r[COL[k]], "") for k in ("kingdom", "phylum", "class", "order", "family")}
        g = group_of(hi) or "none"
        if rank == "SPECIES" and status == "ACCEPTED" and g != "none":
            species_counts[g] += 1
        if canonical in ("", "\\N"):
            continue
        if rank == "GENUS":
            genus_groups[canonical].add(g)
            continue
        if canonical.count(" ") != 1:
            continue
        if binomial.setdefault(canonical, g) != g:
            ambiguous.add(canonical)
    out = ROOT / "data" / "derived"
    out.mkdir(parents=True, exist_ok=True)
    with (out / "genus_groups.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["genus", "groups", "ambiguous"])
        for genus in sorted(genus_groups):
            gs = sorted(genus_groups[genus] - {"none"})
            if gs:
                w.writerow([genus, ";".join(gs), len(genus_groups[genus]) > 1])
    kept = 0
    with gzip.GzipFile(out / "species_groups.csv.gz", "wb", compresslevel=6, mtime=0) as raw, \
            io.TextIOWrapper(raw, encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["binomial", "group"])
        for name in sorted(binomial):
            if name not in ambiguous and binomial[name] != "none":
                w.writerow([name, binomial[name]])
                kept += 1
    with (out / "species_per_group.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["group", "accepted_species_in_backbone"])
        for g in GROUP_ORDER:
            w.writerow([g, species_counts[g]])
    amb = sum(len(v) > 1 for v in genus_groups.values() if v - {"none"})
    print(f"genera with a group: {sum(bool(v - {'none'}) for v in genus_groups.values())} ({amb} also used in another "
          f"group or outside the groups)")
    print(f"species names: {kept} with one group; {len(ambiguous)} names shared by more than one group or kingdom")
    print("accepted species per group:", dict(species_counts))


if __name__ == "__main__":
    main()

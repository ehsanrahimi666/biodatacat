"""Write the example subset of the catalogue shipped with the biodatacat R package.

The subset holds every web resource and library entry and a random sample of up to 250 entries per
taxon group (seed fixed), plus the entries that name the monarch butterfly or a pollination network,
so that the package examples and tests cover every search path. The full release is read with
bd_set_catalogue().
Inputs
    data/derived/catalogue.csv.gz
    config/catalogue.yaml (DataCite clients excluded from the catalogue)
Outputs
    package/biodatacat/inst/extdata/catalogue_example.csv.gz
    package/biodatacat/inst/extdata/excluded_clients.csv (read by bd_live())
Run
    python src/package_data.py
"""
import pathlib

import numpy as np
import pandas as pd
import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
COLUMNS = ["entry_id", "tier", "title", "link", "doi", "member_dois", "related_paper_dois", "repository", "year",
           "year_flag", "creators", "groups", "group_basis", "data_types", "realms", "extent", "regions",
           "licence_class", "access_route", "supplement", "record_class", "core", "sources", "citations", "downloads",
           "known_issue",
           "description"]


def main() -> None:
    cat = pd.read_csv(ROOT / "data" / "derived" / "catalogue.csv.gz", dtype=str, keep_default_na=False)
    rng = np.random.default_rng(20261213)
    keep = set(cat.index[cat["tier"].isin(["B_web", "L_library"])])
    text = cat["title"] + " " + cat["description"]
    keep |= set(cat.index[text.str.contains(r"Danaus plexippus|monarch butterfl|pollination network", case=False, regex=True)])
    groups = cat.assign(group=cat["groups"].str.split(";")).explode("group")
    for _, sub in groups.groupby("group"):
        idx = sub.index.unique().to_numpy()
        keep |= set(rng.choice(idx, size=min(250, len(idx)), replace=False).tolist())
    out = cat.loc[sorted(keep), COLUMNS]
    dest = ROOT / "package" / "biodatacat" / "inst" / "extdata" / "catalogue_example.csv.gz"
    dest.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(dest, index=False, compression="gzip", encoding="utf-8")
    print(f"example subset: {len(out)} entries, {dest.stat().st_size / 1e6:.1f} MB")
    cfg = yaml.safe_load((ROOT / "config" / "catalogue.yaml").read_text(encoding="utf-8"))
    clients = pd.DataFrame(list(cfg["datacite"]["exclude_clients"].items()) +
                           [(f"{p}*", "GBIF node clients: GBIF-registered datasets (GBIF listed once)")
                            for p in cfg["datacite"]["exclude_client_prefixes"]], columns=["client_id", "reason"])
    clients.to_csv(dest.parent / "excluded_clients.csv", index=False, encoding="utf-8")
    print(f"excluded DataCite clients: {len(clients)}")


if __name__ == "__main__":
    main()

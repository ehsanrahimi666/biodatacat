"""Draw the figures of the data descriptor from the saved outputs of src/build_full.py.

Inputs
    output/full/*.csv, data/derived/catalogue.csv.gz, data/external/naturalearth/ne_110m_admin_0_countries.zip,
    output/full/package_example.csv (written by package/run_example.R)
Outputs
    output/figures/fig1_workflow.png ... fig8_package.png (600 dpi PNG) and PDF copies
Run
    python src/figures.py
"""
from __future__ import annotations

import pathlib
import textwrap

import geopandas as gpd
import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "output" / "full"
FIG = ROOT / "output" / "figures"
FIG.mkdir(parents=True, exist_ok=True)
# Arial (or Liberation Sans, which has the same metrics), as the journal asks; DejaVu Sans supplies missing glyphs
_INSTALLED = {f.name for f in mpl.font_manager.fontManager.ttflist}
mpl.rcParams.update({"font.family": [f for f in ("Arial", "Liberation Sans") if f in _INSTALLED] + ["DejaVu Sans"],
                     "font.size": 7.5, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.linewidth": 0.5, "xtick.major.width": 0.5,
                     "ytick.major.width": 0.5, "savefig.facecolor": "white", "figure.facecolor": "white"})
MM = 1 / 25.4
LABELS = {"mammals": "Mammals", "birds": "Birds", "reptiles": "Reptiles", "amphibians": "Amphibians", "fishes": "Fishes",
          "bees": "Bees", "butterflies_moths": "Butterflies and moths", "beetles": "Beetles",
          "other_insects": "Other insects", "arachnids": "Arachnids", "crustaceans": "Crustaceans", "molluscs": "Molluscs",
          "cnidarians": "Corals and other cnidarians", "other_invertebrates": "Other invertebrates",
          "vascular_plants": "Vascular plants", "bryophytes": "Bryophytes", "algae_protists": "Algae and protists",
          "fungi_lichens": "Fungi and lichens", "microorganisms": "Microorganisms", "pollinators": "Pollinators (unspecified)",
          "multi_taxon": "Multi-taxon"}
TYPES = {"traits": "Traits", "interactions": "Interactions", "distribution_ranges": "Distributions and ranges",
         "abundance_monitoring": "Abundance and monitoring", "movement_tracking": "Movement and tracking",
         "images_sound": "Images and sound", "genetic": "Genetic", "phylogeny": "Phylogeny",
         "physiology_behaviour": "Physiology and behaviour", "pathogens_parasites": "Pathogens and parasites",
         "checklists_taxonomy": "Checklists and taxonomy", "unclassified": "Unclassified"}
TIER = {"A_repository": ("Repository datasets", "#2b6f77"), "A_miner": ("Data papers and harvested datasets", "#c58b2c"),
        "L_library": ("Library list", "#7d5ba6"), "B_web": ("Web resources", "#b5475c")}
ACCENT, GREY = "#2b6f77", "#bdbdbd"


def thousands(ax, axis: str = "x", n: int = 4) -> None:
    target = ax.xaxis if axis == "x" else ax.yaxis
    target.set_major_locator(mpl.ticker.MaxNLocator(n, integer=True))
    target.set_major_formatter(mpl.ticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))


def panel(ax, letter: str, title: str) -> None:
    ax.set_title(f"{letter}  {title}", loc="left", fontweight="bold", fontsize=8.5, pad=6)


def save(fig, name: str) -> None:
    fig.savefig(FIG / f"{name}.png", dpi=600, bbox_inches="tight")
    fig.savefig(FIG / f"{name}.pdf", bbox_inches="tight")
    plt.close(fig)


def fig_workflow(flow: pd.DataFrame, bench: dict) -> None:
    def val(step):
        row = flow[flow["step"] == step]
        return int(row["removed"].iloc[0]) if len(row) else 0
    dc = flow[flow["source"] == "DataCite"]
    excluded = {k.replace("excluded: ", ""): val(k) for k in dc["step"] if str(k).startswith("excluded: ")}
    kept = int(dc.loc[dc["step"] == "records about organisms after exclusions", "out"].iloc[0])
    merged = int(dc.loc[dc["step"] == "merge versions, copies, parts and identical titles", "out"].iloc[0])
    layers = excluded.get("remote sensing", 0) + excluded.get("environmental layer", 0) + excluded.get("paleoclimate proxy", 0)
    first = (val("specimen-level or excluded client") + val("3D models, scans and photographs of museum objects")
             + val("published through a GBIF IPT") + val("theses, reports and other text records") + val("occurrence download")
             + val("copies of GBIF or OBIS occurrence records"))
    shown = (first + layers + val("file of a dataset excluded by its title") + val("version of a dataset excluded by its title")
             + val("no organism group in title or subjects")
             + sum(excluded.get(k, 0) for k in ("molecular", "collector attribution", "biomedical", "chemistry", "astronomy",
                                                 "software", "engineering", "spam")))
    removed =int(pd.to_numeric(dc.loc[~dc["step"].isin(["harvested", "duplicate DOI across partitions",
                                                          "records about organisms after exclusions",
                                                          "merge versions, copies, parts and identical titles"])
                                       & ~dc["step"].str.startswith("remove "), "removed"]).sum())
    if shown != removed:
        raise ValueError(f"Figure 1 shows {shown} removed DataCite records; the flow table removes {removed}")
    social = val("remove social-science records of an archive that republishes datasets (copies of agency datasets are kept)")
    untitled = val("remove entries without a title")
    shared = val("remove entries that share a DOI with an earlier entry")
    stage = {0: "#e3eef0", 1: "#f6ead6", 2: "#ece4f3", 3: "#e2efe0", 4: "#f5e1e5"}
    boxes = {
        "dc": (0, 2.35, "DataCite records", [f"{val('harvested'):,} dataset DOIs", "group named in title", "or subjects"]),
        "miner": (0, 1.25, "scidata_miner", ["data journals,", "repositories and", "papers with data;",
                                             "same screening rules:", f"{bench['miner_records_about_organisms']:,.0f} datasets about",
                                             "organisms"]),
        "lib": (0, 0.3, "Library and web", [f"{bench['library_seeds']:.0f} library datasets",
                                            f"{bench['web_resources']:.0f} web resources"]),
        "excl": (1, 1.95, "Exclusions", ["clients, uploaders,",
                                        "IPT, theses,",
                                        f"downloads, copies {first:,}",
                                        f"molecular {excluded.get('molecular', 0):,}",
                                        f"collector lists {excluded.get('collector attribution', 0):,}",
                                        "medical,",
                                        f"chemistry {excluded.get('biomedical', 0) + excluded.get('chemistry', 0):,}",
                                        f"astronomy {excluded.get('astronomy', 0):,}",
                                        "code, engineering,",
                                        f"spam {excluded.get('software', 0) + excluded.get('engineering', 0) + excluded.get('spam', 0):,}",
                                        "imagery, layers,",
                                        f"proxies {layers:,}",
                                        "files, versions of",
                                        f"excluded {val('file of a dataset excluded by its title') + val('version of a dataset excluded by its title'):,}"]),
        "cls": (2, 2.35, "Classification", ["groups (common names,", "GBIF Backbone species)",
                                            f"no group {val('no organism group in title or subjects'):,}",
                                            f"{kept:,} records kept"]),
        "merge": (3, 2.35, "Merging", ["versions, copies, parts", "and identical titles", f"{merged:,} entries",
                                       f"social-science entries {social:,}"]),
        "match": (3, 0.8, "Matching", ["by DOI and name", f"{bench['miner_entries_final']:,.0f} harvested entries",
                                       "library, web entries", f"shared DOI {shared:,}, untitled {untitled:,}"]),
        "cat": (4, 2.35, "Catalogue", [f"{bench['entries_total']:,.0f} entries", f"core set {bench['core_entries']:,.0f}",
                                       f"flagged {bench['entries_total'] - bench['core_entries']:,.0f}"]),
        "pkg": (4, 0.8, "biodatacat", ["R package: search,", "filter, count, cite,", "live DataCite search"]),
    }
    fig, ax = plt.subplots(figsize=(174 * MM, 84 * MM))
    ax.set_xlim(0, 5)
    ax.set_ylim(-0.25, 3.3)
    ax.axis("off")
    for i, name in enumerate(["Sources", "Screening", "Classification", "Merging and\nmatching", "Outputs"]):
        ax.text(i + 0.5, 3.18, name, ha="center", va="center", fontweight="bold", fontsize=7.2, linespacing=1.1)
    geom = {}
    for key, (col, y, title, lines) in boxes.items():
        h = 0.36 + 0.135 * len(lines)  # title band, then about 0.135 axis units per line of 5.1-pt text
        x0 = col + 0.05
        ax.add_patch(FancyBboxPatch((x0, y - h / 2), 0.9, h, boxstyle="round,pad=0.015,rounding_size=0.05",
                                    fc=stage[col], ec="#8a8a8a", lw=0.5))
        ax.text(col + 0.5, y + h / 2 - 0.14, title, ha="center", va="center", fontweight="bold", fontsize=6.6)
        ax.text(col + 0.5, y + h / 2 - 0.26, "\n".join(lines), ha="center", va="top", fontsize=5.1, linespacing=1.35)
        geom[key] = (x0, y, h)

    def arrow(a, b, side_a="right", side_b="left", dy_a=0.0, dy_b=0.0):
        (xa, ya, ha), (xb, yb, hb) = geom[a], geom[b]
        pa = {"right": (xa + 0.9, ya + dy_a), "bottom": (xa + 0.45, ya - ha / 2), "top": (xa + 0.45, ya + ha / 2)}[side_a]
        pb = {"left": (xb, yb + dy_b), "top": (xb + 0.45, yb + hb / 2), "bottom": (xb + 0.45, yb - hb / 2)}[side_b]
        ax.add_patch(FancyArrowPatch(pa, pb, arrowstyle="-|>", mutation_scale=6, lw=0.6, color="#555555",
                                     shrinkA=1, shrinkB=1))
    arrow("dc", "excl")
    arrow("excl", "cls")
    arrow("cls", "merge")
    arrow("merge", "cat")
    arrow("merge", "match", "bottom", "top")
    arrow("miner", "excl", dy_b=geom["miner"][1] - geom["excl"][1])  # scidata_miner records pass the same screening
    arrow("excl", "match", dy_a=geom["match"][1] + 0.15 - geom["excl"][1], dy_b=0.15)  # and go to matching
    arrow("lib", "match")
    arrow("match", "cat", "right", "left")
    arrow("cat", "pkg", "bottom", "top")
    save(fig, "fig1_workflow")


def fig_gaps(gap: pd.DataFrame) -> None:
    g = gap[gap["group"].isin(LABELS) & ~gap["group"].isin(["pollinators", "multi_taxon", "microorganisms"])].copy()
    g = g.sort_values("entries")
    fig, axes = plt.subplots(1, 2, figsize=(174 * MM, 95 * MM), sharey=True, gridspec_kw={"wspace": 0.08})
    y = np.arange(len(g))
    axes[0].barh(y, g["entries"], color=ACCENT, height=0.65)
    for yi, v in zip(y, g["entries"]):
        axes[0].text(v, yi, f" {v:,}", va="center", fontsize=6)
    axes[0].set_yticks(y, [LABELS[x] for x in g["group"]])
    axes[0].set_xlabel("Core-set entries")
    axes[0].set_xlim(0, g["entries"].max() * 1.28)
    thousands(axes[0])
    panel(axes[0], "a", "Entries per group")
    per = g["entries_per_1000_species"]
    axes[1].hlines(y, per.min() * 0.5, per, color=GREY, lw=0.6)
    axes[1].scatter(per, y, s=18, color="#b5475c", zorder=3)
    for yi, v, n in zip(y, per, g["accepted_species_in_backbone"]):
        axes[1].text(v * 1.18, yi, f"{v:,.0f}", va="center", fontsize=6)
    axes[1].set_xscale("log")
    axes[1].set_xlabel("Entries per 1,000 accepted species (log scale)")
    panel(axes[1], "b", "Entries relative to accepted species")
    save(fig, "fig2_groups")


def fig_types(gt: pd.DataFrame) -> None:
    gt = gt.set_index("group")
    rows = [r for r in LABELS if r in gt.index and r not in ("pollinators",)]
    colsel = [c for c in TYPES if c in gt.columns and c != "unclassified"]
    m = gt.loc[rows, colsel]
    m = m.loc[m.sum(axis=1).sort_values(ascending=False).index]
    fig, ax = plt.subplots(figsize=(174 * MM, 118 * MM))
    data = np.log10(m.values + 1)
    im = ax.imshow(data, cmap="YlGnBu", aspect="auto")
    for i in range(m.shape[0]):
        for j in range(m.shape[1]):
            v = m.values[i, j]
            ax.text(j, i, f"{v:,}", ha="center", va="center", fontsize=5.2,
                    color="white" if data[i, j] > data.max() * 0.62 else "#222222")
    ax.set_xticks(range(len(colsel)), [TYPES[c] for c in colsel], fontsize=6.2, rotation=35, ha="left",
                  rotation_mode="anchor")
    ax.xaxis.set_ticks_position("top")
    ax.set_yticks(range(len(m)), [LABELS[r] for r in m.index])
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0)
    cb = fig.colorbar(im, ax=ax, orientation="horizontal", fraction=0.04, pad=0.04, aspect=40)
    cb.set_label("Core-set entries (log10 of count + 1)")
    save(fig, "fig3_group_by_type")


def fig_geography(cont: pd.DataFrame, realm: pd.DataFrame) -> None:
    """cont: core entries naming each continent (each entry counted once); realm: realm mentions by group."""
    world = gpd.read_file(ROOT / "data" / "external" / "naturalearth" / "ne_110m_admin_0_countries.zip")
    world = world[world["CONTINENT"] != "Seven seas (open ocean)"].explode(index_parts=False)
    # French Guiana is part of the France polygon in Natural Earth; the classification counts it in South America
    guiana = (world["ADM0_A3"] == "FRA") & (world.geometry.representative_point().x < -30)
    world.loc[guiana, "CONTINENT"] = "South America"
    totals = cont.set_index("continent")["entries"]
    world["n"] = world["CONTINENT"].map(totals)
    world = world.to_crs("+proj=eqearth")
    fig = plt.figure(figsize=(174 * MM, 180 * MM))
    gs = fig.add_gridspec(2, 1, height_ratios=[1.5, 1], hspace=0.2)
    bottom = gs[1].subgridspec(1, 2, width_ratios=[0.75, 1], wspace=0.95)
    ax = fig.add_subplot(gs[0])
    world.plot(column="n", ax=ax, cmap="BuPu", edgecolor="white", linewidth=0.2, legend=True,
               legend_kwds={"orientation": "horizontal", "shrink": 0.5, "pad": 0.01,
                            "format": mpl.ticker.FuncFormatter(lambda v, _: f"{v:,.0f}"),
                            "label": "Entries naming the continent or a country in it"},
               missing_kwds={"color": "#e6e6e6"})
    ax.set_axis_off()
    fig.axes[-1].xaxis.set_major_locator(mpl.ticker.MaxNLocator(5))
    panel(ax, "a", "Entries by continent")
    ax2 = fig.add_subplot(bottom[0, 0])
    order = totals.sort_values()
    ax2.barh(range(len(order)), order.values, color="#7d5ba6", height=0.6)
    for i, v in enumerate(order.values):
        ax2.text(v, i, f" {v:,}", va="center", fontsize=6)
    ax2.set_yticks(range(len(order)), order.index)
    ax2.set_xlim(0, order.max() * 1.4)
    thousands(ax2, n=3)
    ax2.set_xlabel("Core-set entries")
    panel(ax2, "b", "Continents named")
    ax3 = fig.add_subplot(bottom[0, 1])
    r = realm.set_index("group")
    r = r.loc[[g for g in LABELS if g in r.index and g not in ("pollinators", "microorganisms")]]
    keep = [c for c in ["marine", "freshwater", "terrestrial", "not stated"] if c in r.columns]
    share = r[keep].div(r[keep].sum(axis=1), axis=0) * 100
    share = share.sort_values("marine")
    colours = {"marine": "#2b6f77", "freshwater": "#6fb3c4", "terrestrial": "#c58b2c", "not stated": GREY}
    left = np.zeros(len(share))
    for c in keep:
        ax3.barh(range(len(share)), share[c], left=left, color=colours[c], height=0.65, label=c.capitalize())
        left += share[c].values
    ax3.set_yticks(range(len(share)), [LABELS[g] for g in share.index])
    ax3.set_xlabel("Share of realm mentions (%)")
    ax3.legend(frameon=False, fontsize=6, ncol=2, loc="upper center", bbox_to_anchor=(0.45, -0.16))
    panel(ax3, "c", "Realms named")
    save(fig, "fig4_geography")


def fig_growth(year: pd.DataFrame, cat: pd.DataFrame) -> None:
    cat = cat.assign(y=pd.to_numeric(cat["year"], errors="coerce"))
    sub = cat[(cat["y"] >= 1995) & (cat["y"] <= 2026)]
    tiers = sub.groupby(["y", "tier"]).size().unstack(fill_value=0)
    fig, axes = plt.subplots(1, 2, figsize=(174 * MM, 72 * MM), gridspec_kw={"wspace": 0.35})
    bottom = np.zeros(len(tiers))
    for t in ["A_repository", "A_miner"]:
        if t in tiers:
            axes[0].bar(tiers.index, tiers[t], bottom=bottom, color=TIER[t][1], width=0.8, label=TIER[t][0])
            bottom += tiers[t].values
    axes[0].set_xlabel("Publication year")
    axes[0].set_ylabel("Entries")
    thousands(axes[0], "y")
    axes[0].legend(frameon=False, fontsize=6, loc="upper left")
    panel(axes[0], "a", "Entries per publication year")
    yr = year.set_index("y")
    yr = yr[(yr.index >= 2005) & (yr.index <= 2025)]
    top = [g for g in yr.sum().sort_values(ascending=False).index if g in LABELS and g != "multi_taxon"][:6]
    palette = ["#2b6f77", "#c58b2c", "#7d5ba6", "#b5475c", "#5a8f3d", "#4a6fa5"]
    ends = sorted((np.log10(max(yr[g].iloc[-1], 1)), g, c) for g, c in zip(top, palette))
    placed = []
    for v, g, c in ends:
        v = max(v, placed[-1] + 0.11) if placed else v
        placed.append(v)
        axes[1].plot(yr.index, yr[g], marker="o", ms=2.2, lw=1, color=c)
        axes[1].text(yr.index.max() + 0.6, 10 ** v, LABELS[g], color=c, fontsize=6, va="center")
    axes[1].set_yscale("log")
    axes[1].set_xlim(2005, 2030)
    axes[1].set_xlabel("Publication year")
    axes[1].set_ylabel("Entries (log scale)")
    panel(axes[1], "b", "Six largest groups, 2005 to 2025")
    save(fig, "fig5_growth")


def fig_access(repo: pd.DataFrame, lic: pd.DataFrame, cat: pd.DataFrame) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(174 * MM, 74 * MM), gridspec_kw={"wspace": 1.0, "width_ratios": [1.2, 1, 1]})
    r = repo.set_index("repository").sum(axis=1).drop(index=["other"], errors="ignore").sort_values().tail(12)
    axes[0].barh(range(len(r)), r.values, color=ACCENT, height=0.65)
    for i, v in enumerate(r.values):
        axes[0].text(v, i, f" {v:,}", va="center", fontsize=5.8)
    axes[0].set_yticks(range(len(r)), [textwrap.shorten(x.split(" - ")[0], 30) for x in r.index])
    axes[0].set_xlim(0, r.max() * 1.35)
    thousands(axes[0], n=3)
    axes[0].set_xlabel("Entries")
    panel(axes[0], "a", "Largest sources")
    a = cat[cat["tier"].isin(["A_repository", "A_miner"])]
    share = a["licence_class"].value_counts(normalize=True).mul(100).sort_values()
    axes[1].barh(range(len(share)), share.values, color="#c58b2c", height=0.6)
    for i, v in enumerate(share.values):
        axes[1].text(v, i, f" {v:.1f}%", va="center", fontsize=6)
    axes[1].set_yticks(range(len(share)), share.index)
    axes[1].set_xlim(0, share.max() * 1.4)
    axes[1].set_xlabel("Share of entries (%)")
    panel(axes[1], "b", "Licences")
    w = cat[cat["tier"] == "B_web"]["access_route"].value_counts().sort_values()
    axes[2].barh(range(len(w)), w.values, color="#b5475c", height=0.6)
    for i, v in enumerate(w.values):
        axes[2].text(v, i, f" {v}", va="center", fontsize=6)
    axes[2].set_yticks(range(len(w)), [{"unknown": "not stated"}.get(x, x.replace("_", " ")) for x in w.index])
    axes[2].set_xlim(0, w.max() * 1.35)
    axes[2].set_xlabel("Web resources")
    panel(axes[2], "c", "Access to web resources")
    save(fig, "fig6_access")


def fig_coverage(lib: pd.DataFrame, web: pd.DataFrame, bench: dict) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(174 * MM, 82 * MM), gridspec_kw={"wspace": 0.75})
    lib = lib.assign(how=lib["method"].map({"DOI": "Found by DOI", "name": "Found by name",
                                            "review": "Found by DOI from repository search"}).fillna("Not found"))
    tab = lib.groupby(["topic", "how"]).size().unstack(fill_value=0)
    tab.index = [textwrap.fill(t.split("_", 1)[1].replace("_", " "), 26) for t in tab.index]
    colours = {"Found by DOI": ACCENT, "Found by name": "#6fb3c4", "Found by DOI from repository search": "#d1a03f",
               "Not found": GREY}
    left = np.zeros(len(tab))
    for c in [c for c in colours if c in tab.columns]:
        axes[0].barh(range(len(tab)), tab[c], left=left, color=colours[c], height=0.6, label=c)
        left += tab[c].values
    axes[0].set_yticks(range(len(tab)), tab.index, fontsize=5.8, linespacing=1.0)
    axes[0].set_xlabel("Library datasets")
    axes[0].legend(frameon=False, fontsize=5.8, loc="upper center", bbox_to_anchor=(0.4, -0.3), ncol=1)
    panel(axes[0], "a", "Library datasets")
    w = web.groupby(["source", "found_by_automatic_sources"]).size().unstack(fill_value=0)
    w.index = [{"re3data": "re3data", "curated": "Curated", "web_search": "Web searches"}.get(i, i) for i in w.index]
    left = np.zeros(len(w))
    for c, col, lab in [(True, ACCENT, "Found by DOI in automatic sources"), (False, GREY, "Web only")]:
        if c in w.columns:
            axes[1].barh(range(len(w)), w[c], left=left, color=col, height=0.6, label=lab)
            left += w[c].values
    axes[1].set_yticks(range(len(w)), w.index)
    axes[1].set_xlabel("Web resources")
    axes[1].legend(frameon=False, fontsize=5.8, loc="upper center", bbox_to_anchor=(0.4, -0.3))
    panel(axes[1], "b", "Web resources")
    both = bench["datacite_entries_also_in_miner"]
    dc_only = bench["datacite_entries"] - both
    miner_only = bench["miner_entries_final"]
    vals = [dc_only, both, miner_only]
    labs = ["DataCite only", "Both sources", "scidata_miner only"]
    axes[2].barh(range(3), vals, color=[ACCENT, "#7d5ba6", "#c58b2c"], height=0.6)
    for i, v in enumerate(vals):
        axes[2].text(v, i, f" {v:,}", va="center", fontsize=6)
    axes[2].set_yticks(range(3), labs)
    axes[2].set_xlim(0, max(vals) * 1.4)
    thousands(axes[2], n=3)
    axes[2].set_xlabel("Entries")
    panel(axes[2], "c", "Overlap of automatic sources")
    save(fig, "fig7_coverage")


def fig_package(example: pd.DataFrame) -> None:
    ex = example.reset_index(drop=True)
    counts = ex["result"].str.replace(",", "").str.extract(r"(\d+)")[0].astype(int)
    fig, (axt, axb) = plt.subplots(1, 2, figsize=(174 * MM, 62 * MM), gridspec_kw={"width_ratios": [1.45, 1], "wspace": 0.04})
    n = len(ex)
    axt.set_xlim(0, 1)
    axt.set_ylim(n - 0.5, -0.5)
    axt.axis("off")
    for i, r in ex.iterrows():
        axt.text(0.0, i - 0.17, f"{i + 1}  {r['step']}", fontweight="bold", fontsize=6.8, va="center")
        axt.text(0.045, i + 0.2, r["code"], fontsize=5.6, family="DejaVu Sans Mono", va="center", color="#333333")
    colours = ["#2b6f77", "#3f8790", "#6fb3c4", "#c58b2c", "#b5475c"]
    axb.barh(range(n), counts, color=colours[:n], height=0.55)
    for i, (v, lab) in enumerate(zip(counts, ex["result"])):
        axb.text(v * 1.15, i, lab, va="center", fontsize=6.2)
    axb.set_xscale("log")
    axb.set_xlim(100, counts.max() * 12)
    axb.set_ylim(n - 0.5, -0.5)
    axb.set_yticks([])
    axb.spines["left"].set_visible(False)
    axb.set_xlabel("Entries returned (log scale)")
    save(fig, "fig8_package")


def main() -> None:
    flow = pd.read_csv(OUT / "flow_table.csv")
    bench = dict(pd.read_csv(OUT / "benchmark_summary.csv").values)
    bench = {k: int(float(v)) for k, v in bench.items()}
    cat = pd.read_csv(ROOT / "data" / "derived" / "catalogue.csv.gz", dtype=str, keep_default_na=False)
    bench["miner_entries_final"] = int((cat["tier"] == "A_miner").sum())   # after entries sharing a DOI were removed
    cat = cat[cat["core"] == "True"]
    fig_workflow(flow, bench)
    fig_gaps(pd.read_csv(OUT / "gap_by_group.csv"))
    fig_types(pd.read_csv(OUT / "group_by_data_type.csv"))
    fig_geography(pd.read_csv(OUT / "entries_by_continent.csv"), pd.read_csv(OUT / "group_by_realm.csv"))
    fig_growth(pd.read_csv(OUT / "year_by_group.csv"), cat)
    fig_access(pd.read_csv(OUT / "repository_by_tier.csv"), pd.read_csv(OUT / "licence_by_tier.csv"), cat)
    fig_coverage(pd.read_csv(OUT / "coverage_library.csv"), pd.read_csv(OUT / "coverage_web.csv"), bench)
    ex = OUT / "package_example.csv"
    if ex.exists():
        fig_package(pd.read_csv(ex))
    print("figures written to", FIG)


if __name__ == "__main__":
    main()

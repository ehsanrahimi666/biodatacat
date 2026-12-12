"""Draw the package logo and the README workflow figure.

Outputs: man/figures/logo.png and man/figures/workflow.png (paths relative to the package root).
Run from the package root: python data-raw/package_figures.py
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch, PathPatch, Polygon
from matplotlib.path import Path as MPath
import numpy as np

SLATE, SAGE, WHEAT, CLAY, CREAM, INK = "#3D405B", "#81B29A", "#F2CC8F", "#E07A5F", "#F4F1DE", "#2B2D42"
OUT = Path("man/figures")


def leaf(ax, cx, cy, size, angle, colour):
    """A leaf outline made of two quadratic curves, with a midrib."""
    t = np.deg2rad(angle)
    rot = np.array([[np.cos(t), -np.sin(t)], [np.sin(t), np.cos(t)]])
    pts = np.array([[0, -1], [0.85, 0], [0, 1], [-0.85, 0], [0, -1]]) * size
    pts = pts @ rot.T + [cx, cy]
    codes = [MPath.MOVETO, MPath.CURVE3, MPath.CURVE3, MPath.CURVE3, MPath.CURVE3]
    ax.add_patch(PathPatch(MPath(pts, codes), facecolor=colour, edgecolor="none", zorder=10))
    rib = (np.array([[0, -0.95], [0, 0.95]]) * size) @ rot.T + [cx, cy]
    ax.plot(rib[:, 0], rib[:, 1], color=CREAM, lw=1.8, solid_capstyle="round", zorder=11)


def logo():
    fig = plt.figure(figsize=(4.39 / 2.54 * 2, 5.08 / 2.54 * 2), dpi=300)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(-0.88, 0.88)
    ax.set_ylim(-1.02, 1.02)
    ax.set_aspect("equal")
    ax.axis("off")
    ang = np.deg2rad(np.arange(90, 450, 60))
    hexagon = np.c_[np.cos(ang), np.sin(ang)] * 0.97
    ax.add_patch(Polygon(hexagon, closed=True, facecolor=SLATE, edgecolor=SAGE, lw=9, joinstyle="round", zorder=1))
    # three catalogue cards, each with a coloured taxon dot and text lines
    for k, (dy, dot) in enumerate(zip([0.40, 0.17, -0.06], [SAGE, WHEAT, CLAY])):
        x0, y0 = -0.47 + 0.035 * k, dy
        ax.add_patch(FancyBboxPatch((x0, y0), 0.84, 0.17, boxstyle="round,pad=0.0,rounding_size=0.035",
                                    facecolor=CREAM, edgecolor="none", zorder=3 + k))
        ax.add_patch(Circle((x0 + 0.095, y0 + 0.085), 0.045, facecolor=dot, edgecolor="none", zorder=4 + k))
        for j, w in enumerate([0.52, 0.38]):
            yy = y0 + 0.112 - 0.055 * j
            ax.plot([x0 + 0.19, x0 + 0.19 + w], [yy, yy], color="#9A9CB0", lw=2.6, solid_capstyle="round",
                    zorder=4 + k)
    # magnifying glass over the last card, with a leaf in the lens
    lens_c, lens_r = (0.25, -0.20), 0.205
    ax.add_patch(Circle(lens_c, lens_r, facecolor=CREAM, edgecolor=WHEAT, lw=7, zorder=8))
    leaf(ax, lens_c[0], lens_c[1], 0.135, -35, SAGE)
    ax.plot([0.40, 0.53], [-0.35, -0.48], color=WHEAT, lw=13, solid_capstyle="round", zorder=9)
    ax.text(0, -0.62, "biodatacat", ha="center", va="center", color=CREAM, fontsize=19, fontweight="bold",
            family="DejaVu Sans", zorder=10)
    fig.savefig(OUT / "logo.png", transparent=True, dpi=300)
    plt.close(fig)


def box(ax, x, y, w, h, title, lines, fill, edge):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.0,rounding_size=0.12", facecolor=fill,
                                edgecolor=edge, lw=1.2))
    n_title = title.count("\n") + 1
    ax.text(x + w / 2, y + h - 0.28, title, ha="center", va="top", fontsize=9, fontweight="bold", color=INK,
            family="DejaVu Sans Mono" if title.startswith("bd_") else "DejaVu Sans", linespacing=1.25)
    ax.text(x + w / 2, y + h - 0.32 - 0.46 * n_title - 0.05, "\n".join(lines), ha="center", va="top",
            fontsize=7.4, color="#3C3F52", linespacing=1.35)


def arrow(ax, a, b):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=12, lw=1.3, color="#6B6E85",
                                 shrinkA=2, shrinkB=2))


def workflow():
    fig, ax = plt.subplots(figsize=(11.0, 3.6), dpi=200)
    fig.patch.set_facecolor("white")
    ax.set_xlim(0, 22)
    ax.set_ylim(0, 6.9)
    ax.axis("off")
    w, h, y = 3.15, 2.5, 3.9
    steps = [
        ("Zenodo release", ["catalogue.csv.gz,", "one row per dataset"], "#E9EAF0", SLATE),
        ("bd_download()", ["downloads once,", "checks MD5, caches"], "#E3EFE7", SAGE),
        ("bd_catalogue()", ["reads the cached", "release"], "#E3EFE7", SAGE),
        ("bd_search()", ["taxon group, species", "or free text; ranked"], "#E3EFE7", SAGE),
        ("bd_filter()", ["type, realm, region,", "extent, years, core"], "#FBF1DD", "#D9A441"),
        ("bd_count()\nbd_cite()", ["counts by group or type,", "RIS or BibTeX"], "#F9E4DD", CLAY),
    ]
    xs = [0.2 + i * 3.62 for i in range(len(steps))]
    for x, (t, lines, f, e) in zip(xs, steps):
        box(ax, x, y, w, h, t, lines, f, e)
    for i in range(len(xs) - 1):
        arrow(ax, (xs[i] + w, y + h / 2), (xs[i + 1], y + h / 2))
    yb, hb = 0.35, 2.3
    box(ax, xs[3], yb, w, hb, "DataCite API", ["records newer than", "the catalogue release"], "#EEF0F3",
        "#8D90A6")
    box(ax, xs[4], yb, w, hb, "bd_live()", ["unscreened records;", "known ones dropped"], "#EEF0F3", "#8D90A6")
    arrow(ax, (xs[3] + w, yb + hb / 2), (xs[4], yb + hb / 2))
    arrow(ax, (xs[4] + w / 2, yb + hb), (xs[4] + w / 2, y))
    fig.savefig(OUT / "workflow.png", facecolor="white", dpi=200, bbox_inches="tight", pad_inches=0.08)
    plt.close(fig)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    logo()
    workflow()

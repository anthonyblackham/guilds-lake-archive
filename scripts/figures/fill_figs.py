r"""Chart and map figures for the story "Filling Guild's Lake".

    python -E scripts/figures/fill_figs.py

  ch4-owners-1922  The fill each owner needed, from the "Summary of Quantities" on the Port of Portland's September
                   1922 survey (transcribed in lewis-clark-1905/data/pop1922_fill_quantities.csv; every column checks
                   against the printed totals): cubic yards to +32 within the neat lines, plus the bracket-line slopes.
  ch5-fill-depth   How deep the ground has been filled since the 1902-05 surveys: today's ground (2019 lidar) minus
                   the historic ground (lewis-clark-1905/qgis/terrain/change_dem.tif), over a grey hillshade of today,
                   with Guild's Lake's 1852 and 1902 shorelines and Kittredge Lake (historic_hydrography.gpkg).
"""
import csv
import json

import cv2
import matplotlib.patheffects as pe
import numpy as np
from matplotlib.colors import LightSource, LinearSegmentedColormap
from pyogrio.raw import read
from pyproj import Transformer
from shapely import from_wkb

import figstyle as S

OUT = S.HERE / "stories" / "fill" / "figures"
T = S.PROJECT / "qgis" / "terrain"
plt = S.plt


def owners():
    rows = list(csv.DictReader(open(S.PROJECT / "data" / "pop1922_fill_quantities.csv", encoding="utf-8")))
    by = {}
    for r in rows:
        o = r["owner"] or "Not named (G, H1, I1): the Guild estate?"
        a = by.setdefault(o, [0.0, 0.0, 0.0])
        a[0] += float(r["acres_neat"]); a[1] += float(r["cu_yd_fill_to_32"]); a[2] += float(r["cu_yd_total"])
    items = sorted(by.items(), key=lambda kv: kv[1][2])
    fig = S.figure(0.5)
    ax = fig.add_axes([0.40, 0.14, 0.56, 0.78])
    y = np.arange(len(items))
    ax.barh(y, [v[1] / 1e6 for _, v in items], color="#c97b3d", height=0.62, label="to +32 within the tract (neat lines)")
    ax.barh(y, [(v[2] - v[1]) / 1e6 for _, v in items], left=[v[1] / 1e6 for _, v in items], color="#e8b98d", height=0.62,
            label="the slopes outside it (bracket line, 6:1)")
    for i, (o, v) in enumerate(items):
        ax.text(v[2] / 1e6 + 0.06, i, f"{v[2] / 1e6:.2f}M cu yd · {v[0]:.0f} ac", va="center", fontsize=7.5, color=S.INK)
    ax.set_yticks(y, [o for o, _ in items], fontsize=8)
    ax.set_xlim(0, 6.2)
    ax.set_xlabel("million cubic yards of fill", fontsize=8)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.set_facecolor(S.PAPER)
    ax.tick_params(labelsize=7.5)
    ax.legend(loc="lower right", fontsize=7, frameon=False)
    tot = sum(v[2] for _, v in items)
    fig.text(0.02, 0.95, f"9,036,530 cubic yards to fill Guild's Lake to +32, by owner (September 1922)", fontsize=10,
             fontweight="bold", va="top")
    assert round(tot) == 9036530, tot
    S.save(fig, OUT / "ch4-owners-1922.jpg")


def fill_depth():
    a = cv2.imread(str(T / "change_dem.tif"), cv2.IMREAD_UNCHANGED).astype(np.float32)
    w = [float(v) for v in (T / "change_dem.tfw").read_text().split()]
    a[a < -9000] = np.nan
    H, W = a.shape
    X0, Y1 = w[4] - w[0] / 2, w[5] - w[3] / 2
    X1, Y0 = X0 + W * w[0], Y1 + H * w[3]
    # today's ground for the hillshade: the lidar on the same grid
    gx, gy = np.meshgrid(X0 + (np.arange(W) + 0.5) * w[0], Y1 + (np.arange(H) + 0.5) * w[3])
    import sys
    sys.path.insert(0, str(S.PROJECT / "scripts"))
    import westover_cross_section as xs
    step = 4
    today = np.vstack([xs.sample("viewer_footprint_dem", gx[i, ::step], gy[i, ::step]) for i in range(0, H, step)])
    today = np.where(np.isnan(today), np.nanmedian(today), today)
    shade = LightSource(315, 40).hillshade(today, vert_exag=2, dx=w[0] * step, dy=w[0] * step)
    fill = a[::step, ::step]
    fig = S.figure((Y1 - Y0) / (X1 - X0))
    ax = fig.add_axes([0, 0, 1, 1])
    ext = (X0, X1, Y0, Y1)
    ax.imshow(np.clip(0.45 + 0.5 * shade, 0, 1), cmap="gray", vmin=0, vmax=1, extent=ext, interpolation="bilinear")
    cm = LinearSegmentedColormap.from_list("fill", ["#fde8cf", "#f2a65a", "#c9622a", "#7a2e10"])
    f = np.where(fill > 2, fill, np.nan)
    im = ax.imshow(f, cmap=cm, vmin=0, vmax=45, extent=ext, alpha=0.85, interpolation="bilinear")
    ax.set_xlim(X0, X1); ax.set_ylim(Y0, Y1); ax.set_aspect("equal"); ax.axis("off")
    halo = [pe.withStroke(linewidth=2.6, foreground="white")]
    m, _, g, d = read(S.HERE / "gis" / "historic_hydrography.gpkg", layer="lakes")
    F = dict(zip(m["fields"], d))
    styles = {"1852": (S.INK, (0, (2, 2)), "Guild's Lake, 1852"), "1902-08": (S.INK, "solid", "Guild's Lake, August 1902"),
              "1922-12": ("#1d5b85", "solid", "Kittredge Lake, December 1922")}
    for geom, name, date in zip(g, F["name"], F["date"]):
        if date not in styles:
            continue
        col, ls, _ = styles[date]
        q = from_wkb(geom)
        for poly in getattr(q, "geoms", [q]):
            x, y = poly.exterior.xy
            ax.plot(x, y, color=col, lw=1.4, ls=ls, path_effects=halo)
    cax = fig.add_axes([0.06, 0.08, 0.30, 0.018])
    cb = fig.colorbar(im, cax=cax, orientation="horizontal")
    cb.set_label("ground raised since 1902-05 (ft)", fontsize=7.5)
    cb.ax.tick_params(labelsize=7)
    for i, (_, (col, ls, lab)) in enumerate(styles.items()):
        yy = 0.20 - i * 0.035
        fig.lines.append(plt.Line2D([0.06, 0.11], [yy, yy], transform=fig.transFigure, color=col, ls=ls, lw=1.6))
        fig.text(0.12, yy, lab, va="center", fontsize=7.5)
    S.north_arrow(ax, 0.95, 0.94)
    S.scale_bar(ax, X1 - 1500, Y0 + 160, 1000)
    ax.text(X1 - 60, Y0 + 50, "Base: today's ground, 2019 lidar hillshade", ha="right", fontsize=6.5, color=S.MUTED)
    S.save(fig, OUT / "ch5-fill-depth.jpg")


if __name__ == "__main__":
    owners()
    fill_depth()

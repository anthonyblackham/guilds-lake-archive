r"""Map figure for the Westover story, chapter 3 (carving the terraces).

    python -E scripts/figures/westover_ch3.py

  ch3-progress-1911  The cut on the 1911 progress map (Olmsted job 3740 plan 20), on today's ground: the areas worked
                     by 30 April, 31 May and 30 June 1911, the top of the bulkhead and the two giants' stations, all
                     traced by the user from the georeferenced sheet (lewis-clark-1905/qgis/terrain/
                     westover_progress_1911.gpkg, layers cut_areas_by-date, bulkhead, points; georeference
                     scripts/georef_job3740_plan20.py), over the whole cut of 1910-14 (the 1917 M/1697 survey against
                     the 2019 lidar, cut over 3 ft). Base: today's ground as a grey hillshade (a map of the past).
"""
import json
import sys

import matplotlib.patheffects as pe
import numpy as np
from matplotlib.colors import LightSource
from pyogrio.raw import read
from pyproj import Transformer
from shapely import from_wkb

import figstyle as S

sys.path.insert(0, str(S.PROJECT / "scripts"))
import westover_cross_section as xs  # noqa: E402

T = S.PROJECT / "qgis" / "terrain"
GPKG = T / "westover_progress_1911.gpkg"
OUT = S.HERE / "stories" / "westover" / "figures"
X0, X1, Y0, Y1 = 7635250, 7636850, 686850, 688300
CELL = 3.0
DATES = [("4/30/1911", "by 30 April 1911", "#7a1712"), ("5/31/1911", "added by 31 May", "#c8402f"),
         ("6/30/1911", "added by 30 June", "#ef9a7e")]
STREETS = {"Northwest Cornell Road": "NW Cornell Rd", "Northwest Westover Road": "NW Westover Rd",
           "Northwest 27th Avenue": "NW 27th Ave", "Northwest Fairfax Terrace": "Fairfax Ter",
           "Northwest Pettygrove Street": "NW Pettygrove St", "Northwest Summit Avenue": "NW Summit Ave",
           "Northwest Shenandoah Terrace": "Shenandoah Ter"}


def surface(name, gx, gy):
    return np.vstack([xs.sample(name, gx[i], gy[i]) for i in range(gx.shape[0])])


def main():
    gx, gy = np.meshgrid(np.arange(X0, X1, CELL) + CELL / 2, np.arange(Y1, Y0, -CELL) - CELL / 2)
    today = surface("viewer_footprint_dem", gx, gy) - xs.NAVD_TO_CITY
    old = surface("m1697_dem", gx, gy) - xs.OFFSET
    shade = LightSource(315, 40).hillshade(np.nan_to_num(today, nan=np.nanmin(today)), vert_exag=1.6, dx=CELL, dy=CELL)

    fig = S.figure((Y1 - Y0) / (X1 - X0))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.imshow(np.clip(0.42 + 0.55 * shade, 0, 1), cmap="gray", vmin=0, vmax=1, extent=(X0, X1, Y0, Y1),
              interpolation="bilinear")
    cut = np.where(np.isfinite(old) & (old - today > 3), 1.0, np.nan)
    ax.contourf(gx[0], gy[:, 0], cut, levels=[0.5, 1.5], colors=[S.CUT_SINCE], alpha=0.22)
    ax.contour(gx[0], gy[:, 0], np.nan_to_num(cut), levels=[0.5], colors=[S.CUT_SINCE], linewidths=0.9, alpha=0.8)
    ax.set_xlim(X0, X1); ax.set_ylim(Y0, Y1); ax.set_aspect("equal"); ax.axis("off")
    halo = [pe.withStroke(linewidth=2.4, foreground="white")]

    m, _, g, d = read(GPKG, layer="cut_areas_by-date")
    for key, _, col in DATES:
        for geom, n in zip(g, d[0]):
            if n == key:
                q = from_wkb(geom)
                for poly in getattr(q, "geoms", [q]):
                    x, y = poly.exterior.xy
                    ax.fill(x, y, color=col, alpha=0.75, lw=0)
                    ax.plot(x, y, color=S.INK, lw=0.7)
    m, _, g, d = read(GPKG, layer="bulkhead")
    for geom in g:
        x, y = from_wkb(geom).xy
        ax.plot(x, y, color=S.INK, lw=2.2, path_effects=halo, solid_capstyle="round")
    bx, by = from_wkb(g[0]).xy
    m, _, g, d = read(GPKG, layer="points")
    giants = [(from_wkb(geom), note) for geom, note in zip(g, d[1]) if note]
    for p, note in giants:
        ax.plot(p.x, p.y, marker="o", ms=8, color="white", mec=S.INK, mew=1.6, zorder=6)
        ax.plot(p.x, p.y, marker="o", ms=3, color=S.INK, zorder=7)

    tr = Transformer.from_crs(4326, 2913, always_xy=True)
    seen = set()
    for e in json.loads((T / "osm_roads_westover.json").read_text(encoding="utf-8")).get("elements", []):
        n = e.get("tags", {}).get("name")
        if n not in STREETS or n in seen or "geometry" not in e:
            continue
        x, y = tr.transform([q["lon"] for q in e["geometry"]], [q["lat"] for q in e["geometry"]])
        x, y = np.array(x), np.array(y)
        ins = (x > X0 + 90) & (x < X1 - 90) & (y > Y0 + 90) & (y < Y1 - 90)
        if ins.sum() < 2:
            continue
        seen.add(n)
        i = np.flatnonzero(ins)[ins.sum() // 2]
        j, h = min(i + 1, len(x) - 1), max(i - 1, 0)
        ang = ((np.degrees(np.arctan2(y[j] - y[h], x[j] - x[h])) + 90) % 180) - 90
        ax.text((x[i] + x[j]) / 2, (y[i] + y[j]) / 2, STREETS[n], rotation=ang, rotation_mode="anchor", ha="center",
                va="center", fontsize=7, color=S.INK, path_effects=halo, zorder=5)

    def lab(x, y, text, ha="left", color=S.INK, style="normal", weight="normal", size=8):
        ax.text(x, y, text, ha=ha, va="center", fontsize=size, color=color, fontstyle=style, fontweight=weight, zorder=8,
                bbox=dict(boxstyle="round,pad=0.2", fc=S.PAPER, ec="none", alpha=0.85))

    for p, note in giants:
        date = "29 June 1911" if "June" in note else "2 July 1911"
        lab(p.x + 45, p.y, f"giant, {date}", size=7.5)
    i = len(bx) // 2
    lab(bx[i] + 40, by[i] + 40, "top of bulkhead", size=7.5)
    # legend
    lx, ly = X0 + 40, Y1 - 50
    for k, (_, text, col) in enumerate(DATES):
        ax.fill([lx, lx + 60, lx + 60, lx], [ly - 20 - 55 * k, ly - 20 - 55 * k, ly + 20 - 55 * k, ly + 20 - 55 * k],
                color=col, alpha=0.75, ec=S.INK, lw=0.7, zorder=8)
        lab(lx + 75, ly - 55 * k, text, size=8)
    k = len(DATES)
    ax.fill([lx, lx + 60, lx + 60, lx], [ly - 20 - 55 * k, ly - 20 - 55 * k, ly + 20 - 55 * k, ly + 20 - 55 * k],
            color=S.CUT_SINCE, alpha=0.3, ec=S.CUT_SINCE, lw=0.9, zorder=8)
    lab(lx + 75, ly - 55 * k, "the whole cut, 1910-14", size=8)
    S.north_arrow(ax, 0.95, 0.93)
    S.scale_bar(ax, X1 - 560, Y0 + 75, 400)
    ax.text(X1 - 30, Y0 + 22, "Base: today's ground, 2019 lidar hillshade", ha="right", va="bottom", fontsize=6.5,
            color=S.MUTED, zorder=8, bbox=dict(boxstyle="round,pad=0.25", fc=S.PAPER, ec="none", alpha=0.85))
    S.save(fig, OUT / "ch3-progress-1911.jpg")


if __name__ == "__main__":
    main()

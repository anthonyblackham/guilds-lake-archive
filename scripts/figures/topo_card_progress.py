r"""The topography page's card for the Lewis-Wiley progress map, 1911 (survey lw_progress_1911).

    python -E scripts/figures/topo_card_progress.py

The other surveys' cards come from topo_cards.py (sheet / contours / reconstructed relief). This sheet has spot
heights and dated cut areas instead of contours, so its panels differ, all north up over the same frame:
  topography/cards/lw_progress_1911-original.jpg   the sheet (Olmsted job 3740 plan 20), placed by its similarity fit
  topography/cards/lw_progress_1911-contours.jpg   the traced features: spot heights coloured by height (the cards'
                                                   rainbow), the dated cut areas, the giants and the top of the bulkhead,
                                                   over the sheet faded into the dark ground
  topography/cards/lw_progress_1911-model.jpg      the ground cut away by mid-1911: the hill before the work (M/1697,
                                                   lowered 3.4 ft) minus the spot heights interpolated inside the dated
                                                   areas, over today's ground
and the hero, topography/renders/lw_progress_1911.gif: the month-by-month animation
(stories/westover/figures/westover-spring-1911.gif, made by westover_cut_by_date.py --gif).
"""
import shutil
import sys

import cv2
import matplotlib.patheffects as pe
import numpy as np
from matplotlib.colors import LightSource, LinearSegmentedColormap
from pyogrio.raw import read
from scipy.interpolate import griddata
from shapely import contains_xy, from_wkb
from shapely.ops import unary_union

import figstyle as S
import topo_cards as TC

sys.path.insert(0, str(S.PROJECT / "scripts"))
import georef_job3740_plan20 as G20  # noqa: E402
import westover_cross_section as xs  # noqa: E402

SID = "lw_progress_1911"
GPKG = S.HERE / "gis" / "historic_topography.gpkg"
OUT = S.HERE / "topography" / "cards"
plt = S.plt
DATE_COL = {"1911-04-30": "#e3b02b", "1911-05-31": "#e3772b", "1911-06-30": "#b3261e"}


def layer(name):
    m, _, g, d = read(GPKG, layer=name)
    f = dict(zip(m["fields"], d))
    return [(q, {k: v[i] for k, v in f.items()}) for i, q in enumerate(from_wkb(g))]


def main():
    pts = layer(f"{SID}_spot_heights")
    areas = layer(f"{SID}_cut_areas")
    U = unary_union([q for q, _ in areas])
    allx = np.r_[[p.x for p, _ in pts], np.array(U.bounds)[[0, 2]]]
    ally = np.r_[[p.y for p, _ in pts], np.array(U.bounds)[[1, 3]]]
    X0, X1, Y0, Y1 = allx.min() - 160, allx.max() + 160, ally.min() - 160, ally.max() + 160
    W = TC.PW
    H = int(W * (Y1 - Y0) / (X1 - X0))
    cell = (X1 - X0) / W
    gx, gy = np.meshgrid(X0 + (np.arange(W) + 0.5) * cell, Y1 - (np.arange(H) + 0.5) * cell)
    # the sheet, north up: invert its similarity fit (scan px -> EPSG:2913), read at quarter resolution
    a, b, tx, ty = G20.transform()
    s2 = a * a + b * b
    dX, dY = gx - tx, gy - ty
    col, row = (a * dX + b * dY) / s2 / 4, (b * dX - a * dY) / s2 / 4
    scan = cv2.imread(str(G20.SRC), cv2.IMREAD_REDUCED_COLOR_4)[..., ::-1].astype(np.float32) / 255
    sheet = cv2.remap(scan, col.astype(np.float32), row.astype(np.float32), cv2.INTER_AREA, borderValue=(1, 1, 1))
    TC.jpg(OUT / f"{SID}-original.jpg", sheet)

    # traced features over the sheet faded into the dark ground
    grey = sheet.mean(-1, keepdims=True)
    base = TC.DARK * 0.75 + (1 - grey) * 0.35
    feats = [(p, float(r["elev_city"])) for p, r in pts]
    norm = TC.height_norm(feats)
    fig = plt.figure(figsize=(W / 100, H / 100), dpi=100)
    ax = fig.add_axes([0, 0, 1, 1]); ax.axis("off")
    ax.imshow(np.clip(base, 0, 1), extent=(X0, X1, Y0, Y1))
    for q, r in areas:
        for poly in getattr(q, "geoms", [q]):
            x, y = poly.exterior.xy
            ax.fill(x, y, color=DATE_COL[r["date"]], alpha=0.18, lw=0)
            ax.plot(x, y, color=DATE_COL[r["date"]], lw=2)
    m, _, g, d = read(S.HERE / "gis" / "historic_hydrography.gpkg", layer="water_works")
    for q, kind in zip(from_wkb(g), dict(zip(m["fields"], d))["kind"]):
        if kind == "bulkhead":
            for part in getattr(q, "geoms", [q]):
                x, y = part.xy
                ax.plot(x, y, color="white", lw=2.2, ls=(0, (4, 2)))
    halo = [pe.withStroke(linewidth=2.5, foreground="black")]
    for (p, r), (_, e) in zip(pts, feats):
        giant = r["kind"] == "giant"
        ax.plot(p.x, p.y, "o", ms=11 if giant else 6, color=TC.CMAP(norm(e)), mec="white" if giant else "black", mew=1.4 if giant else 0.6)
        ax.text(p.x + 9, p.y + 6, f"{e:.0f}", color="white", fontsize=7.5, path_effects=halo)
    ax.set_xlim(X0, X1); ax.set_ylim(Y0, Y1)
    TC.jpg(OUT / f"{SID}-contours.jpg", TC.rendered(fig))

    # the ground cut away by mid-1911, over today's ground
    P = np.array([[p.x, p.y] for p, _ in pts]); e = np.array([v for _, v in feats])
    s1911 = griddata(P, e, (gx, gy), method="linear")
    pre = TC.sample("m1697_dem", gx, gy) - xs.OFFSET
    today = TC.sample("balch_hills_dem", gx, gy, False) - xs.NAVD_TO_CITY
    inside = contains_xy(U, gx, gy) & np.isfinite(s1911) & np.isfinite(pre)
    cut = np.where(inside, pre - s1911, np.nan)
    hs = LightSource(315, 40).hillshade(np.nan_to_num(today, nan=np.nanmin(today)), vert_exag=1.8, dx=cell, dy=cell)
    fig = plt.figure(figsize=(W / 100, H / 100), dpi=100)
    ax = fig.add_axes([0, 0, 1, 1]); ax.axis("off")
    ax.imshow(np.repeat((TC.DARK.mean() + 0.45 * hs)[..., None], 3, axis=2).clip(0, 1), extent=(X0, X1, Y0, Y1))
    cm = LinearSegmentedColormap.from_list("cut", ["#f7d9cf", "#e07a63", "#b3261e", "#5e100b"])
    im = ax.imshow(np.where(cut > 0, cut, np.nan), cmap=cm, vmin=0, vmax=120, extent=(X0, X1, Y0, Y1), alpha=0.9)
    cs = ax.contour(gx[0], gy[:, 0], pre, levels=np.arange(300, 525, 25), colors="white", linewidths=0.6, linestyles="dashed", alpha=0.6)
    ax.clabel(cs, fmt="%d", fontsize=7, colors="white")
    for q, r in areas:
        for poly in getattr(q, "geoms", [q]):
            x, y = poly.exterior.xy
            ax.plot(x, y, color=DATE_COL[r["date"]], lw=1.6)
    ax.set_xlim(X0, X1); ax.set_ylim(Y0, Y1)
    cax = fig.add_axes([0.06, 0.05, 0.34, 0.018])
    cb = fig.colorbar(im, cax=cax, orientation="horizontal")
    cb.ax.tick_params(labelsize=9, colors="white"); cb.outline.set_edgecolor("white")
    cb.set_label("ft cut away by mid-1911", color="white", fontsize=9)
    TC.jpg(OUT / f"{SID}-model.jpg", TC.rendered(fig))
    gif = S.HERE / "stories" / "westover" / "figures" / "westover-spring-1911.gif"
    dst = S.HERE / "topography" / "renders" / f"{SID}.gif"
    shutil.copy2(gif, dst)
    print("wrote the three panels and", dst.relative_to(S.HERE), f"({H} px tall)")


if __name__ == "__main__":
    main()

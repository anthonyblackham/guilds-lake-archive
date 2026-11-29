r"""The Westover "puzzle piece" with the spring 1911 work lifted out of it in three dated chunks.

    python -E scripts/figures/westover_cut_by_date.py [--lift 160]

Surfaces (city datum, 10 ft grid, as in westover_ch4.volume):
  before   the hill as surveyed before the work (M/1697, lowered 3.4 ft)
  today    the 2019 lidar
  1911     the Lewis-Wiley progress map's 73 spot heights (lewis-clark-1905/qgis/terrain/westover_progress_1911.gpkg,
           the user's points and dated cut areas), interpolated between the points and carried out to the edges of the
           dated areas by the nearest interpolated value; never above `before`, and never below today's ground (the
           sheet reads ~10 ft below today as written, so where it does the chunk stops at today's ground)
The whole cut (before minus today, over 3 ft, islands under an acre dropped) is the blue block. Inside each dated area
the part between `before` and the 1911 surface is lifted out as a chunk coloured by its date: worked by 30 April,
added by 31 May, added by 30 June 1911. What stays blue was cut after June 1911.

Writes stories/westover/figures/ch3-cut-by-date.jpg (not yet placed in the story).
"""
import argparse
import sys

import cv2
import numpy as np
from mpl_toolkits.mplot3d.art3d import Line3DCollection, Poly3DCollection
from pyogrio.raw import read
from scipy.interpolate import NearestNDInterpolator, griddata
from shapely import contains_xy, from_wkb

import figstyle as S

sys.path.insert(0, str(S.PROJECT / "scripts"))
import westover_cross_section as xs  # noqa: E402
import westover_3d_cut_volume as cv  # noqa: E402

GP = S.PROJECT / "qgis" / "terrain" / "westover_progress_1911.gpkg"
OUT = S.HERE / "stories" / "westover" / "figures" / "ch3-cut-by-date.jpg"
DATES = [("4/30/1911", "worked by 30 April 1911", "#7a1712"), ("5/31/1911", "added by 31 May", "#d0502f"),
         ("6/30/1911", "added by 30 June", "#f0a07a")]
plt = S.plt


def rgb(h):
    return np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lift", type=float, default=0.0)
    ap.add_argument("--azim", type=float, default=55)
    ap.add_argument("--elev", type=float, default=26)
    ap.add_argument("--ve", type=float, default=2.0)
    ap.add_argument("--gif", action="store_true", help="a short animation: each month's piece shown, then gone")
    ap.add_argument("--stages", action="store_true", help="three panels: the hill after each date, one more bite each")
    ap.add_argument("--wire", action="store_true", help="one view: each dated chunk as a wireframe in its own colour")
    ap.add_argument("--transparent", action="store_true", help="one view: the dated chunks left in place, earliest most see-through")
    a = ap.parse_args()
    G = cv.GRID
    xg = np.arange(cv.X0, cv.X1 + 1, G) - cv.X0
    yg = np.arange(cv.Y0, cv.Y1 + 1, G) - cv.Y0
    X, Y = np.meshgrid(xg, yg)
    EX, EY = X + cv.X0, Y + cv.Y0
    today = cv.sample2d("viewer_footprint_dem", EX, EY) - xs.NAVD_TO_CITY
    before = cv.sample2d("m1697_dem", EX, EY) - xs.OFFSET
    today = np.where(np.isnan(today), np.nanmin(today), today)
    d = np.where(np.isfinite(before), before - today, 0.0)
    # the whole cut, as in the puzzle-piece figure
    cn = (d > cv.MIN_CUT).astype(np.uint8)
    k = np.ones((3, 3), np.uint8)
    cn = cv2.morphologyEx(cv2.morphologyEx(cn, cv2.MORPH_OPEN, k), cv2.MORPH_CLOSE, k)
    n, lab, st, _ = cv2.connectedComponentsWithStats(cn, connectivity=4)
    keep = np.zeros(n, bool); keep[1:] = st[1:, cv2.CC_STAT_AREA] >= 436
    cut = keep[lab]
    # 1911 surface, out to the edges of the dated areas
    m, _, g, dd = read(GP, layer="points")
    P = np.array([from_wkb(x).coords[0] for x in g])
    e = dd[0].astype(float)
    for i, note in enumerate(dd[1]):
        if note and "Elev" in str(note):
            e[i] = float(str(note).split("Elev ")[1].split("-")[0])
    s = griddata(P, e, (EX, EY), method="linear")
    s = np.where(np.isnan(s), NearestNDInterpolator(P, e)(EX, EY), s)
    m, _, ga, da = read(GP, layer="cut_areas_by-date")
    label = np.full(X.shape, -1)
    for j, (key, _, _) in enumerate(DATES):
        for geom, nm in zip(ga, da[0]):
            if nm == key:
                label[contains_xy(from_wkb(geom), EX, EY) & (label < 0)] = j
    dated = (label >= 0) & np.isfinite(before)
    s = np.clip(s, today, before)
    chunk = dated & cut & (before - s > 0.5)
    top_blue = np.where(chunk, s, before)
    vols = []
    for j in range(len(DATES)):
        mk = chunk & (label == j)
        vols.append(np.sum((before - s)[mk]) * G * G / 27)
    vol_all = np.sum(np.where(cut, before - today, 0)) * G * G / 27
    print("chunks (cu yd):", [f"{v / 1e6:.2f}M" for v in vols], f"total {sum(vols) / 1e6:.2f}M of the whole cut {vol_all / 1e6:.2f}M")

    hs = cv.shade(np.where(np.isfinite(before), before, today))
    hs_t = cv.shade(today)
    blue = rgb(S.CUT_SINCE)
    AT_GRADE = rgb("#b9c9d8")
    ALPHA = [0.22, 0.45, 0.7] if a.transparent else [1.0, 1.0, 1.0]   # earliest cut the most see-through
    polys, cols = [], []

    def quad(i, j, z):
        return [(X[i, j], Y[i, j], z[i, j]), (X[i, j + 1], Y[i, j + 1], z[i, j + 1]),
                (X[i + 1, j + 1], Y[i + 1, j + 1], z[i + 1, j + 1]), (X[i + 1, j], Y[i + 1, j], z[i + 1, j])]

    def cells(mask):
        return mask[:-1, :-1] & mask[1:, :-1] & mask[:-1, 1:] & mask[1:, 1:]

    cb = cells(cut)
    H, W = cb.shape
    if a.gif:
        gif(a, X, Y, xg, yg, cut, chunk, label, s, before, today, hs, hs_t, vols, vol_all, quad, cells, blue, AT_GRADE)
        return
    if a.stages:
        stages(a, X, Y, xg, yg, cut, chunk, label, s, before, today, hs, hs_t, vols, vol_all, quad, cells, blue, AT_GRADE)
        return
    for i in range(H):                                   # ground and the remaining (blue) block's top
        for j in range(W):
            if cb[i, j]:
                polys.append(quad(i, j, top_blue))
                done = (top_blue - today)[i:i + 2, j:j + 2].max() < 1.0      # down to today's grade by June 1911
                f = (0.55 + 0.5 * hs_t[i:i + 2, j:j + 2].mean()) if done else (0.5 + 0.75 * hs[i:i + 2, j:j + 2].mean())
                cols.append((*np.clip((AT_GRADE if done else blue) * f, 0, 1), 1.0))
            else:
                gr = 0.32 + 0.6 * hs_t[i:i + 2, j:j + 2].mean()
                polys.append(quad(i, j, today)); cols.append((gr, gr * 0.985, gr * 0.95, 1.0))

    def walls(cm, lo, hi, colour, dz=0.0, alpha=1.0):
        pad = np.pad(cm, 1)
        for i in range(H):
            for j in range(W):
                if not cm[i, j]:
                    continue
                for cond, p, q, nrm in ((not pad[i, j + 1], (i, j), (i, j + 1), (0, -1)), (not pad[i + 2, j + 1], (i + 1, j + 1), (i + 1, j), (0, 1)),
                                        (not pad[i + 1, j], (i + 1, j), (i, j), (-1, 0)), (not pad[i + 1, j + 2], (i, j + 1), (i + 1, j + 1), (1, 0))):
                    if cond:
                        polys.append([(X[p], Y[p], lo[p] + dz), (X[q], Y[q], lo[q] + dz), (X[q], Y[q], hi[q] + dz), (X[p], Y[p], hi[p] + dz)])
                        f = 0.45 + 0.4 * max(0.0, (-0.6 * nrm[0] + 0.6 * nrm[1]) / 0.85)
                        cols.append((*np.clip(colour * f, 0, 1), alpha))

    walls(cb, today, top_blue, blue)
    n_hill = len(polys)
    lines, lcols = [], []
    if a.wire:                                          # each chunk as a wireframe: its top (the hill before) every 4th
        for j, (_, _, hexc) in enumerate(DATES):        # grid line, its outline at the top and at the 1911 floor, posts
            mk = chunk & (label == j)
            col = (*rgb(hexc), 1.0)
            for i in range(0, mk.shape[0], 4):
                for jj in range(mk.shape[1] - 1):
                    if mk[i, jj] and mk[i, jj + 1]:
                        lines.append([(X[i, jj], Y[i, jj], before[i, jj]), (X[i, jj + 1], Y[i, jj + 1], before[i, jj + 1])]); lcols.append(col)
            for jj in range(0, mk.shape[1], 4):
                for i in range(mk.shape[0] - 1):
                    if mk[i, jj] and mk[i + 1, jj]:
                        lines.append([(X[i, jj], Y[i, jj], before[i, jj]), (X[i + 1, jj], Y[i + 1, jj], before[i + 1, jj])]); lcols.append(col)
            edge = mk & ~cv2.erode(mk.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
            ei = np.argwhere(edge)
            for n_, (i, jj) in enumerate(ei):
                for di, dj in ((0, 1), (1, 0), (1, 1), (1, -1)):
                    i2, j2 = i + di, jj + dj
                    if 0 <= i2 < mk.shape[0] and 0 <= j2 < mk.shape[1] and edge[i2, j2]:
                        for z in (before, s):
                            lines.append([(X[i, jj], Y[i, jj], z[i, jj]), (X[i2, j2], Y[i2, j2], z[i2, j2])]); lcols.append(col)
                if n_ % 6 == 0:
                    lines.append([(X[i, jj], Y[i, jj], s[i, jj]), (X[i, jj], Y[i, jj], before[i, jj])]); lcols.append(col)
    for j, (_, _, hexc) in enumerate(DATES if not a.wire else []):            # the lifted chunks: before on top, the 1911 floor beneath
        c = cells(chunk & (label == j))
        col = rgb(hexc)
        for ii in range(H):
            for jj in range(W):
                if c[ii, jj]:
                    polys.append([(x, y, z + a.lift) for x, y, z in quad(ii, jj, before)])
                    cols.append((*np.clip(col * (0.6 + 0.6 * hs[ii:ii + 2, jj:jj + 2].mean()), 0, 1), ALPHA[j]))
        walls(c, s, before, col, a.lift, ALPHA[j])
    fig = S.figure(0.62)
    zr = (np.nanmin(today) - 10, np.nanmax(before[np.isfinite(before)]) + 10)
    panels = ((([-0.06, -0.04, 1.12, 1.0], slice(0, None)),) if (a.transparent or a.wire) else
              (([-0.02, 0.06, 0.56, 0.78], slice(0, n_hill)), ([0.46, 0.06, 0.56, 0.78], slice(n_hill, None))))
    for k, (box, sel) in enumerate(panels):
        ax = fig.add_axes(box, projection="3d")
        ax.set_facecolor((0, 0, 0, 0))
        ax.computed_zorder = False                       # draw the wireframe over the solid model (it stands above it)
        ax.add_collection3d(Poly3DCollection(polys[sel], facecolors=cols[sel], edgecolors="none", linewidths=0, zorder=1))
        if lines:
            ax.add_collection3d(Line3DCollection(lines, colors=lcols, linewidths=0.8, zorder=2))
        ax.set_box_aspect((xg[-1], yg[-1], (zr[1] - zr[0]) * a.ve), zoom=1.15)
        ax.set_xlim(0, xg[-1]); ax.set_ylim(0, yg[-1]); ax.set_zlim(*zr)
        ax.view_init(elev=a.elev, azim=a.azim)
        ax.set_axis_off()
    fig.text(0.02, 0.965, "Goldsmith Hill: the spring 1911 work outlined where it stood" if a.wire else "Goldsmith Hill: the spring 1911 work, earliest the most faded" if a.transparent else "Goldsmith Hill: the spring 1911 work lifted out", fontsize=10.5, fontweight="bold", va="top")
    y0 = 0.925
    for (_, lab_, hexc), v, al in zip(DATES, vols, ALPHA):
        fig.patches.append(plt.Rectangle((0.02, y0 - 0.018), 0.025, 0.022, transform=fig.transFigure, color=hexc, alpha=al))
        fig.text(0.052, y0 - 0.007, f"{lab_}: {v / 1e6:.2f}M cu yd", fontsize=7.5, va="center")
        y0 -= 0.032
    fig.patches.append(plt.Rectangle((0.02, y0 - 0.018), 0.025, 0.022, transform=fig.transFigure, color=S.CUT_SINCE))
    fig.text(0.052, y0 - 0.007, f"cut after June 1911: {(vol_all - sum(vols)) / 1e6:.2f}M cu yd", fontsize=7.5, va="center")
    y0 -= 0.032
    fig.patches.append(plt.Rectangle((0.02, y0 - 0.018), 0.025, 0.022, transform=fig.transFigure, color="#b9c9d8"))
    fig.text(0.052, y0 - 0.007, "already down to today's grade by June 1911", fontsize=7.5, va="center")
    fig.text(0.02, 0.04, f"Looking south-west, up the hill from NW 26th-27th; vertical exaggeration {a.ve:g}x. The 1911 floor is the "
             "progress map's spot heights,", fontsize=6.3, color=S.MUTED)
    fig.text(0.02, 0.018, ("carried to the edges of each dated area; each piece of the dated work is outlined in its own colour where it stood." if a.wire else "carried to the edges of each dated area; the dated work is left in place, the earliest the most see-through." if a.transparent else "carried to the edges of each dated area; left, the hill with the spring 1911 work taken out; right, the work itself."),
             fontsize=6.3, color=S.MUTED)
    S.save(fig, OUT.with_name(OUT.stem + ("-wire.jpg" if a.wire else "-transparent.jpg")) if (a.transparent or a.wire) else OUT)



def scene(n_gone, k_now, X, Y, cut, chunk, label, s, before, today, hs, hs_t, quad, cells, blue, AT_GRADE, colk):
    """Faces for the hill with the first n_gone months taken out and month k_now (or None) drawn in its colour."""
    cb = cells(cut)
    H, W = cb.shape
    gone = chunk & (label >= 0) & (label < n_gone)
    now = chunk & (label == (k_now if k_now is not None else -9))
    top = np.where(gone, s, before)
    polys, cols = [], []
    for i in range(H):
        for j in range(W):
            if cb[i, j]:
                polys.append(quad(i, j, top))
                if now[i:i + 2, j:j + 2].any():               # the month's piece, sides included
                    c, f = colk, 0.6 + 0.6 * hs[i:i + 2, j:j + 2].mean()
                elif gone[i:i + 2, j:j + 2].all() and (top - today)[i:i + 2, j:j + 2].max() < 1.0:
                    c, f = AT_GRADE, 0.55 + 0.5 * hs_t[i:i + 2, j:j + 2].mean()
                else:
                    c, f = blue, 0.5 + 0.75 * hs[i:i + 2, j:j + 2].mean()
                cols.append((*np.clip(c * f, 0, 1), 1.0))
            else:
                gr = 0.32 + 0.6 * hs_t[i:i + 2, j:j + 2].mean()
                polys.append(quad(i, j, today)); cols.append((gr, gr * 0.985, gr * 0.95, 1.0))

    def walls(cm, lo, hi, colour, split=None):
        pad = np.pad(cm, 1)
        for i in range(H):
            for j in range(W):
                if not cm[i, j]:
                    continue
                for cond, pp, qq, nrm in ((not pad[i, j + 1], (i, j), (i, j + 1), (0, -1)), (not pad[i + 2, j + 1], (i + 1, j + 1), (i + 1, j), (0, 1)),
                                          (not pad[i + 1, j], (i + 1, j), (i, j), (-1, 0)), (not pad[i + 1, j + 2], (i, j + 1), (i + 1, j + 1), (1, 0))):
                    if not cond:
                        continue
                    f = 0.45 + 0.45 * max(0.0, (-0.6 * nrm[0] + 0.6 * nrm[1]) / 0.85)
                    if split is not None and split[pp] and split[qq]:
                        for z0, z1, cc in ((lo, s, colour), (s, hi, colk)):
                            polys.append([(X[pp], Y[pp], z0[pp]), (X[qq], Y[qq], z0[qq]), (X[qq], Y[qq], z1[qq]), (X[pp], Y[pp], z1[pp])])
                            cols.append((*np.clip(cc * f, 0, 1), 1.0))
                        continue
                    polys.append([(X[pp], Y[pp], lo[pp]), (X[qq], Y[qq], lo[qq]), (X[qq], Y[qq], hi[qq]), (X[pp], Y[pp], hi[pp])])
                    cols.append((*np.clip(colour * f, 0, 1), 1.0))
    walls(cb, today, top, blue, split=now)
    if k_now is not None:
        walls(cells(now), s, before, colk)
    return polys, cols


def stages(a, X, Y, xg, yg, cut, chunk, label, s, before, today, hs, hs_t, vols, vol_all, quad, cells, blue, AT_GRADE):
    """Three panels, one month each: that month's work drawn in place in its colour (yellow April, orange May, red
    June), with the months before it already taken out (their floor left plain: pale where down to today's grade)."""
    SEQ = ["#e3b02b", "#e3772b", "#b3261e"]
    cb = cells(cut)
    H, W = cb.shape
    fig = S.figure(0.5)
    zr = (np.nanmin(today) - 10, np.nanmax(before[np.isfinite(before)]) + 10)
    gone_tot = 0.0
    for k in range(len(DATES)):
        gone = chunk & (label >= 0) & (label < k)
        now = chunk & (label == k)
        top = np.where(gone, s, before)
        colk = rgb(SEQ[k])
        polys, cols = [], []
        for i in range(H):
            for j in range(W):
                if cb[i, j]:
                    polys.append(quad(i, j, top))
                    if now[i:i + 2, j:j + 2].any():           # the month's piece, including its steep sides where it
                        c, f = colk, 0.6 + 0.6 * hs[i:i + 2, j:j + 2].mean()   # drops to an earlier month's floor
                    elif gone[i:i + 2, j:j + 2].all() and (top - today)[i:i + 2, j:j + 2].max() < 1.0:
                        c, f = AT_GRADE, 0.55 + 0.5 * hs_t[i:i + 2, j:j + 2].mean()
                    else:
                        c, f = blue, 0.5 + 0.75 * hs[i:i + 2, j:j + 2].mean()
                    cols.append((*np.clip(c * f, 0, 1), 1.0))
                else:
                    gr = 0.32 + 0.6 * hs_t[i:i + 2, j:j + 2].mean()
                    polys.append(quad(i, j, today)); cols.append((gr, gr * 0.985, gr * 0.95, 1.0))

        def walls(cm, lo, hi, colour, split=None):
            pad = np.pad(cm, 1)
            for i in range(H):
                for j in range(W):
                    if not cm[i, j]:
                        continue
                    for cond, pp, qq, nrm in ((not pad[i, j + 1], (i, j), (i, j + 1), (0, -1)), (not pad[i + 2, j + 1], (i + 1, j + 1), (i + 1, j), (0, 1)),
                                              (not pad[i + 1, j], (i + 1, j), (i, j), (-1, 0)), (not pad[i + 1, j + 2], (i, j + 1), (i + 1, j + 1), (1, 0))):
                        if cond:
                            f = 0.45 + 0.45 * max(0.0, (-0.6 * nrm[0] + 0.6 * nrm[1]) / 0.85)
                            if split is not None and split[pp] and split[qq]:   # an outer side of the month's piece:
                                for z0, z1, cc in ((lo, s, colour), (s, hi, colk)):  # blue below its floor, its colour above
                                    polys.append([(X[pp], Y[pp], z0[pp]), (X[qq], Y[qq], z0[qq]), (X[qq], Y[qq], z1[qq]), (X[pp], Y[pp], z1[pp])])
                                    cols.append((*np.clip(cc * f, 0, 1), 1.0))
                                continue
                            polys.append([(X[pp], Y[pp], lo[pp]), (X[qq], Y[qq], lo[qq]), (X[qq], Y[qq], hi[qq]), (X[pp], Y[pp], hi[pp])])
                            cols.append((*np.clip(colour * f, 0, 1), 1.0))
        walls(cb, today, top, blue, split=now)
        walls(cells(now), s, before, colk)               # the month's own block, its sides from the 1911 floor up
        ax = fig.add_axes([-0.04 + k * 0.33, 0.0, 0.42, 0.86], projection="3d")
        ax.set_facecolor((0, 0, 0, 0))
        ax.add_collection3d(Poly3DCollection(polys, facecolors=cols, edgecolors="none", linewidths=0))
        ax.set_box_aspect((xg[-1], yg[-1], (zr[1] - zr[0]) * a.ve), zoom=1.2)
        ax.set_xlim(0, xg[-1]); ax.set_ylim(0, yg[-1]); ax.set_zlim(*zr)
        ax.view_init(elev=a.elev, azim=a.azim)
        ax.set_axis_off()
        title = ["By 30 April 1911", "By 31 May 1911", "By 30 June 1911"][k]
        fig.text(0.04 + k * 0.33, 0.83, title, fontsize=9.5, fontweight="bold", color=SEQ[k])
        fig.text(0.04 + k * 0.33, 0.79, f"{vols[k] / 1e6:.2f}M cu yd this time" + ("" if k == 0 else f"; {gone_tot / 1e6:.2f}M before"),
                 fontsize=7.5)
        gone_tot += vols[k]
    fig.text(0.02, 0.96, "Goldsmith Hill, spring 1911: the work month by month", fontsize=10.5, fontweight="bold", va="top")
    fig.text(0.02, 0.915, "Each panel shows that month's work in place, with the months before it already taken out. Blue: "
             f"still to come ({(vol_all - gone_tot) / 1e6:.2f}M cu yd after June); pale: down to today's grade.", fontsize=7, va="top")
    fig.text(0.02, 0.02, f"Looking south-west, up the hill from NW 26th-27th; vertical exaggeration {a.ve:g}x. The 1911 floor is "
             "the Lewis-Wiley progress map's spot heights, carried to the edges of each dated area.", fontsize=6.2, color=S.MUTED)
    S.save(fig, OUT.with_name("ch3-month-by-month.jpg"))

def gif(a, X, Y, xg, yg, cut, chunk, label, s, before, today, hs, hs_t, vols, vol_all, quad, cells, blue, AT_GRADE):
    """Frames: the hill; April's piece in yellow; gone; May's in orange; gone; June's in red; gone. Writes
    stories/westover/figures/westover-spring-1911.gif."""
    import io
    from PIL import Image
    SEQ = ["#e3b02b", "#e3772b", "#b3261e"]
    NAMES = ["April", "May", "June"]
    zr = (np.nanmin(today) - 10, np.nanmax(before[np.isfinite(before)]) + 10)
    plan = [(0, None, "Goldsmith Hill before the work (spring 1910)", "", 1600)]
    for k in range(3):
        plan.append((k, k, f"Worked by {['30 April', '31 May', '30 June'][k]} 1911", f"{vols[k] / 1e6:.2f}M cu yd", 1300))
        plan.append((k + 1, None, f"Gone by {['30 April', '31 May', '30 June'][k]} 1911",
                     f"{sum(vols[:k + 1]) / 1e6:.2f}M cu yd removed so far", 900))
    plan[-1] = (*plan[-1][:4], 2600)
    frames, durs = [], []
    for n_gone, k_now, title, sub, ms in plan:
        colk = rgb(SEQ[k_now]) if k_now is not None else blue
        polys, cols = scene(n_gone, k_now, X, Y, cut, chunk, label, s, before, today, hs, hs_t, quad, cells, blue, AT_GRADE, colk)
        fig = plt.figure(figsize=(6.4, 4.6), dpi=150, facecolor=S.PAPER)
        ax = fig.add_axes([-0.08, -0.12, 1.16, 1.12], projection="3d")
        ax.set_facecolor((0, 0, 0, 0))
        ax.add_collection3d(Poly3DCollection(polys, facecolors=cols, edgecolors="none", linewidths=0))
        ax.set_box_aspect((xg[-1], yg[-1], (zr[1] - zr[0]) * a.ve), zoom=1.25)
        ax.set_xlim(0, xg[-1]); ax.set_ylim(0, yg[-1]); ax.set_zlim(*zr)
        ax.view_init(elev=a.elev, azim=a.azim)
        ax.set_axis_off()
        fig.text(0.03, 0.95, title, fontsize=11, fontweight="bold", va="top", color=SEQ[k_now] if k_now is not None else S.INK)
        fig.text(0.03, 0.885, sub, fontsize=8.5, va="top")
        fig.text(0.03, 0.03, f"Blue: still to cut ({vol_all / 1e6:.2f}M cu yd in all); pale: down to today's grade. "
                 "Lewis-Wiley progress map, 1911.", fontsize=6.5, color=S.MUTED)
        buf = io.BytesIO(); fig.savefig(buf, format="png", facecolor=S.PAPER); plt.close(fig)
        frames.append(Image.open(io.BytesIO(buf.getvalue())).convert("RGB").quantize(colors=200, method=Image.Quantize.MEDIANCUT))
        durs.append(ms)
    out = OUT.with_name("westover-spring-1911.gif")
    frames[0].save(out, save_all=True, append_images=frames[1:], duration=durs, loop=0, optimize=True)
    print("wrote", out.relative_to(S.HERE), len(frames), "frames")


if __name__ == "__main__":
    main()

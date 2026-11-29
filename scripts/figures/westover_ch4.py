r"""Model figures for the Westover story, chapter 4 (the finish).

    python -E scripts/figures/westover_ch4.py

  ch4-section-vs-1914  The Sunday Oregonian's "Cross Section of Goldsmith Hill" (13 Sep 1914, s4 p8) above our section
                       along the same line: the c. 1906 ground (the Westover sheets, lowered 3.4 ft) and the 2019 lidar,
                       on the city datum, with the drawing's two lines redrawn at its own scale. The line, the digitised
                       drawing and the scales are lewis-clark-1905/scripts/westover_1914_comparison.py's.
  ch4-cut-volume       The earth washed away as a solid block sitting in the hollow it left: top = the c. 1906 ground
                       (M/1697 sheet), bottom = the 2019 lidar, on a grey hillshade of today's ground. The block is
                       lewis-clark-1905/scripts/westover_3d_cut_volume.py's (cut over 3 ft, islands under an acre dropped).

Both read the research project's rasters read only (qgis/terrain) through its own sampling code.
"""
import sys

import cv2
import numpy as np
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

import figstyle as S

sys.path.insert(0, str(S.PROJECT / "scripts"))
import westover_cross_section as xs  # noqa: E402
import westover_1914_comparison as cmpm  # noqa: E402
import westover_3d_cut_volume as cv  # noqa: E402

OUT = S.HERE / "stories" / "westover" / "figures"
plt = S.plt
SURVEY = "#8a5a2b"      # the c. 1906 ground line (brown, dashed)
DRAWN = "#6d6354"       # the 1914 drawing's lines


def section():
    hx = np.polyfit([s[2] for s in cmpm.STREETS], [s[0] for s in cmpm.STREETS], 1)
    vy = cmpm.DIM_FT / (cmpm.DIM_BOT - cmpm.DIM_TOP)
    (x0, y0), (x1, y1) = cmpm.D_START, cmpm.D_END
    L = float(np.hypot(x1 - x0, y1 - y0))
    s = np.arange(0, L + xs.STEP / 2, xs.STEP)
    X, Y = x0 + (x1 - x0) * s / L, y0 + (y1 - y0) * s / L
    old = xs.sample("hills_1906_dem", X, Y) - xs.OFFSET
    new = xs.sample("viewer_footprint_dem", X, Y) - xs.NAVD_TO_CITY

    def to_ft(pts):
        p = np.array(pts, float)
        return np.polyval(hx, p[:, 0]), -p[:, 1] * vy
    gx, gz = to_ft(cmpm.GRADE)
    ox, oz = to_ft(cmpm.ORIGINAL)
    ok = (gx >= 0) & (gx <= L)
    shift = float(np.mean(np.interp(gx[ok], s, new) - gz[ok]))
    gz, oz = gz + shift, oz + shift
    fair = cmpm.STREETS[1][0]
    io = int(round(fair / xs.STEP))
    o_dim = float(np.interp(fair, ox, oz))
    print(f"Fairfax Ter: survey cut {old[io] - new[io]:.0f} ft, drawing {o_dim - new[io]:.0f} ft; "
          f"crest survey {np.nanmax(old):.0f}, drawing {oz.max():.0f}")

    fig = S.figure(1.02)
    clip = cv2.cvtColor(cv2.imread(str(cmpm.CLIP)), cv2.COLOR_BGR2RGB)[:470]
    ax = fig.add_axes([0.02, 0.53, 0.96, 0.43])
    ax.imshow(clip)
    ax.set_axis_off()
    ax.text(0.0, 1.01, "1914: the Oregonian's drawing", transform=ax.transAxes, fontsize=9, fontweight="bold", va="bottom")

    ax = fig.add_axes([0.09, 0.07, 0.89, 0.40])
    both = ~np.isnan(old) & ~np.isnan(new)
    ax.fill_between(s, new, old, where=both & (new < old), color=S.CUT_SINCE, alpha=0.35, lw=0, interpolate=True,
                    label="cut: c. 1906 ground to 2019 lidar")
    ax.plot(s, new, color=S.INK, lw=1.6, label="2019 lidar (today's terraces)")
    ax.plot(s, old, color=SURVEY, lw=1.6, ls=(0, (5, 2)), label="c. 1906 survey (Westover sheet)")
    ax.plot(ox, oz, color=DRAWN, lw=1.1, ls=":", label="1914 drawing: original ground line")
    ax.plot(gx, gz, color=DRAWN, lw=1.1, ls="-.", label="1914 drawing: finished grade")
    for ft, n, _ in cmpm.STREETS:
        z = new[int(round(ft / xs.STEP))]
        ax.plot([ft, ft], [z, z - 12], color=S.INK, lw=0.7)
        ax.text(ft, z - 15, n, ha="center", va="top", fontsize=7.5,
                bbox=dict(boxstyle="round,pad=0.15", fc=S.PAPER, ec="none", alpha=0.9))
    ax.annotate("", (fair - 7, new[io]), (fair - 7, o_dim), arrowprops=dict(arrowstyle="<->", color=DRAWN, lw=0.9))
    ax.text(fair - 15, new[io] + 25, "drawing:\n140 ft", ha="right", va="center", fontsize=7.5, color=DRAWN)
    ax.annotate("", (fair + 7, new[io]), (fair + 7, old[io]), arrowprops=dict(arrowstyle="<->", color=S.CUT_SINCE, lw=1))
    ax.text(fair + 15, (new[io] + old[io]) / 2, f"survey:\n{old[io] - new[io]:.0f} ft", ha="left", va="center",
            fontsize=7.5, color=S.CUT_SINCE, fontweight="bold")
    ax.set_xlim(0, L)
    ax.set_ylim(np.floor((np.nanmin(new) - 40) / 50) * 50, np.ceil((max(np.nanmax(old), oz.max()) + 20) / 50) * 50)
    ax.grid(True, color="#ddd5c6", lw=0.5)
    ax.set_axisbelow(True)
    ax.set_facecolor(S.PAPER)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.tick_params(labelsize=7.5)
    ax.set_xlabel("Distance from Westover Road end (ft)", fontsize=8)
    ax.set_ylabel("Elevation (ft, city datum)", fontsize=8)
    ax.text(0.0, 1.03, "The same line on the ground: survey, lidar and the drawing redrawn", transform=ax.transAxes,
            fontsize=9, fontweight="bold", va="bottom")
    ax.legend(loc="lower right", fontsize=7, frameon=False)
    ax.text(1.0, -0.2, f"Vertical exaggeration {hx[0] / vy:.1f}x (the drawing's own). 1906 sheets lowered {xs.OFFSET} ft.",
            transform=ax.transAxes, ha="right", fontsize=6.5, color=S.MUTED)
    S.save(fig, OUT / "ch4-section-vs-1914.jpg")


def volume(azim=55, elev=24, ve=2.0):
    G = cv.GRID
    xg = np.arange(cv.X0, cv.X1 + 1, G) - cv.X0
    yg = np.arange(cv.Y0, cv.Y1 + 1, G) - cv.Y0
    X, Y = np.meshgrid(xg, yg)
    new = cv.sample2d("viewer_footprint_dem", X + cv.X0, Y + cv.Y0) - xs.NAVD_TO_CITY
    old = cv.sample2d("m1697_dem", X + cv.X0, Y + cv.Y0) - xs.OFFSET
    new = np.where(np.isnan(new), np.nanmin(new), new)
    d = np.where(np.isfinite(old), old - new, 0.0)
    cn = (d > cv.MIN_CUT).astype(np.uint8)
    cell = (cn[:-1, :-1] & cn[1:, :-1] & cn[:-1, 1:] & cn[1:, 1:]).astype(np.uint8)
    k = np.ones((3, 3), np.uint8)
    cell = cv2.morphologyEx(cv2.morphologyEx(cell, cv2.MORPH_OPEN, k), cv2.MORPH_CLOSE, k)
    n_lab, lab, st, _ = cv2.connectedComponentsWithStats(cell, connectivity=4)
    keep = np.zeros(n_lab, bool)
    keep[1:] = st[1:, cv2.CC_STAT_AREA] >= 436
    cell = keep[lab]
    vol = np.sum(np.where(cell, (d[:-1, :-1] + d[1:, :-1] + d[:-1, 1:] + d[1:, 1:]) / 4, 0)) * G * G
    dmax = np.nanmax(np.where(np.pad(cell, ((0, 1), (0, 1))), d, np.nan))
    print(f"block {cell.sum() * G * G / 43560:.1f} ac, {vol / 27 / 1e6:.2f}M cu yd, deepest {dmax:.0f} ft")

    blue = np.array([int(S.CUT_SINCE[i:i + 2], 16) / 255 for i in (1, 3, 5)])
    top, bot = old, new
    hs_new, hs_old = cv.shade(new), cv.shade(np.where(np.isfinite(old), old, new))
    polys, cols = [], []

    def quad(i, j, z):
        return [(X[i, j], Y[i, j], z[i, j]), (X[i, j + 1], Y[i, j + 1], z[i, j + 1]),
                (X[i + 1, j + 1], Y[i + 1, j + 1], z[i + 1, j + 1]), (X[i + 1, j], Y[i + 1, j], z[i + 1, j])]
    H, W = cell.shape
    for i in range(H):
        for j in range(W):
            if cell[i, j]:
                polys.append(quad(i, j, top))
                cols.append((*np.clip(blue * (0.55 + 0.75 * hs_old[i:i + 2, j:j + 2].mean()), 0, 1), 1.0))
            else:
                g = 0.32 + 0.6 * hs_new[i:i + 2, j:j + 2].mean()
                polys.append(quad(i, j, new))
                cols.append((g, g * 0.985, g * 0.95, 1.0))
    pad = np.pad(cell, 1)
    for i in range(H):
        for j in range(W):
            if not cell[i, j]:
                continue
            for cond, p, q, n in ((not pad[i, j + 1], (i, j), (i, j + 1), (0, -1)), (not pad[i + 2, j + 1], (i + 1, j + 1), (i + 1, j), (0, 1)),
                                  (not pad[i + 1, j], (i + 1, j), (i, j), (-1, 0)), (not pad[i + 1, j + 2], (i, j + 1), (i + 1, j + 1), (1, 0))):
                if cond:
                    polys.append([(X[p], Y[p], bot[p]), (X[q], Y[q], bot[q]), (X[q], Y[q], top[q]), (X[p], Y[p], top[p])])
                    f = 0.45 + 0.35 * max(0.0, (-0.6 * n[0] + 0.6 * n[1]) / 0.85)
                    cols.append((*np.clip(blue * f, 0, 1), 1.0))
    fig = S.figure(0.66)
    ax = fig.add_axes([-0.06, -0.14, 1.12, 1.16], projection="3d")
    ax.set_facecolor(S.PAPER)
    ax.add_collection3d(Poly3DCollection(polys, facecolors=cols, edgecolors="none", linewidths=0))
    zr = (np.nanmin(new) - 10, np.nanmax(np.r_[new.ravel(), top[np.isfinite(top)]]) + 10)
    ax.set_box_aspect((xg[-1], yg[-1], (zr[1] - zr[0]) * ve), zoom=1.25)
    ax.set_xlim(0, xg[-1]); ax.set_ylim(0, yg[-1]); ax.set_zlim(*zr)
    ax.view_init(elev=elev, azim=azim)
    ax.set_axis_off()
    fig.text(0.02, 0.025, f"Looking south-west, up the hill from NW 26th-27th. Vertical exaggeration {ve:g}x; "
             f"cut under {cv.MIN_CUT:g} ft left out.", fontsize=6.5, color=S.MUTED)
    fig.text(0.02, 0.965, f"{vol / 27 / 1e6:.1f} million cubic yards", fontsize=11, fontweight="bold", color=S.CUT_SINCE, va="top")
    fig.text(0.02, 0.925, "on the 1917 Westover sheet alone", fontsize=8, color=S.INK, va="top")
    S.save(fig, OUT / "ch4-cut-volume.jpg")


if __name__ == "__main__":
    section()
    volume()

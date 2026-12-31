r"""Figures for the story "The Fair and the Lake".

    python scripts/figures/fair_story.py

Scans are shown as they are, only reduced (the 1910 newspaper pictures are cropped to their frames, and the mounted prints to the picture). ch7-today is made
from the fair model's GeoPackage and the research project's 2025 aerial (all read only).
"""
import cv2
import matplotlib.patheffects as pe
import numpy as np
from PIL import Image
from pyogrio.raw import read
from shapely import from_wkb

import figstyle as S

Image.MAX_IMAGE_PIXELS = None
OUT = S.HERE / "stories" / "fair" / "figures"
MCL = S.PROJECT / "sources" / "mcl" / "downloads"
NHS = S.PROJECT / "sources" / "olmsted-nhs"
MODEL = S.HERE.parent / "lewis-clark-1905-model"
UO = S.PROJECT / "sources" / "uo" / "PH037"
SCANS = {
    "ch1-lake-low": (next(UO.glob("ph037_b156_S00489*")), 1600),
    "ch1-dosch": (MCL / "JWpic-001097.jpg", 800),
    "ch1-survey-1902": (NHS / "job02399_plan01_huber-maxwell-survey-1902.jpg", 1600),
    "ch2-olmsted-plan": (NHS / "job02399_plan04_preliminary-sketch-plan-1903.jpg", 1600),
    "ch3-huber": (MCL / "JWpic-001120.jpg", 800),
    "ch3-trail-piles": (next(UO.glob("ph037_b216_Z01534*")), 1600),
    "ch4-fair-map": (MODEL / "gis" / "fair-map.png", 1180),
    "ch4-from-peninsula": (MCL / "JWpic-000170.jpg", 1600),
    "ch4-night": (next(UO.glob("ph037_b228_00136*")), 1600),
    "ch5-fireworks": (next(UO.glob("ph037_b216_Z01531*")), 1600),
    "ch7-olmsted-parks": (next(NHS.glob("*02640-7-pt1 front*")), 1600),
    "ch6-ruins-1910": (S.PROJECT / "sources" / "newspapers" / "oregonian_1910-02-18_p13_government-building-ruins_photo.jpg", 1200),
    "ch6-halls-1910": (S.PROJECT / "sources" / "newspapers" / "oregon-sunday-journal_1910-07-31_p29_goldsmith-hill-regrade-flume_photos.jpg", 1200),
    "ch6-wrecking-1910": (S.PROJECT / "sources" / "newspapers" / "oregon-journal_1910-08-21_p17_wrecking-historic-fair-buildings_photo.jpg", 1200),
}
# scans of mounted prints: the picture without its mount, colour target and scan edges (fractions of the scan)
CROP = {
    "ch7-olmsted-parks": (0.05, 0.27, 0.36, 0.60),
    "ch1-lake-low": (0.0, 0.10, 1.0, 0.985),
    "ch3-trail-piles": (0.025, 0.03, 0.925, 0.905),
    "ch4-night": (0.14, 0.31, 0.965, 0.745),
    "ch5-fireworks": (0.09, 0.05, 0.965, 0.95),
}


def scans():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, (src, width) in SCANS.items():
        im = Image.open(src).convert("RGB")
        if name == "ch6-ruins-1910":          # the picture and its caption, without the page around them
            im = im.crop((22, 20, 1095, 942))
        if name == "ch6-halls-1910":          # the first of the page's four pictures
            im = im.crop((48, 128, 924, 606))
        if name in CROP:
            f = CROP[name]
            im = im.crop((round(f[0] * im.width), round(f[1] * im.height), round(f[2] * im.width), round(f[3] * im.height)))
        w = min(width, im.width)
        im.resize((w, round(im.height * w / im.width)), Image.LANCZOS).save(OUT / f"{name}.jpg", quality=88)
        print("wrote", name, w)


def layer(path, name):
    m, _, g, d = read(path, layer=name)
    return from_wkb(g), dict(zip(m["fields"], d))


def parts(geom):
    return getattr(geom, "geoms", [geom])


def today():
    fair = MODEL / "gis" / "lewis_clark_fair_1905.gpkg"
    lake, _ = layer(fair, "lake")
    landing = layer(fair, "fair_boundary")[0][1]
    decks, _ = layer(fair, "walkways")    # Esplanade, Trail, Bridge of Nations
    buildings, _ = layer(fair, "fair_buildings")
    fence, _ = layer(fair, "fence")
    x0, y0, x1, y1 = lake[0].bounds
    bx = np.array([q.bounds for q in buildings])
    x0, y0, x1, y1 = min(x0, bx[:, 0].min()) - 350, min(y0, bx[:, 1].min()) - 350, max(x1, bx[:, 2].max()) + 350, 695300   # stops short of the outlet slough, dammed for the fair
    t = S.PROJECT / "qgis" / "terrain"
    photo = cv2.imread(str(t / "basemap_aerial_2025.jpg"))
    w = [float(v) for v in (t / "basemap_aerial_2025.jgw").read_text().split()]
    cell = (x1 - x0) / S.WIDTH_PX
    gx, gy = np.meshgrid(np.arange(x0, x1, cell), np.arange(y1, y0, -cell))
    px, py = (gx - w[4]) / w[0], (gy - w[5]) / w[3]
    print("outside the aerial:", float(np.mean((px < 0) | (py < 0) | (px >= photo.shape[1]) | (py >= photo.shape[0]))))
    img = cv2.remap(photo, px.astype(np.float32), py.astype(np.float32), cv2.INTER_LINEAR)[..., ::-1] / 255.0
    img = img * 0.6 + 0.3 * img.mean(-1, keepdims=True)
    fig = S.figure((y1 - y0) / (x1 - x0))
    ax = fig.add_axes([0, 0, 1, 1]); ax.axis("off")
    ax.imshow(np.clip(img, 0, 1), extent=(x0, x1, y0, y1))
    halo = [pe.withStroke(linewidth=2.4, foreground=S.INK)]
    from matplotlib.path import Path as MP
    from matplotlib.patches import PathPatch
    for p in parts(lake[0]):
        rings = [np.asarray(r.coords)[:, :2] for r in (p.exterior, *p.interiors)]
        codes = np.concatenate([[MP.MOVETO] + [MP.LINETO] * (len(r) - 2) + [MP.CLOSEPOLY] for r in rings])
        ax.add_patch(PathPatch(MP(np.concatenate(rings), codes), fc=S.WATER, ec="white", lw=1.6, alpha=0.6))
    for p in parts(landing):
        xy = np.asarray(p.exterior.coords)[:, :2].T
        ax.fill(*xy, fc="#f3e3b8", alpha=0.55, zorder=2.4)
        ax.plot(*xy, color="white", lw=1.3, ls=(0, (1, 2)), zorder=2.5, path_effects=halo)
    ax.text(landing.centroid.x, landing.centroid.y, "River landing\n(approximate)", ha="center", va="center", fontsize=7.5, color=S.INK, zorder=6)
    for q in decks:
        for p in parts(q):
            ax.fill(*np.asarray(p.exterior.coords)[:, :2].T, fc="#e6d3a8", ec=S.INK, lw=0.6, zorder=2.5)
    for q in buildings:
        for p in parts(q):
            ax.fill(*np.asarray(p.exterior.coords)[:, :2].T, fc="white", ec=S.INK, lw=0.6, alpha=0.92, zorder=3)
    for q in fence:
        for p in parts(q):
            ax.plot(*np.asarray(p.coords)[:, :2].T, color="white", lw=1.1, ls=(0, (4, 3)), zorder=2, path_effects=halo)
    ax.set_xlim(x0, x1); ax.set_ylim(y0, y1); ax.set_aspect("equal")
    box = dict(boxstyle="round,pad=0.35", fc=S.PAPER, ec="none", alpha=0.88)
    ax.text(7633820, 692130, "Guild's Lake, 1905", ha="center", va="center", fontstyle="italic", fontsize=11, bbox=box, zorder=6)
    from matplotlib.patches import Rectangle
    ax.add_patch(Rectangle((x0 + 90, y0 + 90), 1290, 330, fc=S.PAPER, ec="none", alpha=0.88, zorder=5))
    ax.add_patch(Rectangle((x1 - 420, y1 - 800), 290, 560, fc=S.PAPER, ec="none", alpha=0.88, zorder=5))
    n0 = len(ax.lines), len(ax.texts)
    S.scale_bar(ax, x0 + 170, y0 + 180, 1000)
    S.north_arrow(ax, 0.96, 0.96)
    for art in ax.lines[n0[0]:] + ax.texts[n0[1]:]:
        art.set_zorder(6)
    S.save(fig, OUT / "ch7-today.jpg")


if __name__ == "__main__":
    scans()
    today()

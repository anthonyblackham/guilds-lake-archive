r"""The Port of Portland's two 1922 Guild's Lake sheets as one image, for the 1922 topography card and its hero.

    python -P -E scripts/figures/pop1922_stitch.py

Sheet 2 was tied to sheet 1 by the user (its `_aligned.tif` world file puts it in sheet 1's frame), and sheet 1 is
fitted to the ground (transform_pop1922.fit: affine on the user's 8 ground points). So both scans are laid in sheet
1's pixel frame, sheet 1 on top (sheet 2 was traced only where sheet 1 has no ground), on a dark table where neither
sheet reaches. Writes build/pop1922/pop1922_stitched.jpg and .jgw (pixel-centre world file, EPSG:2913, true
ground: the same place the exported pop1922_s1 / pop1922_s2 lines sit). Reads the research project read-only.
"""
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parents[2]
P = HERE.parent / "lewis-clark-1905"
SH = P / "qgis" / "pop1922-trace" / "sheets"
S1, S2 = SH / "PoP_guilds-lake-topo-sheet1-1922", SH / "PoP_guilds-lake-district-topo-sheet2-1922"
OUT = HERE / "build" / "pop1922"
K = 4                       # canvas pixel = 4 sheet-1 pixels (~2 ft); the hero texture is at most 8192 px wide
TABLE = (44, 50, 56)        # BGR: where neither sheet reaches
GAP_FT = 250.0              # paper reaches this far round the river outlines where no sheet does
Image.MAX_IMAGE_PIXELS = None


def geotiff(path):
    """3x3 (col, row, 1) -> sheet space, from a GeoTIFF's ModelTransformation tag."""
    t = Image.open(path).tag_v2[34264]
    return np.array([[t[0], t[1], t[3]], [t[4], t[5], t[7]], [0, 0, 1]])


def paper_gap(out, Q):
    """Cloned sheet-1 paper over the table inside the river outlines (+ GAP_FT): the unsurveyed strip between sheets."""
    from pyogrio.raw import read
    from shapely import from_wkb, union_all
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from relief_prep import clean_patch, tile_paper
    m, _, g, d = read(str(P / "qgis" / "pop1922-trace" / "pop1922_trueground.gpkg"), layer="water")
    river = union_all([q for q, n in zip(from_wkb(g), d[0]) if str(n) in ("Willamette River", "Water Extrapolated")])
    river = river.buffer(GAP_FT)
    Qi = np.linalg.inv(Q)
    H, W = out.shape[:2]
    reach = np.zeros((H, W), np.uint8)
    for pg in getattr(river, "geoms", [river]):
        cr = (np.c_[np.asarray(pg.exterior.coords), np.ones(len(pg.exterior.coords))] @ Qi.T)[:, :2]
        cv2.fillPoly(reach, [cr.round().astype(np.int32)], 1)
    table = np.all(out == TABLE, axis=2)
    fill = (reach > 0) & table
    if not fill.any():
        return out
    g8 = cv2.cvtColor(out, cv2.COLOR_BGR2GRAY).astype(np.float32)
    paper = np.median(g8[~table])
    ink = cv2.dilate(((paper - g8) > 22).astype(np.uint8), np.ones((5, 5), np.uint8))   # dark linework, and the table
    patch = clean_patch(out, ink, 320, rows=(0.0, 1.0))
    ys, xs = np.nonzero(fill)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    tile = tile_paper(patch, y1 - y0, x1 - x0, seed=3)
    near = cv2.dilate((~table).astype(np.uint8), np.ones((41, 41), np.uint8)) > 0    # match the paper beside the gap
    edge = out[near & fill.__invert__() & ~table][::7]
    tile += (np.median(edge, axis=0) - np.median(tile[::5, ::5].reshape(-1, 3), axis=0)).astype(np.float32)
    sub = out[y0:y1, x0:x1]
    f = fill[y0:y1, x0:x1]
    sub[f] = np.clip(tile, 0, 255).astype(np.uint8)[f]
    print(f"paper over the gap: {fill.sum() * np.hypot(Q[0, 0], Q[1, 0]) ** 2 / 43560:.0f} ac")
    return out


def main():
    sys.path.insert(0, str(P / "scripts"))
    import transform_pop1922 as TP                           # the user's ground points -> sheet space to EPSG:2913
    C = TP.fit("sheet1")                                     # [sx, sy, 1] @ C = (E, N)
    G = np.vstack([C.T, [0, 0, 1]])                          # sheet space -> ground
    A1 = geotiff(S1.with_suffix(".tif"))
    A2 = geotiff(SH / (S2.name + "_aligned.tif"))
    B = np.linalg.inv(A1) @ A2                               # sheet 2 px -> sheet 1 px
    w1, h1 = Image.open(S1.with_suffix(".jpg")).size
    w2, h2 = Image.open(S2.with_suffix(".jpg")).size
    corners = np.c_[(B @ np.array([[0, 0, 1], [w2, 0, 1], [w2, h2, 1], [0, h2, 1]]).T)[:2], [[0, w1, w1, 0], [0, 0, h1, h1]]]
    x0, y0 = np.floor(corners.min(axis=1)); x1, y1 = np.ceil(corners.max(axis=1))
    W, H = int((x1 - x0) / K), int((y1 - y0) / K)
    D = np.array([[1 / K, 0, -x0 / K], [0, 1 / K, -y0 / K], [0, 0, 1]])   # sheet 1 px -> canvas px
    out = np.empty((H, W, 3), np.uint8); out[:] = TABLE
    for img, M in ((S2.with_suffix(".jpg"), D @ B), (S1.with_suffix(".jpg"), D)):   # sheet 1 last = on top
        a = cv2.imread(str(img), cv2.IMREAD_REDUCED_COLOR_2)                         # read at half size
        Mh = (M @ np.diag([2, 2, 1]))[:2]
        warped = cv2.warpAffine(a, Mh, (W, H), flags=cv2.INTER_AREA, borderValue=TABLE)
        mask = cv2.warpAffine(np.full(a.shape[:2], 255, np.uint8), Mh, (W, H), flags=cv2.INTER_NEAREST)
        mask = cv2.erode(mask, np.ones((3, 3), np.uint8))   # no grey fringe at the paper's edge
        out[mask > 0] = warped[mask > 0]
        del a, warped
    Q = G @ A1 @ np.linalg.inv(D)                            # canvas (col, row) corner convention -> ground
    out = paper_gap(out, Q)
    OUT.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(OUT / "pop1922_stitched.jpg"), out, [cv2.IMWRITE_JPEG_QUALITY, 92])
    a, b, c = Q[0]; d, e, f = Q[1]
    cc, ff = c + a / 2 + b / 2, f + d / 2 + e / 2            # world files give the centre of the top-left pixel
    (OUT / "pop1922_stitched.jgw").write_text("\n".join(f"{v:.10f}" for v in (a, d, b, e, cc, ff)) + "\n")
    print(f"stitched {W} x {H} px, {np.hypot(a, d):.2f} ft/px ->", OUT / "pop1922_stitched.jpg")


if __name__ == "__main__":
    main()

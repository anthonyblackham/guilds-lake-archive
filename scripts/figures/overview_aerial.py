r"""A wider copy of the Portland Maps summer 2025 aerial for topography/overview.jpg, now that the surveys reach the
Port of Portland's 1922 lowland (beyond the research project's basemap_aerial_2025, which stops at the fair).

    python -P -E scripts/figures/overview_aerial.py

The extent is every traced survey line in gis/historic_topography.gpkg plus 600 ft, at 6 ft per pixel (tiles at zoom
16, ~2.4 m). Tiles are fetched and cached with the research project's fetch_basemaps.tile (its cache folder and
User-Agent). Writes build/overview/aerial_2025_wide.jpg + .jgw (EPSG:2913).
"""
import math
import sys
from pathlib import Path

import cv2
import numpy as np
from pyogrio import list_layers
from pyogrio.raw import read
from pyproj import Transformer
from shapely import from_wkb

HERE = Path(__file__).resolve().parents[2]
P = HERE.parent / "lewis-clark-1905"
GPKG = HERE / "gis" / "historic_topography.gpkg"
OUT = HERE / "build" / "overview"
RES, ZOOM, MARGIN, R = 6.0, 16, 600.0, 6378137.0


def main():
    sys.path.insert(0, str(P / "scripts"))
    import fetch_basemaps as FB
    xs, ys = [], []
    for L, _ in list_layers(GPKG):
        if L == "surveys":
            continue
        _, _, g, _ = read(GPKG, layer=L, columns=[])
        for q in from_wkb(g):
            x0_, y0_, x1_, y1_ = q.bounds
            xs += [x0_, x1_]; ys += [y0_, y1_]
    x0, x1, y0, y1 = min(xs) - MARGIN, max(xs) + MARGIN, min(ys) - MARGIN, max(ys) + MARGIN
    w, h = int(round((x1 - x0) / RES)), int(round((y1 - y0) / RES))
    gx, gy = np.meshgrid(x0 + (np.arange(w) + 0.5) * RES, y1 - (np.arange(h) + 0.5) * RES)
    mx, my = Transformer.from_crs(2913, 3857, always_xy=True).transform(gx, gy)
    n = 256 * 2 ** ZOOM
    px = (mx + math.pi * R) / (2 * math.pi * R) * n
    py = (math.pi * R - my) / (2 * math.pi * R) * n
    tx0, ty0, tx1, ty1 = int(px.min() // 256), int(py.min() // 256), int(px.max() // 256), int(py.max() // 256)
    print(f"{w} x {h} px at {RES} ft; {(tx1 - tx0 + 1) * (ty1 - ty0 + 1)} tiles at zoom {ZOOM}")
    url = FB.SOURCES["aerial_2025"][0]
    mosaic = np.zeros(((ty1 - ty0 + 1) * 256, (tx1 - tx0 + 1) * 256, 3), np.uint8)
    for ty in range(ty0, ty1 + 1):
        for tx in range(tx0, tx1 + 1):
            t = FB.tile(url.format(z=ZOOM, x=tx, y=ty), FB.TERRAIN / "tile_cache" / "aerial_2025" / f"{ZOOM}_{tx}_{ty}")
            mosaic[(ty - ty0) * 256:(ty - ty0 + 1) * 256, (tx - tx0) * 256:(tx - tx0 + 1) * 256] = cv2.resize(t, (256, 256))
    img = cv2.remap(mosaic, (px - tx0 * 256 - 0.5).astype(np.float32), (py - ty0 * 256 - 0.5).astype(np.float32),
                    cv2.INTER_LINEAR)
    OUT.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(OUT / "aerial_2025_wide.jpg"), img, [cv2.IMWRITE_JPEG_QUALITY, 88])
    (OUT / "aerial_2025_wide.jgw").write_text(f"{RES}\n0\n0\n{-RES}\n{x0 + RES / 2}\n{y1 - RES / 2}\n")
    print("->", OUT / "aerial_2025_wide.jpg")


if __name__ == "__main__":
    main()

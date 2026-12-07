r"""Data for stories/subdivisions/ (the plat-year slider): the subdivisions around Westover Terraces, Scotch Nubbin and
the Guild's Lake fill site, each sheet with its plat year, drawn over today's ground.

    python -P -E scripts/figures/subdivision_slider.py

Reads the research project's data/subdivisions (the user's dated plat list: nw_subdivisions_pre1920.csv + .gpkg,
not_developed.csv), the 1902 lake shore (expo-model.gpkg huber_1902_lakebed_refit, moved like the Huber inputs) and
the Scotch Nubbin cut extent; today's ground from portland-base/terrain/today_navd88.tif (12 ft). Never-developed
plats are left off. Writes stories/subdivisions/data.js (window.SUBDIV, coordinates in image pixels; a script so the page works from disk) and hillshade.jpg.
"""
import csv
import json
import re
import sys
from pathlib import Path

import cv2
import numpy as np
from pyogrio.raw import read
from shapely import from_wkb
from shapely.affinity import translate
from shapely.geometry import box, shape
from shapely.ops import unary_union

HERE = Path(__file__).resolve().parents[2]
CC = HERE.parent
P = CC / "lewis-clark-1905"
D = P / "data" / "subdivisions"
OUT = HERE / "stories" / "subdivisions"
VIEW = (7632900, 7638400, 685700, 691900)   # x0, x1, y0, y1 (EPSG:2913 ft)
PX = 3.0                                     # ft per image pixel


def year_of(r):
    m = re.search(r"(1[89]\d\d)", r.get("plat_date") or "")
    return int(m.group(1)) if m else (int(r["year_est"]) if r.get("year_est") else None)


def clean(nm):
    nm = re.sub(r"\s*-\s*replat.*|\s+block\s+\w+$", "", nm, flags=re.I).strip()
    return re.sub(r"Terrace$", "Terraces", re.sub(r"^King Heights", "Kings Heights", nm))


def main():
    x0, x1, y0, y1 = VIEW
    W, H = int((x1 - x0) / PX), int((y1 - y0) / PX)
    frame = box(x0, y0, x1, y1)
    to_px = lambda x, y: [round((x - x0) / PX, 1), round((y1 - y) / PX, 1)]

    def rings(g):
        g = g.intersection(frame).simplify(4)
        return [[to_px(x, y) for x, y in p.exterior.coords] for p in getattr(g, "geoms", [g]) if p.geom_type == "Polygon" and not p.is_empty]

    rows = {r["survey_id"]: r for r in csv.DictReader((D / "nw_subdivisions_pre1920.csv").open(encoding="utf-8-sig"))}
    nd = {v["survey_id"] for v in csv.DictReader((D / "not_developed.csv").open(encoding="utf-8-sig")) if v["not_developed"].strip()}
    m, _, g, d = read(D / "nw_subdivisions_pre1920.gpkg", layer="subdivisions")
    sheets, byname = [], {}
    for sid, q in zip(dict(zip(m["fields"], d))["survey_id"], from_wkb(g)):
        r = rows.get(sid, {})
        if not q.intersects(frame) or sid in nd or (r.get("not_developed") or "").strip():
            continue
        yr, nm = year_of(r), clean(r.get("name", ""))
        sheets.append({"id": sid, "name": nm, "year": yr, "rings": rings(q)})
        byname.setdefault(nm, []).append((q, yr))
    sheets.sort(key=lambda s: (s["year"] or 9999))
    labels = []
    for nm, parts in byname.items():
        u = unary_union([q for q, _ in parts]).intersection(box(x0 + 300, y0 + 300, x1 - 300, y1 - 300))
        yrs = [y for _, y in parts if y]
        if u.area < 1.5 * 43560 or not yrs:
            continue
        c = u.representative_point()
        labels.append({"name": nm, "year": min(yrs), "at": to_px(c.x, c.y)})
    sys.path.insert(0, str(P / "scripts"))
    from build_combined_surface import HUBER_SHIFT
    lake = translate(from_wkb(read(P / "qgis" / "expo-model.gpkg", layer="huber_1902_lakebed_refit")[2][0]), *HUBER_SHIFT)
    nub = shape(json.loads((P / "qgis" / "terrain" / "nubbin_cut_extent_derived.geojson").read_text())["features"][0]["geometry"])
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "data.js").write_text("window.SUBDIV = " + json.dumps({
        "size": [W, H], "ft_per_px": PX, "view_epsg2913": VIEW, "sheets": sheets, "labels": labels,
        "lake1902": [[to_px(x, y) for x, y in p.exterior.coords] for p in getattr(lake.intersection(frame).simplify(4), "geoms", [lake.intersection(frame).simplify(4)])],
        "nubbin": rings(nub)}, separators=(",", ":")) + ";\n")
    # today's ground, hillshaded
    T = CC / "portland-base" / "terrain"
    dem = cv2.imread(str(T / "today_navd88.tif"), cv2.IMREAD_UNCHANGED).astype(np.float32)
    t = [float(v) for v in (T / "today_navd88.tfw").read_text().split()]
    gx, gy = np.meshgrid(x0 + (np.arange(W) + .5) * PX, y1 - (np.arange(H) + .5) * PX)
    z = cv2.remap(dem, ((gx - t[4]) / t[0]).astype(np.float32), ((gy - t[5]) / t[3]).astype(np.float32), cv2.INTER_CUBIC)
    z = cv2.GaussianBlur(z, (0, 0), 1.2)
    dy, dx = np.gradient(z, PX)
    az, alt = np.radians(315), np.radians(40)
    nx, ny, nz = -dx * 2, dy * 2, np.ones_like(z)
    n = np.sqrt(nx * nx + ny * ny + nz * nz)
    lx, ly, lz = -np.cos(alt) * np.sin(np.radians(45)) , np.cos(alt) * np.cos(np.radians(45)), np.sin(alt)
    hs = np.clip((nx * lx + ny * ly + nz * lz) / n, 0, 1)
    img = (60 + 180 * hs).astype(np.uint8)
    cv2.imwrite(str(OUT / "hillshade.jpg"), img, [cv2.IMWRITE_JPEG_QUALITY, 82])
    print(f"{len(sheets)} sheets, {len(labels)} labels, {W} x {H} px ->", OUT)


if __name__ == "__main__":
    main()

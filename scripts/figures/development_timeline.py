r"""Data for stories/development/ (the cut & fill timeline): the ground around Guild's Lake as it stood about 1900, and
every dated piece of cut and fill from portland-base's stage builder, for a small 3D view with a year slider.

    python -P -E scripts/figures/development_timeline.py

Reads portland-base/terrain: c1902_05_navd88.tif (the ground before the stages; on the hills it is today's lidar, so
the hills are put back by undoing each stage's cut) and stages.json with its stage_<piece>.tif grids (12 ft, positive =
ground added). Water outlines and levels come from the model's water layer (base.gpkg water), the Pence flumes from
the research project's pence_flumes_1906_trace.gpkg (the user's trace, read only).
Writes stories/development/data.js (window.DEV: heights as base64 int16 tenths of a foot on a 24 ft grid).
"""
import base64
import json
from pathlib import Path

import cv2
import numpy as np
from pyogrio.raw import read
from shapely import from_wkb

HERE = Path(__file__).resolve().parents[2]
CC = HERE.parent
TERR = CC / "portland-base" / "terrain"
LC = CC / "lewis-clark-1905" / "qgis" / "terrain"
OUT = HERE / "stories" / "development"
CELL, X0, Y1 = 12.0, 7625000.0, 706000.0      # the base grid, padded north as build_stages.py pads it
NORTH = 500                                    # rows of lidar north of the base terrain (north_strip_dem.tif)
VIEW = (7628000, 7641500, 684500, 704000)      # x0, x1, y0, y1 (EPSG:2913 ft): north over Mocks Bottom to the bluff
K = 2                                          # 24 ft cells on the page
# the stages on the page, in order; one at a time (user, 2026-12-07: Pence first)
STAGES = ["ship_channel", "pence", "westover_sluicing", "early_fills", "port_terminal", "owners_fill", "swan_island", "mocks_bottom"]
STORY = {"ship_channel": None, "pence": "../pence/", "westover_sluicing": "../westover/", "port_terminal": "../fill/", "owners_fill": "../fill/", "swan_island": None, "mocks_bottom": None}
SHORT = {"ship_channel": "Ship channel 1891-1921", "pence": "Pence 1906-07", "westover_sluicing": "Westover 1910-14", "port_terminal": "Port terminal 1922", "owners_fill": "Owners' fill 1922-29", "early_fills": "Other fill 1906-21", "swan_island": "Swan Island and the old channel 1926-79", "mocks_bottom": "Mocks Bottom 1967-73 (estimate)"}
CAMERA = {"ship_channel": {"target": [7637300, 697300, -10], "position": [7642600, 691600, 3300]},
          "pence": {"target": [7634900, 690500, 120], "position": [7636900, 686000, 2300]},
          "westover_sluicing": {"target": [7635750, 688800, 200], "position": [7638500, 691700, 1900]},
          "port_terminal": {"target": [7635000, 695000, 10], "position": [7639300, 690200, 2700]},
          "owners_fill": {"target": [7634300, 694300, 10], "position": [7640200, 687600, 5200]},
          "swan_island": {"target": [7637300, 696800, 10], "position": [7642800, 691200, 3600]},
          "mocks_bottom": {"target": [7637800, 700300, 20], "position": [7643500, 694300, 4200]}}   # EPSG:2913 ft, NAVD88 ft


def b64(a):
    return base64.b64encode(np.ascontiguousarray(a, "<i2").tobytes()).decode()


def tif(name):
    a = cv2.imread(str(TERR / name), cv2.IMREAD_UNCHANGED).astype(np.float32)
    if name.startswith("stage_"):
        return a
    return np.vstack([cv2.imread(str(LC / "north_strip_dem.tif"), cv2.IMREAD_UNCHANGED).astype(np.float32), a])


def pad(a):
    return np.vstack([np.zeros((NORTH, a.shape[1]), a.dtype), a])


def view_block(a, part=False):
    """The view window of a base grid, block-averaged to the page cell: NaN ignored, or with part=True (a stage piece)
    counted as 0, so a page cell the piece only partly covers gets its share, not the whole depth (pieces that meet
    would otherwise both count in full along the seam: spikes)."""
    c0, c1 = int((VIEW[0] - X0) / CELL), int((VIEW[1] - X0) / CELL)
    r0, r1 = int((Y1 - VIEW[3]) / CELL), int((Y1 - VIEW[2]) / CELL)
    w = a[r0:r1, c0:c1]
    h, wd = (w.shape[0] // K) * K, (w.shape[1] // K) * K
    w = w[:h, :wd].reshape(h // K, K, wd // K, K)
    ok = np.isfinite(w)
    n = ok.sum((1, 3))
    if part:
        return np.where(n > 0, np.where(ok, w, 0).sum((1, 3)) / (K * K), np.nan)
    return np.where(n > 0, np.where(ok, w, 0).sum((1, 3)) / np.maximum(n, 1), np.nan)


def pxy(x, y):
    """EPSG:2913 to page grid (column, row) as fractions."""
    return [round((x - VIEW[0]) / (CELL * K), 2), round((VIEW[3] - y) / (CELL * K), 2)]


def month(s):
    y, m = (int(v) for v in s.split("-"))
    return y + (m - 1) / 12


def main():
    stages = json.loads((TERR / "stages.json").read_text())
    # the ground before the stages: the 1902-05 surveys; where they are missing but the Port's 1922 sheets are not, the
    # 1922 ground (the river bed and banks before the West Channel and the later fills); else today's lidar
    s02 = pad(cv2.imread(str(TERR / "c1902_05_source.png"), 0) // 80)
    s22 = pad(cv2.imread(str(TERR / "c1922_source.png"), 0) // 80)
    b0 = tif("c1902_05_navd88.tif")
    b0 = np.where(np.isin(s02, (0, 3)) & (s22 == 1), tif("c1922_navd88.tif"), b0)   # 3: the 1902 lake bed placeholder
    base = view_block(b0)
    # when that ground was measured: today's lidar (it holds every change), the Port's 1922 sheets (Sep 1922), or the
    # 1902-05 surveys. A cut or fill finished before then is in it and is taken out; a later one is not (undoing it
    # would raise the 1922 river bed above the water, user 2026-12-07)
    when = np.where((s02 == 0) & (s22 != 1), 9999.0, np.where(np.isin(s02, (0, 3)) & (s22 == 1), 1922 + 8 / 12, 1902.5))
    when = view_block(when.astype(np.float32))
    pieces, cards = [], []
    for sid in STAGES:
        st = stages[sid]
        card = {"id": sid, "quiet": st.get("quiet", False), "provisional": st.get("provisional", False), "estimate": st.get("estimate", False), "title": st["title"], "short": SHORT.get(sid), "camera": CAMERA.get(sid), "years": st["years"], "story": STORY.get(sid), "pieces": [],
                "cut_from": st.get("cut_from"), "fill_from": st.get("fill_from"), "split": st.get("split")}
        for pid, p in st["pieces"].items():
            d = view_block(tif(p["grid"]), part=True)
            done_by = month(p["span"][1]) + 1 / 12
            base = np.where(np.isfinite(d) & (done_by <= when + 1e-3), base - d, base)   # the ground before this piece
            m = np.isfinite(d) & (np.abs(d) > 0.05)
            rs, cs = np.nonzero(m)
            r0, r1, c0, c1 = rs.min(), rs.max() + 1, cs.min(), cs.max() + 1
            sub = np.where(m[r0:r1, c0:c1], d[r0:r1, c0:c1], 0)
            span = [month(p["span"][0]), month(p["span"][1]) + 1 / 12]
            pieces.append({"stage": sid, "id": pid, "kind": p["kind"], "span": span, "box": [int(c0), int(r0), int(c1 - c0), int(r1 - r0)],
                           "d": b64(np.round(sub * 10)), "cu_yd": p["cut_cu_yd"] if p["kind"] == "cut" else p["fill_cu_yd"], "where": p.get("where", "hill" if p["kind"] == "cut" else "fill"),
                           "acres": p["acres"], "label": p["label"]})
            card["pieces"].append({"id": pid, "kind": p["kind"], "where": pieces[-1]["where"], "span": p["span"], "cu_yd": pieces[-1]["cu_yd"],
                                   "acres": p["acres"], "label": p["label"]})
        cards.append(card)
    base = np.nan_to_num(base, nan=float(np.nanmin(base)))

    # water: Guild's Lake 1902 (at its own shore), the fair's raised lake (1905), the Port's 1922 lake and river lines
    man = json.loads((HERE / "model" / "data" / "manifest.json").read_text())
    W = json.loads((HERE / "model" / "data" / man["layers"]["water"]["file"]).read_text())["features"]
    H = base

    def rings(f):
        polys = f["coordinates"] if f["type"] == "MultiPolygon" else [f["coordinates"]]
        return [[[pxy(x, y) for x, y in r] for r in p] for p in polys]

    def shore(rs):
        hs = []
        for p in rs:
            for c, r in p[0]:
                if 0 <= r < H.shape[0] - 1 and 0 <= c < H.shape[1] - 1:
                    hs.append(H[int(r), int(c)])
        return round(float(np.median(hs)), 1) if hs else 10.0

    water = []
    for f in W:
        p = f["properties"]
        if p["name"] == "Guild's Lake" and p["year_from"] == 1902 and p["preferred"] == 1:
            rs = rings(f); water.append({"name": "Guild's Lake (1902 survey shore)", "from": 1890, "to": 1921.99, "level": shore(rs), "rings": rs})
        elif p["name"] == "Guild's Lake (fair)":
            water.append({"name": "Guild's Lake, raised for the fair", "from": 1905, "to": 1905.99, "level": p["level_navd88"], "rings": rings(f)})
        elif p["period"] == "c1922" and p["name"] in ("Guild's Lake", "Willamette River (1922)"):
            water.append({"name": p["name"], "from": 1922 if "Lake" in p["name"] else 1890, "to": 1985, "level": p["level_navd88"], "rings": rings(f)})
    # the 1902 shore gives way to the fair's lake in 1905
    for w in water:
        if w["name"].startswith("Guild's Lake (1902"):
            w["skip"] = [1905, 1905.99]

    # lines: the Pence flumes (user's trace), the nubbin cut outline, the Government Building
    lines = []
    m, _, g, f = read(LC / "pence_flumes_1906_trace.gpkg", layer="flume_lines")
    F = dict(zip(m["fields"], f))
    for q, kind, note in zip(from_wkb(g), F["kind"], F["note"]):
        if kind in ("Flume", "sewer") and (note or kind == "sewer"):
            nm = "Pence spoil flume" if note and "Spoil" in note else ("Sewer line to the lake" if kind == "sewer" else "Pence flume")
            if note and "westover" in note.lower():     # drawn on the 1910 Forestry Extension sheet
                lines.append({"name": "Flume feeding Westover", "stage": "westover_sluicing", "from": 1910.25, "to": 1914.67,
                              "pts": [pxy(x, y) for x, y, *_ in q.coords]})
                continue
            lines.append({"name": nm, "stage": "pence", "from": 1906.75, "to": 1907.99, "pts": [pxy(x, y) for x, y, *_ in q.coords]})
    m, _, g, f = read(CC / "portland-base" / "base.gpkg", layer="water_lines", columns=["kind", "date_from"])
    for q, kind, df in zip(from_wkb(g), f[0], f[1]):
        if kind == "bulkhead" and str(df).startswith("1911"):
            for part in getattr(q, "geoms", [q]):
                lines.append({"name": "Top of bulkhead, 1911", "stage": "westover_sluicing", "from": 1911.0, "to": 1911.99,
                              "pts": [pxy(x, y) for x, y, *_ in part.coords]})
    m, _, g, f = read(CC / "portland-base" / "base.gpkg", layer="structures", columns=["name"])
    for q, n in zip(from_wkb(g), f[0]):
        if n and "Government Building" in str(n):
            for p in getattr(q, "geoms", [q]):
                lines.append({"name": "US Government Building (1905)", "from": 1905, "to": 1908, "pts": [pxy(x, y) for x, y in p.exterior.coords]})
    _, _, g, f = read(LC.parent / "pop1922-trace" / "pop1922_trace.gpkg", layer="sheet1_channel")
    for q, v in zip(from_wkb(g), f[0]):
        if v and v > 0:
            for p in getattr(q, "geoms", [q]):
                lines.append({"name": "West Channel block (Port of Portland, 1922)", "stage": "port_terminal", "from": 1922.0, "to": 1922.99,
                              "colour": "#1f4e79", "pts": [pxy(x, y) for x, y, *_ in p.exterior.coords]})
    labels = [{"name": "Scotch Nubbin", "at": pxy(7633990, 688600)}, {"name": "Government Building", "at": pxy(7635150, 692880)},
              {"name": "Guild's Lake", "at": pxy(7634300, 692000)}, {"name": "Willamette River", "at": pxy(7638200, 694800)},
              {"name": "Westover Terraces", "at": pxy(7635900, 687000)}, {"name": "Balch's Gulch", "at": pxy(7635300, 689700)},
              {"name": "Industrial Center", "at": pxy(7635700, 691000)},
              {"name": "West Channel", "at": pxy(7634700, 697300)}, {"name": "Railroad terminal", "at": pxy(7635400, 694100)},
              {"name": "Toward Bridgeport", "at": pxy(7629800, 699200)},
              {"name": "Swan Island", "at": pxy(7637200, 697600)}, {"name": "Mocks Bottom", "at": pxy(7639100, 698700)},
              {"name": "N Going St causeway", "at": pxy(7639300, 696450)}]

    OUT.mkdir(parents=True, exist_ok=True)
    data = {"view": VIEW, "cell": CELL * K, "size": [int(base.shape[1]), int(base.shape[0])], "base": b64(np.round(base * 10)),
            "pieces": pieces, "stages": cards, "water": water, "lines": lines, "labels": labels,
            "range": [1890, 1985]}
    (OUT / "data.js").write_text("window.DEV = " + json.dumps(data, separators=(",", ":")) + ";\n")
    print("data.js", round((OUT / "data.js").stat().st_size / 1e6, 2), "MB", base.shape, [(p["id"], p["cu_yd"]) for p in pieces],
          [(w["name"], w["level"]) for w in water])


if __name__ == "__main__":
    main()

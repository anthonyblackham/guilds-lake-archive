r"""Export the project's traced historic topography as one public GeoPackage: gis/historic_topography.gpkg.

    python scripts/export_topography.py

Reads the research project (lewis-clark-1905) read-only; the user's QGIS layers there stay the working copies, this is
an export. One layer per survey (contours, spot heights) with a common schema, plus `surveys`, an index of each
survey's footprint and metadata. CRS EPSG:2913 (NAD83(HARN) / Oregon North, international feet).

Common fields
  survey_id     key into `surveys`
  date          ISO 8601 date of what the feature shows (YYYY, YYYY-MM or YYYY-MM-DD); date_to closes a span
  date_qualifier blank (as dated) | circa
  elev_printed  the figure as it appears on the sheet (ft); for Huber & Maxwell lake soundings, the depth
  elev_city     elevation on the City of Portland datum (= NAVD88 - 2.10 ft), after the survey's correction
  kind          contour | index | spot | sounding | high_water | road | fence | stadia ...
  method        hand (traced by hand) | raster_scribe (QGIS Raster Scribe plugin, checked) | auto (machine traced)
                | mixed (auto pieces joined/edited by hand) | unknown
  flag          known problems, blank if none
  source_id     the sheet's entry in the Guild's Lake Archive catalogue (catalog/sources.csv)
  note          free text
"""
import re
import sys
from pathlib import Path

import numpy as np
from pyogrio.raw import read, write
from shapely import from_wkb, to_wkb, union_all
from shapely.affinity import translate

HERE = Path(__file__).resolve().parent.parent
P = HERE.parent / "lewis-clark-1905"
OUT = HERE / "gis" / "historic_topography.gpkg"
EXPO = P / "qgis" / "expo-model.gpkg"
TER = P / "qgis" / "terrain"
CRS = "EPSG:2913"
FIELDS = ["survey_id", "date", "date_to", "date_qualifier", "elev_printed", "elev_city", "kind", "method", "flag", "source_id", "note"]
POP = P / "qgis" / "pop1922-trace"   # the user's 1922 trace, moved to true ground by transform_pop1922.py (2026-12-06)
PROGRESS = TER / "westover_progress_1911.gpkg"   # the user's layers traced off Olmsted job 3740 plan 20 (2026-11-28)

SURVEYS = [  # survey_id, title, date, surveyor, interval, datum_correction_ft, position, fit, source_id, catalogue note
    ("usgs_1896", "USGS Portland quadrangle (1:62,500), the Scotch Nubbin", "surveyed 1896", "U.S. Geological Survey (E. C. Barnard)",
     "25 ft", 0.0, "re-anchored on today's remnant knob: +308 E, +57 N from the traced position",
     "traced on J. C. Olmsted's copy (Olmsted job 2640 plan 6), shifted +500 E, +460 N to the Willamette Heights road and Thurman St, then +308 E, +57 N; a small summit at 1:62,500, generalised by 100-250 ft",
     "map-00058-02640-6-front-jpg6366319132355342"),
    ("huber_1902", "Map of Willamette Heights and Guild's Lake (Huber & Maxwell survey)", "August 1902", "Huber & Maxwell, Engineers",
     "1 ft (labelled every 5); lake soundings", 0.0, "+20 E, -10 N (fit to Olmsted plan 6 in their overlap)",
     "georeferenced in QGIS on street corners; shift fitted against plan 6 (mean |dz| 2.07 -> 1.45 ft)",
     "map-job02399-plan09-huber-maxwell-survey-blu"),
    ("olmsted_p6_1903", "Topographic survey of the main grounds (Olmsted job 2399 plan 6, sheets 1-2 stitched)", "c. 1903",
     "for Olmsted Brothers", "1 ft (index every 5)", 0.0, "as georeferenced", "14 street-corner GCPs, RMS 4.4 ft",
     "map-job02399-plan06-topographic-survey-stitc"),
    ("m1698_1906", "Contour map of Blytheswood Park, part of the Danford Balch DLC (City Archives M/1698)", "30 November 1906",
     "for Russell & Blyth", "10 ft (index every 50)", -3.4, "as georeferenced",
     "sheet reads 3.4 ft above the city datum (index-line fit against the 2019 lidar)", "pdx-archives-m1698"),
    ("m1697_westover", "Contour Map of Parts of Westover Terraces and Vicinity (City Archives M/1697)",
     "traced 22 March 1917 from surveys of c. 1906-10", "Dept of Public Works (Herner tracing)", "25 ft", -3.4,
     "as georeferenced (stitched from photographs)", "read 3.4 ft lower to match M/1698", "pdx-archives-m1697"),
    ("job5174_1910", "Lewis-Wiley Company: Balch's Gulch, north of Thurman Street (Olmsted job 5174 plan 1)", "10 May 1910",
     "Lewis-Wiley Co.", "contours ~5 ft, spot heights", 0.0, "as georeferenced", "matches Olmsted plan 6 within ~2 ft (median)",
     "map-job05174-plan01-north-of-thurman-sheet-b"),
    ("forestry_ext_c1910", "Contours along Forestry Extension, taken from map of Russell & Blythe (Dept of Parks sheet 2)",
     "c. 1909-10", "Dept of Parks, after Russell & Blyth", "contours from Russell & Blyth; pencilled creek marks and stadia shots",
     0.0, "thin plate spline warp", "TPS on street and section GCPs, RMS 7.7 ft (leave-one-out median 13.6 ft); "
     "stadia shots read ~15 ft high and are corrected by -15 ft", "pdx-archives-forestry-extension"),
    ("lw_progress_1911", "Goldsmith Hill Progress Map, Lewis-Wiley Hydraulic Co. (Olmsted job 3740 plan 20)",
     "30 April to 2 July 1911 (dated cut edges and giant stations)", "Lewis-Wiley Hydraulic Co.",
     "spot heights; the cut by date", 0.0,
     "similarity fit on five street-centre intersections at the sheet's lower right (scripts/georef_job3740_plan20.py "
     "in the research project)",
     "residuals under 11 ft; the drawn Cornell Rd and Summit Ct fall on today's within 10-20 ft. The sheet's heights "
     "read about 9 ft below today's ground (median), inside the working and outside it; datum not confirmed, left "
     "uncorrected", "map-job03740-plan20-goldsmith-hill-progress"),
    ("pop1922_s1", "The Port of Portland: Topographic Map of Guild's Lake, sheet 1", "surveyed September 1922",
     "The Port of Portland", "contours and spot heights (1 ft); soundings below the U.S.G.S. zero", 2.45,
     "affine fit on 8 ground points (scripts/transform_pop1922.py in the research project)",
     "21 ft RMS, each point left out lands within 50 ft. Printed on the U.S.G.S. datum: city = U.S.G.S. + 2.45 ft "
     "(NAVD88 = U.S.G.S. + 4.55). Figures inside the 'sea level' area are depths below zero (elev_city negative)",
     "map-pop-topographic-map-of-guilds-lake-sheet"),
    ("pop1922_s2", "The Port of Portland: Topographic Map of Guild's Lake District, sheet 2", "surveyed December 1922",
     "The Port of Portland", "contours and spot heights (1 ft); soundings below the U.S.G.S. zero", 2.45,
     "tied to sheet 1 on 8 common points (affine, 4.5 ft RMS), then sheet 1's ground fit",
     "traced only where sheet 1 has no ground; contours joined to sheet 1's at the seam. Datum and depths as sheet 1. "
     "A 34 ft crest line along the railroad embankment and contours across the river between the sheets were added "
     "by the tracer (flag)", "map-pop-topographic-map-of-guilds-lake-distr"),
]
# ISO 8601 dates for each survey (date, date_to, qualifier); the SURVEYS date column stays as words (date_text)
SURVEY_DATES = {
    "usgs_1896": ("1896", "", ""), "huber_1902": ("1902-08", "", ""), "olmsted_p6_1903": ("1903", "", "circa"),
    "m1698_1906": ("1906-11-30", "", ""), "m1697_westover": ("1906", "1910", "circa"),
    "job5174_1910": ("1910-05-10", "", ""), "forestry_ext_c1910": ("1909", "1910", "circa"),
    "lw_progress_1911": ("1911-04-30", "1911-07-02", ""),
    "pop1922_s1": ("1922-09", "", ""), "pop1922_s2": ("1922-12", "", ""),
}


def layer(path, name):
    m, _, g, d = read(path, layer=name)
    f = dict(zip(m["fields"], d))
    return [(q, {k: v[i] for k, v in f.items()}) for i, q in enumerate(from_wkb(g)) if q is not None]


def num(v):
    try:
        x = float(v)
        return x if np.isfinite(x) else None
    except (TypeError, ValueError):
        return None


def s(v):
    return "" if v is None or (isinstance(v, float) and not np.isfinite(v)) or str(v) in ("None", "nan") else str(v)


def put(rows, name, geom_type):
    if not rows:
        return
    geoms = np.array([to_wkb(r[0]) for r in rows], dtype=object)
    cols = [np.array([r[1].get(k) if r[1].get(k) is not None else (np.nan if k in ("elev_printed", "elev_city") else "")
                      for r in rows], dtype=object if k not in ("elev_printed", "elev_city") else float) for k in FIELDS]
    write(OUT, geoms, cols, fields=FIELDS, layer=name, driver="GPKG", geometry_type=geom_type, crs=CRS,
          append=OUT.exists() and name != "surveys", promote_to_multi=False)
    print(f"{name}: {len(rows)}")


def rec(sid, ep, ec, kind, method, flag="", note="", date=None):
    src = next(x[8] for x in SURVEYS if x[0] == sid)
    d, dt, q = date or SURVEY_DATES[sid]
    return {"survey_id": sid, "date": d, "date_to": dt, "date_qualifier": q, "elev_printed": ep, "elev_city": ec,
            "kind": kind, "method": method, "flag": flag, "source_id": src, "note": note}


def us_date(v):
    """'4/30/1911' -> '1911-04-30' (the user's progress layers write dates as M/D/YYYY)."""
    m = re.match(r"\s*(\d{1,2})/(\d{1,2})/(\d{4})", str(v))
    return f"{m.group(3)}-{int(m.group(1)):02d}-{int(m.group(2)):02d}" if m else ""


def main():
    OUT.parent.mkdir(exist_ok=True)
    if OUT.exists():
        OUT.unlink()
    out = {}
    # USGS 1896 Nubbin rings (user's trace), re-anchored on the knob
    rows = []
    for q, a in layer(TER / "scotch_nubbin_usgs1896.gpkg", "nubbin_usgs_contours_hand"):
        e = num(a["elev"])
        flag = "" if e is None or e >= 350 else "below 350 ft: traced running north along the Willamette Heights slope; placement doubtful after the re-anchoring"
        rows.append((translate(q, 308, 57), rec("usgs_1896", e, e, "contour", "hand", flag)))
    out["usgs_1896_contours"] = (rows, "LineString")
    # Huber & Maxwell 1902
    rows = []
    for q, a in layer(EXPO, "huber_contours_hand"):
        e, k = num(a["elev"]), s(a["kind"])
        kind = {"topo": "contour", "Average H.W.": "high_water", "H.W. 1894": "high_water", "6 FT Level": "level_line"}.get(k, k.lower())
        if not kind and e is not None:                       # lines traced with a height but no kind are contours
            kind = "contour"
        note = {"Average H.W.": "Average high water, given 25 ft", "H.W. 1894": "high water of 1894, given 30 ft",
                "6 FT Level": "'6 ft level' line, height unknown"}.get(k, "")
        rows.append((translate(q, 20, -10), rec("huber_1902", e, e, kind, "hand", s(a["flag"]), note)))
    out["huber_1902_contours"] = (rows, "LineString")
    rows = []
    for q, a in layer(EXPO, "huber_spot_heights"):
        v, k = num(a["value"]), s(a["kind"])
        if k == "bed":
            rows.append((translate(q, 20, -10), rec("huber_1902", v, None if v is None else round(8 - v, 2), "sounding", "hand",
                                                    s(a["note"]) if s(a["note"]) else "", "depth below the 8 ft shore; elev_city = 8 - depth")))
        else:
            rows.append((translate(q, 20, -10), rec("huber_1902", v, v, "spot", "hand", "", s(a["note"]))))
    out["huber_1902_spot_heights"] = (rows, "Point")
    # Olmsted plan 6
    rows = []
    for q, a in layer(EXPO, "p6_contours_joined"):
        e = num(a["elev"])
        method = {"user": "hand", "auto": "auto", "mixed": "mixed"}.get(s(a["status"]), "unknown")
        rows.append((q, rec("olmsted_p6_1903", e, e, "contour", method,
                            "" if method != "unknown" else "elevation not confirmed")))
    out["olmsted_p6_1903_contours"] = (rows, "LineString")
    # M/1698 (hand + Raster Scribe)
    rows = []
    for q, a in layer(EXPO, "m1698_contours_combined"):
        e = num(a["elev"])
        method = {"hand": "hand", "scribe": "raster_scribe"}.get(s(a["source"]), "unknown")
        rows.append((q, rec("m1698_1906", e, None if e is None else round(e - 3.4, 1),
                            "index" if s(a["kind"]) == "index" else "contour", method)))
    out["m1698_1906_contours"] = (rows, "LineString")
    # M/1697 Westover (the user's hand trace)
    rows = []
    for q, a in layer(EXPO, "m1697_contours_hand"):
        e = num(a["elev"])
        rows.append((q, rec("m1697_westover", e, None if e is None else round(e - 3.4, 1), "contour", "hand", s(a["flag"]))))
    out["m1697_westover_contours"] = (rows, "LineString")
    # job 5174
    rows = []
    for q, a in layer(TER / "job5174_gulch_trace.gpkg", "job5174_contours_hand"):
        e = num(a["elev"])
        rows.append((q, rec("job5174_1910", e, e, "contour", "hand", s(a["flag"]),
                            "extrapolated by the tracer to follow the original stream" if s(a["flag"]) == "extrapolated" else "")))
    out["job5174_1910_contours"] = (rows, "LineString")
    rows = [(q, rec("job5174_1910", num(a["elev"]), num(a["elev"]), "spot", "hand", "", s(a["note"])))
            for q, a in layer(TER / "job5174_gulch_trace.gpkg", "job5174_spot_heights_hand")
            if s(a["note"]) != "bridge"]                    # bridge-deck heights are not the gulch: left out
    out["job5174_1910_spot_heights"] = (rows, "Point")
    # forestry extension sheet: creek marks, stadia shots, Russell & Blyth contours
    rows = []
    for q, a in layer(TER / "forestry_creek_spot_heights.gpkg", "forestry_creek_spot_heights"):
        v, fl = num(a["sheet_ft"]), s(a["flag"])
        if fl == "stadia":
            rows.append((q, rec("forestry_ext_c1910", v, None if v is None else round(v - 15, 1), "stadia", "hand",
                                "stadia shots read ~15 ft high (own benchmark); elev_city = printed - 15")))
        else:
            rows.append((q, rec("forestry_ext_c1910", v, v, "creek_mark", "hand", fl, s(a["note"]))))
    out["forestry_ext_c1910_spot_heights"] = (rows, "Point")
    rows = []
    for q, a in layer(TER / "pence_flumes_1906_trace.gpkg", "blyth_topo_trace"):
        e = num(a["elevation"])
        odd = e == 300 and q.length < 500                    # the short 300 ft piece that reads ~12 ft low (the long
                                                             # 300 ft line matches today's ground)
        rows.append((q, rec("forestry_ext_c1910", e, e, "contour", "hand",
                            "reads ~15 ft below today's ground: fill or a misread label" if odd else "",
                            "Russell & Blyth contour")))
    out["forestry_ext_c1910_contours"] = (rows, "LineString")
    # the 1911 progress map (Lewis-Wiley): the user's spot heights, two giant stations and the cut by date
    rows = []
    for q, a in layer(PROGRESS, "points"):
        note = s(a["notes"])
        if note.lower().startswith("giant"):                 # "Giant June 29 1911 Elev 439.5-C28.01"
            m = re.search(r"Giant (\w+) (\d+) (\d{4}) Elev ([\d.]+)", note)
            mo = {"June": 6, "July": 7}.get(m.group(1)) if m else None
            e = float(m.group(4)) if m else num(a["elevation"])
            d = (f"{m.group(3)}-{mo:02d}-{int(m.group(2)):02d}", "", "") if mo else None
            rows.append((q, rec("lw_progress_1911", e, e, "giant", "hand", "datum not confirmed (see surveys.fit)",
                                "a hydraulic giant's station as written on the sheet: " + note, date=d)))
        else:
            e = num(a["elevation"])
            rows.append((q, rec("lw_progress_1911", e, e, "spot", "hand", "datum not confirmed (see surveys.fit)", note)))
    out["lw_progress_1911_spot_heights"] = (rows, "Point")
    rows = []
    areas = sorted(layer(PROGRESS, "cut_areas_by-date"), key=lambda r: us_date(r[1]["notes"]))
    first = us_date(areas[0][1]["notes"]) if areas else ""
    for q, a in areas:
        d = us_date(a["notes"])
        rows.append((q, rec("lw_progress_1911", None, None, "cut_area", "hand", "",
                            "ground worked by this date" if d == first else "ground added since the previous date",
                            date=(d, "", ""))))
    out["lw_progress_1911_cut_areas"] = (rows, "Polygon")
    # the Port of Portland's 1922 sheets (the user's trace on true ground: transform_pop1922.py)
    for sid, fn, lay in (("pop1922_s1", "pop1922_trueground.gpkg", "sheet1"), ("pop1922_s2", "pop1922_trueground_sheet2.gpkg", "sheet2")):
        rows = []
        for q, a in layer(POP / fn, f"{lay}_contours"):
            e, ez, k, nt = num(a["elev"]), num(a["elev_navd88"]), s(a["kind"]), s(a["note"])
            low = nt.lower()
            if "harbor line" in low:
                kind, note = "harbor_line", nt + ": a regulatory line, not a height"
            elif ez is None:                                 # roads, section lines, channel centre: no height
                continue
            elif k == "shoreline" or low in ("shoreline", "water line"):
                kind, note = "shoreline", "water line on the day of the survey"
            else:
                kind, note = "contour", ""
            flag = ("extrapolated by the tracer across the river between the sheets (no survey here)"
                    if low == "extrapolated" else "")
            rows.append((q, rec(sid, e, None if ez is None else round(ez - 2.10, 2), kind, "hand", flag, note)))
        out[f"{sid}_contours"] = (rows, "LineString")
        rows = []
        for q, a in layer(POP / fn, f"{lay}_spot_heights"):
            e, ez, u = num(a["elev"]), num(a["elev_navd88"]), num(a["elev_usgs1922"])
            deep = u is not None and u < 0
            rows.append((q, rec(sid, e, None if ez is None else round(ez - 2.10, 2), "sounding" if deep else "spot", "hand",
                                "", ("depth below the U.S.G.S. zero; " if deep else "") + s(a["note"]).lower())))
        out[f"{sid}_spot_heights"] = (rows, "Point")

    # the index: one footprint per survey (hull of its traced features + 100 ft)
    idx = []
    for sid, title, date, who, interval, corr, pos, fit, src in SURVEYS:
        geoms = [g for k, (rows, _) in out.items() if k.startswith(sid) for g, _ in rows]
        idx.append((union_all(geoms).convex_hull.buffer(100), (sid, title, *SURVEY_DATES[sid], date, who, interval, corr,
                                                               pos, fit, src,
                                                               sum(1 for k, (r, _) in out.items() if k.startswith(sid) for _ in r))))
    ifields = ["survey_id", "title", "date", "date_to", "date_qualifier", "date_text", "surveyor", "interval",
               "datum_correction_ft", "position", "fit", "source_id", "features"]
    write(OUT, np.array([to_wkb(g) for g, _ in idx], dtype=object),
          [np.array([v[i] for _, v in idx], dtype=object if i not in (8, 12) else float) for i in range(len(ifields))],
          fields=ifields, layer="surveys", driver="GPKG", geometry_type="Polygon", crs=CRS)
    print("surveys:", len(idx))
    for name, (rows, gt) in out.items():
        put(rows, name, gt)
    print("wrote", OUT.relative_to(HERE), f"{OUT.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()

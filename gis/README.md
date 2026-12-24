# Historic topography of Guild's Lake and the hills behind it

`historic_topography.gpkg` holds contour lines and spot heights traced from historic surveys of Guild's Lake, the
1905 Lewis and Clark Exposition grounds, and the hills to the south and west (the Scotch Nubbin, Blythswood,
Westover Terraces and Balch Gulch), from 1896 to 1911, before and during the sluicing and filling that reshaped
them, and the Port of Portland's 1922 survey of the lowland (Guild's Lake, Kittredge Lake, Swan Island and the river
bank) just before the Port filled it. They're traced from scans in the archives listed in the [catalogue](../catalog/sources.csv).

Licence: **CC BY 4.0** (see [LICENSE](LICENSE)). Credit: *Guild's Lake Archive, historic topography traces (Anthony
Blackham)*. The scans the lines were traced from belong to their archives; see each survey's `source_id` in the catalogue.

## Coordinate system and heights
- **CRS:** EPSG:2913, NAD83(HARN) / Oregon North, international feet.
- **Heights:** every feature has `elev_printed` (the figure on the sheet) and `elev_city`, the elevation on the
  **City of Portland datum**, which is **NAVD88 minus 2.10 ft** (so a 2019 lidar value minus 2.10 compares directly).
  Corrections made for each survey are listed in the `surveys` layer (`datum_correction_ft`).

## Layers
| Layer | What |
|---|---|
| `surveys` | one footprint per survey (hull of its traced features + 100 ft) with title, date, surveyor, contour interval, datum correction, how it was positioned, fit, catalogue `source_id`, feature count |
| `usgs_1896_contours` | USGS Portland quadrangle, the Scotch Nubbin's 25 ft rings |
| `huber_1902_contours`, `huber_1902_spot_heights` | Huber & Maxwell's survey for the exposition: 1 ft contours, high-water lines, roads and fences, and ~300 lake soundings |
| `olmsted_p6_1903_contours` | Olmsted plan 6, the main grounds at 1 ft |
| `m1698_1906_contours` | City Archives M/1698, Blythswood, 10 ft |
| `m1697_westover_contours` | City Archives M/1697, Westover Terraces, 25 ft |
| `job5174_1910_contours`, `job5174_1910_spot_heights` | Lewis-Wiley Co., Balch Gulch north of Thurman St, May 1910 |
| `forestry_ext_c1910_spot_heights`, `forestry_ext_c1910_contours` | Parks Dept "Contours along Forestry Extension": pencilled creek marks, stadia shots, and Russell & Blyth's contours |
| `lw_progress_1911_spot_heights`, `lw_progress_1911_cut_areas` | Lewis-Wiley Hydraulic Co.'s Goldsmith Hill progress map (Olmsted job 3740 plan 20), spring 1911: spot heights across the working, two hydraulic giants' stations (`kind` = giant, dated 29 Jun and 2 Jul 1911), and the ground cut by 30 Apr, 31 May and 30 Jun 1911 (one polygon per date's addition) |
| `pop1922_s1_contours`, `pop1922_s1_spot_heights` | The Port of Portland, Topographic Map of Guild's Lake, sheet 1 (Sep 1922): the lake bed, its shore and the ground around it, ~2,800 figures, soundings below zero (`kind` = sounding), shorelines and harbor lines |
| `pop1922_s2_contours`, `pop1922_s2_spot_heights` | sheet 2, the district toward Kittredge Lake (Dec 1922): Kittredge Lake, Swan Island and the river bank, traced only where sheet 1 has no ground |

## Fields (all feature layers)
`survey_id`, `date`, `date_to`, `date_qualifier`, `elev_printed`, `elev_city`, `kind`, `method`, `flag`, `source_id`, `note`.

- **Dates** (in both GeoPackages) are ISO 8601: `YYYY`, `YYYY-MM` or `YYYY-MM-DD`. `date_to` closes a span (for a
  survey made over several years, or a feature that stood from one date to another). `date_qualifier` is blank when
  the source dates it, `circa` when the date is approximate, and `current` for modern data (as it is today; `date` is
  when the data was taken). Contours and spot heights take their survey's date; the 1911 progress layers carry the
  date written on the sheet for each area and giant. The `surveys` layer also keeps the date in words (`date_text`).

- **`method`** says how each line was made: `hand` (traced by hand), `raster_scribe` (the QGIS Raster Scribe
  plugin, then checked), `auto` (machine traced), `mixed` (machine pieces joined and edited by hand), `unknown`.
  **M/1698 mixes two methods**: 11 lines traced by hand and 44 with Raster Scribe, from a test of the two.
- **`flag`** marks known problems; blank means none known.

## Survey notes and known problems
- **USGS 1896:** a small summit on a 1:62,500 sheet, generalised by 100-250 ft. Traced on J. C. Olmsted's copy of the
  quadrangle and re-anchored so the knoll sits on today's remnant knob (+308 ft E, +57 ft N of the traced position),
  where its summit, the valley behind it and the 1907 newspaper picture all agree. Rings below 350 ft are flagged.
- **Huber & Maxwell 1902:** shifted +20 ft E, -10 ft N to fit Olmsted plan 6 where they overlap. The lake figures are
  **depths** below a shore at 8 ft (`elev_city` = 8 - depth); a few soundings had their decimal points restored.
  The Average High Water and 1894 high-water lines are given 25 and 30 ft; the "6 ft level" line has no height.
- **M/1698 and M/1697:** both sheets read 3.4 ft above the city datum and are corrected by -3.4 ft.
- **Job 5174:** five contours were extrapolated by the tracer to follow the original stream (flagged).
- **Lewis-Wiley progress map, 1911:** placed by a similarity fit on five street-centre intersections in the city grid
  at the sheet's lower right (residuals under 11 ft); the drawn Cornell Road and Summit Court fall on today's within
  10-20 ft. The heights written on the sheet read about 9 ft below today's ground (median), outside the working as well
  as inside it, which looks like a different datum; it is not confirmed, so `elev_city` = printed and every point is
  flagged. The cut areas are the author's tracing of the sheet's dated edges; the dates are as written on the lines.
- **Forestry extension:** the stadia shots carry their own benchmark and read about 15 ft high against the city
  datum; `elev_city` = printed - 15. One short Russell & Blyth 300 ft piece reads ~12 ft below today's ground (flagged).
- **Port of Portland 1922:** printed on the U.S.G.S. datum, so `elev_city` = printed + 2.45 ft (NAVD88 = printed +
  4.55). Figures inside the sheets' "sea level" area are depths below that zero, so their `elev_city` is negative
  (`kind` = sounding). Sheet 1 is placed by an affine fit on 8 ground points (21 ft RMS); sheet 2 is tied to sheet 1 on
  8 common points (4.5 ft RMS). On sheet 2 the tracer added a 34 ft crest line along the railroad embankment (the grade
  averages 32-34 ft printed) and carried the depth contours across the river where neither sheet was surveyed; those
  river lines are flagged `extrapolated`. Harbor lines (`kind` = harbor_line) are regulatory boundaries with no height.
- Positions are as good as each sheet's georeference: see `fit` in `surveys` (a few feet on the large-scale sheets,
  hundreds of feet on the USGS quadrangle).

## Rebuilding
`python scripts/export_topography.py` regenerates the file from the project's working layers.

# Historic hydrography

`historic_hydrography.gpkg` holds the historic water of Guild's Lake and Balch Creek: Guild's Lake at four dates and its neighbours Kittredge and Doane lakes, the
Willamette at its 1922 water line and the Port of Portland's West Channel cuts, the creek as drawn and as it runs today, Lafe Pence's
flumes and canal, and two floods, each with its date and source. Same licence
and credit (CC BY 4.0), same coordinate system (EPSG:2913) and height datum (City of Portland = NAVD88 - 2.10 ft).

## Layers
| Layer | What |
|---|---|
| `lakes` | Guild's Lake in **1852** (GLO meanders, M/1542, 229 ac), **Aug 1902** (Huber & Maxwell, 8 ft shore, 283 ac) and **1905** (fair time, 18 ft, 364 ac; derived) and **Sep 1922** (Port of Portland sheet 1, 9.35 ft, 83 ac); **Kittredge Lake** (Port of Portland, Dec 1922, 9.35 ft) and **Doane Lake** (county survey G8/15, c. 1906-10) |
| `river` | the Willamette at its water line on the Port of Portland's two 1922 surveys (Sep and Dec 1922, 6.05 ft = 3.6 ft U.S.G.S.): the main channel and the West Channel behind Swan Island, plus a separate strip the tracer carried across between the sheets (flagged **extrapolated**) |
| `streams` | Balch Creek as drawn **c. 1910** (Forestry Extension sheet) and **1896** (USGS), and **today** from the USGS National Hydrography Dataset, split into open channel and the piped section under the fill |
| `sewers` | the Balch Gulch trunk sewer across the lake bed from the City of Portland's storm pipe records: the 1921 54 in monolithic concrete main (part still in service, part abandoned 2016) and the later pipes on its line (1972, 2016, undated), picked out along its path on the Port of Portland's 1924 reclamation map |
| `water_works` | the Pence Company Canal and High Line Flume as **planned** (1906 map); the flumes, ditch, tunnel and intakes drawn on the Forestry Extension sheet (c. 1906-10, including a flume feeding Westover); the 1907 spoil flumes from the Oregonian photograph (**built**); and the top of Lewis-Wiley's bulkhead on Goldsmith Hill from their 1911 progress map |
| `dredging` | the Port of Portland's West Channel as **planned** on 1922 sheet 1: twenty 300 ft cuts, two per 1,000 ft station (0+00 to 98+00), each with the cubic yards written on the sheet (5,398,434 cu yd in all; station 0+00 to 10+00 cut 2 has none written) |
| `floods` | the water at the crest of the **June 1894** flood (traced from the tint of Lewis & Dryden's high water map, M/4197; river included, cut off by the sheet edge) and the City of Portland's **1996** Title 24 flood hazard area (the February 1996 flood composited with the FEMA 100-year floodplain) |

## Fields (all layers)
`name`, `kind` (lake, river, creek, sewer, flume, spoil flume, canal, ditch, tunnel, bulkhead, channel cut, flood), `status` (existing as drawn, built, planned,
abandoned, open or piped today), `date`, `date_to` and `date_qualifier` (ISO 8601, as above), `level_ft_city` (water level, where known), `method` (hand,
derived, modern data), `source` (in words), `source_id` (catalogue id), `flag`, `note`.

## Notes
- **1905 lake** is derived, and is the same shoreline as in the
  [fair reconstruction](https://github.com/anthonyblackham/lewis-clark-1905-model/tree/main/gis): the Huber & Maxwell 1902 ground filled to
  18 ft, the lake level printed on the 1905 Sanborn, less the ground built up for the fair, stopped at the dam on the outlet slough. The level
  is uncertain: Olmsted planned 12 ft, and the Oregon Daily Journal's "eight feet of water" (8 Mar 1907) works out to about 13.
- **Pence canal and flume** are what the 1906 map shows, not what was built (about 26 miles built against 35 claimed).
- **1922 water lines** are the Port's own: 3.6 ft U.S.G.S. for the river and 6.9 ft U.S.G.S. for the creeks and lakes
  on the survey days (city = U.S.G.S. 1922 + 2.45 ft). The lakes stood 3.3 ft above the river behind the fill.
- **West Channel yardage** is as written per cut; the cuts were dredged after the survey. The deeper first cut inside
  them was already dredged by 1922.
- **1996 flood area** is a regulatory composite and reaches further than the 1996 water alone; compare it with 1894
  with that in mind.
- **USGS 1896 creek:** position only; the sheet's contours along it read 40-90 ft low.

## Rebuilding
`python scripts/export_hydrography.py` regenerates the file from the project's working layers, the 1922 trace on true ground
(`pop1922_trueground.gpkg`) and the West Channel yardage table, the NHD extract and the 1996 flood hazard download.

# The 1905 fair

The fairground as map data (buildings, fence, walks, lawns, trees, lamps, statues) lives with the 3D model:
[Lewis & Clark Fair 1905: A GIS Reconstruction](https://github.com/anthonyblackham/lewis-clark-1905-model/tree/main/gis).

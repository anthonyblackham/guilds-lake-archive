r"""Build a survey's finished relief render (the hero image on its topography card) in one go, with the settings
chosen for it:

    python scripts/figures/relief_make.py <survey_id>

Runs relief_prep.py, renders the sheet in Blender twice (relief, and flat with the same light when the sheet fades
its relief at the edge), then relief_finish.py for the border. Writes topography/renders/<id>-relief.png (lossless
master) and -relief.jpg (web copy); build_pages.py shows them on the card with CAPTION.
Blender: set BLENDER or install 5.2 in the default place.
"""
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[2]
FIG = HERE / "scripts" / "figures"
BLENDER = os.environ.get("BLENDER", r"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe")

SETTINGS = {   # survey: relief_render.py options (heights x, sun, water ...), as chosen sheet by sheet
    "huber_1902": ["--vex", "5", "--sun-alt", "30", "--water", "1"],
    "pop1922": ["--vex", "5", "--sun-alt", "30", "--water", "1", "--water-min", "0.4", "--water-max", "0.85", "--width", "3600"],
    "usgs_1896": ["--vex", "3", "--sun-alt", "30", "--width", "2600"],
    "olmsted_p6_1903": ["--vex", "3", "--sun-alt", "30", "--width", "3600"],
    "m1698_1906": ["--vex", "2", "--sun-alt", "35", "--width", "3600"],
    "m1697_westover": ["--vex", "1.8", "--sun-alt", "35", "--width", "3600"],
    "job5174_1910": ["--vex", "2", "--sun-alt", "32", "--width", "3000"],
    "forestry_ext_c1910": ["--vex", "1", "--sun-alt", "30", "--width", "3600"],
}
LABEL = {      # for sheets that point out one feature (relief_prep MARK): label text ("title|subtitle"), where (its left edge, middle), and "0" for no leader line
    "usgs_1896": ("Scotch Nubbin|~425 ft in 1896, site of Lafe Pence's sluicing operation in 1906", "0.04,0.645", "0"),
}
BORDER = {     # border colour (R,G,B) where the default pale blue-white doesn't suit the paper
    "m1698_1906": "72,58,40",
    "forestry_ext_c1910": "72,58,40",
}
CAPTION = {    # read by build_pages.py
    "pop1922": "The Port of Portland's two 1922 sheets in relief: Guild's Lake, Kittredge Lake and Swan Island the "
               "year before the Port filled the bottomland to +32 ft, raised from the traced contours and soundings "
               "(heights x5). The river and the lakes stand at their water lines on the survey days, tinted by depth: "
               "the darkest blue is the dredged West Channel and the rectangle cut beside it. The strip of river "
               "between the sheets was never surveyed; its depths are extended by the tracer.",
    "forestry_ext_c1910": "The sheet in relief: the hills either side of Balch Canyon, from the Russell & Blyth "
                          "contours copied onto the Forestry Extension sheet and its spot heights in the canyon; Macleay Park "
                          "(lower left), where the ground is little changed, from the 2019 lidar (true heights).",
    "job5174_1910": "The sheet in relief: Balch Gulch north of Thurman Street in 1910, its walls and the flats "
                    "below raised from the traced contours and spot heights (heights x2).",
    "m1697_westover": "The sheet in relief: the hill under Westover Terraces before it was sluiced away, raised from "
                      "the contours traced off this 1917 copy of the 1906-10 survey (heights x1.8).",
    "m1698_1906": "The sheet in relief: the spurs and ravines of Blytheswood Park below Cornell Road raised from the "
                  "traced contours (heights x2).",
    "olmsted_p6_1903": "The sheet in relief: the hill above Thurman Street, Balch Gulch and the bluff along St. Helens "
                       "Road raised from the traced contours (heights x3).",
    "usgs_1896": "Olmsted's copy of the 1896 USGS map, the only drawing of the Scotch Nubbin before it was sluiced "
                 "away: its summit rings raised and circled in red (heights x3).",
    "huber_1902": "The sheet in relief: Guild's Lake in 1902 at its 8 ft shore, the peninsula and the hill above "
                  "Thurman Street raised from the traced contours (heights x5).",
}


def run(*cmd):
    print(">", " ".join(str(c) for c in cmd))
    subprocess.run([str(c) for c in cmd], check=True)


def make(sid):
    py = [sys.executable, "-P", "-E"]
    run(*py, FIG / "relief_prep.py", sid)
    build = HERE / "build" / "relief" / sid
    out = HERE / "topography" / "renders" / f"{sid}-relief.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    relief, flat = build / "render.png", build / "render_flat.png"
    opts = SETTINGS.get(sid, [])
    run(BLENDER, "-b", "-P", FIG / "relief_render.py", "--", sid, *opts, "--out", relief)
    finish = [*py, FIG / "relief_finish.py", relief, out]
    if (build / "fade.png").exists():
        run(BLENDER, "-b", "-P", FIG / "relief_render.py", "--", sid, *opts, "--flat", "1", "--out", flat)
        finish += [f"--flat={flat}", f"--fade={build / 'fade.png'}"]
    if sid in BORDER:
        finish += [f"--colour={BORDER[sid]}"]
    if sid in LABEL:
        text, at, *leader = LABEL[sid]
        finish += [f"--mark={build / 'relief.json'}", f"--label={text}", f"--label-at={at}",
                   f"--leader={leader[0] if leader else '1'}"]
    run(*finish)


if __name__ == "__main__":
    for s in sys.argv[1:]:
        make(s)

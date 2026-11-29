r"""Scan and photograph figures for the Westover story (every chapter).

    python scripts/figures/westover_scans.py

Each figure is a crop of a scan saved in the research project (lewis-clark-1905/sources, read only), shown as printed:
cropped to the picture, not retouched. Crops are fractions of the source (x0, x1, y0, y1).

  ch1-partners       W. H. Lewis (Sunday Oregonian, 6 Oct 1912, p. 17, ad portrait) beside Charles S. Wiley (Oregon
                     Daily Journal, 14 Jul 1910, p. 10, the drowning report)
  ch1-tracts-1909    the Oregonian's sketch of the tracts bought (Sunday Oregonian, 21 Nov 1909, s4 p7)
  ch2-trestle-1910   the trestle under construction (Oregon Sunday Journal, 20 Feb 1910, p. 18)
  ch2-flume-1910     "Portland's First Regrade Work Will Continue Three Years" (Oregon Sunday Journal, 31 Jul 1910, p. 29)
  ch2-forestry-trestle  the Forestry Building with the Lewis-Wiley trestle behind it (Angelus Studio, UO PH037 b044 23369)
  ch2-cutting-1910   "Cutting away Goldsmith Hill to fill Guild's Lake" (Sunday Oregonian, 11 Sep 1910, s7 p6)
  ch3-realty-board   the Portland Realty Board at the cut face, Apr 1911 (Angelus Studio, UO PH037 df71zw770)
  ch3-steeple        "Steeple of earth left for time by streams at Westover Terrace" (Sunday Oregonian, 14 May 1911, s2 p6)
  ch3-progress-map   Goldsmith Hill Progress Map, Lewis-Wiley Hydraulic Co., 1911 (Olmsted job 3740 plan 20)
  ch3-plan-1911      Westover Terrace Revised Preliminary Plan, 28 Jul 1911 (Olmsted job 3740 plan 22)
  ch3-ad-1912        "An Open Statement About Westover Terraces" (Sunday Oregonian, 22 Sep 1912, p. 15)
  ch4-giant-1914     "Hydraulic giant at work, Goldsmith Hill", with Wiley's portrait (Sunday Oregonian, 13 Sep 1914, s4 p8)
  ch5-kings-heights-1921  "Westover Terraces from Kings Heights", 17 Nov 1921 (Angelus Studio, UO PH037 b213 08109)
  ch5-fairfax-1921   "Westover Terraces, south from Fairfax Terrace", 17 Nov 1921 (Angelus Studio, UO PH037 b220 08104)
"""
import cv2
import numpy as np

import figstyle as S

OUT = S.HERE / "stories" / "westover" / "figures"
SRC = S.PROJECT / "sources"
NEWS = SRC / "newspapers"

CROPS = {
    "ch1-tracts-1909": (NEWS / "sunday-oregonian_1909-11-21_s4-p7_lewis-wiley-tracts-goldsmith-cottle-scott-drawing.jpg", (0, 1, 0, 0.79)),
    "ch2-trestle-1910": (NEWS / "oregon-sunday-journal_1910-02-20_p18_flume-goldsmith-hill-to-guilds-lake_photo.jpg", (0.11, 0.89, 0.0, 0.775)),
    "ch2-flume-1910": (NEWS / "oregon-sunday-journal_1910-07-31_p29_goldsmith-hill-regrade-flume_photos.jpg", (0, 1, 0, 0.915)),
    "ch2-forestry-trestle": (SRC / "uo" / "PH037" / "ph037_b044_23369_forestry-building-lewis-wiley-flume-trestle.jpg", (0, 1, 0, 1)),
    "ch2-cutting-1910": (NEWS / "sunday-oregonian_1910-09-11_s7-p6_cutting-away-goldsmith-hill_photos.jpg", (0, 1, 0, 1)),
    "ch3-realty-board": (SRC / "uo" / "PH037" / "ph037_df71zw770_westover-giant-group-visit.jpg", (0, 1, 0, 1)),
    "ch3-steeple": (NEWS / "sunday-oregonian_1911-05-14_s2-p6_steeple-of-earth-westover_photo.jpg", (0.02, 0.98, 0.04, 0.70)),
    "ch3-progress-map": (SRC / "olmsted-nhs" / "job03740_plan20_goldsmith-hill-progress-map-lewis-wiley-1911.jpg", (0.36, 0.99, 0.02, 0.76)),
    "ch3-plan-1911": (SRC / "olmsted-nhs" / "job03740_plan22_westover-terrace-revised-preliminary-plan-1911.jpg", (0, 1, 0, 1)),
    "ch3-ad-1912": (NEWS / "sunday-oregonian_1912-09-22_p15_open-statement-westover-terraces-second-section-ad.jpg", (0, 1, 0, 1)),
    "ch4-giant-1914": (NEWS / "sunday-oregonian_1914-09-13_s4-p8_hydraulic-giant-at-work_photo.jpg", (0, 1, 0, 1)),
    "ch5-kings-heights-1921": (SRC / "uo" / "PH037" / "ph037_b213_08109_print_westover-from-kings-heights-1921-11-17.jpg", (0.06, 0.99, 0.02, 0.97)),
    "ch5-fairfax-1921": (SRC / "uo" / "PH037" / "ph037_b220_08104_print_westover-south-from-fairfax-1921-11-17.jpg", (0.02, 0.98, 0.01, 0.80)),
}


def read(p):
    a = cv2.imdecode(np.fromfile(str(p), np.uint8), cv2.IMREAD_COLOR)
    assert a is not None, p
    return a


def fit(a, width):
    h, w = a.shape[:2]
    if w == width:
        return a
    return cv2.resize(a, (width, round(h * width / w)), interpolation=cv2.INTER_AREA if w > width else cv2.INTER_CUBIC)


def write(name, a):
    OUT.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(OUT / f"{name}.jpg"), a, [cv2.IMWRITE_JPEG_QUALITY, 88])
    print("wrote", name, a.shape[1], "x", a.shape[0])


def main():
    cv2.setNumThreads(4)
    for name, (p, (x0, x1, y0, y1)) in CROPS.items():
        a = read(p)
        h, w = a.shape[:2]
        a = a[int(h * y0):int(h * y1), int(w * x0):int(w * x1)]
        write(name, fit(a, min(S.WIDTH_PX, a.shape[1]) if a.shape[1] < 900 else S.WIDTH_PX))
    # the partners, side by side at one height, on the figure ground
    lew = read(NEWS / "sunday-oregonian_1912-10-06_p17_will-my-dream-come-true-lewis-westover-wh-lewis_portrait.jpg")
    wil = read(NEWS / "oregon-journal_1910-07-14_p10_charles-s-wiley_portrait.jpg")
    wil = wil[int(wil.shape[0] * 0.21):, :]               # below the headline
    H = 640
    lew, wil = [cv2.resize(x, (round(x.shape[1] * H / x.shape[0]), H), interpolation=cv2.INTER_CUBIC) for x in (lew, wil)]
    gap = np.full((H, 28, 3), (228, 239, 244), np.uint8)  # PAPER #f4efe4 in BGR
    write("ch1-partners", np.hstack([lew, gap, wil]))


if __name__ == "__main__":
    main()

r"""Scan, clipping and photograph figures for the story "Filling Guild's Lake".

    python -E scripts/figures/fill_scans.py

Shown as printed: cropped to the picture, not retouched. Newspaper pages are cropped from the Historic Oregon
Newspapers PDFs (page units = PDF points) and rendered at 200 dpi.

  ch1-sewer-1922     the Balch Gulch trunk sewer laid across the drained lake bed, looking north (City of Portland
                     Archives A2001-008.05, 1922)
  ch3-terminal-1922  "Business Club Heads Inspect Port": the dredge Columbia, the new roundhouse and teams grading for
                     track on the Guild's Lake fill (Oregon Sunday Journal, 2 Jul 1922, p 4)
  ch3-record-1922    "Dredger Makes World's Record" (Oregon Sunday Journal, 7 May 1922, p 22)
  ch4-survey-1922    The Port of Portland's Topographic Map of Guild's Lake, surveyed September 1922 (sheet 1)
"""
import cv2
import numpy as np
import pymupdf
from PIL import Image

import figstyle as S

OUT = S.HERE / "stories" / "fill" / "figures"
NEWS = S.PROJECT / "sources" / "newspapers"
Image.MAX_IMAGE_PIXELS = None


def save(name, im, width=S.WIDTH_PX):
    OUT.mkdir(parents=True, exist_ok=True)
    if im.width != width:
        im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    im.convert("RGB").save(OUT / f"{name}.jpg", quality=88)
    print("wrote", name, im.size)


def page_crop(pdf, rect, dpi=200):
    p = pymupdf.open(NEWS / pdf)[0]
    pix = p.get_pixmap(clip=pymupdf.Rect(*rect) & p.rect, dpi=dpi)
    return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)


def main():
    save("ch1-sewer-1922", Image.open(S.PROJECT / "sources" / "portland-archives" / "balch-gulch-sewer" /
                                      "A2001-008.05_looking-n-across-guilds-lake-from-owi-roadway.jpg"))
    save("ch3-terminal-1922", page_crop("oregon-sunday-journal_1922-07-02_p4_guilds-lake-terminal-fill-completed-photos.pdf",
                                        (240, 95, 778, 995)), 1200)
    save("ch3-record-1922", page_crop("oregon-sunday-journal_1922-05-07_p22_dredger-makes-worlds-record.pdf",
                                      (785, 22, 982, 615), 260), 760)
    im = Image.open(S.PROJECT / "qgis" / "georeference" / "PoP_guilds-lake-topo-sheet1-1922.jpg")
    save("ch4-survey-1922", im)


if __name__ == "__main__":
    main()

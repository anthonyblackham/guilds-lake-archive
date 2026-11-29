r"""Figure for the airship story: the 26 Sep 1905 route over today's city.

    python -P -E scripts/figures/airship_route.py

Writes stories/airship/figures/ch3-route-today.jpg. Base: Portland Maps Summer 2025 aerial tiles (cached in build/tiles),
shaded with the 2019 lidar hillshade (portland-base/terrain/today_navd88.tif), as stories/FIGURES.md asks for a
"today" map. Route and landmarks: the engine's route layer (model/data, from sanborn-modeling/build_airship_route.py),
smoothed the same way the 3D flight smooths it. Solid legs are drawn from the sketch's named landmarks; dashed legs
are drawn only where a leg is still a guess (none since the 27 Sep 1905 Oregonian article).
"""
import io
import json
import math
import urllib.request

import cv2
import numpy as np
from PIL import Image
from pyproj import Transformer

import figstyle as S

BASE = S.HERE.parent / "portland-base"
OUT = S.HERE / "stories" / "airship" / "figures"
TILES = S.HERE / "build" / "tiles" / "summer_2025"
SERVICE = "https://www.portlandmaps.com/arcgis/rest/services/Public/Aerial_Photos_Summer_2025/MapServer/tile/{z}/{y}/{x}"
Z = 16
X0, X1, Y0, Y1 = 7633000, 7647900, 681300, 692300
CELL = 6.0


def tile(z, x, y):
    p = TILES / str(z) / f"{y}_{x}.jpg"
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(SERVICE.format(z=z, x=x, y=y), headers={"User-Agent": "story-figures"})
        p.write_bytes(urllib.request.urlopen(req, timeout=30).read())
    return np.asarray(Image.open(io.BytesIO(p.read_bytes())).convert("RGB"))


def aerial(gx, gy):
    to_m = Transformer.from_crs(2913, 3857, always_xy=True)
    mx, my = to_m.transform(gx, gy)
    R = 20037508.342789244
    n = 2 ** Z
    px = (mx + R) / (2 * R) * n * 256          # global pixel coords at zoom Z
    py = (R - my) / (2 * R) * n * 256
    tx0, tx1 = int(px.min() // 256), int(px.max() // 256)
    ty0, ty1 = int(py.min() // 256), int(py.max() // 256)
    mosaic = np.zeros(((ty1 - ty0 + 1) * 256, (tx1 - tx0 + 1) * 256, 3), np.uint8)
    for ty in range(ty0, ty1 + 1):
        for tx in range(tx0, tx1 + 1):
            mosaic[(ty - ty0) * 256:(ty - ty0 + 1) * 256, (tx - tx0) * 256:(tx - tx0 + 1) * 256] = tile(Z, tx, ty)
    return cv2.remap(mosaic, (px - tx0 * 256).astype(np.float32), (py - ty0 * 256).astype(np.float32), cv2.INTER_LINEAR)


def hillshade(gx, gy):
    a = cv2.imread(str(BASE / "terrain" / "today_navd88.tif"), cv2.IMREAD_UNCHANGED).astype(np.float32)
    w = [float(v) for v in (BASE / "terrain" / "today_navd88.tfw").read_text().split()]
    z = cv2.remap(a, ((gx - w[4]) / w[0]).astype(np.float32), ((gy - w[5]) / w[3]).astype(np.float32), cv2.INTER_LINEAR)
    gy_, gx_ = np.gradient(z, CELL)
    slope = np.arctan(np.hypot(gx_, gy_) * 1.6)
    aspect = np.arctan2(-gx_, gy_)
    az, alt = math.radians(315), math.radians(40)
    return np.clip(math.sin(alt) * np.cos(slope) + math.cos(alt) * np.sin(slope) * np.cos(az - aspect), 0, 1)


def chaikin(pts, n=3):
    p = np.asarray(pts, float)
    for _ in range(n):
        q = [p[0]]
        for a, b in zip(p[:-1], p[1:]):
            q += [0.75 * a + 0.25 * b, 0.25 * a + 0.75 * b]
        q.append(p[-1])
        p = np.array(q)
    return p


def main():
    gx, gy = np.meshgrid(np.arange(X0, X1, CELL), np.arange(Y1, Y0, -CELL))
    photo = aerial(gx, gy).astype(np.float32) / 255
    photo = photo * 0.8 + 0.2 * photo.mean(-1, keepdims=True)
    shade = hillshade(gx, gy)
    base = np.clip(0.7 * photo * (0.3 + 0.9 * shade)[..., None] + 0.3 * np.clip(0.2 + 0.8 * shade, 0, 1)[..., None], 0, 1)

    man = json.load(open(S.HERE / "model" / "data" / "manifest.json", encoding="utf-8"))
    route = json.load(open(S.HERE / "model" / "data" / man["layers"]["route"]["file"], encoding="utf-8"))

    import matplotlib.patheffects as pe
    fig = S.figure((Y1 - Y0) / (X1 - X0))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.imshow(base, extent=(X0, X1, Y0, Y1), interpolation="bilinear")
    ax.set_xlim(X0, X1); ax.set_ylim(Y0, Y1); ax.set_aspect("equal"); ax.axis("off")
    halo = [pe.withStroke(linewidth=4.2, foreground=S.INK)]

    for leg in route["legs"]:
        p = chaikin(leg["points"]) if len(leg["points"]) > 2 else np.asarray(leg["points"], float)
        low = leg["confidence"] == "low"
        ax.plot(p[:, 0], p[:, 1], color="white", lw=2.2, ls=(0, (5, 3)) if low else "-", path_effects=halo,
                solid_capstyle="round", dash_capstyle="round")

    def lab(x, y, text, ha="left", weight="normal", style="normal", size=8.5, color=S.INK):
        ax.text(x, y, text, ha=ha, va="center", fontsize=size, color=color, fontweight=weight, fontstyle=style,
                bbox=dict(boxstyle="round,pad=0.25", fc=S.PAPER, ec="none", alpha=0.88))

    L = {m["key"]: m["xy"] for m in route["landmarks"]}
    for k in ("launch", "chamber", "oregonian", "post_office"):
        ax.plot(*L[k], marker="o", ms=6.5, color="white", mec=S.INK, mew=1.4, zorder=5)
    lab(L["launch"][0] - 500, L["launch"][1] + 420, "Aeronautic Concourse, the Exposition\nup 11:18 a.m., back 12:13 p.m.", weight="bold")
    lab(7640300, 683950, "home up Washington St", ha="center", size=8)
    lab(7638550, 684350, "then a diagonal\nfrom NW 23rd", ha="right", size=8)
    lab(7641400, 687300, "out \"in almost a direct line\"", size=8)
    lab(L["chamber"][0] + 200, L["chamber"][1] - 60, "Chamber of\nCommerce roof\ndown 11:22\nup 11:44", weight="bold")
    lab(L["oregonian"][0] - 260, L["oregonian"][1] + 250, "Oregonian tower\nmessage dropped 11:48", ha="right", weight="bold")
    lab(L["post_office"][0] - 200, L["post_office"][1] - 260, "Post Office", ha="right")
    lab(7636900, 691500, "Guild's Lake (filled)", style="italic", color=S.MUTED)
    lab(7642900, 688100, "Willamette River", style="italic", color=S.MUTED)
    lab(X0 + 180, Y0 + 260, "course from the Morning Oregonian, 27 Sep 1905, and Harry Murphy's drawing",
        size=7.2, color=S.MUTED)
    lab(X1 - 180, Y0 + 260, "2025 aerial (City of Portland) on 2019 lidar (DOGAMI)", ha="right", size=7.2, color=S.MUTED)

    ax.add_patch(__import__("matplotlib.patches", fromlist=["x"]).FancyBboxPatch(
        (X1 - 640, Y1 - 1050), 480, 900, boxstyle="round,pad=20", fc=S.PAPER, ec="none", alpha=0.85))
    S.north_arrow(ax, (X1 - 400 - X0) / (X1 - X0), 0.955, 0.065)
    ax.add_patch(__import__("matplotlib.patches", fromlist=["x"]).FancyBboxPatch(
        (X0 + 140, Y0 + 520), 2350, 500, boxstyle="round,pad=20", fc=S.PAPER, ec="none", alpha=0.85))
    S.scale_bar(ax, X0 + 300, Y0 + 600, 2000, "2,000 ft")
    S.save(fig, OUT / "ch3-route-today.jpg")


if __name__ == "__main__":
    main()

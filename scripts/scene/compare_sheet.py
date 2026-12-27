"""Real pictures beside the walk-through from the same spot. Writes results/walk_compare.jpg and results/walk_views.jpg.

Needs: node scripts/scene/browser.mjs shots prelinger_006297+bare prelinger_007100+bare north_1902+bare+hide=mutual west_side portrait \\
       hecht_1905 eye_crowd eye_walk eye_island eye_shops eye_road eye_ferry
"""
import json
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
CAMS = {c["name"]: c for k in ("photos", "film") for c in json.loads((ROOT / "build/scene/cameras.json").read_text())[k]}


def pair(name: str, h: int, crop=(0, 0, 1, 1), title: str = "", version: str = "") -> np.ndarray:
    x0, y0, x1, y1 = crop
    out = []
    for i, im in enumerate((cv2.imread(str(ROOT / CAMS[name]["image"])), cv2.imread(str(ROOT / f"build/renders/web_{name}{version}.png")))):
        if i == 0:
            im = cv2.cvtColor(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)
        else:                                                             # the browser window is a little wider or taller than the picture
            W, H = CAMS[name]["size"]
            k = min(im.shape[1] / W, im.shape[0] / H)
            a, b = round((im.shape[1] - W * k) / 2), round((im.shape[0] - H * k) / 2)
            im = im[b:im.shape[0] - b, a:im.shape[1] - a]
        ih, iw = im.shape[:2]
        im = im[int(y0 * ih):int(y1 * ih), int(x0 * iw):int(x1 * iw)]
        im = cv2.resize(im, (round(im.shape[1] * h / im.shape[0]), h), interpolation=cv2.INTER_AREA if im.shape[0] > h else cv2.INTER_CUBIC)
        text = title if i == 0 else "Walk-through, same spot"
        (tw, _), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, .7, 1)
        cv2.rectangle(im, (0, h - 40), (tw + 24, h), (0, 0, 0), -1)
        cv2.putText(im, text, (12, h - 13), cv2.FONT_HERSHEY_SIMPLEX, .7, (255, 255, 255), 1, cv2.LINE_AA)
        out.append(im)
    out[1] = cv2.resize(out[1], (out[0].shape[1], h))
    return np.hstack([out[0], np.full((h, 6, 3), 255, np.uint8), out[1]])


def fit(rows: list, w: int) -> np.ndarray:
    return np.vstack([cv2.copyMakeBorder(cv2.resize(r, (w, round(r.shape[0] * w / r.shape[1])), interpolation=cv2.INTER_AREA), 0, 8, 0, 0, cv2.BORDER_CONSTANT, value=(255, 255, 255)) for r in rows])


if __name__ == "__main__":
    call = np.hstack([pair("portrait", 900, (.30, .12, .68, .68), "Photograph, 1900"), np.full((900, 14, 3), 255, np.uint8), pair("west_side", 900, (.52, .05, .98, .62), "Photograph, 1900")])
    cv2.imwrite(str(ROOT / "results/walk_compare.jpg"), fit([
        pair("prelinger_006297", 900, title="Film, April 1906", version="_bare"), pair("prelinger_007100", 900, title="Film, April 1906", version="_bare"),
        pair("north_1902", 900, title="Photograph, 1902. The Monadnock and the Mutual Bank were built later; the Bank is hidden here", version="_bare_hide"), call], 2000), [cv2.IMWRITE_JPEG_QUALITY, 86])
    # the library asks for permission before its scan is reused, so this one stays out of results/
    cv2.imwrite(str(ROOT / "build/renders/compare_hecht_1905.jpg"), pair("hecht_1905", 1100, title="Photograph by T. E. Hecht, March 1905. People and vehicles in the model are invented"))
    e = [cv2.imread(str(ROOT / f"build/renders/web_eye_{n}.png")) for n in ("crowd", "walk", "island", "shops", "road", "ferry")]
    cv2.imwrite(str(ROOT / "results/walk_views.jpg"), fit([np.hstack(e[i:i + 2]) for i in (0, 2, 4)], 2000), [cv2.IMWRITE_JPEG_QUALITY, 86])

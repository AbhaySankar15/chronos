"""Put renders next to the pictures they imitate. usage: side_by_side.py OUT HEIGHT NAME [NAME...]  or NAME:x0,y0,x1,y1 (fractions)"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    out, height = sys.argv[1], int(sys.argv[2])
    cams = json.loads((ROOT / "build/scene/cameras.json").read_text())
    allc = {c["name"]: c for c in cams["photos"] + cams["film"]}
    row = []
    for a in sys.argv[3:]:
        n, _, crop = a.partition(":")
        x0, y0, x1, y1 = map(float, crop.split(",")) if crop else (0, 0, 1, 1)
        for p in (ROOT / allc[n]["image"], ROOT / f"build/renders/{n}.png"):
            g = cv2.imread(str(p), 0)
            h, w = g.shape
            g = g[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)]
            row.append(cv2.resize(g, (round(g.shape[1] * height / g.shape[0]), height), interpolation=cv2.INTER_AREA if g.shape[0] > height else cv2.INTER_CUBIC))
            row.append(np.full((height, 8), 255, np.uint8))
    cv2.imwrite(out, np.hstack(row[:-1]), [cv2.IMWRITE_JPEG_QUALITY, 92])


if __name__ == "__main__":
    main()

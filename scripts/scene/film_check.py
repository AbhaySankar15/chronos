"""How far is the modelled entrance from where the film shows it? Slides each render over its film frame to find the best match.

Needs renders of the frames in package.CHECK:   node scripts/scene/browser.mjs shots $(python scripts/scene/film_check.py names)
Writes results/walk_film_check.json.
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np
import yaml
from package import CHECK

ROOT = Path(__file__).resolve().parents[2]
SEARCH = 1.6                                           # metres either way at the building


def edges(g: np.ndarray, s: float) -> tuple[np.ndarray, np.ndarray]:
    g = cv2.GaussianBlur(g.astype(np.float32), (0, 0), s)
    x, y = cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1)
    m = np.hypot(x, y)
    k = m / (m + np.median(m) + 1e-3)                   # keep strong edges, ignore how bright they are
    return x / (m + 1e-6) * k, y / (m + 1e-6) * k


def main() -> None:
    cams = {c["name"]: c for c in json.loads((ROOT / "build/scene/cameras.json").read_text())["film"]}
    call = yaml.safe_load((ROOT / "data/measurements/facades/call.yaml").read_text())
    xc, y0 = call["west_end_station_m"] + call["width_ft"] * .3048 / 2, -18.5
    rows = []
    for n in CHECK:
        c = cams[n]
        R, C = np.array(c["R"]), np.array(c["centre"])
        def px(p, R=R, C=C, c=c):
            q = R @ (np.asarray(p, float) - C)
            return q[:2] / q[2] * c["focal"] + c["pp"], q[2]
        # the entrance: 6 m either side of its centre, from above the crowd to the lamps
        P = np.array([px((xc + a, y0 + b, z))[0] for a in (-6.2, 6.2) for b in (0, 2.4) for z in (3.0, 15.5)])
        d = px((xc, y0 + 1, 7))[1]
        W, H = c["size"]
        lo, hi = np.maximum(P.min(0), 4).astype(int), np.minimum(P.max(0), [W - (150 if "pre" in n else 6), H - 4]).astype(int)
        film = cv2.imread(str(ROOT / c["image"]), 0)
        ren = cv2.resize(cv2.imread(str(ROOT / f"build/renders/web_{n}_bare.png"), 0), (W, H), interpolation=cv2.INTER_AREA)
        m = c["focal"] / d                              # pixels per metre at the entrance
        r = int(SEARCH * m)
        s = max(1.2, m * .035)
        fx, fy = edges(film, s)
        gx, gy = edges(ren, s)
        x0, y0p, x1, y1 = *lo, *hi
        x0, y0p, x1, y1 = max(x0, r), max(y0p, r), min(x1, W - r), min(y1, H - r)
        if x1 - x0 < 3 * m or y1 - y0p < 3 * m:
            print(f"{n}: entrance is out of the picture")
            continue
        score = sum(cv2.matchTemplate(f[y0p - r:y1 + r, x0 - r:x1 + r], g[y0p:y1, x0:x1], cv2.TM_CCORR) for f, g in ((fx, gx), (fy, gy)))
        norm = np.sqrt((gx[y0p:y1, x0:x1] ** 2 + gy[y0p:y1, x0:x1] ** 2).sum() * (fx[y0p:y1, x0:x1] ** 2 + fy[y0p:y1, x0:x1] ** 2).sum())
        v, u = np.unravel_index(np.argmax(score), score.shape)
        far = score.copy()
        far[max(0, v - int(.5 * m)):v + int(.5 * m) + 1, max(0, u - int(.5 * m)):u + int(.5 * m) + 1] = -1
        rows.append({"frame": n, "distance_m": round(d, 1), "right_m": round((u - r) / m, 2), "up_m": round((r - v) / m, 2), "right_px": int(u - r), "match": round(float(score.max() / norm), 3), "next_best": round(float(far.max() / norm), 3)})
        print(rows[-1])
    good = [q for q in rows if q["match"] > 1.1 * q["next_best"]]
    out = {"what": "Shift of the film's entrance relative to the model, by sliding edge pictures", "frames": rows, "clear_matches": len(good),
               "median_right_m": float(np.median([q["right_m"] for q in good])) if good else None, "median_up_m": float(np.median([q["up_m"] for q in good])) if good else None}
    (ROOT / "results/walk_film_check.json").write_text(json.dumps(out, indent=1))
    print({k: v for k, v in out.items() if k != "frames"})


if __name__ == "__main__":
    if sys.argv[1:] == ["names"]:
        print(*(f"{c}+bare" for c in CHECK))
    else:
        main()

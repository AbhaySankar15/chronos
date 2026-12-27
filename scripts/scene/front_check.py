"""How far is each modelled front from where the film shows it?

Flattens film frames and the renders from the same cameras onto each front's wall, then slides one over the other. Several
frames vote together. Only frames that were never used for measuring are allowed. The film frame is also flattened onto
walls a little nearer and farther, because a wall drawn in the wrong plane looks like a wall shifted along the street.

This test turned out to be weak: given the wrong piece of street on purpose, it still calls about one match in ten clear.
film_fronts.py compares in the picture itself and separates right from wrong places far better.

Needs renders of the frames in package.CHECK:   node scripts/scene/browser.mjs shots $(python scripts/scene/film_check.py names)
usage: front_check.py [folder for pictures]        writes results/walk_front_check.json
"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import cache
from pathlib import Path

import cv2
import numpy as np
import yaml
from film_check import edges
from package import CHECK

ROOT = Path(__file__).resolve().parents[2]
PX = 10                                                # picture points per metre on the flattened wall
ALONG, UP = 8.0, 1.5                                   # how far to search, in metres
WRONG = [-30.0, -20.0, 20.0, 30.0]                     # metres: the model is taken from the wrong place, to see how often the test is fooled
BACK = [-.8, -.4, 0.0, .4, .8]                         # wall planes to try, metres further from the street's centre


@cache
def setting() -> tuple[list, dict, np.ndarray]:
    """Check cameras, walls {id: (name, x0, x1, y, top)}, and the ground line."""
    cams = json.loads((ROOT / "build/scene/cameras.json").read_text())["film"]
    film = [c for c in cams if c["name"] in CHECK and c["name"].startswith("pre")]
    used = json.loads((ROOT / "data/measurements/frames_used.json").read_text())["prelinger"]
    if {int(c["name"][-6:]) for c in film} & set(used):
        raise SystemExit("a check frame was used for measuring")
    st, call, fronts = (yaml.safe_load((ROOT / f"data/measurements/{f}.yaml").read_text()) for f in ("street", "facades/call", "facades/fronts"))
    fronts.pop("defaults")
    x = call["west_end_station_m"]
    walls = {"call": ("Call Building", x, x + call["width_ft"] * .3048, -18.5 - call["set_back_m"], 36.0)}
    for k, b in fronts.items():
        e = np.array(b["faces"]["market"]["edge"], float)
        y = st["north_line_m"] if e[0, 1] > 0 else e[0, 1]
        walls[k] = (b["name"], *sorted(e[:, 0]), y, min(b["height"], 46.0) + 1.0)
    return film, walls, np.array(json.loads((ROOT / "build/scene/walk.json").read_text())["ground"])


def flatten(im, c, X, Z, y, ground) -> tuple[np.ndarray, np.ndarray, float]:
    """What a camera sees of the upright plane at y: picture, which points are good, and the typical distance."""
    W = np.stack([X, np.full_like(X, y), Z + np.interp(X, ground[:, 0], ground[:, 1])], -1)
    q = (W - c["centre"]) @ np.array(c["R"]).T
    d = q[..., 2]
    with np.errstate(divide="ignore", invalid="ignore"):
        u, v = (q[..., i] / d * c["focal"] + c["pp"][i] for i in (0, 1))
    w, h = c["size"]
    good = (d > 8) & (u > 110) & (u < w - 160) & (v > 75) & (v < h - 70)
    return cv2.remap(im, u.astype(np.float32), v.astype(np.float32), cv2.INTER_LINEAR), good, float(np.median(d))


def lines(g: np.ndarray, s: float, weight: np.ndarray) -> list[np.ndarray]:
    """Upright and level edges as two pictures, whichever side is lighter: paint and shade may differ, lines should not."""
    x, y = edges(g, s)
    m = np.hypot(x, y) + 1e-6
    out = []
    for e in (x * x / m, y * y / m):
        e = e * weight
        out.append((e - cv2.GaussianBlur(e, (0, 0), 1.2 * PX)).astype(np.float32))       # what stands out from its surroundings
    return out


def compare(job) -> dict:
    """Best position of one front with the film flattened onto a wall `back` metres behind the modelled one.

    `wrong` takes the model from that many metres along the street instead: a right answer is then impossible.
    """
    cv2.setNumThreads(1)
    k, back, folder, wrong = job
    film, walls, ground = setting()
    _, x0, x1, y, top = walls[k]
    ra, ru = int(ALONG * PX), int(UP * PX)
    X, Z = np.meshgrid(np.arange(x0 - ALONG, x1 + ALONG, 1 / PX), np.arange(top + UP, 3.5 - UP, -1 / PX))
    cut, total, n, best, detail = np.s_[ru:-ru, ra:-ra], 0, 0, (0, None), []
    for c in film:
        a = cv2.imread(str(ROOT / c["image"]), 0)
        b = cv2.resize(cv2.imread(str(ROOT / f"build/renders/web_{c['name']}_bare.png"), 0), tuple(c["size"]), interpolation=cv2.INTER_AREA)
        fa, ga, d = flatten(cv2.GaussianBlur(a, (0, 0), .8), c, X, Z, y + np.sign(y) * back, ground)
        fb, gb, _ = flatten(cv2.GaussianBlur(b, (0, 0), .8), c, X + wrong, Z, y, ground)
        good = ga & gb
        fine = c["focal"] * abs(y - c["centre"][1]) / max(d, 1) ** 2         # film points per metre along the wall
        if good[cut].mean() < .4 or fine < 2.2:
            continue
        s = max(1.5, .6 * PX / fine)
        soft = cv2.GaussianBlur(cv2.erode(good.astype(np.uint8), np.ones((9, 9))).astype(np.float32), (0, 0), 3)
        f, r = lines(fa, s, soft), lines(fb, s, soft)
        score = sum(cv2.matchTemplate(p, q[cut], cv2.TM_CCORR) for p, q in zip(f, r, strict=True))
        total = total + score / np.sqrt(sum((q[cut] ** 2).sum() for q in r) * sum((p[cut] ** 2).sum() for p in f))
        n += 1
        detail.append(fine)
        best = max(best, (fine, (fa, fb)), key=lambda t: t[0])
    if not n:
        return {"building": k, "back_m": back, "frames": 0}
    total = total / n
    j, i = np.unravel_index(np.argmax(total), total.shape)
    far = total.copy()
    far[max(0, j - 8):j + 9, max(0, i - 14):i + 15] = -1
    edge = i < 3 or i > 2 * ra - 3 or j < 1 or j > 2 * ru - 1                # a match at the edge of the search is no match
    if folder and back == 0 and not wrong:
        pair = [cv2.createCLAHE(2, (4, 4)).apply(q if y > 0 else q[:, ::-1]) for q in best[1]]
        wide = pair[0].shape[1] > 1.4 * pair[0].shape[0]
        gap = np.full((6, pair[0].shape[1]) if wide else (pair[0].shape[0], 6), 255, np.uint8)
        cv2.imwrite(f"{folder}/front_{k}.png", (np.vstack if wide else np.hstack)([pair[0], gap, pair[1]]))
    return {"building": k, "back_m": back, "frames": n, "film_points_per_m": round(float(np.median(detail)), 1), "along_m": round((i - ra) / PX, 1), "up_m": round((ru - j) / PX, 1), "match": round(float(total[j, i]), 3),
            "next_best": round(float(far.max()), 3), "clear": bool(total[j, i] > 1.25 * far.max() and not edge)}


def north_line() -> dict:
    """How far back must the north wall stand for edges read from the film to land on the map? One unknown, six edges."""
    st = yaml.safe_load((ROOT / "data/measurements/street.yaml").read_text())
    film, mapped, d = np.array(list(st["north_edges"].values()), float).T
    camera = np.median([c["centre"][1] for c in setting()[0]])
    lever = d / (st["width_m"] / 2 - camera)                                 # metres along the street per metre of wall position
    back = float(lever @ (mapped - film) / (lever @ lever))
    left = mapped - film - lever * back
    return {"wall_back_m": round(back, 2), "used_m": round(st["north_line_m"] - st["width_m"] / 2, 2), "before_m": np.round(mapped - film, 1).tolist(), "after_m": np.round(left, 1).tolist()}


def main() -> None:
    folder = sys.argv[1] if sys.argv[1:] else None
    film, walls, _ = setting()
    with ProcessPoolExecutor(6) as pool:
        tests = [t for t in pool.map(compare, [(k, 0.0, None, w) for k in walls for w in WRONG]) if t["frames"]]
        rows = list(pool.map(compare, [(k, b, folder, 0.0) for k in walls for b in BACK]))
    out = []
    for k, w in walls.items():
        mine = {r["back_m"]: r for r in rows if r["building"] == k}
        r = {"name": w[0], **mine[0.0]}
        r.pop("back_m")
        if r["frames"]:
            r["wall_moved_back"] = {str(b): [q["match"], q["along_m"], q["up_m"]] for b, q in mine.items()}
            print(f"{k:10} {r['frames']:2} frames {r['film_points_per_m']:4.1f} pt/m  along {r['along_m']:+5.1f}  up {r['up_m']:+4.1f}  {'clear' if r['clear'] else '  -  '}  match when moved back:",
                  "  ".join(f"{b:+.1f}: {q['match']:.3f} ({q['along_m']:+.1f})" for b, q in mine.items()))
        out.append(r)
    clear = [r for r in out if r.get("clear")]
    summary = {"clear": len(clear), "of": len(out)} | ({"median_size_along_m": float(np.median([abs(r["along_m"]) for r in clear])), "median_size_up_m": float(np.median([abs(r["up_m"]) for r in clear]))} if clear else {})
    fooled = {"tries": len(tests), "called_clear": sum(t["clear"] for t in tests)}
    edges_read = north_line()
    print(summary, {"wrong place on purpose": fooled}, edges_read, sep="\n")
    (ROOT / "results/walk_front_check.json").write_text(json.dumps({
        "what": "Shift in metres that best lays each modelled front over the film; along is towards the Ferry Building. 'clear' means the best position beats any other by 25%. "
                "'wall_moved_back' lists [match, along, up] with the film flattened onto a wall that many metres further from the street's centre.",
        "frames": [c["name"] for c in film], "summary": summary, "wrong_place_on_purpose": fooled, "north_line": edges_read, "fronts": out}, indent=1))


if __name__ == "__main__":
    main()

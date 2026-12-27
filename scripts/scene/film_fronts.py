"""Does each modelled front land on the same front in the 1906 film? Compared in the picture itself, without flattening.

Each front's render is slid over film frames that were never used for measuring, up to 1.6 m sideways and up or down at the
building's distance, and the frames vote together. The same is done with the film window moved 4 or 6 m aside, where a right
answer is impossible. If the fronts are where they should be, the right place matches better than the wrong ones, and its best
shift is close to zero instead of anywhere in the search.

Needs the same renders as film_check.py. Adds "fronts_in_picture" to results/walk_front_check.json; run after front_check.py.
"""
import json
from concurrent.futures import ProcessPoolExecutor
from functools import cache
from math import comb

import cv2
import numpy as np
from film_check import edges
from front_check import ROOT, setting

SEARCH, STEP = 1.6, .1
WRONG = [-6.0, -4.0, 4.0, 6.0]
LAG = np.arange(-SEARCH, SEARCH + STEP / 2, STEP)


@cache
def pictures(name: str, image: str, size: tuple) -> tuple:
    film = cv2.imread(str(ROOT / image), 0)
    ren = cv2.resize(cv2.imread(str(ROOT / f"build/renders/web_{name}_bare.png"), 0), size, interpolation=cv2.INTER_AREA)
    return edges(film, 1.6), edges(ren, 1.6)


def one_frame(i: int) -> list:
    """Score maps (up, sideways) for every front in one frame, at the right place and at the wrong ones."""
    cv2.setNumThreads(1)
    film, walls, ground = setting()
    c, out = film[i], []
    R, C, (W, H) = np.array(c["R"]), np.array(c["centre"]), c["size"]
    F, G = pictures(c["name"], c["image"], (W, H))
    for k, (_, x0, x1, y, top) in walls.items():
        X = np.linspace(x0, x1, 40)
        g = np.interp(X, ground[:, 0], ground[:, 1])
        q = (np.r_[np.c_[X, np.full(40, y), g + 3.5], np.c_[X, np.full(40, y), g + top][::-1]] - C) @ R.T
        near = q[:, 2] > 12
        if near.sum() < 20:
            continue
        px = q[near, :2] / q[near, 2:] * c["focal"] + c["pp"]
        m = c["focal"] / np.median(q[near, 2])                                # film points per metre, facing the camera
        r = int(np.ceil(SEARCH * m)) + 1
        mask = np.zeros((H, W), np.float32)
        cv2.fillPoly(mask, [px.astype(np.int32)], 1.0)
        mask = cv2.dilate(mask, np.ones((5, 5)))
        mask[:75 + r] = mask[H - 70 - r:] = 0
        for s in (0.0, *WRONG):
            part, o = mask.copy(), round(s * m)
            part[:, :max(0, 110 + r - o)] = 0
            part[:, max(0, min(W, W - 160 - r - o)):] = 0
            on = np.argwhere(part > 0)
            if len(on) < 2500:
                continue
            (a0, b0), (a1, b1) = on.min(0), on.max(0) + 1
            if b1 - b0 < 1.5 * m or a1 - a0 < 1.5 * m:
                continue
            w = part[a0:a1, b0:b1]
            score = sum(cv2.matchTemplate(f[a0 - r:a1 + r, b0 + o - r:b1 + o + r], q_[a0:a1, b0:b1] * w, cv2.TM_CCORR) for f, q_ in zip(F, G, strict=True))
            score /= np.sqrt(sum(((q_[a0:a1, b0:b1] * w) ** 2).sum() for q_ in G) * sum(((f[a0:a1, b0 + o:b1 + o] * w) ** 2).sum() for f in F))
            u, v = np.meshgrid(r + LAG * m, r - LAG * m)
            out.append((k, s, float(m), cv2.remap(score.astype(np.float32), u.astype(np.float32), v.astype(np.float32), cv2.INTER_LINEAR)))
    return out


def vote(maps: list) -> dict:
    t = np.mean(maps, 0)
    j, i = np.unravel_index(np.argmax(t), t.shape)
    far = t.copy()
    far[max(0, j - 5):j + 6, max(0, i - 5):i + 6] = -1
    edge = min(i, j) < 1 or max(i, j) > len(LAG) - 2
    return {"frames": len(maps), "sideways_m": round(float(LAG[i]), 1), "up_m": round(float(LAG[j]), 1), "match": round(float(t[j, i]), 3), "next_best": round(float(far.max()), 3),
            "clear": bool(t[j, i] > 1.25 * far.max() and not edge and len(maps) > 1)}


def main() -> None:
    film, walls, _ = setting()
    with ProcessPoolExecutor(6) as pool:
        rows = [r for part in pool.map(one_frame, range(len(film))) for r in part]
    fronts, wrong = {}, []
    for k in walls:
        votes = {}
        for s in (0.0, *WRONG):
            got = [r for r in rows if r[0] == k and r[1] == s]
            if len(got) > 1:
                votes[s] = vote([r[3] for r in got]) | {"film_points_per_m": round(float(np.median([r[2] for r in got])), 1)}
        if 0.0 not in votes or len(votes) < 5:                              # judge only fronts that can be tried in all five places
            continue
        others = [v for s, v in votes.items() if s]
        wrong += others
        fronts[k] = votes[0.0] | {"best_match_in_a_wrong_place": max(v["match"] for v in others), "beats_every_wrong_place": votes[0.0]["match"] > max(v["match"] for v in others)}
        print(f"{k:10}", fronts[k])
    n, wins = len(fronts), sum(v["beats_every_wrong_place"] for v in fronts.values())
    size = lambda vs, a: round(float(np.median([abs(v[a]) for v in vs])), 2)
    summary = {"fronts": n, "right_place_beats_all_four_wrong_ones": wins, "expected_by_luck": round(n / 5, 1),
               "chance_of_that_many_by_luck": float(f"{sum(comb(n, i) * .2 ** i * .8 ** (n - i) for i in range(wins, n + 1)):.2g}"),
               "median_size_of_shift_m": {"right place": [size(fronts.values(), a) for a in ("sideways_m", "up_m")], "wrong places": [size(wrong, a) for a in ("sideways_m", "up_m")]},
               "called_clear": {"right place": f"{sum(v['clear'] for v in fronts.values())} of {n}", "wrong places": f"{sum(v['clear'] for v in wrong)} of {len(wrong)}"}}
    print(summary)
    p = ROOT / "results/walk_front_check.json"
    p.write_text(json.dumps(json.loads(p.read_text()) | {"fronts_in_picture": {"summary": summary, "fronts": fronts}}, indent=1))


if __name__ == "__main__":
    main()

"""Cameras of old street photographs, solved from the lot lines of the 1905 map (data/measurements/photo_lots.yaml).

Buildings meet at lines whose places along the street are mapped. Where those lines cross a picture fixes the lens, the direction and
the place of the camera along the street; the kerb or the foot of the wall fixes its height; people set the scale only weakly.
usage: python scripts/scene/photo_lots.py            solve all, leave each line out in turn, write results/photo_lots.json
       python scripts/scene/photo_lots.py NAME x0 x1 top OUT.png     flatten the south fronts, with metres and lot lines drawn on
"""
import json
import sys
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np
import yaml
from scipy.interpolate import make_smoothing_spline
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

from chronos.photo import View, look_at

ROOT = Path(__file__).resolve().parents[2]
SPEC = yaml.safe_load((ROOT / "data/measurements/photo_lots.yaml").read_text())
WALL = SPEC["wall_y"]
PAVE = .17


def ground():
    el = np.array(json.loads((ROOT / "data/measurements/modern_survey.json").read_text())["elevation_m"])
    s = make_smoothing_spline(el[:, 0], el[:, 1], lam=3e4)
    return lambda x: s(np.asarray(x, float)) - s(-49.07)


GZ = ground()
KERB = -yaml.safe_load((ROOT / "data/measurements/street.yaml").read_text())["kerb_y"]


def image(d: dict) -> np.ndarray:
    if "image" in d:
        return cv2.imread(str(ROOT / d["image"]))
    z = zipfile.ZipFile(ROOT / "data/raw/books/sanfranciscoinru00giverich_jp2.zip")
    page = sorted(n for n in z.namelist() if n.endswith(".jp2"))[d["page"]]
    return cv2.rotate(cv2.imdecode(np.frombuffer(z.read(page), np.uint8), 1), cv2.ROTATE_90_CLOCKWISE)


def view(d: dict, p) -> View:
    w, h = d["size"]
    x0, y0, x1, y1 = d.get("window", [0, 0, w, h])
    return View("p", (w, h), float(np.exp(p[0])), np.array([(x0 + x1) / 2, (y0 + y1) / 2 + p[7]]), p[1:4], p[4:7])


def rays(v: View, uv) -> np.ndarray:
    uv = np.atleast_2d(np.asarray(uv, float))
    return np.c_[(uv - v.pp) / v.focal, np.ones(len(uv))] @ Rotation.from_rotvec(v.rot).as_matrix()


def on_wall(v: View, uv, y=WALL) -> np.ndarray:
    """Where sight lines meet the building line."""
    r = rays(v, uv)
    return v.centre + r * ((y - v.centre[1]) / r[:, 1])[:, None]


def on_ground(v: View, uv) -> np.ndarray:
    r, t = rays(v, [uv])[0], 40.0
    for _ in range(30):
        t = (float(GZ((v.centre + r * t)[0])) - v.centre[2]) / r[2]
    return v.centre + r * t


def row_error(v: View, pts, y, lift) -> np.ndarray:
    """How far a line along the street at (y, ground + lift) passes above or below the picked points."""
    pts = np.asarray(pts, float)
    x = on_wall(v, pts, y)[:, 0]
    return v.project(np.c_[x, np.full(len(x), y), GZ(x) + lift])[:, 1] - pts[:, 1]


def heights(v: View, uv) -> np.ndarray:
    """Height above the pavement of points on the south building line."""
    q = on_wall(v, uv)
    return q[:, 2] - GZ(q[:, 0]) - PAVE


def tall(v: View, d: dict) -> np.ndarray:
    out = []
    for u, foot, head in d.get("people", []):
        g = on_ground(v, (u, foot))
        out.append(v.height_above((u, head), g[:2]) - g[2])
    return np.array(out)


def solve(name: str, leave_out: str | None = None, levels: list = (), people: bool = True) -> tuple[View, dict]:
    """`levels` are [picture point, height above the pavement, spread]. People count only where nothing better sets the scale."""
    d = SPEC["photos"][name]
    X = np.array([SPEC["lots"][k] for k, q in d["lines"].items() for _ in q])
    UV = np.array([q for v in d["lines"].values() for q in v], float)
    keep = np.array([k != leave_out for k, q in d["lines"].items() for _ in q])
    mean, spread = SPEC["person_m"]
    h = np.diff(np.reshape(d.get("window", [0, 0, *d["size"]]), (2, 2)), axis=0)[0, 1]

    st = d["start"]

    def columns(v):
        z = on_wall(v, UV)[:, 2]
        return v.project(np.c_[X, np.full(len(X), WALL), z])[:, 0] - UV[:, 0]

    def cost(p):
        v = view(d, p)
        up = Rotation.from_rotvec(v.rot).apply([0, 0, 1.0])
        r = [columns(v) * keep / 1.5, [up[0] / .01, p[7] / (.12 * h), (p[0] - np.log(st["focal"])) / .4]]      # the last keeps the lens possible
        if "kerb" in d:
            r.append(row_error(v, d["kerb"], KERB, .05) / 2)
        if "base" in d:
            r.append(row_error(v, d["base"], WALL, PAVE) / 2)
        if levels:
            r.append((heights(v, [q for q, _, _ in levels]) - [z for _, z, _ in levels]) / [q for _, _, q in levels])
        if people and d.get("people_set_scale", True):
            r.append((tall(v, d) - mean) / spread)
        return np.concatenate(r)

    best = None
    for f in ((1,) if leave_out else (.75, 1.3)):
        for dx in ((0,) if leave_out else (-10, 10)):
            c = np.array(st["centre"], float) + [dx, 0, 0]
            p = np.r_[np.log(st["focal"] * f), look_at(c, st["target"]), c, 0]
            try:
                r = least_squares(cost, p, x_scale=np.maximum(np.abs(p), .1), max_nfev=300)
            except ValueError:                                              # a start that looks the wrong way
                continue
            if best is None or r.cost < best.cost:
                best = r
    v, sd = view(d, best.x), np.sqrt(np.diag(np.linalg.pinv(best.jac.T @ best.jac)))
    names = [k for k, q in d["lines"].items() for _ in q]
    err = {k: round(float(np.mean(columns(v)[[n == k for n in names]])), 1) for k in d["lines"]}
    metres = on_wall(v, UV)[:, 0] - X
    return v, {"focal_px": round(v.focal), "camera_m": v.centre.round(1).tolist(), "camera_sd_m": sd[4:7].round(1).tolist(), "line_error_px": err,
               "line_error_m": {k: round(float(np.mean(metres[[n == k for n in names]])), 2) for k in d["lines"]}, "people_m": tall(v, d).round(2).tolist()}


def chain(people: bool = True) -> dict:
    """Solve the pictures in order, handing the scale on through windows seen in two of them."""
    done = {}
    for n in SPEC["order"]:
        lv = list(SPEC["film_levels"].get(n, []))
        for q in SPEC["shared"].values():
            other = next((k for k in q if k != n and k in done), None)
            if n in q and other:
                lv.append([q[n], float(heights(done[other][0], [q[other]])[0]), .5])
        done[n] = (*solve(n, levels=lv, people=people), lv)
    return done


def flatten(name: str, x0: float, x1: float, top: float, out: str) -> None:
    d = SPEC["photos"][name]
    v = chain()[name][0]
    k = min(1900 / (x1 - x0), 1500 / top)
    xs, zs = np.arange(x1, x0, -1 / k), np.arange(top, -.5, -1 / k)
    XX, ZZ = np.meshgrid(xs, zs)
    q = v.project(np.c_[XX.ravel(), np.full(XX.size, WALL), (ZZ + GZ(XX) + PAVE).ravel()]).reshape(*XX.shape, 2).astype(np.float32)
    a = cv2.remap(image(d), q[..., 0], q[..., 1], cv2.INTER_CUBIC)
    for m in range(int(np.ceil(x0)), int(x1) + 1):
        c = int((x1 - m) * k)
        cv2.line(a, (c, 0), (c, 12 if m % 2 == 0 else 6), (0, 0, 255), 2)
        if m % 2 == 0:
            cv2.putText(a, str(m), (c + 2, 24), 0, .5, (0, 0, 255), 1)
    for z in range(int(top) + 1):
        r = int((top - z) * k)
        cv2.line(a, (0, r), (a.shape[1] if z % 2 == 0 else 14, r), (0, 140, 255), 1)
        cv2.putText(a, str(z), (2, r - 3), 0, .5, (0, 0, 255), 1)
    for n, s in SPEC["lots"].items():
        c = int((x1 - s) * k)
        cv2.line(a, (c, 0), (c, a.shape[0]), (255, 120, 0), 1)
        cv2.putText(a, f"{n[2:]} {s}", (c + 3, a.shape[0] - 6), 0, .5, (255, 60, 0), 1)
    cv2.imwrite(out, a)


def left_out(job) -> tuple:
    n, k, lv = job
    return n, k, solve(n, k, lv)[1]["line_error_m"][k]


def main() -> None:
    done, free = chain(), chain(people=False)
    out = {n: {"source": SPEC["photos"][n]["source"], **r, "left_out_error_m": {}} for n, (_, r, _) in done.items()}
    with ProcessPoolExecutor(6) as pool:
        for name, k, e in pool.map(left_out, [(n, k, lv) for n, (_, _, lv) in done.items() for k in SPEC["photos"][n]["lines"]]):
            out[name]["left_out_error_m"][k] = e
    out["shared_heights_m"] = {k: {n: round(float(heights(done[n][0], [p])[0]), 1) for n, p in q.items()} for k, q in SPEC["shared"].items()}
    out["shared_heights_scaled_by_film_only_m"] = {k: {n: round(float(heights(free[n][0], [p])[0]), 1) for n, p in q.items()} for k, q in SPEC["shared"].items()}
    out["people_when_scaled_by_film_only_m"] = {n: r["people_m"] for n, (_, r, _) in free.items()}
    (ROOT / "results/photo_lots.json").write_text(json.dumps(out, indent=1))
    for k, v in out.items():
        print(k, *(f"\n   {a}: {b}" for a, b in v.items()))


if __name__ == "__main__":
    if len(sys.argv) > 1:
        flatten(sys.argv[1], *map(float, sys.argv[2:5]), sys.argv[5])
    else:
        main()

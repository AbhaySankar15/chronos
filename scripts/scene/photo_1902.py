"""Where did the photographer of the 1902 view stand? Solved from the Call Building's windows and mapped corners.

The regular grid of windows on a wall of known width fixes the lens and the distance. Four corners of other buildings, mapped
separately, then test the answer: each is left out in turn and predicted. Writes results/photo_1902.json.
"""
import json
from pathlib import Path

import numpy as np
import yaml
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

from chronos.photo import View, look_at

ROOT = Path(__file__).resolve().parents[2]
FT = .3048


def solve(leave_out: str | None = None) -> dict:
    d = yaml.safe_load((ROOT / "data/measurements/photo_1902.yaml").read_text())
    call = yaml.safe_load((ROOT / "data/measurements/facades/call.yaml").read_text())
    st = yaml.safe_load((ROOT / "data/measurements/street.yaml").read_text())
    w, h = d["size"]
    west, y = call["west_end_station_m"], -st["width_m"] / 2 - call["set_back_m"]
    east, back = west + call["width_ft"] * FT, y - 70 * FT
    grid = [(i, j, (a + b) / 2, t) for i, r in d["call_windows"].items() for j, (a, b, t) in enumerate(r)]
    I, J, U, T = map(np.array, zip(*grid, strict=True))
    ends = [((*{"north_east": (east, y), "north_west": (west, y), "south_east": (east, back)}[k], z), u) for k, u in d["call_edges_px"].items() for z in (27, 40)]
    north = st["north_line_m"] - st["width_m"] / 2                           # plans north of the street are written for a line at 18.5
    corners = {k: (np.array(c["at"]) + [0, north if c["at"][1] > 0 else 0, 0], c["column"]) for k, c in d["corners"].items()}
    used = [c for k, c in corners.items() if k != leave_out]
    col = lambda v, p: float(v.project(np.array([p], float))[0, 0])

    def model(p):
        v = View("north_1902", (w, h), float(np.exp(p[0])), p[1:3], p[3:6], p[6:9])
        shift = np.array([p[9], p[10], 0])                                   # the Call Building's own place is uncertain too
        wins = np.c_[(east + west) / 2 - (J - 2) * p[11] * FT, np.full(len(J), y), (p[12] * 76.2 + p[13] * 12.83 * I) * .985 * FT + .12] + shift
        return v, shift, v.project(wins)

    def cost(p):
        v, shift, q = model(p)
        up = Rotation.from_rotvec(v.rot).apply([0, 0, 1])
        return np.r_[(q[:, 0] - U) / 1.5, (q[:, 1] - T) / 1.5, [(col(v, np.array(c) + shift) - u) / 3 for c, u in ends], [(col(v, c) - u) / 8 for c, u in used],
                     (p[1] - w / 2) / (.12 * w), (p[2] - 1700) / 80, up[2] / .008, p[9] / 1.4, p[10] / .7, (p[12] - 1) / .01, (p[13] - 1) / .01]

    fits = []
    for s in ([-60, 70, 33], [-90, 60, 33], [-40, 120, 33], [-20, 100, 33]):
        p = np.r_[np.log(4000), w / 2, 1700, look_at(np.array(s, float), np.array([-25, -15, 33.0])), s, 0, 0, 13.4, 1, 1]
        fits.append(least_squares(cost, p, x_scale=np.maximum(np.abs(p), .1), max_nfev=4000))
    b = min(fits, key=lambda r: r.cost)
    sd = np.sqrt(np.diag(np.linalg.pinv(b.jac.T @ b.jac)))
    v, shift, q = model(b.x)
    return {"view": v, "image": d["image"], "centre_sd": sd[6:9], "call_shift": shift[:2], "call_shift_sd": sd[9:11], "window_spacing_ft": float(b.x[11]),
            "rms_px": np.sqrt(((q - np.c_[U, T]) ** 2).mean(0)), "corner_error_px": {k: col(v, c) - u for k, (c, u) in corners.items()}}


def camera() -> dict:
    s = solve()
    v = s["view"]
    return {"name": "north_1902", "image": s["image"], "size": list(v.size), "focal": v.focal, "pp": v.pp.tolist(), "R": Rotation.from_rotvec(v.rot).as_matrix().tolist(), "centre": v.centre.tolist()}


if __name__ == "__main__":
    s, r = solve(), lambda a, n=1: np.round(np.asarray(a, float), n).tolist()
    v = s["view"]
    names = yaml.safe_load((ROOT / "data/measurements/photo_1902.yaml").read_text())["corners"]
    out = {"focal_px": round(v.focal), "camera_m": r(v.centre), "camera_sd_m": r(s["centre_sd"]), "call_shift_m": r(s["call_shift"], 2), "call_shift_sd_m": r(s["call_shift_sd"], 2), "window_spacing_ft": round(s["window_spacing_ft"], 2),
           "window_rms_px": r(s["rms_px"], 2), "corner_error_px": {k: round(e, 1) for k, e in s["corner_error_px"].items()}, "corner_error_when_left_out_px": {k: round(solve(k)["corner_error_px"][k], 1) for k in names}}
    print(json.dumps(out, indent=1))
    (ROOT / "results/photo_1902.json").write_text(json.dumps(out, indent=1))

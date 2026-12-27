"""Measure a rectangular building from old photographs of its corner.

Each photograph shows two walls meeting at a near corner. The wall width along the street is known from the map.
Everything else is solved: where the photographer stood, the lens, the building's depth and the height of each ledge.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation


@dataclass
class View:
    """One photograph. `rot` is a rotation vector, `centre` the camera position in metres (x along, y back, z up)."""
    name: str
    size: tuple[int, int]
    focal: float
    pp: np.ndarray
    rot: np.ndarray
    centre: np.ndarray

    def project(self, xyz) -> np.ndarray:
        v = Rotation.from_rotvec(self.rot).apply(np.atleast_2d(xyz) - self.centre)
        return v[:, :2] / v[:, 2:] * self.focal + self.pp

    def ray(self, uv) -> np.ndarray:
        d = np.r_[(np.asarray(uv, float) - self.pp) / self.focal, 1.0]
        return Rotation.from_rotvec(self.rot).inv().apply(d)

    def height_above(self, uv, xy) -> float:
        """Height at which the sight line through a pixel passes a vertical axis at plan position xy."""
        d, c = self.ray(uv), self.centre
        t = ((np.asarray(xy) - c[:2]) @ d[:2]) / (d[:2] @ d[:2])
        return float(c[2] + t * d[2])


def look_at(centre, target) -> np.ndarray:
    """Rotation vector for a level-ish camera at `centre` looking at `target`; image y points down."""
    f = np.asarray(target, float) - centre
    f /= np.linalg.norm(f)
    r = np.cross(f, [0, 0, 1.0])
    r /= np.linalg.norm(r)
    return Rotation.from_matrix(np.stack([r, np.cross(f, r), f])).as_rotvec()


@dataclass
class Solution:
    views: list[View]
    depth: float
    levels: dict[str, float]
    residual_px: dict[str, float]
    sigma: dict[str, float] = field(default_factory=dict)


def solve(photos: list[dict], x0: float, x1: float, depth0: float, levels0: dict[str, float],
          click_px: float = 3.0, pp_sigma: float = 0.15) -> Solution:
    """Solve cameras, depth and ledge heights together.

    photos: name, size (w, h), start (a guess of the camera position), focal, picks {level: {corner: [u, v]}}.
    Corners are "x0y0", "x1y0", "x0y1", "x1y1": the two ends along the street, at the front (y0) and back (y1).
    The ground is the level "ground", fixed at 0. The lens centre may be off the picture centre, as prints were
    cropped and view cameras shifted; `pp_sigma` is how far, as a fraction of picture size.
    """
    names = [k for k in levels0 if k != "ground"]
    p = [depth0, *(levels0[k] for k in names)]
    for ph in photos:
        w, h = ph["size"]
        c = np.asarray(ph["start"], float)
        p += [np.log(ph["focal"]), w / 2, h / 2, *look_at(c, [(x0 + x1) / 2, 0, 30]), *c]
    p = np.array(p, float)
    n0 = 1 + len(names)

    def unpack(p):
        lv = dict(zip(names, p[1:n0], strict=True)) | {"ground": 0.0}
        vs = [View(ph["name"], tuple(ph["size"]), float(np.exp(q[0])), q[1:3], q[3:6], q[6:9])
              for ph, q in zip(photos, p[n0:].reshape(-1, 9), strict=True)]
        return p[0], lv, vs

    def parts(p):
        d, lv, vs = unpack(p)
        out = []
        for ph, v in zip(photos, vs, strict=True):
            xyz, uv = [], []
            for level, corners in ph["picks"].items():
                for c, px in corners.items():
                    xyz.append([x0 if c[:2] == "x0" else x1, 0.0 if c[2:] == "y0" else d, lv[level]])
                    uv.append(px)
            out.append(((v.project(np.array(xyz)) - np.array(uv)) / click_px).ravel())
        return out, vs

    def cost(p):
        out, vs = parts(p)
        prior = [(v.pp - np.array(v.size) / 2) / (pp_sigma * np.array(v.size)) for v in vs]
        return np.concatenate(out + prior)

    r = least_squares(cost, p, x_scale=np.maximum(np.abs(p), 0.1), max_nfev=4000)
    d, lv, vs = unpack(r.x)
    out, _ = parts(r.x)
    rms = {v.name: float(np.sqrt(np.mean(o ** 2)) * click_px) for v, o in zip(vs, out, strict=True)}
    cov = np.linalg.pinv(r.jac.T @ r.jac)
    s = np.sqrt(np.diag(cov)) * max(1.0, np.sqrt(2 * r.cost / max(1, len(r.fun) - len(p))))
    sig = {"depth": float(s[0])} | {k: float(s[1 + i]) for i, k in enumerate(names)}
    sig |= {f"{v.name}_centre": s[n0 + 9 * i + 6:n0 + 9 * i + 9].tolist() for i, v in enumerate(vs)}
    return Solution(vs, float(d), {k: float(v) for k, v in lv.items()}, rms, sig)

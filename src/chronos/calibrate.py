"""Put a reconstruction of a straight street into metres, using mapped walls and the street width."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import yaml

from chronos.georef import Wall, fit_walls
from chronos.metric import end_walls, facade_lines, good_points, path_basis


@dataclass
class Site:
    street_w: float
    street_sigma: float
    walls: list[Wall]            # first right-hand wall, then left-hand wall, in order along the street
    held_out: dict
    scans: dict


def load_site(path: Path) -> Site:
    d = yaml.safe_load(Path(path).read_text())
    walls = [Wall(*(w[k] for k in ("name", "side", "corner_m", "slope", "off_min", "off_max"))) for w in d["walls"]]
    return Site(d["street_width_m"]["value"], d["street_width_m"]["sigma"], walls, d["held_out"], d["scans"])


def load_run(run: Path):
    """The largest model in a run folder."""
    import pycolmap as pc

    models = [pc.Reconstruction(p) for p in (Path(run) / "sparse").iterdir() if p.is_dir()]
    if not models:
        raise FileNotFoundError(f"no reconstruction in {run}")
    return max(models, key=lambda r: r.num_reg_images())


@dataclass
class Calibration:
    names: list[str]
    basis: np.ndarray            # rows: right, along, up
    cams: np.ndarray             # camera centres in that basis, model units, first camera at the origin
    points: np.ndarray           # 3D points, same frame
    err: np.ndarray
    track: np.ndarray
    left: float                  # building lines, model units from the first camera
    right: float
    scale: float                 # metres per model unit across the street and upwards
    along: float                 # metres per model unit along the street; differs because focal length was assumed
    fit: dict
    focal_used: float
    seen_slope: dict
    wall_points: dict
    next_wall_m: float | None    # position of the next left-hand wall after those fitted: a held-out prediction

    @property
    def stations(self) -> np.ndarray:
        return self.fit["station0_m"] + self.cams[:, 1] * self.along


def calibrate(rec, site: Site) -> Calibration:
    f = float(next(iter(rec.cameras.values())).params[0])
    names, C, B = path_basis(rec)
    xyz, err, track = good_points(rec)
    q = (xyz - C[0]) @ B.T
    L = np.linalg.norm(C[-1] - C[0])
    wl, wr = facade_lines(q, 0.02 * L, 0.05 * L, 0.6 * L)
    W = wl + wr
    walls = end_walls(q, wl, wr)
    z = q[:, 1] / W
    off = {"left": (-q[:, 0] - wl) / W, "right": (q[:, 0] - wr) / W}
    high = q[:, 2] > 0.06 * W
    first = max(walls["right"], key=lambda t: t[1])[0]
    second = min(walls["left"], key=lambda t: abs(t[0] - first * 1.25))[0]
    depth, offset, slope = {}, {}, {}
    for a, z0 in zip(site.walls, (first, second), strict=True):
        o = off[a.side] * site.street_w
        m = high & (o > a.off_min) & (o < a.off_max) & (np.abs(z - z0) < 0.35)
        depth[a.name], offset[a.name] = z[m], off[a.side][m]
    fit = fit_walls(site.walls, depth, offset, f, site.street_w, site.street_sigma)
    for a in site.walls:          # held out: wall direction in plan is never given to the reconstruction
        slope[a.name] = float(np.polyfit(offset[a.name] * site.street_w, depth[a.name] * fit["metres_per_width"], 1)[0])
    later = [t for t in walls["left"] if t[0] > second + 0.5]
    ahead = fit["station0_m"] + fit["metres_per_width"] * later[0][0] if later else None
    return Calibration(names, B, (C - C[0]) @ B.T, q, err, track, wl, wr, site.street_w / W, fit["metres_per_width"] / W,
                       fit, f, slope, {k: len(v) for k, v in depth.items()}, ahead)

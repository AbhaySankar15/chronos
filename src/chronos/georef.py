"""Metric calibration of a forward-motion reconstruction against mapped landmarks.

Driving straight ahead, a wrong focal length f' yields a scene stretched along the street by f'/f
while cross-street proportions stay right. Two outside measurements therefore fix everything:
the street width gives scale, and along-street landmark spacing gives focal length.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass
class StreetFit:
    focal_px: float
    focal_sigma: float
    station0_m: float          # along-street station of the first camera
    residuals_m: np.ndarray
    metres_per_width: float


def fit_focal(z_over_w, stations_m, focal_used: float, street_width_m: float,
              width_sigma_m: float = 0.0) -> StreetFit:
    """Fit station = s0 + k * (z/W); then f = focal_used * k / street_width.

    z_over_w: along-street depth of each landmark divided by reconstructed street width.
    """
    z, s = np.asarray(z_over_w, float), np.asarray(stations_m, float)
    if len(z) < 2:
        raise ValueError("need at least two landmarks at different stations")
    a = np.c_[np.ones_like(z), z]
    (s0, k), *_ = np.linalg.lstsq(a, s, rcond=None)
    res = s - a @ [s0, k]
    f = focal_used * k / street_width_m
    dof = len(z) - 2
    var_k = (res @ res / dof) * np.linalg.inv(a.T @ a)[1, 1] if dof > 0 else np.nan
    sig = f * np.sqrt(var_k / k**2 + (width_sigma_m / street_width_m) ** 2)
    return StreetFit(float(f), float(sig), float(s0), res, float(k))


def focal_from_tower(dy_px: float, distance_m: float, tower_top_elev_m: float,
                     camera_elev_m: float, grade: float) -> float:
    """Focal length from a distant object of known elevation.

    dy_px is the height of the object's top above the focus of expansion, which lies along the
    direction of travel. On a grade that direction is not horizontal, hence the correction.
    """
    rise = tower_top_elev_m - camera_elev_m - grade * distance_m
    if rise <= 0:
        raise ValueError("object top is not above the line of travel")
    return dy_px * distance_m / rise


def sanborn_station(offset_px: float, px_per_ft: float) -> float:
    """Distance in metres within a single block. Never use across a street: Sanborn streets are
    drawn schematically wide (Annie St., labelled 28-38 ft, is drawn at over 100 ft)."""
    return offset_px / px_per_ft * 0.3048


@dataclass
class Wall:
    """A camera-facing wall, straight in plan, starting at a surveyed corner on the building line.

    slope is d(station)/d(offset): negative when the wall leans back towards the camera as it
    recedes from the street. Points outside [off_min, off_max] metres are ignored.
    """
    name: str
    side: str
    corner_m: float
    slope: float
    off_min: float
    off_max: float


def fit_walls(walls: list[Wall], depth: dict[str, np.ndarray], offset: dict[str, np.ndarray],
              focal_used: float, width_m: float, width_sigma_m: float = 0.0,
              corner_sigma_m: float = 1.0, n_boot: int = 500, seed: int = 0) -> dict:
    """Solve s0 + k*z = corner + slope*offset over angled walls, weighting each wall equally.

    depth, offset: per wall, point depths and distances behind the building line, both in street
    widths. The bootstrap resamples points and perturbs corner positions and street width.
    """
    rng = np.random.default_rng(seed)

    def solve(sample, corners, w):
        z = np.array([np.median(depth[a.name][i]) for a, i in zip(walls, sample)])
        s = np.array([c + a.slope * np.median(offset[a.name][i]) * w
                      for a, i, c in zip(walls, sample, corners)])
        (s0, k), *_ = np.linalg.lstsq(np.c_[np.ones_like(z), z], s, rcond=None)
        return focal_used * k / w, s0, k

    full = [np.arange(len(depth[a.name])) for a in walls]
    f, s0, k = solve(full, [a.corner_m for a in walls], width_m)
    boot = [solve([rng.choice(i, len(i)) for i in full],
                  [rng.normal(a.corner_m, corner_sigma_m) for a in walls],
                  rng.normal(width_m, width_sigma_m))[0] for _ in range(n_boot)]
    return {"focal_px": float(f), "sigma_px": float(np.std(boot)), "station0_m": float(s0),
            "metres_per_width": float(k)}

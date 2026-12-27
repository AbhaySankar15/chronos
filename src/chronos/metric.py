"""Put a reconstruction into street coordinates: metres along, right of, and above the street."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from chronos.sfm import camera_centers


@dataclass
class StreetFrame:
    """Rows of `basis` are right, forward, up in reconstruction units; `scale` is metres per unit."""
    origin: np.ndarray
    basis: np.ndarray
    scale: float
    station0: float       # station of the first camera
    right_line: float     # metres from the camera path to the right-hand building line
    camera_height: float
    grade: float

    def to_street(self, xyz: np.ndarray) -> np.ndarray:
        """-> [station, right-of-centreline, height above street at that station]"""
        q = (np.atleast_2d(xyz) - self.origin) @ self.basis.T * self.scale
        # The camera path itself climbs with the street, so it is already the local grade line.
        return np.c_[q[:, 1] + self.station0, q[:, 0], q[:, 2] + self.camera_height]


def path_basis(rec) -> tuple[list[str], np.ndarray, np.ndarray]:
    names, c = camera_centers(rec)
    fwd = c[-1] - c[0]
    fwd /= np.linalg.norm(fwd)
    up = -np.mean([i.cam_from_world().rotation.matrix()[1]
                   for i in rec.images.values() if i.has_pose], axis=0)
    up -= (up @ fwd) * fwd
    up /= np.linalg.norm(up)
    return names, c, np.stack([np.cross(fwd, up), fwd, up])


def good_points(rec, min_track: int = 4, max_error: float = 2.0):
    ps = [p for p in rec.points3D.values() if p.track.length() >= min_track and p.error < max_error]
    return (np.array([p.xyz for p in ps]), np.array([p.error for p in ps]),
            np.array([p.track.length() for p in ps]))


def histogram_mode(x: np.ndarray, lo: float, hi: float, bins: int = 160) -> float:
    h, e = np.histogram(x, np.linspace(lo, hi, bins + 1))
    i = int(h.argmax())
    return float(np.median(x[(x >= e[max(i - 1, 0)]) & (x <= e[min(i + 2, bins)])]))


def facade_lines(q: np.ndarray, min_h: float, lo: float, hi: float) -> tuple[float, float]:
    """Distance from the camera path to the (left, right) building lines, same units as q."""
    up = q[q[:, 2] > min_h]
    return (histogram_mode(-up[up[:, 0] < -lo, 0], lo, hi),
            histogram_mode(up[up[:, 0] > lo, 0], lo, hi))


def end_walls(q: np.ndarray, wl: float, wr: float, step: float = 0.12, min_points: int = 12) -> dict:
    """Depths (in street widths) where points pile up just behind a building line.

    Such piles are walls facing the camera, i.e. the near ends of buildings at a cross street.
    """
    w = wl + wr
    out = {}
    for side, line, sign in (("left", wl, -1), ("right", wr, 1)):
        lat = sign * q[:, 0]
        z = q[(lat > line + 0.05 * w) & (lat < line + 0.45 * w) & (q[:, 2] > 0.06 * w), 1] / w
        h, e = np.histogram(z, np.arange(0.5, 14, step))
        out[side] = [(float(np.median(z[np.abs(z - e[i] - step / 2) < step])), int(h[i]))
                     for i in range(1, len(h) - 1)
                     if h[i] >= min_points and h[i] >= h[i - 1] and h[i] > h[i + 1]]
    return out


def write_ply(path, xyz: np.ndarray, rgb: np.ndarray) -> None:
    with open(path, "w") as f:
        f.write("ply\nformat ascii 1.0\ncomment metres: x=right of camera path, y=along street, z=up\n"
                f"element vertex {len(xyz)}\nproperty float x\nproperty float y\nproperty float z\n"
                "property uchar red\nproperty uchar green\nproperty uchar blue\nend_header\n")
        f.writelines(f"{p[0]:.3f} {p[1]:.3f} {p[2]:.3f} {int(c[0])} {int(c[1])} {int(c[2])}\n" for p, c in zip(xyz, rgb))

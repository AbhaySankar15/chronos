"""Find where sky meets buildings, automatically, and turn those pixels into heights.

Every threshold here was set by checking detected outlines on frames, before any height was computed.
"""
from __future__ import annotations

import cv2
import numpy as np

SKY_TOLERANCE = 25      # grey levels darker than the sky reference still counted as sky
SAMPLE = 76             # rows below the top of the picture used to measure the sky


def skyline(gray: np.ndarray, centre_x: float, top: int = 4) -> np.ndarray:
    """Row of the first non-sky pixel in each column; NaN where the roof is above the picture.

    `top` is the first row that is picture and not film edge.
    """
    g = cv2.GaussianBlur(gray, (0, 0), 2).astype(np.int16)
    x0 = int(np.clip(centre_x, 40, gray.shape[1] - 40))
    ref = np.median(g[top:top + SAMPLE, x0 - 40:x0 + 40])
    sky = (g > ref - SKY_TOLERANCE).astype(np.uint8)
    sky[:top] = 0
    _, lab = cv2.connectedComponents(sky, connectivity=4)
    seed = lab[top:top + SAMPLE, x0 - 40:x0 + 40]
    label = np.bincount(seed[seed > 0]).argmax() if (seed > 0).any() else -1
    region = lab == label
    out = np.full(gray.shape[1], np.nan)
    for x in np.flatnonzero(region[top + 1]):
        stop = np.flatnonzero(~region[top + 1:, x])
        if len(stop):
            out[x] = top + 1 + stop[0]
    return out


def heights_on_facade(x, y, focal, cx, cy, rot, centre, line):
    """Intersect pixel rays with the vertical plane of a building line.

    `rot` maps street axes (right, along, up) to the camera; `centre` is the camera in those axes;
    `line` is the signed distance of the building line to the right. Returns (along, up).
    """
    v = np.c_[(np.asarray(x) - cx) / focal, (np.asarray(y) - cy) / focal, np.ones(len(x))] @ rot
    with np.errstate(divide="ignore", invalid="ignore"):
        t = (line - centre[0]) / v[:, 0]
    t = np.where((t > 0) & (v[:, 1] > 0), t, np.nan)
    return centre[1] + t * v[:, 1], centre[2] + t * v[:, 2]


def apparent_height(height: float, camera: float, near: float, far: float) -> float:
    """Height a roof at distance `far` seems to have when it is read off a wall at distance `near`."""
    return camera + (height - camera) * near / far

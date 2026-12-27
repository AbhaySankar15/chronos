"""Extract the genuine frames of a film transfer, dropping copies added for playback speed."""
from __future__ import annotations

import json
from concurrent.futures import ProcessPoolExecutor
from itertools import pairwise
from pathlib import Path

import cv2
import numpy as np


def small(gray: np.ndarray) -> np.ndarray:
    return cv2.resize(gray, (360, 270), interpolation=cv2.INTER_AREA).astype(np.float32)


def copy_threshold(changes) -> float:
    """Change below which a frame is a copy of the one before, found from the film itself.

    Copies are never identical after video compression, and how much they differ depends on the scan:
    0.0-0.6 grey levels in the Library of Congress file, 1.1-1.7 in the Prelinger one. What holds in
    both is an empty gap between copies and real frames, so this returns the middle of the widest
    one. Without a clear gap (a factor of two) nothing is called a copy.
    """
    v = np.sort(np.maximum(np.asarray(changes, float), 0.5))
    lo, hi = int(0.05 * len(v)), int(0.6 * len(v))
    if hi - lo < 2:
        return 0.0
    gap = np.diff(np.log(v))[lo:hi]
    k = lo + int(gap.argmax())
    return float(np.sqrt(v[k] * v[k + 1])) if v[k + 1] >= 2 * v[k] else 0.0


def _chunk(video: str, out: str, start: int, end: int) -> list[dict]:
    v = cv2.VideoCapture(video)
    v.set(cv2.CAP_PROP_POS_FRAMES, max(start - 1, 0))
    grey = lambda f: cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)
    prev = small(grey(v.read()[1])) if start > 0 else None
    rows = []
    for i in range(start, end):
        ok, f = v.read()
        if not ok:
            break
        g = grey(f)
        s = small(g)
        change = float(np.abs(prev - s).mean()) if prev is not None else None
        prev = s
        cv2.imwrite(f"{out}/f{i:06d}.png", g, [cv2.IMWRITE_PNG_COMPRESSION, 1])
        rows.append({"frame": i, "change": None if change is None else round(change, 3), "mean": round(float(g.mean()), 1),
                     "sharpness": round(float(cv2.Laplacian(g, cv2.CV_64F).var()), 1)})
    return rows


def extract(video: Path, out: Path, start: int, end: int, workers: int = 4) -> list[dict]:
    """Write unique frames as f<source index>.png; no cropping, denoising or interpolation."""
    out.mkdir(parents=True, exist_ok=True)
    edges = np.linspace(start, end, workers + 1).astype(int)
    with ProcessPoolExecutor(workers) as ex:
        jobs = [ex.submit(_chunk, str(video), str(out), int(a), int(b)) for a, b in pairwise(edges)]
        rows = [r for j in jobs for r in j.result()]
    limit = copy_threshold([r["change"] for r in rows if r["change"] is not None])
    for r in rows:
        r["duplicate"] = r["change"] is not None and r["change"] < limit
        if r["duplicate"]:
            (out / f"f{r['frame']:06d}.png").unlink()
    (out.parent / "frame_quality.json").write_text(json.dumps({"copy_threshold": round(limit, 3), "frames": rows}))
    return rows

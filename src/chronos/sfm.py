"""Structure-from-motion runs with recorded configuration and metrics.

pycolmap aborts if torch is loaded in the same process, so this module must never import torch.
"""
from __future__ import annotations

import json
import shutil
import sqlite3
import time
from dataclasses import asdict, dataclass
from pathlib import Path

import cv2
import numpy as np


@dataclass
class SfmConfig:
    name: str
    frames: str
    start: int
    end: int
    stride: int = 6
    preprocess: str = "raw"        # raw | clahe
    mask: str = "none"             # none | road
    mapper: str = "incremental"    # incremental | global
    camera_model: str = "SIMPLE_RADIAL"
    focal_prior: float = 0.0       # pixels; 0 lets COLMAP guess
    overlap: int = 8
    max_features: int = 6000
    min_tri_angle: float = 0.5     # degrees; low because parallax is small when driving forward
    fix_focal: bool = True         # film alone cannot determine focal length (docs/RESULTS.md, E2)
    threads: int = 4


def select_frames(frames_dir: Path, start: int, end: int, stride: int) -> list[Path]:
    """Unique frames in [start, end), thinned by `stride` in *unique-frame* counts."""
    paths = [p for p in sorted(Path(frames_dir).glob("f*.png")) if start <= int(p.stem[1:]) < end]
    return paths[::stride]


def road_mask(h: int, w: int, horizon: float = 0.47, half_width_top: float = 0.10) -> np.ndarray:
    """Static mask (0 = ignore) for the carriageway, where nearly all moving traffic appears.

    It is a trapezoid opening downward from the vanishing region. It also discards static road
    texture, which is a deliberate trade: traffic would otherwise supply confident wrong matches.
    """
    m = np.full((h, w), 255, np.uint8)
    y0 = int(horizon * h)
    cx = w / 2
    pts = np.array([[cx - half_width_top * w, y0], [cx + half_width_top * w, y0],
                    [w, int(0.60 * h)], [w, h], [0, h], [0, int(0.60 * h)]], np.int32)
    cv2.fillPoly(m, [pts], 0)
    return m


def prepare(cfg: SfmConfig, run: Path) -> list[str]:
    img, msk = run / "images", run / "masks"
    for d in (img, msk):
        d.mkdir(parents=True, exist_ok=True)
    names = []
    for p in select_frames(Path(cfg.frames), cfg.start, cfg.end, cfg.stride):
        g = cv2.imread(str(p), cv2.IMREAD_GRAYSCALE)
        if cfg.preprocess == "clahe":
            g = cv2.createCLAHE(2.0, (8, 8)).apply(g)
        cv2.imwrite(str(img / p.name), g, [cv2.IMWRITE_PNG_COMPRESSION, 1])
        if cfg.mask == "road":
            cv2.imwrite(str(msk / f"{p.name}.png"), road_mask(*g.shape))
        names.append(p.name)
    return names


def matched_pairs(db: Path) -> list[tuple[int, int, int, int]]:
    """Verified pairs as (index gap, inliers, image_id1, image_id2), in filename order."""
    with sqlite3.connect(db) as c:
        names = dict(c.execute("select image_id, name from images"))
        rows = c.execute("select pair_id, rows from two_view_geometries").fetchall()
    order = {i: k for k, i in enumerate(sorted(names, key=names.get))}
    out = []
    for pair_id, n in rows:
        b = pair_id % 2147483647
        a = (pair_id - b) // 2147483647
        if a in order and b in order:
            out.append((abs(order[a] - order[b]), n, a, b))
    return out


def choose_initial_pair(pairs, min_inliers: int = 250) -> tuple[int, int]:
    """The best-matched pair among those with the longest baseline that still match well.

    Close pairs leave a second, false solution (sideways motion) almost as good as the true one.
    """
    good = [p for p in pairs if p[1] >= min_inliers]
    if not good:
        raise ValueError(f"no pair has {min_inliers} verified matches")
    gap = max(p[0] for p in good)
    best = max((p for p in good if p[0] == gap), key=lambda p: p[1])
    return best[2], best[3]


def facing_travel(rec) -> float:
    """Smallest cosine between viewing direction and overall direction of travel.

    A camera fixed facing forward on a vehicle must give a value near 1. The false forward-motion
    solution registers every image with low error, yet fails this test badly (0.09 to 0.57).
    """
    ims = sorted((i for i in rec.images.values() if i.has_pose), key=lambda i: i.name)
    d = ims[-1].projection_center() - ims[0].projection_center()
    d /= np.linalg.norm(d)
    return float(min(i.cam_from_world().rotation.matrix()[2] @ d for i in ims))


def features(cfg: SfmConfig, run_dir: Path) -> dict:
    """Write images and masks, then detect and match features into run_dir/db.db."""
    import pycolmap as pc

    run_dir = Path(run_dir)
    if run_dir.exists():
        shutil.rmtree(run_dir)
    run_dir.mkdir(parents=True)
    t0 = time.time()
    names = prepare(cfg, run_dir)
    db = run_dir / "db.db"
    reader = pc.ImageReaderOptions()
    reader.camera_model = cfg.camera_model
    if cfg.mask != "none":
        reader.mask_path = str(run_dir / "masks")
    if cfg.focal_prior > 0:
        h, w = cv2.imread(str(run_dir / "images" / names[0]), 0).shape
        reader.camera_params = ",".join(map(str, [cfg.focal_prior, w / 2, h / 2, 0.0]))
    ext = pc.FeatureExtractionOptions()
    ext.num_threads = cfg.threads
    ext.sift.max_num_features = cfg.max_features
    pc.extract_features(db, run_dir / "images", camera_mode=pc.CameraMode.SINGLE,
                        reader_options=reader, extraction_options=ext)
    t1 = time.time()
    mo = pc.FeatureMatchingOptions()
    mo.num_threads = cfg.threads
    po = pc.SequentialPairingOptions()
    po.overlap = cfg.overlap
    po.quadratic_overlap = True
    pc.match_sequential(db, matching_options=mo, pairing_options=po)
    return {"names": names, "features": round(t1 - t0, 1), "matching": round(time.time() - t1, 1)}


def run(cfg: SfmConfig, out: Path) -> dict:
    import pycolmap as pc

    run_dir = Path(out) / cfg.name
    ft = features(cfg, run_dir)
    names, db, t2 = ft.pop("names"), run_dir / "db.db", time.time()

    sparse = run_dir / "sparse"
    sparse.mkdir()
    if cfg.mapper == "global":
        recs = pc.global_mapping(db, run_dir / "images", sparse)
    else:
        o = pc.IncrementalPipelineOptions()
        o.num_threads = cfg.threads
        # COLMAP refuses forward-moving starting pairs by default (limit 0.95); all of ours are.
        o.mapper.init_max_forward_motion = 1.0
        o.mapper.init_min_tri_angle = 2.0
        o.mapper.init_min_num_inliers = 50
        o.mapper.abs_pose_min_num_inliers = 15
        o.mapper.filter_min_tri_angle = cfg.min_tri_angle
        o.triangulation.min_angle = cfg.min_tri_angle
        o.multiple_models = False
        o.init_image_id1, o.init_image_id2 = choose_initial_pair(matched_pairs(db))
        o.mapper.init_min_tri_angle = 1.0
        if cfg.fix_focal:
            o.ba_refine_focal_length = False
            o.ba_refine_extra_params = False
            o.ba_refine_principal_point = False
        recs = pc.incremental_mapping(db, run_dir / "images", sparse, options=o)
    t3 = time.time()

    metrics = {"config": asdict(cfg), "n_images": len(names), "n_models": len(recs),
               "seconds": {**ft, "mapping": round(t3 - t2, 1)},
               "facing_travel": [round(facing_travel(r), 3) for r in recs.values()],
               "models": [summarise(r) for r in sorted(recs.values(), key=lambda r: -r.num_reg_images())]}
    metrics["accepted"] = bool(recs) and max(metrics["facing_travel"]) > 0.98
    (run_dir / "metrics.json").write_text(json.dumps(metrics, indent=1))
    return metrics


def summarise(rec) -> dict:
    cam = next(iter(rec.cameras.values()))
    ang = triangulation_angles(rec)
    return {"registered": rec.num_reg_images(), "points": rec.num_points3D(),
            "mean_reproj_px": round(rec.compute_mean_reprojection_error(), 3),
            "mean_track": round(rec.compute_mean_track_length(), 2),
            "camera": cam.model.name if hasattr(cam.model, "name") else str(cam.model),
            "params": [round(float(x), 4) for x in cam.params],
            "tri_angle_deg_p10_p50_p90": [round(float(x), 2) for x in np.percentile(ang, [10, 50, 90])]
            if len(ang) else None}


def camera_centers(rec) -> tuple[list[str], np.ndarray]:
    ims = sorted((i for i in rec.images.values() if i.has_pose), key=lambda i: i.name)
    return [i.name for i in ims], np.array([i.projection_center() for i in ims])


def triangulation_angles(rec) -> np.ndarray:
    """Largest angle subtended at each 3D point by the cameras observing it, in degrees."""
    centers = {k: i.projection_center() for k, i in rec.images.items() if i.has_pose}
    out = []
    for p in rec.points3D.values():
        c = np.array([centers[e.image_id] for e in p.track.elements if e.image_id in centers])
        if len(c) < 2:
            continue
        r = c - p.xyz
        r /= np.linalg.norm(r, axis=1, keepdims=True)
        out.append(np.degrees(np.arccos(np.clip((r @ r.T).min(), -1, 1))))
    return np.array(out)

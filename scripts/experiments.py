"""E1, E2, E4, E5 and E8: every reconstruction run behind docs/RESULTS.md, including the failures.

usage: python scripts/experiments.py [--out runs/experiments] [--only name,name] [--workers 4]
       python scripts/experiments.py --repeat 5     (E4: how often does each solver fail?)

Three feature databases are built first; every other run re-solves one of them with a different focal
length or starting pair, so differences come from the solver and not from the features.
"""
import argparse
import json
import shutil
import sqlite3
import struct
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FRAMES = ROOT / "data/processed/film_loc/third_st/frames"
SECTION = {"start": 4900, "end": 5900, "stride": 8, "max_features": 4000, "threads": 2}
DATABASES = {"b_road": {"mask": "road"}, "b_none": {"mask": "none"}, "b_clahe": {"mask": "road", "preprocess": "clahe"}}
# name: (database, focal px, start) where start is None (solver chooses), a frame pair, or a solver name
RUNS = {
    "free_road": ("b_road", None, "defaults"), "free_none": ("b_none", None, "defaults"),
    **{f"sw_f{f}": ("b_road", f, None) for f in (1700, 2200, 2700, 3200, 3800, 4600)},
    **{f"ip_f3130_{a}_{b}": ("b_road", 3130, (a, b)) for a, b in ((4906, 5098), (5098, 5194), (5098, 5290), (5302, 5494))},
    "ip_f3200_5098_5290": ("b_road", 3200, (5098, 5290)), "ip_f4600_5098_5290": ("b_road", 4600, (5098, 5290)),
    "nomask_f3130_5098_5290": ("b_none", 3130, (5098, 5290)), "clahe_f3130_5098_5290": ("b_clahe", 3130, (5098, 5290)),
    **{f"global_f{f}": ("b_road", f, "global") for f in (3130, 3200, 4600)},
}

REPEATED = ["sw_f3200", "sw_f4600", "ip_f3200_5098_5290", "ip_f4600_5098_5290", "global_f3200", "global_f4600"]


def build(name, out):
    from chronos.sfm import SfmConfig, features
    t = time.time()
    features(SfmConfig(name=name, frames=str(FRAMES), **SECTION, **DATABASES[name]), Path(out) / "databases" / name)
    return name, round(time.time() - t)


def solve(name, out, seed=-1):
    import pycolmap as pc

    from chronos.sfm import facing_travel, summarise
    source, focal, start = RUNS[name]
    src, d = Path(out) / "databases" / source, Path(out) / (name if seed < 0 else f"repeats/{name}_s{seed}")
    shutil.rmtree(d, ignore_errors=True)
    (d / "sparse").mkdir(parents=True)
    shutil.copy(src / "db.db", d / "db.db")
    with sqlite3.connect(d / "db.db") as c:
        if focal:
            c.execute("update cameras set params=?, prior_focal_length=1", (struct.pack("<4d", focal, 720.0, 540.0, 0.0),))
        ids = {int(n[1:7]): i for i, n in c.execute("select image_id, name from images")}
    t = time.time()
    if start == "global":
        o = pc.GlobalPipelineOptions()
        o.random_seed = seed
        o.num_threads, o.multiple_models, o.mapper.min_tri_angle_deg, o.mapper.retriangulation.min_angle = 2, False, 0.5, 0.5
        o.mapper.bundle_adjustment.refine_focal_length = False
        o.mapper.bundle_adjustment.refine_extra_params = False
        o.mapper.bundle_adjustment.refine_principal_point = False
        recs = pc.global_mapping(d / "db.db", src / "images", d / "sparse", options=o)
    else:
        o = pc.IncrementalPipelineOptions()
        o.random_seed = seed
        o.num_threads = 1
        if start == "defaults":                 # E1: close to COLMAP defaults, focal length free
            o.mapper.init_min_tri_angle, o.triangulation.min_angle = 4.0, 1.5
        else:
            o.ba_refine_focal_length = o.ba_refine_extra_params = o.ba_refine_principal_point = False
            o.multiple_models, o.min_num_matches, o.triangulation.min_angle = False, 15, 0.5
            m = o.mapper
            m.init_max_forward_motion, m.filter_min_tri_angle, m.abs_pose_min_num_inliers = 1.0, 0.5, 15
            m.init_min_tri_angle, m.init_min_num_inliers = (1.0, 30) if start else (2.0, 50)
            if start:
                o.init_image_id1, o.init_image_id2 = (ids[min(ids, key=lambda k: abs(k - s))] for s in start)
        recs = pc.incremental_mapping(d / "db.db", src / "images", d / "sparse", options=o)
    r = {"name": name, "seed": seed, "database": source, "focal_px": focal, "start": start, "seconds": round(time.time() - t)}
    if recs:
        best = max(recs.values(), key=lambda x: x.num_reg_images())
        r |= summarise(best) | {"facing_travel": round(facing_travel(best), 3) if best.num_reg_images() > 2 else None}
    (d / "metrics.json").write_text(json.dumps(r, indent=1))
    return r


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default=str(ROOT / "runs/experiments"))
    ap.add_argument("--only", default="")
    ap.add_argument("--repeat", type=int, default=0)
    ap.add_argument("--workers", type=int, default=4)
    x = ap.parse_args()
    if x.repeat:
        jobs = [(n, k) for k in range(x.repeat) for n in REPEATED]
        with ProcessPoolExecutor(x.workers) as ex:
            got = list(ex.map(solve, [n for n, _ in jobs], [x.out] * len(jobs), [k for _, k in jobs]))
        table = {n: [{k: r.get(k) for k in ("seed", "registered", "mean_reproj_px", "facing_travel")} for r in got if r["name"] == n] for n in REPEATED}
        for n, rs in table.items():
            ok = sum(r["registered"] == 85 and r["facing_travel"] > 0.98 for r in rs)
            print(f"{n:22} correct {ok} of {len(rs)}  facing {[r['facing_travel'] for r in rs]}")
        (ROOT / "results/repeatability.json").write_text(json.dumps(table, indent=1))
        raise SystemExit
    todo = [n for n in RUNS if not x.only or n in x.only.split(",")]
    need = [d for d in DATABASES if any(RUNS[n][0] == d for n in todo) and not (Path(x.out) / "databases" / d / "db.db").exists()]
    with ProcessPoolExecutor(min(3, x.workers)) as ex:
        for name, s in ex.map(build, need, [x.out] * len(need)):
            print(f"database {name}: {s} s", flush=True)
    with ProcessPoolExecutor(x.workers) as ex:
        for r in ex.map(solve, todo, [x.out] * len(todo)):
            print(f"{r['name']:26} {r['seconds']:>4} s  registered {r.get('registered', 0):>2}  error {r.get('mean_reproj_px')}  facing {r.get('facing_travel')}", flush=True)

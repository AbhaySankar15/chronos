"""chronos acquire | frames | sfm | model | scene | walk | bundle"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
SCANS = yaml.safe_load((ROOT / "data/measurements/site.yaml").read_text())["scans"]


def frames_dir(scan: str) -> Path:
    return ROOT / f"data/processed/film_{scan}/third_st/frames"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="chronos", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("acquire", help="download evidence and verify checksums")
    a.add_argument("--all", action="store_true", help="include large optional files")
    fr = sub.add_parser("frames", help="extract unique film frames")
    fr.add_argument("--scan", choices=SCANS, default="loc")
    s = sub.add_parser("sfm", help="recover camera motion and 3D points")
    s.add_argument("--scan", choices=SCANS, default="loc")
    s.add_argument("--name", help="run name; default 'dense', or 'dense_<scan>' for another scan")
    s.add_argument("--focal", type=float, help="pixels; fixed, not refined")
    s.add_argument("--stride", type=int, default=5)
    s.add_argument("--range", type=int, nargs=2)
    s.add_argument("--preprocess", choices=["raw", "clahe"], default="raw")
    s.add_argument("--mask", choices=["road", "none"], default="road")
    s.add_argument("--threads", type=int, default=6)
    m = sub.add_parser("model", help="calibrate, validate, and build model, figures and viewer")
    m.add_argument("--run", default="dense")
    sub.add_parser("scene", help="build the walkable scene from measurements (about a minute)")
    sub.add_parser("bundle", help="pack the built scene into one zip for other people")
    w = sub.add_parser("walk", help="open the walkable scene in a browser")
    w.add_argument("--port", type=int, default=8906)
    w.add_argument("--no-browser", action="store_true")
    x = ap.parse_args(argv)

    if x.cmd == "acquire":
        from chronos.acquire import acquire
        res = acquire(include_optional=x.all)
        print(*(f"{i:32} {st}" for i, st in res), sep="\n")
        return int(any(st not in ("ok", "present, no checksum recorded") for _, st in res))
    if x.cmd == "frames":
        from chronos.film import extract
        rows = extract(ROOT / "data/raw" / SCANS[x.scan]["video"], frames_dir(x.scan), *SCANS[x.scan]["extract"])
        print(f"{sum(not r['duplicate'] for r in rows)} unique of {len(rows)} frames")
        return 0
    if x.cmd == "sfm":
        from chronos.sfm import SfmConfig, run
        scan = SCANS[x.scan]
        start, end = x.range or scan["solve"]
        name = x.name or ("dense" if x.scan == "loc" else f"dense_{x.scan}")
        r = run(SfmConfig(name=name, frames=str(frames_dir(x.scan)), start=start, end=end, stride=x.stride,
                          preprocess=x.preprocess, mask=x.mask, focal_prior=x.focal or scan["focal_px"], max_features=4000,
                          threads=x.threads), ROOT / "runs/sfm")
        print(json.dumps({k: r[k] for k in ("n_images", "seconds", "facing_travel", "accepted", "models")}, indent=1))
        return 0 if r["accepted"] else 1
    if x.cmd == "walk":
        from chronos.walk import serve
        return serve(ROOT, x.port, not x.no_browser)
    # steps in one group do not depend on each other and run together
    if x.cmd == "bundle":
        groups = ([["scene/bundle.py"]],)
    elif x.cmd == "scene":
        groups = ([["scene/textures.py"], ["scene/people.py"], ["scene/build_scene.py"]], [["scene/sky.py"]],
                  [["scene/bake.py"]], [["scene/package.py"]])
    else:
        groups = ([["metric_model.py", f"runs/sfm/{x.run}"]], [["skyline_heights.py"]],
                  [["build_model.py"], ["trajectory.py"]], [["make_viewer.py"], ["overlay.py"]])
    for group in groups:
        jobs = [subprocess.Popen([sys.executable, str(ROOT / "scripts" / c[0]), *c[1:]], cwd=ROOT) for c in group]
        codes = [j.wait() for j in jobs]
        if any(codes):
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

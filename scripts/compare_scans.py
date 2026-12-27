"""E9: does the result depend on which print and scan of the film is used? (results/scan_comparison.json)

usage: python scripts/compare_scans.py      after `chronos sfm` and `chronos sfm --scan prelinger`

Both scans go through the same steps with the same settings; nothing is tuned for the second one.
The prints come from one negative, so agreement shows robustness and is not independent evidence.
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

from chronos.calibrate import calibrate, load_run, load_site
from chronos.sfm import facing_travel

ROOT = Path(__file__).resolve().parents[1]
OFFSET = 1428                                    # source frame in scan 2 minus scan 1, to within 3 frames
site = load_site(ROOT / "data/measurements/site.yaml")
SIZE = {k: v["size"] for k, v in site.scans.items()}
out, cals = {}, {}
for scan, run in (("loc", "runs/sfm/dense"), ("prelinger", "runs/sfm/dense_prelinger")):
    rec = load_run(ROOT / run)
    c = cals[scan] = calibrate(rec, site)
    subprocess.run([sys.executable, str(ROOT / "scripts/skyline_heights.py"), run, scan, f"skyline_heights_{scan}"], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    sky = json.loads((ROOT / f"results/skyline_heights_{scan}.json").read_text())
    h = {b["id"]: [b["film_ft"], b["sigma_ft"], b["reading"]] for b in sky["buildings"] if "film_ft" in b}
    out[scan] = {"run": run, "registered": rec.num_reg_images(), "points": rec.num_points3D(), "reproj_px": round(rec.compute_mean_reprojection_error(), 3),
                 "reproj_px_at_first_scan_size": round(rec.compute_mean_reprojection_error() / SIZE[scan], 3), "track": round(rec.compute_mean_track_length(), 1),
                 "facing_travel": round(facing_travel(rec), 3), "focal_px_at_first_scan_size": [round(c.fit["focal_px"] / SIZE[scan]), round(c.fit["sigma_px"] / SIZE[scan])],
                 "camera_right_of_centre_m": round((c.left - c.right) / 2 * c.scale, 2), "path_m": round(float(c.stations[-1] - c.stations[0]), 1),
                 "crocker_station_m": None if c.next_wall_m is None else round(c.next_wall_m, 1), "wall_slopes": {k: round(v, 2) for k, v in c.seen_slope.items()},
                 "skyline_heights_ft": {k: h[k] for k in ("chronicle", "crocker", "palace") if k in h}, "palace_overhang": sky["overhang_test"]}
a, b = cals["loc"], cals["prelinger"]
fa, fb = (np.array([int(n[1:7]) for n in c.names]) for c in (a, b))
d = np.interp(fa + OFFSET, fb, b.stations) - a.stations
d = d[(fa + OFFSET >= fb[0]) & (fa + OFFSET <= fb[-1])]
out["same_moment_station_difference_m"] = {"mean": round(float(d.mean()), 2), "sd": round(float(d.std()), 2), "largest": round(float(np.abs(d).max()), 2), "frames": len(d)}
(ROOT / "results/scan_comparison.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))

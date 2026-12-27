"""E3: calibrate a reconstruction to metres, test it on held-out facts, and export it.

usage: python scripts/metric_model.py runs/sfm/dense
"""
import csv
import json
import sys
from pathlib import Path

import cv2
import numpy as np

from chronos.calibrate import calibrate, load_run, load_site
from chronos.georef import focal_from_tower
from chronos.metric import write_ply

ROOT = Path(__file__).resolve().parents[1]
run = ROOT / (sys.argv[1] if len(sys.argv) > 1 else "runs/sfm/dense")
rec = load_run(run)
f_used, cx, cy = next(iter(rec.cameras.values())).params[:3]
site = load_site(ROOT / "data/measurements/site.yaml")
STREET_W, STREET_W_SIG = site.street_w, site.street_sigma
GAUGE = 1.435                         # m; ASSUMED standard gauge for the cable track

cal = calibrate(rec, site)
names, B, fit, stn, W = cal.names, cal.basis, cal.fit, cal.stations, cal.left + cal.right
wl, wr, q, err, track = cal.left, cal.right, cal.points, cal.err, cal.track


def foe(name):
    """Image point the camera is moving towards (independent of focal length to first order)."""
    im = next(i for i in rec.images.values() if i.name == name)
    v = im.cam_from_world().rotation.matrix() @ B[1]
    return f_used * v[0] / v[2] + cx, f_used * v[1] / v[2] + cy


def frame_near(n, tol=8):
    """Registered frame closest to n. Refuses distant ones: a vanishing point from another part
    of the ride would silently give a wrong measurement."""
    best = min(names, key=lambda s: abs(int(s[1:7]) - n))
    if abs(int(best[1:7]) - n) > tol:
        raise LookupError(f"no registered frame within {tol} of {n} (nearest is {best})")
    return best


foes = np.array([foe(n) for n in names])

# ---- held-out check 1: Ferry Building tower --------------------------------------------------
es, ee = np.array(json.loads((ROOT / "data/measurements/modern_survey.json").read_text())["elevation_m"]).T
TOWER_X, TOWER_Y, TOWER_FRAME = 758.0, 321.0, 5301      # hand-measured tip, +/- 2 px
i = names.index(frame_near(TOWER_FRAME))
seg = (es >= -200) & (es <= -40)
grade = float(np.polyfit(es[seg], ee[seg], 1)[0])
cam_el = float(np.interp(stn[i], es, ee)) + 2.3
dist = 1225.0 - stn[i]
f_tower = focal_from_tower(foes[i][1] - TOWER_Y, dist, 3.3 + 74.7, cam_el, grade)
f_level = focal_from_tower(foes[i][1] - TOWER_Y, dist, 3.3 + 74.7, cam_el, 0.0)

# ---- camera height from the rails, then held-out check 2: Hearst Building height -------------
RAIL_Y, RAIL_XL, RAIL_XR, RAIL_FRAME = 667.0, 675.0, 831.0, 5101     # hand-measured, +/- 4 px
fy = foe(frame_near(RAIL_FRAME))[1]
cam_h = GAUGE * (RAIL_Y - fy) / (RAIL_XR - RAIL_XL)
rng = np.random.default_rng(0)
smooth = np.array([np.convolve(np.pad(c, 4, "edge"), np.ones(9) / 9, "valid") for c in foes.T]).T
jit = np.std(foes - smooth, axis=0)
grade_line = np.polyfit(es[seg], ee[seg], 1)


def roof_height(pick):
    """Height above local ground. Focal length only enters through the small ground correction."""
    fx, fy_ = foe(frame_near(int(pick["frame"])))
    cam = stn[names.index(frame_near(int(pick["frame"])))]
    line = (wr if pick["side"] == "right" else wl) * STREET_W / W
    x, y, sx, sy = (float(pick[k]) for k in ("x", "y", "sx", "sy"))
    s = float(pick["station_m"]) if pick["station_m"] else cam + fit["focal_px"] * line / abs(x - fx)
    drop = np.polyval(grade_line, s) - np.interp(s, es, ee)      # ground below the line of travel
    h = line * (fy_ - y) / abs(x - fx) + cam_h + drop
    n = 4000
    mc = (line * rng.normal(1, STREET_W_SIG / STREET_W, n) * (fy_ - y + rng.normal(0, np.hypot(sy, jit[1]), n))
          / (abs(x - fx) + rng.normal(0, np.hypot(sx, jit[0]), n))
          + cam_h * rng.normal(1, 0.1, n) + drop + rng.normal(0, 0.5, n))
    return {"building": pick["building"], "station_m": round(s, 1), "measured_ft": round(h / .3048, 1),
            "sigma_ft": round(float(np.std(mc)) / .3048, 1), "sanborn_ft": float(pick["printed_ft"]),
            "error_pct": round(100 * (h / .3048 / float(pick["printed_ft"]) - 1), 1), "note": pick["note"]}


rows = [ln for ln in (ROOT / "data/measurements/roof_picks.csv").read_text().splitlines() if not ln.startswith("#")]
heights = [roof_height(r) for r in csv.DictReader(rows)]

out = {
    "run": str(run.relative_to(ROOT)), "images_registered": rec.num_reg_images(), "points_total": rec.num_points3D(),
    "points_kept": len(q), "mean_reproj_px": round(rec.compute_mean_reprojection_error(), 3),
    "focal_used_px": f_used,
    "path": {"length_m": round(float(stn[-1] - stn[0]), 1), "from_station_m": round(float(stn[0]), 1),
             "to_station_m": round(float(stn[-1]), 1),
             "monotonic": bool((np.diff(stn) > 0).all()),
             "lateral_rms_m": round(float(np.std(cal.cams[:, 0]) * cal.scale), 3)},
    "camera_right_of_centre_m": round(float((wl - wr) / 2 / W * STREET_W), 2),
    "focal_from_walls_px": [round(fit["focal_px"]), round(fit["sigma_px"])],
    "walls_fitted": [{"name": a.name, "points": cal.wall_points[a.name], "corner_station_m": a.corner_m,
                      "plan_slope_mapped": a.slope, "plan_slope_recovered": round(cal.seen_slope[a.name], 2)} for a in site.walls],
    "heldout_crocker_station_m": {"predicted": None if cal.next_wall_m is None else round(cal.next_wall_m, 1),
                                  **site.held_out["crocker_wall_station_m"]},
    "heldout_focal_from_ferry_tower_px": [round(f_tower), round(f_tower * jit[1] / (foes[i][1] - TOWER_Y))], "same_if_street_assumed_level_px": round(f_level),
    "street_grade": round(grade, 5), "camera_height_m": round(cam_h, 2),
    "heldout_heights": heights,
    "vanishing_point_jitter_px": [round(float(v), 2) for v in jit],
}
(ROOT / "results/metric_model.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))

# ---- export ----------------------------------------------------------------------------------
P = np.c_[q[:, 0] * STREET_W / W, fit["station0_m"] + q[:, 1] / W * fit["metres_per_width"], q[:, 2] * STREET_W / W + cam_h]
grey = np.zeros(len(P))
imgs = {}
pts = [p for p in rec.points3D.values() if p.track.length() >= 4 and p.error < 2]
for k, p in enumerate(pts):
    e = p.track.elements[len(p.track.elements) // 2]
    im = rec.images[e.image_id]
    if im.name not in imgs:
        imgs[im.name] = cv2.imread(str(ROOT / "data/processed/film_loc/third_st/frames" / im.name), 0)
    x, y = im.points2D[e.point2D_idx].xy
    grey[k] = imgs[im.name][min(int(y), 1079), min(int(x), 1439)]
ok = (P[:, 2] > -3) & (P[:, 2] < 110) & (np.abs(P[:, 0]) < 60)
write_ply(ROOT / "results/third_market_sparse.ply", P[ok], np.c_[grey, grey, grey][ok])
np.savez_compressed(ROOT / "results/street_points.npz", P=P[ok], err=err[ok], track=track[ok], cams=np.c_[np.zeros(len(stn)), stn], names=names)
print("exported points:", int(ok.sum()))

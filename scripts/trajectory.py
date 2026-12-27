"""Camera path, speed and position uncertainty (results/trajectory.json and .png)."""
import json
from pathlib import Path

import matplotlib
import numpy as np

from chronos.calibrate import calibrate, load_run, load_site
from chronos.metric import facade_lines, good_points, path_basis

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
M = json.loads((ROOT / "results/metric_model.json").read_text())
recorded = lambda name, empty: json.loads(p.read_text()) if (p := ROOT / "results" / name).exists() else empty
# comparison runs come from scripts/experiments.py and are optional
runs = [r for r in recorded("experiments.json", [])
        if r["verdict"] == "accepted" and (ROOT / r["path"] / "sparse").exists()]


site = load_site(ROOT / "data/measurements/site.yaml")
rec = load_run(ROOT / M["run"])
cal = calibrate(rec, site)
names, f, lat, stn = cal.names, cal.focal_used, cal.cams[:, 0] * cal.scale, cal.stations
look = np.array([next(i for i in rec.images.values() if i.name == n).cam_from_world().rotation.matrix()[2] @ cal.basis.T for n in names])


def load(run):
    """Names and camera positions (sideways, along) in metres, for a run that need not see the calibration walls."""
    r = load_run(ROOT / run)
    names, C, B = path_basis(r)
    Q, L = (C - C[0]) @ B.T, np.linalg.norm(C[-1] - C[0])
    wl, wr = facade_lines((good_points(r)[0] - C[0]) @ B.T, 0.02 * L, 0.05 * L, 0.6 * L)
    return names, Q / (wl + wr) * site.street_w, float(next(iter(r.cameras.values())).params[0])


fr = np.array([int(n[1:7]) for n in names])
t = (fr - fr[0]) / 24.0                                        # file time; copies keep it uniform
ref = dict(zip(names, zip(stn, lat, strict=True), strict=True))

dev = []
for r in runs:
    if r["path"] == M["run"] or r["registered"] != 85:
        continue
    n2, Q2, f2 = load(r["path"])
    pairs = [(ref[n][0], ref[n][1], z * cal.along / cal.scale * f / f2, x) for n, x, z in zip(n2, Q2[:, 0], Q2[:, 1], strict=True) if n in ref]
    a = np.array(pairs)
    if len(a) < 10:
        continue
    ds, dl = a[:, 2] - a[:, 0], a[:, 3] - np.polyval(np.polyfit(a[:, 0], a[:, 3], 1), a[:, 0]) - (a[:, 1] - np.polyval(np.polyfit(a[:, 0], a[:, 1], 1), a[:, 0]))
    dev.append({"run": r["run"], "focal_px": round(f2), "frames_compared": len(a), "along_rms_m": round(float(np.std(ds)), 2), "sideways_rms_m": round(float(np.std(dl)), 3)})
    print(dev[-1])

if not dev:                                                    # comparison runs not on this machine: keep the record
    dev = recorded("trajectory.json", {}).get("agreement_between_runs", [])
fw, sfw = M["focal_from_walls_px"]
ft = M["heldout_focal_from_ferry_tower_px"][0]
anchor = np.mean([w["corner_station_m"] for w in M["walls_fitted"]])
sig = (anchor - stn) * sfw / fw                                # a wrong focal length stretches distances from the walls
speed = np.gradient(np.convolve(np.pad(stn, 3, "edge"), np.ones(7) / 7, "valid"), t)[3:-3]
heading = np.degrees(np.arctan2(look[:, 0], look[:, 1]))
pitch = np.degrees(np.arcsin(look[:, 2]))
out = {"path_m": M["path"]["length_m"], "path_sigma_m": round(M["path"]["length_m"] * sfw / fw, 1),
       "path_if_tower_focal_used_m": round(M["path"]["length_m"] * ft / fw, 1),
       "station_sigma_first_last_m": [round(float(sig[0]), 1), round(float(sig[-1]), 1)],
       "duration_s_as_transferred": round(float(t[-1]), 1),
       "speed_m_s_as_transferred": {"mean": round(float((stn[-1] - stn[0]) / t[-1]), 2), "min": round(float(speed.min()), 2), "max": round(float(speed.max()), 2)},
       "heading_deg_mean_sd": [round(float(heading.mean()), 2), round(float(heading.std()), 2)],
       "pitch_deg_mean_sd": [round(float(pitch.mean()), 2), round(float(pitch.std()), 2)], "agreement_between_runs": dev}
(ROOT / "results/trajectory.json").write_text(json.dumps(out, indent=1))
print(json.dumps({k: v for k, v in out.items() if k != "agreement_between_runs"}, indent=1))

INK, MUTED, BLUE = "#191919", "#666666", "#257de0"
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": MUTED, "text.color": INK, "axes.labelcolor": INK})
fig, ax = plt.subplots(3, 1, figsize=(11, 8), sharex=True)
ax[0].plot(stn, 100 * lat, color=BLUE, lw=2)
ax[0].set(ylabel="sideways position (cm)", ylim=(-60, 60))
ax[0].set_title("The recovered path is almost straight, though nothing forced it to be", loc="left", fontsize=11)
ax[1].plot(stn[3:-3], speed, color=BLUE, lw=2)
ax[1].set(ylabel="speed (m/s)", ylim=(0, None))
ax[1].set_title("Cable car speed, if the film was shot at the 16 frames per second it plays at", loc="left", fontsize=11)
ax[2].fill_between(stn, -sig, sig, color=BLUE, alpha=.25, lw=0)
ax[2].axhline(0, color=MUTED, lw=1)
ax[2].set(ylabel="error along street (m)", xlabel="metres along Market Street from the Hearst corner, towards the Ferry Building")
ax[2].set_title("Position along the street, one standard deviation, from focal length alone", loc="left", fontsize=11)
for a in ax:
    a.grid(axis="y", color="#e6e6e6", lw=.8)
fig.tight_layout()
fig.savefig(ROOT / "results/trajectory.png", dpi=130)

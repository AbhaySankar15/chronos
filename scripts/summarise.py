"""Collect every run, including rejected ones, into results/experiments.json and a figure."""
import json
from pathlib import Path

import matplotlib
import numpy as np
import pycolmap as pc

from chronos.metric import end_walls, facade_lines, good_points, path_basis
from chronos.sfm import facing_travel

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
START = {"free": "focal length free, solver near its defaults", "sw": "focal length fixed, solver chooses the starting pair",
         "ip": "focal length fixed, starting pair given", "nomask": "as ip, no road mask", "clahe": "as ip, contrast enhanced",
         "global": "focal length fixed, global solver", "dense": "all 196 frames, long-baseline starting pair"}
rows = []
runs = sorted(p for p in (ROOT / "runs/experiments").iterdir() if (p / "sparse").exists())
runs += [p for p in (ROOT / "runs/sfm/dense", ROOT / "runs/sfm/dense_prelinger") if (p / "sparse").exists()]
for d in runs:
    models = [p for p in (d / "sparse").iterdir() if p.is_dir()]
    r = {"run": d.name, "path": str(d.relative_to(ROOT)), "setup": START[d.name.split("_")[0]] + ("; second scan" if "prelinger" in d.name else "")}
    if not models:
        rows.append({**r, "registered": 0, "verdict": "no model: mapper could not start from this pair"})
        continue
    rec = max((pc.Reconstruction(p) for p in models), key=lambda m: m.num_reg_images())
    cam = next(iter(rec.cameras.values()))
    ft = facing_travel(rec) if rec.num_reg_images() > 2 else None
    r |= {"focal_px": round(float(cam.params[0])), "registered": rec.num_reg_images(), "points": rec.num_points3D(),
          "reproj_px": round(rec.compute_mean_reprojection_error(), 3), "track": round(rec.compute_mean_track_length(), 1),
          "facing_travel": None if ft is None else round(ft, 3)}
    good = rec.num_reg_images() >= 80 and ft is not None and ft > 0.98
    r["verdict"] = "accepted" if good else ("rejected: false sideways solution" if rec.num_reg_images() >= 80 else "failed: few frames registered")
    if good:
        _, C, B = path_basis(rec)
        q, L = (good_points(rec)[0] - C[0]) @ B.T, np.linalg.norm(C[-1] - C[0])
        wl, wr = facade_lines(q, 0.02 * L, 0.05 * L, 0.6 * L)
        w = end_walls(q, wl, wr)
        if w["right"]:
            r["hearst_depth_widths"] = round(max(w["right"], key=lambda t: t[1])[0], 3)
            r["hearst_depth_per_focal_x1000"] = round(1000 * r["hearst_depth_widths"] / r["focal_px"], 4)
        r["camera_offset_fraction"] = round(wr / (wl + wr), 3)
    rows.append(r)
(ROOT / "results/experiments.json").write_text(json.dumps(rows, indent=1))
for r in rows:
    print(f"{r['run']:28} f={r.get('focal_px', '-'):>5} reg={r['registered']:>3} err={r.get('reproj_px', '-'):>6} face={r.get('facing_travel')!s:>6} depth/f={r.get('hearst_depth_per_focal_x1000', '-'):>7} {r['verdict']}")

M = json.loads((ROOT / "results/metric_model.json").read_text())
sw = sorted((r for r in rows if r["verdict"] == "accepted" and r["run"].split("_")[0] in ("sw", "ip") and "hearst_depth_widths" in r), key=lambda r: r["focal_px"])
INK, BLUE, OCHRE, GREY = "#191919", "#257de0", "#f47230", "#666666"
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": GREY, "text.color": INK})
fig, ax = plt.subplots(1, 3, figsize=(14, 4.4))
f = [r["focal_px"] for r in sw]
ax[0].plot(f, [r["reproj_px"] for r in sw], "o", color=BLUE)
ax[0].set(ylim=(0, 1.2), xlabel="assumed focal length (px)", ylabel="reprojection error (px)", title="Film alone cannot tell the focal length")
ax[1].plot(f, [r["hearst_depth_widths"] for r in sw], "o", color=BLUE)
k = np.median([r["hearst_depth_widths"] / r["focal_px"] for r in sw])
ax[1].plot([0, 5000], [0, 5000 * k], color=GREY, lw=1)
ax[1].set(xlim=(0, 5000), ylim=(0, None), xlabel="assumed focal length (px)", ylabel="depth to Hearst wall (street widths)", title="A wrong value only stretches the street")
auto = json.loads((ROOT / "results/skyline_heights.json").read_text())
sky = {b["id"]: b for b in auto["buildings"]}
hand = {h["building"]: h for h in M["heldout_heights"]}
order = [("hearst", "Hearst Building"), ("chronicle", "Chronicle Building"), ("crocker", "Crocker Building (roof top)"), ("palace", "Palace Hotel")]
for y, (key, name) in zip(range(3, -1, -1), order, strict=True):
    h, a, first = hand[name], sky[key], y == 3
    if "film_ft" in a:
        ax[2].errorbar(a["film_ft"], y + .14, xerr=a["sigma_ft"], fmt="o", ms=8, color=BLUE, capsize=3, label="film, automatic (±1σ)" if y == 2 else None)
    ax[2].errorbar(h["measured_ft"], y - .14, xerr=h["sigma_ft"], fmt="o", ms=8, mfc="white", color=BLUE, capsize=3, label="film, hand-picked (±1σ)" if first else None)
    ax[2].plot(h["sanborn_ft"], y, "D", ms=8, color=OCHRE, label="printed on 1905 map" if first else None)
ax[2].set_yticks(range(3, -1, -1), [n.split(" (")[0] for _, n in order])
ax[2].set(xlim=(80, 180), ylim=(-0.6, 3.5), xlabel="height (ft)", title="Building heights, not used in the fit")
ax[2].legend(frameon=False, loc="upper center", bbox_to_anchor=(0.45, -0.16), ncol=3, fontsize=8.5)
for a in ax:
    a.grid(axis="y" if a is not ax[2] else "x", color="#e6e6e6", lw=.8)
    a.set_axisbelow(True)
fig.tight_layout()
fig.savefig(ROOT / "results/validation.png", dpi=130)

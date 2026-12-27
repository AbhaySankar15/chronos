"""E7: building heights from automatically detected skylines, with no hand-picked pixels.

usage: python scripts/skyline_heights.py [run] [scan] [output name]     (defaults: the calibrated run, loc)

Rules fixed before any height was computed: use columns whose ray meets the building line inside a
building's mapped front, trimmed 2 m at each end; take the median of per-frame medians; call the
result an upper limit when a skyline farther on, within 100 m, would show above it.

Two corrections were made after seeing results, neither using a printed height. The upper-limit rule
first compared heights without allowing for distance, and passed a 28 ft building as 155 ft. And the
stated uncertainty now includes roofs standing out from the wall, which the first version ignored.
"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import matplotlib
import numpy as np
import yaml

from chronos.calibrate import calibrate, load_run, load_site
from chronos.skyline import apparent_height, heights_on_facade, skyline

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
TRIM, BEHIND = 2.0, 100.0
OVERHANG_SIG = 1.0          # m; cornices and bays stand out from the mapped wall by an unknown amount of this order
M = json.loads((ROOT / "results/metric_model.json").read_text())
table = yaml.safe_load((ROOT / "data/measurements/buildings.yaml").read_text())["buildings"]
RUN = sys.argv[1] if len(sys.argv) > 1 else M["run"]
SCAN = sys.argv[2] if len(sys.argv) > 2 else "loc"
NAME = sys.argv[3] if len(sys.argv) > 3 else "skyline_heights"
rec = load_run(ROOT / RUN)
f, cx, cy = next(iter(rec.cameras.values())).params[:3]
site = load_site(ROOT / "data/measurements/site.yaml")
cal = calibrate(rec, site)
names, B, Q, wl, wr, scale, s0, per_unit = cal.names, cal.basis, cal.cams, cal.left, cal.right, cal.scale, cal.fit["station0_m"], cal.along
ims = {i.name: i for i in rec.images.values()}
el = np.array(json.loads((ROOT / "data/measurements/modern_survey.json").read_text())["elevation_m"])
seg = (el[:, 0] >= -200) & (el[:, 0] <= -40)
travel = np.polyfit(el[seg, 0], el[seg, 1], 1)


def one_frame(n):
    k = names.index(n)
    R = ims[n].cam_from_world().rotation.matrix() @ B.T
    v = R @ np.array([0.0, 1.0, 0.0])
    foe = f * v[0] / v[2] + cx
    y = skyline(cv2.imread(str(ROOT / "data/processed" / f"film_{SCAN}" / "third_st/frames" / n), 0), foe, site.scans[SCAN]["picture_top"])
    x = np.flatnonzero(~np.isnan(y))
    out = {}
    for side, line in (("south", wr), ("north", -wl)):
        a, u = heights_on_facade(x, y[x], f, cx, cy, R, Q[k], line)
        s = s0 + a * per_unit
        out[side] = np.c_[s, u * scale + M["camera_height_m"] + np.polyval(travel, s) - np.interp(s, el[:, 0], el[:, 1])]
    return out


with ThreadPoolExecutor(6) as ex:
    frames = list(ex.map(one_frame, names))


def front(side, lo, hi, columns=3):
    """Median height of each frame that sees at least `columns` skyline columns in [lo, hi].

    Short windows need columns=1: at 300 m, 2 m of building line covers about one pixel column.
    """
    h = [np.median(m[:, 1]) for fr in frames if (m := fr[side][(fr[side][:, 0] > lo) & (fr[side][:, 0] < hi)]).shape[0] >= columns]
    return np.array(h)


def shows_above(side, lo, hi, m):
    """Would any skyline beyond `hi` appear about as high as m when seen over this building?"""
    used = [k for k, fr in enumerate(frames) if ((fr[side][:, 0] > lo) & (fr[side][:, 0] < hi)).sum() >= 3]
    cam, mid, c = s0 + np.median(Q[used, 1]) * per_unit, (lo + hi) / 2, M["camera_height_m"]
    for s in np.arange(hi, hi + BEHIND, 5):
        z = front(side, s, s + 5, 1)
        if len(z) >= 10 and apparent_height(np.median(z), c, mid - cam, s + 2.5 - cam) > 0.95 * m:
            return True
    return False


rows = []
for b in table:
    lo, hi = b["station_m"]
    h = front(b["side"], lo + TRIM, hi - TRIM) if hi - lo > 2 * TRIM + 1 else np.array([])
    r = {"id": b["id"], "building": b["name"], "side": b["side"], "station_m": b["station_m"],
         "printed_ft": b.get("height_ft_printed"), "frames": len(h)}
    if len(h) >= 10:
        m = float(np.median(h))
        line = (wr if b["side"] == "south" else wl) * scale
        syst = np.sqrt((m * site.street_sigma / site.street_w) ** 2 + (m * OVERHANG_SIG / line) ** 2 + (0.1 * M["camera_height_m"]) ** 2 + 0.5 ** 2)
        r |= {"film_ft": round(m / .3048, 1), "sigma_ft": round(float(np.hypot(np.std(h), syst)) / .3048, 1),
              "reading": "upper limit" if shows_above(b["side"], lo + TRIM, hi - TRIM, m) else "height"}
        if r["printed_ft"]:
            r["error_pct"] = round(100 * (r["film_ft"] / r["printed_ft"] - 1), 1)
    rows.append(r)

def overhang(side, end, floor_ft):
    """AFTER THE FACT, not part of the fixed rules: does a roofline standing out over the street explain a misfit?

    A roof edge nearer the camera's path than the mapped wall looks too far away and too tall by one
    and the same ratio. The ratio comes from where the roof ends on the film against the map, never
    from a printed height; dividing the height by it is then a prediction.
    """
    line, got = (wr if side == "south" else wl) * scale, []
    for k, fr in enumerate(frames):
        cam = s0 + Q[k, 1] * per_unit
        m = fr[side][(fr[side][:, 0] > end - 70) & (fr[side][:, 0] < end + 100)]
        m = m[np.argsort(m[:, 0])]
        tall = np.flatnonzero(m[:, 1] > floor_ft * .3048)
        if len(m) < 15 or len(tall) == 0 or tall[-1] + 1 >= len(m):
            continue
        edge = (m[tall[-1], 0] + m[tall[-1] + 1, 0]) / 2
        roof = m[m[:, 0] < edge - 5, 1]
        if len(roof) >= 3:
            r = (edge - cam) / (end - cam)
            c = M["camera_height_m"]
            got.append((edge, r, line * (1 - 1 / r), np.median(roof) / .3048, ((np.median(roof) - c) / r + c) / .3048))
    return np.array(got)


palace = next(b for b in table if b["id"] == "palace")
o = overhang("south", palace["station_m"][1], 105)
after = {"building": "Palace Hotel", "status": "explanation found after seeing the misfit; not a passed prediction", "frames": len(o),
         "far_edge_on_map_m": palace["station_m"][1], "far_edge_on_film_m": round(float(np.median(o[:, 0])), 1),
         "implied_overhang_m_p10_p50_p90": [round(float(v), 2) for v in np.percentile(o[:, 2], [10, 50, 90])],
         "height_before_ft": round(float(np.median(o[:, 3])), 1), "height_after_ft": round(float(np.median(o[:, 4])), 1),
         "height_after_sd_ft": round(float(np.std(o[:, 4])), 1), "printed_ft": palace["height_ft_printed"]}
print(after)
(ROOT / f"results/{NAME}.json").write_text(json.dumps({"run": RUN, "scan": SCAN, "frames": len(frames), "buildings": rows, "overhang_test": after}, indent=1))
for r in rows:
    print(f"{r['id']:10} {r['side']:5} {r['station_m']!s:16} frames={r['frames']:>3} film={r.get('film_ft', '-'):>6} ± {r.get('sigma_ft', '-'):>5} printed={r['printed_ft']!s:>5} {r.get('error_pct', '')!s:>6} {r.get('reading', 'no reading')}")

INK, MUTED, BLUE, ORANGE = "#191919", "#666666", "#257de0", "#f47230"
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": MUTED, "text.color": INK, "axes.labelcolor": INK})
fig, axes = plt.subplots(2, 1, figsize=(12, 7.2), sharex=True, sharey=True)
for ax, side, title in zip(axes, ("north", "south"), ("North side of Market Street", "South side of Market Street"), strict=True):
    c = np.arange(-60, 260, 2.0)
    band = [front(side, s, s + 2, 1) for s in c]
    ok = np.array([len(z) >= 10 for z in band])
    med, p10, p90 = (np.array([np.percentile(z, p) / .3048 if k else np.nan for z, k in zip(band, ok, strict=True)]) for p in (50, 10, 90))
    ax.fill_between(c + 1, p10, p90, color=BLUE, alpha=.18, lw=0, label="film, middle 80% of frames")
    ax.plot(c + 1, med, color=BLUE, lw=2, label="film, median skyline")
    first = True
    for b in table:
        if b["side"] == side and b.get("height_ft_printed"):
            a, z = b["station_m"]
            ax.plot([a, z], [b["height_ft_printed"]] * 2, color=ORANGE, lw=3, solid_capstyle="round", label="printed on 1905 map" if first else None)
            first = False
            if b["height_ft_printed"] > 100:
                ax.text((a + z) / 2, b["height_ft_printed"] - 6, b["name"].split(" (")[0].replace(" Building", ""), ha="center", va="top", color=INK, fontsize=9)
    ax.set_title(title, loc="left", fontsize=11)
    ax.set(ylabel="height above street (ft)", ylim=(0, 240), xlim=(-62, 260))
    ax.grid(axis="y", color="#e6e6e6", lw=.8)
    ax.set_axisbelow(True)
axes[0].legend(frameon=False, loc="upper right", ncol=3)
axes[1].set_xlabel("metres along Market Street from the Hearst corner, towards the Ferry Building")
fig.tight_layout()
fig.savefig(ROOT / f"results/{NAME}.png", dpi=130)

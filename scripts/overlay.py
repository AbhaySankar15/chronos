"""Draw the mapped blocks on film frames through the recovered cameras (results/overlay.jpg)."""
import json
import sys
from pathlib import Path

import cv2
import numpy as np
import yaml

from chronos.calibrate import calibrate, load_run, load_site

ROOT = Path(__file__).resolve().parents[1]
M = json.loads((ROOT / "results/metric_model.json").read_text())
prov = {b["id"]: b for b in json.loads((ROOT / "results/third_market_1906.provenance.json").read_text())["buildings"]}
table = yaml.safe_load((ROOT / "data/measurements/buildings.yaml").read_text())["buildings"]
rec = load_run(ROOT / M["run"])
cal = calibrate(rec, load_site(ROOT / "data/measurements/site.yaml"))
names, B, stn, f = cal.names, cal.basis, cal.stations, cal.fit["focal_px"]
right, left = cal.right * cal.scale, cal.left * cal.scale
ims = {i.name: i for i in rec.images.values()}
el = np.array(json.loads((ROOT / "data/measurements/modern_survey.json").read_text())["elevation_m"])
ground = lambda s: np.interp(s, el[:, 0], el[:, 1])
COL = {"corroborated": (120, 230, 140), "observed": (255, 190, 90), "inferred": (70, 190, 255)}

panels = []
for want in map(int, sys.argv[1:] or (4501, 4700, 5000, 5300)):
    n = min(names, key=lambda s: abs(int(s[1:7]) - want))
    k = names.index(n)
    R = ims[n].cam_from_world().rotation.matrix() @ B.T            # street axes -> camera
    slope = M["street_grade"]
    cam = np.array([0, stn[k], ground(stn[k]) + M["camera_height_m"]])
    img = cv2.cvtColor(cv2.imread(str(ROOT / "data/processed/film_loc/third_st/frames" / n), 0), cv2.COLOR_GRAY2BGR)

    def proj(p, cam=cam, slope=slope, R=R):
        d = np.asarray(p, float) - cam
        d[2] -= slope * d[1]                                        # basis "forward" climbs with the street
        v = R @ d
        return None if v[2] < 3 else (int(f * v[0] / v[2] + 720), int(f * v[1] / v[2] + 540))

    for b in table:
        sgn, line = (1, right) if b["side"] == "south" else (-1, -left)
        h = next(c["value"] for c in prov[b["id"]]["claims"] if c["attribute"] == "height")
        s0, s1 = (max(v, stn[k] + 12) for v in b["station_m"])
        if s1 - s0 < 1:
            continue
        plan = b.get("plan") or [[s0, 0], [s1, 0], [s1, 6], [s0, 6]]
        ring = [(line + sgn * o, s) for s, o in plan if s > stn[k] + 5]
        col = COL.get(prov[b["id"]]["display_level"], (200, 200, 200))
        for i, (x, s) in enumerate(ring):
            x2, s2 = ring[(i + 1) % len(ring)]
            for a, c in (((x, s, ground(s)), (x, s, ground(s) + h)), ((x, s, ground(s) + h), (x2, s2, ground(s2) + h))):
                if abs(x - line) < 26 and abs(x2 - line) < 26 and (pa := proj(a)) and (pc_ := proj(c)):
                    cv2.line(img, pa, pc_, col, 2, cv2.LINE_AA)
    cv2.putText(img, f"source frame {int(n[1:7])}, {-stn[k]:.0f} m before the Hearst corner", (16, 1062), 0, 1.0, (255, 255, 255), 2, cv2.LINE_AA)
    panels.append(cv2.resize(img, (1000, 750), interpolation=cv2.INTER_AREA))
if len(panels) % 2:
    panels.append(np.zeros_like(panels[0]))
cv2.imwrite(str(ROOT / "results/overlay.jpg"), np.vstack([np.hstack(panels[i:i + 2]) for i in range(0, len(panels), 2)]), [cv2.IMWRITE_JPEG_QUALITY, 88])

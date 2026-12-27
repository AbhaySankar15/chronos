"""Build the walkable scene's geometry and the historical cameras to check it against.

usage: python scripts/scene/build_scene.py       writes build/scene/{call,street}.npz and cameras.json
"""
import json
from pathlib import Path

import call_building
import numpy as np
import street
import yaml
from scipy.interpolate import make_smoothing_spline

from chronos import photo
from chronos.calibrate import calibrate, load_run, load_site

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "build/scene"
FT = 0.3048


def photo_cameras(spec: dict) -> photo.Solution:
    x0 = spec["west_end_station_m"]
    ph = [{"name": k, "size": v["size"], "start": v["start"], "focal": v["focal"], "picks": v["picks"]} for k, v in spec["photos"].items()]
    lv = spec["levels"]
    start = {"ground": 0, "belt_1": lv["belt_1"][0], "belt_2": lv["belt_2"][0], "string_a": lv["string_a"][0], "string_b": lv["string_b"][0]}
    return photo.solve(ph, x0, x0 + spec["width_ft"] * FT, -spec["depth_ft"] * FT, {k: v * FT for k, v in start.items()})


def film_cameras(scan: str, gz) -> list[dict]:
    """Cameras of one film scan in world axes: x along the street, y to the left, z up."""
    run = ROOT / {"loc": "runs/sfm/dense", "prelinger": "runs/sfm/dense_prelinger"}[scan]
    rec, site = load_run(run), load_site(ROOT / "data/measurements/site.yaml")
    cal = calibrate(rec, site)
    ims = {i.name: i for i in rec.images.values()}
    cam = next(iter(rec.cameras.values()))
    y = (cal.left - cal.right) * cal.scale / 2                               # how far right of the centre the camera rides
    slope = (float(gz(np.array(-40.0))) - float(gz(np.array(-230.0)))) / 190
    tilt = np.array([[1, 0, 0], [0, 1, 0], [0, -slope, 1]])                  # path climbs with the street
    swap = np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1.0]])                    # world -> (right, forward, up)
    out = []
    for n, x, c in zip(cal.names, cal.stations, cal.cams, strict=True):
        R = ims[n].cam_from_world().rotation.matrix() @ cal.basis.T @ tilt @ swap
        u, _, vt = np.linalg.svd(R)
        out.append({"name": f"{scan}_{n[1:7]}", "image": f"data/processed/film_{scan}/third_st/frames/{n}", "size": [cam.width, cam.height],
                        "focal": cal.fit["focal_px"], "pp": [float(cam.params[1]), float(cam.params[2])], "R": (u @ vt).tolist(),
                        "centre": [float(x), float(-y - c[0] * cal.scale), float(gz(np.array(x))) + 2.09 + 0.0]})
    return out


EYE = {                             # places to stand, for looking at the result: position, target
    "eye_corner": ([-22, -5, 1.7], [-46, -20, 13]), "eye_west": ([-84, 4, 1.7], [-46, -19, 16]), "eye_door": ([-47.6, -10.5, 1.7], [-47.6, -21, 4.0]),
    "eye_third": ([-20, -34, 1.7], [-38, -24, 7]), "eye_track": ([-90, 0, 1.7], [-20, -2, 1.0]), "eye_up": ([-28, -9, 1.7], [-44, -24, 40]),
}


def eye_cameras(gz) -> list[dict]:
    from scipy.spatial.transform import Rotation
    out = []
    for n, (c, t) in EYE.items():
        c, t = np.array(c, float), np.array(t, float)
        c[2] += float(gz(c[0]))
        out.append({"name": n, "size": [1600, 1000], "focal": 1000, "pp": [800, 500], "R": Rotation.from_rotvec(photo.look_at(c, t)).as_matrix().tolist(), "centre": c.tolist()})
    return out


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    spec = yaml.safe_load((ROOT / "data/measurements/facades/call.yaml").read_text())
    st = yaml.safe_load((ROOT / "data/measurements/street.yaml").read_text())
    table = yaml.safe_load((ROOT / "data/measurements/buildings.yaml").read_text())["buildings"]
    prov = {b["id"]: b for b in json.loads((ROOT / "results/third_market_1906.provenance.json").read_text())["buildings"]}
    el = np.array(json.loads((ROOT / "data/measurements/modern_survey.json").read_text())["elevation_m"])
    mid = spec["west_end_station_m"] + spec["width_ft"] * FT / 2
    smooth = make_smoothing_spline(el[:, 0], el[:, 1], lam=3e4)              # climbs to Third, then falls towards the bay
    gz = lambda x: smooth(np.asarray(x, float)) - smooth(mid)
    line = -st["width_m"] / 2
    call = call_building.build(spec, line, 0.12)
    call.save(OUT / "call.npz")
    ground, walk = street.build(st, table, prov, gz, line)
    walk["solid"] += [street.outline(call_building.footprint(spec, line))]
    walk |= {"ground": [[float(x), round(float(gz(x)), 4)] for x in range(-240, 221, 5)], "bounds": [-150, -26, 60, 18], "start": [-80, 5, -33]}
    (OUT / "walk.json").write_text(json.dumps(walk))
    levels = {f"call|{k}": v for k, v in spec["evidence"].items()}
    levels |= {"street|paving": st["paving_evidence"], "street|tracks": st["tracks"]["evidence"], "street|kerbs": st["kerb_evidence"], "street|posts": st["posts"]["evidence"],
               "street|stand-ins": {"level": "unbuilt", "sources": ["sanborn1905-v2_p133-134"], "note": "Plain block at the mapped size. This building has not been modelled yet."}}
    (OUT / "evidence.json").write_text(json.dumps(levels, indent=1))
    ground.save(OUT / "street.npz")
    print(f"call {call.triangles():,} triangles, street {ground.triangles():,}")
    sol = photo_cameras(spec)
    from scipy.spatial.transform import Rotation
    cams = []
    for v in sol.views:
        c = v.centre + [0, line, 0.12]
        cams.append({"name": v.name, "image": "data/raw/" + spec["photos"][v.name]["file"], "size": list(v.size), "focal": v.focal, "pp": v.pp.tolist(),
                         "R": Rotation.from_rotvec(v.rot).as_matrix().tolist(), "centre": c.tolist()})
    k = {"ft": {n: round(z / FT, 1) for n, z in sol.levels.items()}, "sigma_ft": {n: round(s / FT, 1) for n, s in sol.sigma.items() if np.isscalar(s)},
         "depth_ft": round(-sol.depth / FT, 1), "rms_px": {n: round(r, 1) for n, r in sol.residual_px.items()}}
    print(json.dumps(k))
    (OUT / "cameras.json").write_text(json.dumps({"photos": cams, "film": film_cameras("loc", gz) + film_cameras("prelinger", gz),
                                                  "extra": eye_cameras(gz), "sun": st["sun"], "ground": [[float(x), float(gz(x))] for x in range(-240, 221, 5)], "photo_fit": k}))


if __name__ == "__main__":
    main()

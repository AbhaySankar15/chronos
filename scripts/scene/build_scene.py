"""Build the walkable scene's geometry and the historical cameras to check it against.

usage: python scripts/scene/build_scene.py       writes build/scene/<building>.npz, walk.json, evidence.json and cameras.json
"""
import hashlib
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import call_building
import extras
import fronts
import numpy as np
import photo_1902
import photo_lots
import street
import yaml
from materials import PLAIN, TEXTURES, texture
from scipy.interpolate import make_smoothing_spline

from chronos import photo
from chronos.calibrate import calibrate, load_run, load_site
from chronos.solid import polygons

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
    if not (run / "sparse").exists():
        print(f"no solved cameras for the {scan} film scan, so its frames are left out of the comparison (key C)")
        return []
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
    "eye_hearst": ([-24, 6, 1.7], [-2, -24, 14]), "eye_south": ([-5, 6, 1.7], [60, -18, 12]), "eye_palace": ([62, 6, 1.7], [110, -18, 13]), "eye_north": ([-70, -8, 1.7], [-20, 18, 14]), "eye_mutual": ([-20, -8, 1.7], [-18, 20, 27]),
    "eye_chronicle": ([22, -6, 1.7], [54, 22, 17]), "eye_shops": ([78, -5, 1.7], [118, 18, 9]), "eye_crocker": ([196, 2, 1.7], [160, 20, 20]), "eye_ferry": ([-30, 0, 1.7], [60, -1, 7]), "eye_back": ([40, 2, 1.7], [-60, -3, 14]), "eye_annex": ([-104, 2, 1.7], [-72, -18, 10]),
    "eye_block": ([-128, 4, 1.7], [-150, -20, 9]), "eye_vail": ([-176, 9, 1.7], [-172, -20, 11]), "eye_history": ([-110, 7, 1.7], [-108, -20, 12]), "eye_grant": ([-168, 0, 1.7], [-120, 22, 6]), "eye_island": ([-200, 1.5, 1.7], [-150, 4, 3]), "eye_phelan": ([-150, 0, 1.7], [-178, 24, 11]),
    "eye_fountain": ([15.5, 9.5, 1.7], [24, 14.2, 3.6]), "eye_hotel": ([40, 17, 1.7], [112, -18, 17]), "eye_monad": ([14, 12, 1.7], [48, -18, 19]),
    "eye_crowd": ([-52, -14.2, 1.65], [-30, -12.2, 1.5]), "eye_road": ([-20, 7.5, 1.65], [-60, -2, 1.9]), "eye_walk": ([-100, 15, 1.65], [-80, 14.6, 1.5]),
    "eye_kearny": ([12, 24, 1.7], [44, 50, 14]), "eye_wood": ([-68, 2, 1.7], [-48, 18, 7]), "eye_thirdst": ([-25, -14, 1.7], [-26, -70, 6]), "eye_car": ([4.5, -3.2, 1.7], [-1, 2, 1.9]), "eye_shed": ([15, -15.2, 1.7], [40, -16, 2.4]), "eye_westend": ([-158, -1, 1.7], [-260, 0, 6]), "eye_eastend": ([206, 1, 1.7], [300, 0, 5]), "eye_pave": ([-88, 13.5, 1.7], [-60, 15.5, 2.6]), "eye_wagon": ([-65, -5.5, 1.7], [-71, -9, 1.2]), "eye_shopfront": ([-52, 12.5, 1.7], [-49, 19, 2.6]), "eye_bank": ([-19, 7, 1.7], [-19.4, 19, 5.5]), "above": ([-90, 10, 95], [10, 0, 5]),
}


def slope():
    """Height of the street along Market, 0 in the middle of the Call Building's front."""
    el = np.array(json.loads((ROOT / "data/measurements/modern_survey.json").read_text())["elevation_m"])
    smooth = make_smoothing_spline(el[:, 0], el[:, 1], lam=3e4)              # climbs to Third, then falls towards the bay
    return lambda x: smooth(np.asarray(x, float)) - smooth(-49.07)


def one(job) -> tuple:
    """Build one part of the scene in its own process and save it, unless nothing that shapes it has changed since last time."""
    name, spec, stamp = job
    note = OUT / f"{name}.done.json"
    if note.exists() and (OUT / f"{name}.npz").exists():
        old = json.loads(note.read_text())
        if old["stamp"] == stamp:
            return tuple(old["result"])
    result = make(name, spec)
    note.write_text(json.dumps({"stamp": stamp, "result": result}))
    return result


def make(name: str, spec: dict) -> tuple:
    if name == "call":
        s = call_building.build(spec, *spec.pop("place"))
        s.save(OUT / "call.npz")
        return name, s.triangles(), sorted({p for _, p in s.data}), []
    k = fronts.build(name, spec, slope())
    k.s.move(y=spec.get("move_y", 0.0))
    k.s.save(OUT / f"{name}.npz")
    return name, k.s.triangles(), sorted({p for _, p in k.s.data}), getattr(k, "round", [])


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
    measured = yaml.safe_load((ROOT / "data/measurements/facades/fronts.yaml").read_text())
    shared = measured.pop("defaults")
    filler = extras.neighbours()
    for b in (*measured.values(), *filler.values()):                         # north-side plans are written for a line at 18.5
        b["move_y"] = st["north_line_m"] - st["width_m"] / 2 if min(p[1] for p in b["plan"]) > 0 else 0.0
    gz, line = slope(), -st["width_m"] / 2 - spec["set_back_m"]
    base = .12
    ground, walk = street.build(st, gz)
    ground.save(OUT / "street.npz")
    code = b"".join((ROOT / p).read_bytes() for p in ("scripts/scene/fronts.py", "scripts/scene/specials.py", "scripts/scene/call_building.py", "src/chronos/solid.py", "data/measurements/modern_survey.json", "scripts/scene/build_scene.py"))
    stamp = lambda spec: hashlib.sha256(code + json.dumps(spec, sort_keys=True).encode()).hexdigest()
    jobs = [("call", spec | {"place": (line, base)}), *measured.items(), *filler.items()]
    keep = {n for n, _ in jobs} | {"street", "distant"}
    for old in [*OUT.glob("*.npz"), *OUT.glob("*.done.json")]:
        if old.name.split(".")[0] not in keep:
            old.unlink()
    levels = {f"call|{k}": v for k, v in spec["evidence"].items()}
    levels |= {"street|paving": st["paving_evidence"], "street|tracks": st["tracks"]["evidence"], "street|kerbs": st["kerb_evidence"], "street|posts": st["posts"]["evidence"], "street|island": st["island"]["evidence"], "street|fountain": st["fountain"]["evidence"], "street|wire_poles": st["posts"]["wire_evidence"]}
    names, total, missing = {"call": spec["name"], "street": "Market Street"}, ground.triangles(), []
    with ProcessPoolExecutor(6) as pool:
        for n, t, parts, posts in pool.map(one, [(n, b, stamp(b)) for n, b in jobs]):
            total += t
            walk["round"] += posts
            if n == "call":
                continue
            b = measured.get(n) or filler[n]
            names[n] = b["name"] if n in measured else "Neighbouring building"
            for p in parts:
                e = b["evidence"].get(p) or shared.get(p)
                levels[f"{n}|{p}"] = e
                missing += [f"{n}|{p}"] if e is None else []
    if missing:
        raise SystemExit(f"no evidence note for {missing}")
    undefined = {m for f in OUT.glob("*.npz") for m in (k.split("|")[1] for k in np.load(f).files) if m not in PLAIN and texture(m)[0] not in TEXTURES}
    if undefined:
        raise SystemExit(f"materials without a colour or texture: {sorted(undefined)}")
    far, ev = extras.distant(gz, st["north_line_m"])
    far.save(OUT / "distant.npz")
    cars, moving, ev2 = extras.traffic(gz)
    for old in OUT.glob("go-*.npz"):
        old.unlink()
    for n, c in cars.items():
        c.save(OUT / f"{n}.npz")
    levels |= ev | ev2 | {"crowd|people": {"level": "inferred", "sources": ["film-prelinger-4k", "hecht-562", "strike-1902", "film-loc-00694419"], "note": "Dress and hats follow the film and a photograph of March 1905; cable-car crews wear the caps and double rows of buttons shown in a book of 1902, and the policeman follows a film of 1903. Nobody here is a real person: faces, places and walks are invented, and the body shapes come from a modern public-domain model."},
                          "crowd|horses": {"level": "inferred", "sources": ["film-prelinger-4k"], "note": "Horses pulled most of the traffic in the film. Their build, colours and harness are typical, not copied from one animal."}}
    names |= {"distant": "Farther along Market Street", "crowd": "Passers-by"} | {n: "Street traffic" for n in cars}
    total += far.triangles() + sum(c.triangles() for c in cars.values())
    walk["solid"] += [street.outline(p) for p in polygons(call_building.footprint(spec, line))]
    walk["solid"] += [{"outer": [[float(q[0]), float(q[1]) + b["move_y"]] for q in b["plan"]], "holes": []} for b in (*measured.values(), *filler.values())]
    walk["traffic"] = moving
    walk |= {"ground": [[float(x), round(float(gz(x)), 4)] for x in range(-430, 436, 5)], "bounds": [-214, -108, 212, 108], "start": [-88, 4.5, -20]}
    (OUT / "walk.json").write_text(json.dumps(walk))
    (OUT / "evidence.json").write_text(json.dumps(levels, indent=1))
    (OUT / "names.json").write_text(json.dumps(names))
    print(f"{total:,} triangles in {len(names)} pieces")
    sol = photo_cameras(spec)
    from scipy.spatial.transform import Rotation
    cams = []
    for v in sol.views:
        c = v.centre + [0, line, base]
        cams.append({"name": v.name, "image": "data/raw/" + spec["photos"][v.name]["file"], "size": list(v.size), "focal": v.focal, "pp": v.pp.tolist(),
                         "R": Rotation.from_rotvec(v.rot).as_matrix().tolist(), "centre": c.tolist()})
    cams.append(photo_1902.camera())
    v = photo_lots.chain()["hecht_562"][0]
    cams.append({"name": "hecht_1905", "image": photo_lots.SPEC["photos"]["hecht_562"]["image"], "size": list(v.size), "focal": v.focal, "pp": v.pp.tolist(), "R": Rotation.from_rotvec(v.rot).as_matrix().tolist(), "centre": v.centre.tolist()})
    k = {"ft": {n: round(z / FT, 1) for n, z in sol.levels.items()}, "sigma_ft": {n: round(s / FT, 1) for n, s in sol.sigma.items() if np.isscalar(s)},
         "depth_ft": round(-sol.depth / FT, 1), "rms_px": {n: round(r, 1) for n, r in sol.residual_px.items()}}
    print(json.dumps(k))
    (OUT / "cameras.json").write_text(json.dumps({"photos": cams, "film": film_cameras("loc", gz) + film_cameras("prelinger", gz),
                                                  "extra": eye_cameras(gz), "sun": st["sun"], "ground": [[float(x), float(gz(x))] for x in range(-240, 221, 5)], "photo_fit": k}))


if __name__ == "__main__":
    main()

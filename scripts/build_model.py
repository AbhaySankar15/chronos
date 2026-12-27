"""E4: join the film reconstruction to the 1905 map; write a GLB and a provenance JSON.

usage: python scripts/build_model.py     (after scripts/metric_model.py and scripts/skyline_heights.py)
"""
import json
from collections import Counter
from pathlib import Path

import numpy as np
import trimesh
import yaml
from shapely.geometry import Polygon

from chronos.evidence import Claim, Level, combine

ROOT = Path(__file__).resolve().parents[1]
FT = 0.3048
FILM, WALL_TOL = "film-loc-00694408", 1.5
COLOUR = {Level.CORROBORATED: (46, 125, 90), Level.OBSERVED: (66, 118, 170), Level.INFERRED: (214, 158, 66),
          Level.HYPOTHETICAL: (190, 90, 90), Level.UNKNOWN: (150, 150, 150)}

metric = json.loads((ROOT / "results/metric_model.json").read_text())
table = yaml.safe_load((ROOT / "data/measurements/buildings.yaml").read_text())["buildings"]
d = np.load(ROOT / "results/street_points.npz", allow_pickle=True)
P = d["P"]                                  # x right of camera path, y station, z above street
half = 37.0 / 2
right = half - metric["camera_right_of_centre_m"]          # camera path to south building line
left = 37.0 - right
hand = {h["building"].split(" (")[0].split()[0]: h for h in metric["heldout_heights"] if "eaves" not in h["building"]}
SKY = {}
for scan, source in (("skyline_heights", FILM), ("skyline_heights_prelinger", "film-prelinger-4k")):
    if (p := ROOT / f"results/{scan}.json").exists():
        for h in json.loads(p.read_text())["buildings"]:
            if h.get("reading") == "height" and h["sigma_ft"] < 0.15 * h["film_ft"]:
                SKY.setdefault(h["id"], []).append((h["sigma_ft"], h["film_ft"], h["frames"], source))


def film_height(b):
    """Film height in feet, sigma, source and method. Automatic skylines beat hand-picked pixels.

    Readings that are upper limits, or vaguer than 15%, are not used. The two scans show one negative,
    so the more precise reading is taken and they are never counted as two sources.
    """
    if b["id"] in SKY:
        sig, ft, n, source = min(SKY[b["id"]])
        return ft, sig, source, f"automatic skyline over {n} frames"
    h = next((h for k, h in hand.items() if k in b["name"]), None)
    return (h["measured_ft"], h["sigma_ft"], FILM, "one hand-picked roof pixel") if h else None


ratio = np.array([b["height_ft_printed"] / b["floors"] for b in table if "height_ft_printed" in b])
FLOOR_FT, FLOOR_SIG = float(np.median(ratio)), float(np.std(ratio))
print(f"floor height from {len(ratio)} printed heights: {FLOOR_FT:.1f} ± {FLOOR_SIG:.1f} ft")



def paint(mesh, rgb):
    """Colour by vertex: glTF has no face colours, and exporting them silently gives black."""
    mesh.unmerge_vertices()
    mesh.visual = trimesh.visual.ColorVisuals(mesh, vertex_colors=np.tile((*rgb, 255), (len(mesh.vertices), 1)).astype(np.uint8))


scene, records = trimesh.Scene(), []
for b in table:
    sgn, line = (1, right) if b["side"] == "south" else (-1, -left)
    s0, s1 = b["station_m"]
    maps = [m for m in (b["map_source"], b.get("modern_source")) if m]

    # height: printed on the 1905 map, measured in the film, or estimated from floors
    ms = []
    if "height_ft_printed" in b:
        ms.append((b["height_ft_printed"] * FT, 1.0, b["map_source"]))
    if fh := film_height(b):
        ms.append((fh[0] * FT, fh[1] * FT, fh[2]))
    height = combine("height", ms) if ms else Claim(
        "height", round(b["floors"] * FLOOR_FT * FT, 1), Level.INFERRED, [b["map_source"]],
        round(b["floors"] * FLOOR_SIG * FT, 1), note=f"{b['floors']} floors x {FLOOR_FT:.1f} ft typical")
    if fh:
        height.note = f"{height.note} Film: {fh[3]}, {fh[0]} ± {fh[1]} ft.".strip()

    # facade: film points lying on the mapped wall
    off = sgn * (P[:, 0] - line)
    near = (P[:, 1] > s0 + 1) & (P[:, 1] < s1 - 1) & (P[:, 2] > 2) & (P[:, 2] < height.value + 3)
    on = near & (np.abs(off) < WALL_TOL)
    n = int(on.sum())
    if n >= 15:
        facade = combine("facade_offset", [(0.0, 0.6, b["map_source"]),
                                           (float(np.median(off[on])), max(0.3, float(np.std(off[on]))), FILM)])
        facade.note = (facade.note + f" {n} film points on the wall").strip()
    else:
        facade = Claim("facade_offset", 0.0, Level.OBSERVED, [b["map_source"]], 0.6, note=f"only {n} film points")
    claims = [facade, height,
              Claim("extent_along_street", f"{s0} to {s1}", Level.CORROBORATED if len(maps) > 1 else Level.OBSERVED, maps, 1.0),
              Claim("depth", b["depth_m"], Level.OBSERVED if b["side"] == "south" else Level.INFERRED, [b["map_source"]],
                    note="" if b["side"] == "south" else "not measured; trimmed for display"),
              Claim("rear_and_roof_form", None, Level.UNKNOWN, note="never seen in the film")]
    plan = b.get("plan") or [[s0, 0], [s1, 0], [s1, b["depth_m"]], [s0, b["depth_m"]]]
    poly = Polygon([(line + sgn * o, s) for s, o in plan]).buffer(0)
    solid = trimesh.creation.extrude_polygon(poly, height.value)
    worst = max((facade.level, height.level), key=list(Level).index)     # a block is only as good as its weaker claim
    paint(solid, COLOUR[worst])
    scene.add_geometry(solid, node_name=b["id"], geom_name=b["id"])
    records.append({"id": b["id"], "name": b["name"], "side": b["side"], "display_level": worst.value, "material": b["material"],
                    "film_points_on_facade": n, "note": b.get("note", ""), "claims": [c.to_dict() for c in claims]})
    print(f"{b['name'][:36]:36} {worst.value:13} film pts {n:5}  h {height.value:5.1f} m {height.level.value} {height.note[:60]}")

lo, hi = metric["path"]["from_station_m"] - 25, max(b["station_m"][1] for b in table)
ground = trimesh.creation.box((37.0, hi - lo, 0.1), trimesh.transformations.translation_matrix(((right - left) / 2, (lo + hi) / 2, -0.06)))
paint(ground, (205, 200, 190))
scene.add_geometry(ground, node_name="street", geom_name="street")
scene.apply_transform(trimesh.transformations.rotation_matrix(-np.pi / 2, (1, 0, 0)))      # glTF is y-up
(ROOT / "results/third_market_1906.glb").write_bytes(trimesh.exchange.gltf.export_glb(scene, include_normals=True))
(ROOT / "results/third_market_1906.provenance.json").write_text(json.dumps(
    {"schema": 1, "place": "Market St. at Third, San Francisco", "period": "April 1906",
     "levels": {lv.value: COLOUR[lv] for lv in Level},
     "axes": "x right of camera path, y station from the Hearst corner, z up; metres (GLB is rotated to y-up)",
     "limits": ["Street is modelled flat; the real one crests near Third.", "Blocks are plain volumes without facade detail."],
     "buildings": records}, indent=1, ensure_ascii=False))
check = trimesh.load(ROOT / "results/third_market_1906.glb")
assert all(len(np.unique(g.visual.vertex_colors, axis=0)) == 1 and g.visual.vertex_colors[0, :3].any() for g in check.geometry.values()), "colours lost"
print(Counter(r["display_level"] for r in records))

"""Render the scene from historical cameras. usage: render_views.py WIDTH SAMPLES NAME [NAME...]   (names as in cameras.json)"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import blender_scene as B

width, samples, names = int(B.args()[0]), int(B.args()[1]), B.args()[2:]
cams = json.loads((B.ROOT / "build/scene/cameras.json").read_text())
allc = {c["name"]: c for c in cams["photos"] + cams["film"] + cams.get("extra", [])}
extra = B.ROOT / "build/scene/extra_cameras.json"
if extra.exists():
    allc |= {c["name"]: c for c in json.loads(extra.read_text())}
B.load()
B.lighting()
B.cycles(samples)
out = B.ROOT / "build/renders"
out.mkdir(parents=True, exist_ok=True)
for n in names:
    B.camera(allc[n], width)
    B.render(out / f"{n}.png", 0.0)

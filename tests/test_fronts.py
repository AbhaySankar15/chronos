"""The street fronts: every part must say how it is known, and every plan must be sound."""
import json
import sys
from copy import deepcopy
from pathlib import Path

import numpy as np
import pytest
import yaml
from shapely.geometry import Polygon

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/scene"))
import extras
import fronts
from package import CHECK

from chronos.acquire import load_catalog

SPEC = yaml.safe_load((ROOT / "data/measurements/facades/fronts.yaml").read_text())
SHARED = SPEC.pop("defaults")
LEVELS = {"corroborated", "observed", "inferred", "hypothetical", "unknown"}
flat = lambda x: np.zeros_like(np.asarray(x, float))


@pytest.fixture(scope="module")
def built() -> dict:
    some = {k: SPEC[k] for k in ("hearst", "n-700", "s-653")} | {"t-w1": extras.neighbours()["t-w1"]}
    return {k: (b, fronts.build(k, deepcopy(b), flat)) for k, b in some.items()}


def test_thirty_five_fronts_beside_the_call():
    assert len(SPEC) == 35


def test_every_claim_has_a_level_a_note_and_known_sources():
    known = {i["id"] for i in load_catalog()}
    for name, b in [*SPEC.items(), ("defaults", {"evidence": SHARED})]:
        for part, e in b["evidence"].items():
            assert e["level"] in LEVELS and e["note"], (name, part)
            assert set(e["sources"]) <= known, (name, part)
            assert e["sources"] or e["level"] in {"hypothetical", "unknown"}, f"{name} {part} claims to be {e['level']} without a source"
            assert e["level"] != "corroborated" or len(e["sources"]) > 1, (name, part)


def test_every_built_part_has_evidence(built):
    for name, (b, k) in built.items():
        missing = {p for _, p in k.s.data} - set(b["evidence"]) - set(SHARED)
        assert not missing, (name, missing)


def test_plans_run_anticlockwise_and_do_not_overlap():
    plans = {k: Polygon(b["plan"]) for k, b in SPEC.items()}
    for k, p in plans.items():
        assert p.is_valid and p.exterior.is_ccw, k
    names = list(plans)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            assert plans[a].intersection(plans[b]).area < .5, (a, b)


def test_street_faces_look_outwards(built):
    for name, (b, k) in built.items():
        middle = np.array(Polygon(b["plan"]).representative_point().coords[0])
        for key, (f, w) in k.faces.items():
            assert (f.at(w / 2, 0, 0)[:2] - middle) @ f.n[:2] > 0, (name, key)


def test_walls_reach_the_stated_height(built):
    b, k = built["s-653"]
    top = max(v[:, 2].max() for (_, part), (v, *_) in k.s.merged().items() if part == "front")
    assert top - k.z0 == pytest.approx(b["height"], abs=.6)


def test_check_frames_were_never_used_for_measuring():
    used = set(json.loads((ROOT / "data/measurements/frames_used.json").read_text())["prelinger"])
    assert not {int(c[-6:]) for c in CHECK if c.startswith("prelinger")} & used


def test_north_wall_fit_removes_most_of_the_disagreement():
    import front_check
    st = yaml.safe_load((ROOT / "data/measurements/street.yaml").read_text())
    film, mapped, d = np.array(list(st["north_edges"].values()), float).T
    lever = d / (st["width_m"] / 2 - 1.9)                                    # the camera rode the north or south track, 1.9 m from the middle
    back = lever @ (mapped - film) / (lever @ lever)
    assert .4 < back < 1.0
    assert np.abs(mapped - film - lever * back).max() < .35 * np.abs(mapped - film).max()
    assert callable(front_check.north_line)


def test_1902_camera_fits_the_windows_it_was_solved_from():
    import photo_1902
    s = photo_1902.solve()
    assert s["rms_px"].max() < 1.0
    assert s["window_spacing_ft"] == pytest.approx(13.6, abs=.15)
    assert abs(s["view"].centre[2] - 34.5) < 3


def test_named_shops_fit_their_buildings():
    for name, b in SPEC.items():
        for face in b["faces"].values():
            shops = face.get("shops", {})
            assert set(shops.get("named", {})) <= set(range(len(shops.get("bays", [])))), name
            assert "made_up_names" not in shops, name                       # only the plain filler buildings may have invented names


def test_moving_a_solid_moves_every_corner(built):
    k = fronts.build("s-653", deepcopy(SPEC["s-653"]), flat)
    before = {q: v[0].mean(0) for q, v in k.s.merged().items()}
    k.s.move(y=.7)
    for q, v in k.s.merged().items():
        assert v[0].mean(0) - before[q] == pytest.approx([0, .7, 0], abs=1e-6)


def test_steep_corner_roofs_face_outwards():
    """They were once built inside out, which leaves holes in the browser."""
    k = fronts.build("palace", deepcopy(SPEC["palace"]), flat)
    v, _, _, t = k.s.merged()["slate", "roof"]
    n = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    assert len(t) and (n[:, 2] > 0).all()                       # a sloping roof seen from outside always looks partly up
    v, _, _, t = k.s.merged()["roof", "roof"]
    n = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    assert (n[:, 2] > -1e-9).all()

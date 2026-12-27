"""People and horses: their feet must grip the ground, and they must be the right size."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/scene"))
import horses
import people

HAVE = (people.RAW / "3dobjs/base.obj").exists()


@pytest.fixture(scope="module")
def made() -> dict:
    out = {"horse": horses.weave(True)}
    if HAVE:
        out |= {k: people.weave((k, people.KINDS[k], True)) for k in ("clerk", "carman", "boy")}
    return out


def gait(m, clip) -> tuple[np.ndarray, float]:
    first, n = m["clips"][clip]
    return m["v"][first:first + n], m["stride"][clip]


def slide(m, clip) -> float:
    """How far a planted foot creeps over the ground in one step of the animation, as a share of the distance covered."""
    v, stride = gait(m, clip)
    creep = []
    for a, b in zip(v, np.roll(v, -1, axis=0), strict=True):
        down = (a[:, 2] < .006) & (b[:, 2] < .006)
        creep.append(np.abs((b - a)[down, 0] + stride / len(v)) / (stride / len(v)))
    return float(np.median(np.concatenate(creep)))


def test_feet_do_not_slide(made):
    for name, m in made.items():
        assert slide(m, "walk") < .2, name


def test_nobody_floats_or_sinks(made):
    for name, m in made.items():
        low = gait(m, "walk")[0][:, :, 2].min(1)
        assert np.isfinite(m["v"]).all() and np.abs(low).max() < .03, name


def test_sizes_are_those_of_living_things(made):
    top = {k: float(m["v"][m["clips"]["stand"][0]][:, 2].max()) for k, m in made.items()}
    assert 1.9 < top.pop("horse") < 2.5                                      # ears up
    for name, h in top.items():
        assert abs(h - people.KINDS[name]["height"]) < .12, (name, h)        # the hat adds a little


def test_every_street_vehicle_has_a_driver_facing_forward():
    walk = ROOT / "build/web/walk.json"
    if not walk.exists():
        pytest.skip("scene not built")
    traffic = json.loads(walk.read_text())["traffic"]
    assert len(traffic) == 8
    for name, v in traffic.items():
        assert any(r[4] == "driver" or (v["kind"] == "cable" and r[4] == "stand") for r in v["riders"]), name
        assert v["back"] < 0 < v["front"], name

"""Cameras of old street photographs, solved from the 1905 map."""
import sys
from copy import deepcopy
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/scene"))
import photo_lots

NAME = "nara_522951"
pytestmark = pytest.mark.skipif(not (ROOT / photo_lots.SPEC["photos"][NAME]["image"]).exists(), reason="photograph not downloaded")


def test_the_lots_stand_where_the_fire_photograph_shows_them():
    view, out = photo_lots.solve(NAME, None, [], False)[:2]
    assert max(abs(e) for e in out["line_error_m"].values()) < .5
    assert 800 < view.focal < 4000 and view.centre[1] > 0                    # an ordinary lens, standing in the street


@pytest.mark.parametrize("shift", [-1, 1])
def test_the_wrong_lots_do_not_fit(monkeypatch, shift):
    """Control: the same lines given to the next lots along need an impossible camera."""
    spec = deepcopy(photo_lots.SPEC)
    lots = sorted((k for k in spec["lots"] if k.startswith("l_")), key=spec["lots"].get)
    d = spec["photos"][NAME]
    d["lines"] = {lots[lots.index(k) + shift]: v for k, v in d["lines"].items()}
    monkeypatch.setattr(photo_lots, "SPEC", spec)
    view = photo_lots.solve(NAME, None, [], False)[0]
    assert view.focal > 10 * np.hypot(*d["size"])

import cv2
import numpy as np
import pytest

from chronos.sfm import choose_initial_pair, facing_travel, road_mask, select_frames


def test_road_mask_keeps_facades_and_drops_carriageway():
    m = road_mask(1080, 1440)
    assert m[200, 100] == 255 and m[200, 1340] == 255
    assert m[900, 720] == 0 and m[700, 200] == 0


def test_select_frames_uses_range_and_stride(tmp_path):
    for i in range(100, 130):
        cv2.imwrite(str(tmp_path / f"f{i:06d}.png"), np.zeros((4, 4), np.uint8))
    got = [int(p.stem[1:]) for p in select_frames(tmp_path, 105, 125, 5)]
    assert got == [105, 110, 115, 120]


def test_initial_pair_prefers_long_baseline_that_still_matches():
    pairs = [(1, 1160, 1, 2), (16, 316, 3, 19), (16, 304, 4, 20), (64, 45, 5, 69)]
    assert choose_initial_pair(pairs) == (3, 19)
    with pytest.raises(ValueError):
        choose_initial_pair([(64, 45, 5, 69)])


class _Pose:
    def __init__(self, r):
        self.rotation = type("R", (), {"matrix": lambda _s: r})()


class _Image:
    has_pose = True

    def __init__(self, name, centre, r):
        self.name, self._c, self._r = name, np.array(centre, float), r

    def projection_center(self):
        return self._c.copy()

    def cam_from_world(self):
        return _Pose(self._r)


def test_facing_travel_rejects_sideways_solution():
    fwd = np.eye(3)                                             # looks along +z
    side = np.array([[0, 0, -1.0], [0, 1, 0], [1, 0, 0]])       # looks along +x
    rec = lambda r: type("Rec", (), {"images": {k: _Image(f"f{k}", (0, 0, k), r) for k in range(3)}})()
    assert facing_travel(rec(fwd)) > 0.999
    assert facing_travel(rec(side)) < 0.1

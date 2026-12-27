import numpy as np
import pytest
from shapely.geometry import box

from chronos.solid import Solid, arch, frame, tiles

F = frame([0, 0, 0], [1, 0, 0], [0, -1, 0])


def volume_and_area(s: Solid) -> tuple[float, float]:
    vol = area = 0.0
    for v, n, _, t in s.merged().values():
        a, b, c = (v[t[:, i]] for i in range(3))
        g = np.cross(b - a, c - a)
        assert ((g * n[t[:, 0]]).sum(1) > 0).all()              # every triangle faces the way its normal says
        vol += (a * g).sum() / 6
        area += np.linalg.norm(g, axis=1).sum() / 2
    return vol, area


@pytest.mark.parametrize("cell", [0, 0.6])
def test_wall_with_window_has_right_area_however_it_is_split(cell):
    s = Solid()
    s.cell = cell
    s.extrude("m", F, box(0, 0, 4, 3).difference(box(1, 1, 2, 2)), -0.5, 0)
    # front face 11, plus sides of the wall and of the opening, each 0.5 deep
    assert volume_and_area(s)[1] == pytest.approx(11 + 0.5 * 14 + 0.5 * 4)


def test_turned_shape_is_closed_and_faces_outwards():
    s = Solid()
    s.lathe("m", (5, 5), [(0, 0), (1, 0), (1, 2), (0, 2)], seg=128)
    assert volume_and_area(s)[0] == pytest.approx(2 * np.pi, rel=2e-3)


def test_tiles_cover_shape_exactly():
    p = box(0, 0, 5, 3).difference(arch(2.5, 1.2, 0.4, 2.2))
    q = tiles(p, 0.6)
    assert len(q) > 30 and sum(g.area for g in q) == pytest.approx(p.area)


def test_inside_out_wall_is_refused():
    with pytest.raises(ValueError):
        frame([0, 0, 0], [1, 0, 0], [0, 1, 0])


def test_tube_may_bend_from_level_to_vertical():
    s = Solid()
    s.tube("iron", [(0, 0, 0), (1, 0, .3), (1.5, 0, 0), (1.5, 0, -1)], .05)
    assert all(np.isfinite(v).all() for piece in s.data.values() for v in piece[0])

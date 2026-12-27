import numpy as np
import pytest

from chronos.photo import View, look_at, solve

W, D, LEVELS = 23.0, -21.0, {"ground": 0.0, "belt": 15.0, "top": 48.0}


def picture(name, centre, focal, size=(2600, 4400), noise=0.0, seed=0):
    c = np.array(centre, float)
    v = View(name, size, focal, np.array([1330.0, 2150.0]), look_at(c, [W / 2, 0, 30]), c)
    rng = np.random.default_rng(seed)
    picks = {lv: {k: (v.project([[x, y, z]])[0] + rng.normal(0, noise, 2)).tolist() for k, (x, y) in
                  {"x0y0": (0, 0), "x1y0": (W, 0), "x1y1": (W, D)}.items()} for lv, z in LEVELS.items()}
    return {"name": name, "size": size, "start": (c + [6, -5, 2]).tolist(), "focal": focal * 1.15, "picks": picks}


def test_recovers_depth_and_heights_from_width_alone():
    s = solve([picture("a", [90, 60, 10], 2900), picture("b", [70, 95, 16], 3300)], 0, W, -15.0,
              {"ground": 0, "belt": 12, "top": 40})
    assert s.depth == pytest.approx(D, abs=0.1)
    assert s.levels["belt"] == pytest.approx(15, abs=0.05) and s.levels["top"] == pytest.approx(48, abs=0.1)


def test_click_errors_give_honest_uncertainty():
    s = solve([picture("a", [90, 60, 10], 2900, noise=3, seed=1), picture("b", [70, 95, 16], 3300, noise=3, seed=2)],
              0, W, -15.0, {"ground": 0, "belt": 12, "top": 40})
    assert abs(s.levels["top"] - 48) < 4 * s.sigma["top"] and s.sigma["top"] < 5

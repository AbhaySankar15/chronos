import numpy as np
import pytest

from chronos.georef import fit_focal, focal_from_tower


def simulate(f_true, f_used, width=36.6, s0=-150.0, noise=0.0, seed=0):
    """Landmark depths as a reconstruction with the wrong focal length would report them."""
    st = np.array([-35.0, 0.0, 35.0, 125.0])
    z = (st - s0) * (f_used / f_true) + np.random.default_rng(seed).normal(0, noise, 4)
    return z / width, st


@pytest.mark.parametrize("f_used", [1700, 2700, 3800])
def test_recovers_focal_whatever_value_was_assumed(f_used):
    z, st = simulate(3100, f_used)
    fit = fit_focal(z, st, f_used, 36.6)
    assert fit.focal_px == pytest.approx(3100, rel=1e-6)
    assert fit.station0_m == pytest.approx(-150, abs=1e-6)


def test_noise_stays_within_reported_uncertainty():
    err, sig = [], []
    for seed in range(300):
        z, st = simulate(3100, 2700, noise=2.0, seed=seed)
        r = fit_focal(z, st, 2700, 36.6)
        err.append(r.focal_px - 3100), sig.append(r.focal_sigma)
    assert abs(np.mean(err)) < 15
    assert np.std(err) == pytest.approx(np.sqrt(np.mean(np.square(sig))), rel=0.2)


def test_tower_needs_grade_correction():
    f, d, cam, top, g = 3100, 1345, 16, 78, 0.0067
    dy = f * (top - cam - g * d) / d
    assert focal_from_tower(dy, d, top, cam, g) == pytest.approx(f)
    assert focal_from_tower(dy, d, top, cam, 0.0) < 0.9 * f


def test_single_landmark_rejected():
    with pytest.raises(ValueError):
        fit_focal([3.0], [0.0], 2700, 36.6)


def test_angled_walls_unbiased_and_better_than_ignoring_the_angle():
    from chronos.georef import Wall, fit_walls
    f_true, f_used, w, s0 = 3100, 2700, 37.0, -173.0
    walls = [Wall("a", "right", 0.0, -0.64, 0, 19), Wall("b", "left", 45.9, -1.24, 0, 8.6)]
    flat = [Wall(a.name, a.side, a.corner_m, 0.0, a.off_min, a.off_max) for a in walls]
    err, err_flat, sigma = [], [], []
    for seed in range(40):
        rng = np.random.default_rng(seed)
        depth, offset = {}, {}
        for a, reach in zip(walls, (19, 8.6)):
            off = rng.uniform(1, reach, 80)
            s = a.corner_m + a.slope * off + rng.normal(0, 0.5, 80)
            depth[a.name], offset[a.name] = (s - s0) * f_used / f_true / w, off / w
        r = fit_walls(walls, depth, offset, f_used, w, 0.6, 1.0, n_boot=50)
        err.append(r["focal_px"] - f_true), sigma.append(r["sigma_px"])
        err_flat.append(fit_walls(flat, depth, offset, f_used, w, n_boot=2)["focal_px"] - f_true)
    rms = lambda x: np.sqrt(np.mean(np.square(x)))
    assert abs(np.mean(err)) < 15
    assert rms(err) < 0.5 * rms(err_flat)
    # Reported sigma also carries survey error, so it must not be smaller than the observed scatter.
    assert np.mean(sigma) > np.std(err)

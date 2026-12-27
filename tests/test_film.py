import cv2
import numpy as np

from chronos.film import copy_threshold, extract


def test_extract_drops_repeated_frames_only(tmp_path):
    """A 24 fps file holding 16 real frames per second, as in the LoC transfer."""
    rng = np.random.default_rng(0)
    real = [cv2.resize(rng.integers(0, 255, (12, 16, 3), np.uint8), (320, 240)) for _ in range(16)]
    seq = [f for i, f in enumerate(real) for _ in range(2 if i % 2 else 1)]
    path = tmp_path / "v.avi"
    w = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), 24, (320, 240))
    assert w.isOpened()
    for f in seq:
        w.write(f)
    w.release()
    rows = extract(path, tmp_path / "out", 0, len(seq), workers=2)
    assert len(rows) == 24 and sum(not r["duplicate"] for r in rows) == 16
    assert len(list((tmp_path / "out").glob("f*.png"))) == 16


def test_copy_threshold_adapts_to_scan_noise_and_ignores_films_without_copies():
    rng = np.random.default_rng(0)
    clean = np.r_[rng.uniform(0, 0.6, 300), rng.uniform(2.3, 15, 600)]        # Library of Congress scan
    noisy = np.r_[rng.uniform(1.0, 1.7, 300), rng.uniform(5.7, 15, 600)]      # Prelinger scan
    assert 0.6 < copy_threshold(clean) < 2.3
    assert 1.7 < copy_threshold(noisy) < 5.7
    assert copy_threshold(rng.uniform(4, 15, 900)) == 0.0

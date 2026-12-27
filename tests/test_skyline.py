import numpy as np

from chronos.skyline import apparent_height, heights_on_facade, skyline


def test_skyline_finds_roofs_and_reports_nothing_above_the_picture():
    img = np.full((600, 800), 210, np.uint8)
    img[150:, 100:300] = 90                    # roof at row 150
    img[:, 600:] = 90                          # taller than the picture
    img[450:] = 60                             # street
    y = skyline(img, 450)
    assert abs(np.nanmedian(y[120:280]) - 150) <= 3
    assert np.isnan(y[620:]).all()
    assert abs(np.nanmedian(y[320:580]) - 450) <= 3


def test_height_on_facade_does_not_depend_on_focal_length():
    """Projecting a known roof point, then solving with the wrong focal length: distance changes, height does not."""
    f, cam, roof = 3000.0, np.array([0.0, 0.0, 2.0]), np.array([16.5, 250.0, 36.0])
    d = roof - cam
    x, y = np.array([720 + f * d[0] / d[1]]), np.array([540 - f * d[2] / d[1]])
    rot = np.array([[1.0, 0, 0], [0, 0, -1], [0, 1, 0]])       # street axes (right, along, up) to camera
    for used in (3000.0, 3600.0):
        along, up = heights_on_facade(x, y, used, 720, 540, rot, cam, 16.5)
        assert abs(up[0] - 36) < 1e-6
        assert abs(along[0] - 250 * used / f) < 1e-6


def test_a_tall_building_close_behind_masks_a_low_one_but_a_distant_one_does_not():
    crocker = 45.7                                            # metres; its roof is what shows above the shops
    assert apparent_height(crocker, 2.0, 250, 255) > 0.95 * crocker
    assert apparent_height(crocker, 2.0, 250, 400) < 0.65 * crocker
    assert apparent_height(crocker, 2.0, 250, 250) == crocker

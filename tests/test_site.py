from pathlib import Path

import numpy as np

from chronos.acquire import load_catalog
from chronos.calibrate import load_site

SITE = Path(__file__).resolve().parents[1] / "data/measurements/site.yaml"


def test_site_file_loads_and_every_scan_is_catalogued():
    site = load_site(SITE)
    ids = {i["id"]: i for i in load_catalog()}
    assert [w.side for w in site.walls] == ["right", "left"]
    for s in site.scans.values():
        assert ids[s["evidence"]]["file"] == s["video"]
        assert np.isclose(s["focal_px"] / s["size"], 3130)


def test_held_out_wall_is_not_among_the_fitted_walls():
    site = load_site(SITE)
    lo, hi = site.held_out["crocker_wall_station_m"]["sanborn_1905"]
    assert not any(lo - 5 < w.corner_m < hi + 5 for w in site.walls)

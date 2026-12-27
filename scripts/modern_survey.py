"""Fetch the modern survey data and reduce it to street coordinates (data/measurements/modern_survey.json).

usage: python scripts/modern_survey.py

The result is tracked in git, so the rest of the pipeline does not need this script. Raw OpenStreetMap
replies are kept in data/raw/osm and never overwritten: a new query returns whatever the map says today.
"""
import json
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from pyproj import Transformer

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/osm"
AGENT = {"User-Agent": "HistoricalReconstructionResearch/0.1"}
BOX = "(37.7845,-122.4065,37.7900,-122.3985)"
QUERIES = {
    "market": f'[out:json][timeout:40];(way[building]{BOX};way[highway][name~"Market|3rd|Kearny|Annie|New Montgomery|2nd|Geary|Post|Montgomery"]{BOX};);out tags geom;',
    "ferry": '[out:json][timeout:40];nwr[building][name~"Ferry Building"](37.793,-122.396,37.798,-122.390);out tags geom;'}
BEARING = 45.08                     # degrees; mean direction of the mapped Market Street centre lines
STATIONS = [-260, -200, -160, -120, -80, -40, 0, 40, 100, 200, 350, 500, 700, 900, 1100, 1180]
to_m = Transformer.from_crs(4326, 7131, always_xy=True)          # NAD83(2011) / San Francisco CS13, metres
to_deg = Transformer.from_crs(7131, 4326, always_xy=True)


def get(url, data=None, tries=4):
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data, AGENT), timeout=30) as r:
                return json.load(r)
        except (OSError, ValueError):
            if k == tries - 1:
                raise
            time.sleep(2 * (k + 1))


def osm(name):
    path = RAW / f"{name}.json"
    if not path.exists():
        RAW.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(get("https://overpass-api.de/api/interpreter", urllib.parse.urlencode({"data": QUERIES[name]}).encode())))
    return [e for e in json.loads(path.read_text())["elements"] if "geometry" in e]


metres = lambda e: np.array([to_m.transform(p["lon"], p["lat"]) for p in e["geometry"]])
u = np.array([np.sin(np.radians(BEARING)), np.cos(np.radians(BEARING))])
right = np.array([u[1], -u[0]])
market = osm("market")
hearst = metres(next(e for e in market if e["tags"].get("name") == "Hearst Building"))
origin = hearst[np.argmin(hearst @ right)]                        # its corner on Market Street


def street(e):
    """Corners as (station, offset to the right of the south building line)."""
    return np.round(np.c_[(metres(e) - origin) @ u, (metres(e) - origin) @ right], 1).tolist()


def elevation(s):
    lon, lat = to_deg.transform(*(origin + s * u - 18 * right))
    return s, float(get(f"https://epqs.nationalmap.gov/v1/json?x={lon:.6f}&y={lat:.6f}&wkid=4326&units=Meters&includeDate=false")["value"])


with ThreadPoolExecutor(4) as ex:
    samples = list(ex.map(elevation, STATIONS))
names = {"Hearst Building", "DeYoung Building", "Central Tower", "McKesson Plaza"}
out = {"axis_bearing_deg": BEARING, "crs": "EPSG:7131", "origin": "Hearst Building corner on Market Street",
       "elevation_source": "USGS 3DEP, modern bare earth, sampled 18 m in from the south building line", "elevation_m": samples,
       "footprint_source": "© OpenStreetMap contributors, ODbL 1.0",
       "footprints": {e["tags"]["name"]: street(e) for e in market if e.get("tags", {}).get("name") in names},
       "ferry_building_station_m": [float(f((metres(osm("ferry")[0]) - origin) @ u).round(1)) for f in (np.min, np.max)]}
(ROOT / "data/measurements/modern_survey.json").write_text(json.dumps(out, indent=1))
print(json.dumps({k: v for k, v in out.items() if k != "footprints"}, indent=None), list(out["footprints"]))

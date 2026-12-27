"""Turn the free sky photograph so its sun stands where the 1906 shadows put it.

usage: python scripts/scene/sky.py      writes build/textures/sky_{view,light}.hdr and sky.json
"""
import json
from pathlib import Path

import cv2
import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[2]
MARKET_BEARING = 45.0


def sun_vector(st: dict) -> np.ndarray:
    """Towards the sun: x along Market (north-east), y to the left (north-west), z up."""
    a, h = np.radians(st["sun"]["bearing_deg"] - MARKET_BEARING), np.radians(st["sun"]["height_deg"])
    return np.array([np.cos(a) * np.cos(h), -np.sin(a) * np.cos(h), np.sin(h)])


def main() -> None:
    im = cv2.imread(str(ROOT / "data/raw/textures/kloofendal_43d_clear_puresky.hdr"), cv2.IMREAD_UNCHANGED).astype(np.float32)
    h, w = im.shape[:2]
    lum = im @ np.array([.0722, .7152, .2126], np.float32)
    v, u = np.unravel_index(np.argmax(cv2.GaussianBlur(lum, (0, 0), 6)), lum.shape)
    s = sun_vector(yaml.safe_load((ROOT / "data/measurements/street.yaml").read_text()))
    want = (-np.arctan2(s[1], s[0]) / (2 * np.pi) + .5) * w
    im, lum = np.roll(im, round(want - u), 1), np.roll(lum, round(want - u), 1)
    lat = np.pi / 2 - (np.arange(h) + .5) / h * np.pi
    U, V = np.meshgrid((np.arange(w) + .5) / w, lat)
    az = -(U - .5) * 2 * np.pi
    d = np.dstack([np.cos(V) * np.cos(az), np.cos(V) * np.sin(az), np.sin(V)])
    ang = np.degrees(np.arccos(np.clip(d @ s, -1, 1)))
    # the sun itself is a separate lamp, so cap the disc in the copy that lights the scene
    cap = float(np.percentile(lum[(ang > 8) & (ang < 14)], 95))
    light = im * np.minimum(1, cap / np.maximum(lum, 1e-6))[..., None]
    up = lat > 0
    om = (np.pi / h) * (2 * np.pi / w) * np.cos(lat)
    E = float((lum * np.minimum(1, cap / np.maximum(lum, 1e-6)) * np.sin(np.maximum(lat, 0))[:, None] * om[:, None])[up].sum())
    view = im * np.minimum(1, 60 * cap / np.maximum(lum, 1e-6))[..., None]
    cv2.imwrite(str(ROOT / "build/textures/sky_view.hdr"), cv2.resize(view, (4096, 2048), interpolation=cv2.INTER_AREA))
    cv2.imwrite(str(ROOT / "build/textures/sky_light.hdr"), cv2.resize(light, (1024, 512), interpolation=cv2.INTER_AREA))
    out = {"sun": s.tolist(), "sky_height_deg": round(90 - (v + .5) / h * 180, 1), "sky_irradiance": round(E, 4), "cap": round(cap, 3)}
    (ROOT / "build/textures/sky.json").write_text(json.dumps(out))
    print(out)


if __name__ == "__main__":
    main()

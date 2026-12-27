"""Surface textures: free scans from Poly Haven (CC0), and stonework drawn at measured block sizes.

usage: python scripts/scene/textures.py      writes build/textures/
"""
import hashlib
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[2]
OUT, RAW = ROOT / "build/textures", ROOT / "data/raw/textures"
SCANS = ("asphalt_01", "concrete_floor_worn_001", "granite_tile")
SKY = "kloofendal_43d_clear_puresky"
FT = 0.3048


def get(url: str, path: Path) -> None:
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["curl", "-sfL", "--retry", "3", "-m", "180", "-o", str(path), url], check=True)


def fetch() -> None:
    names = [f"{a}_{t}.jpg" for a in SCANS for t in ("diff", "nor", "rough")] + [f"{SKY}.hdr"]
    if all((RAW / n).exists() for n in names):
        return                                                       # nothing to download; works offline
    jobs = []
    for a in SCANS:
        d = json.loads(subprocess.run(["curl", "-sf", "-m", "30", f"https://api.polyhaven.com/files/{a}"], capture_output=True, check=True).stdout)
        for kind, tag in (("Diffuse", "diff"), ("nor_gl", "nor"), ("Rough", "rough")):
            jobs.append((d[kind]["2k"]["jpg"]["url"], RAW / f"{a}_{tag}.jpg"))
    d = json.loads(subprocess.run(["curl", "-sf", "-m", "30", f"https://api.polyhaven.com/files/{SKY}"], capture_output=True, check=True).stdout)
    jobs.append((d["hdri"]["4k"]["hdr"]["url"], RAW / f"{SKY}.hdr"))
    with ThreadPoolExecutor(5) as ex:
        list(ex.map(lambda j: get(*j), jobs))
    want = {n: s for a in yaml.safe_load((ROOT / "data/catalog/assets.yaml").read_text())["assets"] for n, s in a["files"].items()}
    bad = [p.name for _, p in jobs if hashlib.sha256(p.read_bytes()).hexdigest() != want.get(p.name)]
    if bad:
        raise SystemExit(f"textures do not match data/catalog/assets.yaml: {bad}")


def noise(n: int, beta: float, seed: int, shape=None) -> np.ndarray:
    """Seamless cloud noise with unit spread."""
    h, w = shape or (n, n)
    rng = np.random.default_rng(seed)
    fy, fx = np.fft.fftfreq(h)[:, None] * h, np.fft.fftfreq(w)[None] * w
    r = np.hypot(fy, fx)
    r[0, 0] = 1
    f = np.fft.fft2(rng.standard_normal((h, w))) / r ** beta
    f[0, 0] = 0
    x = np.fft.ifft2(f).real
    return x / x.std()


def normal_map(height_m: np.ndarray, dy: float, dx: float) -> np.ndarray:
    gx = (np.roll(height_m, -1, 1) - np.roll(height_m, 1, 1)) / (2 * dx)
    gy = (np.roll(height_m, -1, 0) - np.roll(height_m, 1, 0)) / (2 * dy)
    n = np.dstack([-gx, gy, np.ones_like(gx)])                 # row 0 is the top of the image; green points up
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return n


def write(name: str, albedo: np.ndarray, nor: np.ndarray, rough: np.ndarray) -> None:
    srgb = lambda c: np.where(c <= .0031308, 12.92 * c, 1.055 * np.clip(c, 1e-6, 1) ** (1 / 2.4) - .055)
    q = [cv2.IMWRITE_JPEG_QUALITY, 90]
    cv2.imwrite(str(OUT / f"{name}_diff.jpg"), (srgb(np.clip(albedo, 0, 1))[..., ::-1] * 255).round().astype(np.uint8), q)
    cv2.imwrite(str(OUT / f"{name}_nor.jpg"), ((nor * .5 + .5)[..., ::-1] * 255).round().astype(np.uint8), q)
    cv2.imwrite(str(OUT / f"{name}_rough.jpg"), (np.clip(rough, 0, 1) * 255).astype(np.uint8), q)


def stone(name, base, n=2048, blocks=None, tile=(3.837, 4.2), seed=1, phase=0.0) -> None:
    """Dressed sandstone. `blocks` = (courses, blocks per course) draws joints and block-to-block colour change."""
    H, W = tile
    dy, dx = H / n, W / n
    y, x = np.mgrid[0:n, 0:n].astype(float)
    y, x = (n - 1 - y) * dy, x * dx                                  # metres from the bottom left
    fine, mid, big = noise(n, .35, seed), noise(n, 1.0, seed + 1), noise(n, 1.7, seed + 2)
    tone = 1 + .035 * fine + .035 * mid + .05 * big
    hue = .012 * noise(n, 1.6, seed + 3)
    height = .00022 * fine + .0005 * mid
    if blocks:
        nc, nb = blocks
        rng = np.random.default_rng(seed)
        ch, bw = H / nc, W / nb
        yy = (y - phase) % H
        c = np.minimum((yy / ch).astype(int), nc - 1)
        shift = np.array([(.5 * (i % 2) + rng.uniform(-.13, .13)) * bw for i in range(nc)])
        xx = (x + shift[c]) % W
        jit = rng.uniform(-.16, .16, (nc, nb)) * bw
        edges = np.sort(np.arange(nb)[None] * bw + jit, axis=1)
        b = np.zeros(c.shape, int)
        dl = np.full(c.shape, 9.0)
        for i in range(nc):
            m = c == i
            e = edges[i]
            k = np.searchsorted(e, xx[m]) - 1
            b[m] = k % nb
            l, r = e[k % nb], e[(k + 1) % nb]
            dl[m] = np.minimum((xx[m] - l) % W, (r - xx[m]) % W)
        shade = rng.normal(1, .11, (nc, nb))[c, b]
        warm = rng.normal(0, .018, (nc, nb))[c, b]
        tone *= shade
        hue = hue + warm
        d = np.minimum(np.minimum(yy % ch, ch - yy % ch), dl)
        joint = np.clip(1 - d / .0045, 0, 1)
        soft = np.exp(-(d / .012) ** 2)
        height -= .0035 * joint + .0012 * soft
        height += rng.normal(0, .0009, (nc, nb))[c, b]
        tone *= 1 - .42 * joint - .10 * soft
    base = np.array(base)
    alb = base * tone[..., None] * np.dstack([1 + hue, np.ones_like(hue), 1 - 1.5 * hue])
    write(name, alb, normal_map(height, dy, dx), .82 + .05 * mid * .5)


def setts(name, n=2048, tile=2.4, seed=5) -> None:
    """Basalt blocks laid in courses across the street, as the film shows. Block size is a period-typical guess."""
    rng = np.random.default_rng(seed)
    nc, nb = 20, 10                                                    # courses along the street, blocks across
    d = tile / n
    y, x = np.mgrid[0:n, 0:n] * d
    wob = .004 * noise(n, 1.8, seed + 1)
    ch, bw = tile / nc, tile / nb
    xw = (x + wob) % tile
    c = np.minimum((xw / ch).astype(int), nc - 1)
    sh = np.array([(.5 * (i % 2) + rng.uniform(-.2, .2)) * bw for i in range(nc)])
    yy = (y + sh[c] + .003 * noise(n, 1.6, seed + 2)) % tile
    b = np.minimum((yy / bw).astype(int), nb - 1)
    u, v = xw % ch, yy % bw
    gx, gy = np.minimum(u, ch - u), np.minimum(v, bw - v)
    r = np.clip(np.minimum(gx, gy) / .022, 0, 1)
    dome = 1 - (1 - r) ** 2.4
    lift = rng.normal(0, .0035, (nc, nb))[c, b]
    tx, ty = rng.normal(0, .05, (nc, nb))[c, b] * (u - ch / 2), rng.normal(0, .03, (nc, nb))[c, b] * (v - bw / 2)
    m, fine = noise(n, 1.1, seed + 3), noise(n, .5, seed + 4)
    height = .017 * dome + (1.5 * lift + 1.4 * tx + 1.4 * ty) * dome + .0011 * m + .0004 * fine
    shade = rng.normal(1, .24, (nc, nb)).clip(.4, 1.7)[c, b]
    dirt = np.clip(1 - dome * 1.25, 0, 1)
    dust = np.clip(.5 + .35 * noise(n, 1.7, seed + 6), 0, 1)
    rock = np.array([.105, .100, .094]) * (shade * (1 + .10 * m * .5 + .06 * fine))[..., None]
    sand = np.array([.060, .050, .040])
    mix = np.clip(dirt * .95 + dust * .22, 0, 1)[..., None]
    write(name, rock * (1 - mix) + sand * mix, normal_map(height, d, d), .74 + .16 * mix[..., 0])


def brick(name, base, mortar, n=1024, cols=12, rows=36, seed=31, spread=.10) -> None:
    """Running-bond brickwork at real brick size (8 1/4 by 2 1/4 inches with a narrow joint)."""
    rng = np.random.default_rng(seed)
    H, W = rows * .0667, cols * .2145
    dy, dx = H / n, W / n
    y, x = np.mgrid[0:n, 0:n].astype(float)
    y, x = (n - 1 - y) * dy, x * dx
    r = np.minimum((y / .0667).astype(int), rows - 1)
    xx = (x + .5 * .2145 * (r % 2)) % W
    c = np.minimum((xx / .2145).astype(int), cols - 1)
    u, v = xx - c * .2145, y - r * .0667
    d = np.minimum(np.minimum(u, .2145 - u), np.minimum(v, .0667 - v))
    j = np.clip(1 - (d - .0025) / .0025, 0, 1)
    fine, mid = noise(n, .5, seed + 1), noise(n, 1.4, seed + 2)
    tone = (rng.normal(1, spread, (rows, cols))[r, c] * (1 + .06 * fine + .06 * mid)).clip(.4, 1.7)[..., None]
    hue = rng.normal(0, .05, (rows, cols))[r, c]
    alb = np.array(base) * tone * np.dstack([1 + hue, np.ones_like(hue), 1 - hue]) * (1 - j[..., None]) + np.array(mortar) * (1 + .1 * mid[..., None]) * j[..., None]
    h = -.0022 * j + rng.normal(0, .0006, (rows, cols))[r, c] * (1 - j) + .00025 * fine
    write(name, alb, normal_map(h, dy, dx), .84 + .04 * fine)


def clay_tiles(name, n=1024, seed=41) -> None:
    """Half-round mission tiles running down the slope: 8 rows across 2 m, 6 courses in 2.4 m."""
    rng = np.random.default_rng(seed)
    W, H = 2.0, 2.4
    y, x = np.mgrid[0:n, 0:n].astype(float)
    y, x = (n - 1 - y) * H / n, x * W / n
    c, r = (x / .25).astype(int) % 8, np.minimum((y / .4).astype(int), 5)
    u, v = (x % .25) / .25 - .5, (y % .4) / .4
    cover = np.abs(u) < .32
    h = np.where(cover, .055 * np.sqrt(np.clip(1 - (u / .32) ** 2, 0, 1)), .012 * np.clip(1 - (np.abs(np.abs(u) - .5) / .18) ** 2, 0, 1) * -1) + .014 * (1 - v)
    tone = rng.normal(1, .16, (6, 8))[r, c] * (1 + .08 * noise(n, .8, seed + 1)) * np.where(cover, 1, .5) * (1 - .4 * (v < .05))
    write(name, np.array([.33, .125, .062]) * tone.clip(.2, 1.8)[..., None], normal_map(h, H / n, W / n), .8 + 0 * h)


def adapt(src, name, base, gain=1.0, contrast=1.0, rough=None) -> None:
    """Keep a scan's fine detail but set its average colour."""
    im = cv2.imread(str(RAW / f"{src}_diff.jpg"))[..., ::-1].astype(float) / 255
    lin = np.where(im <= .04045, im / 12.92, ((im + .055) / 1.055) ** 2.4)
    rel = lin / lin.mean((0, 1), keepdims=True)
    lum = rel.mean(2, keepdims=True)
    alb = np.array(base) * (1 + contrast * (lum - 1)) * (1 + .5 * (rel / np.maximum(lum, 1e-3) - 1))
    nor = cv2.imread(str(RAW / f"{src}_nor.jpg"))[..., ::-1].astype(float) / 127.5 - 1
    nor[..., :2] *= gain
    nor /= np.linalg.norm(nor, axis=2, keepdims=True)
    r = cv2.imread(str(RAW / f"{src}_rough.jpg"), 0).astype(float) / 255
    write(name, alb, nor, r if rough is None else np.clip(r - r.mean() + rough, .05, 1))


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    fetch()
    call = yaml.safe_load((ROOT / "data/measurements/facades/call.yaml").read_text())
    k = call["height_scale"] * FT
    course = call["stone_course_ft"] * k
    sill = (call["levels"]["shaft"]["first_head"] - call["levels"]["shaft"]["height"]) * k
    buff = (.50, .455, .375)
    jobs = [lambda: stone("ashlar", buff, blocks=(6, 4), tile=(6 * course, 4.2), phase=(sill + .12) % (6 * course)),
            lambda: stone("stone", (.51, .465, .39), tile=(3.0, 3.0), seed=11), lambda: stone("terracotta", (.50, .455, .385), tile=(3.0, 3.0), seed=21),
            lambda: setts("setts"), lambda: adapt("asphalt_01", "asphalt", (.150, .136, .116), 1.3, 1.3, .92),
            lambda: adapt("concrete_floor_worn_001", "pavement", (.25, .235, .21), .9, .9, .88), lambda: adapt("granite_tile", "granite", (.43, .42, .40), .25, .5, .7),
            lambda: brick("brick", (.205, .092, .064), (.20, .17, .14)), lambda: brick("brick_pale", (.47, .40, .295), (.36, .32, .265), seed=51, spread=.07),
            lambda: stone("plaster", (.72, .70, .645), n=1024, tile=(4.0, 4.0), seed=61), lambda: clay_tiles("claytile")]
    with ThreadPoolExecutor(4) as ex:
        for j in [ex.submit(j) for j in jobs]:
            j.result()
    (OUT / "tiles.json").write_text(json.dumps({"ashlar": [4.2, 6 * course], "stone": [3, 3], "terracotta": [3, 3], "setts": [2.4, 2.4],
                                                "asphalt": [3.0, 3.0], "pavement": [2.5, 2.5], "granite": [2.0, 2.0],
                                                "brick": [12 * .2145, 36 * .0667], "brick_pale": [12 * .2145, 36 * .0667], "plaster": [4.0, 4.0], "claytile": [2.0, 2.4]}))
    print("textures:", sorted(p.name for p in OUT.glob("*_diff.jpg")))

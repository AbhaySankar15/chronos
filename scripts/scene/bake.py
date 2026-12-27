"""Work out the soft light: how much sky each surface sees, and how much sunlight bounces onto it from its surroundings.

Direct sunlight is left out, because the browser draws that live with sharp shadows. Everything is stored at the corners of
the mesh, so no extra pictures are needed. Runs on all cores with Intel's Embree ray tracer.

usage: python scripts/scene/bake.py [rays]      reads build/scene/*.npz, writes build/web/scene.glb
"""
import itertools
import json
import struct
import sys
import time
from multiprocessing import get_context
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
SRC, TEX, OUT = ROOT / "build/scene", ROOT / "build/textures", ROOT / "build/web"
SUN_TO_SKY = 4.6
SUN_COLOUR = np.array([1.0, .93, .82])
E_SCALE = 4.0                             # stored as sqrt(light / E_SCALE) in 8 bits
CLOSE = 1.2                               # metres; how near something must be to count as a sheltered, dirt-catching spot
G = {}


def load() -> dict:
    sys.path.insert(0, str(Path(__file__).parent))
    from materials import PLAIN, texture
    tiles = json.loads((TEX / "tiles.json").read_text())
    average = {}
    parts, V, N, U, T, A = [], [], [], [], [], []
    nv = nt = 0
    still = None
    for f in sorted((p.stem for p in SRC.glob("*.npz")), key=lambda n: (n.startswith("go-"), n)):     # things that move come last
        if f.startswith("go-") and still is None:
            still = nt
        d = np.load(SRC / f"{f}.npz")
        for key in sorted({k.rsplit("|", 1)[0] for k in d.files}, key=lambda k: int(k.split("|")[0])):
            _, mat, part = key.split("|")
            v, n, uv, t = (d[f"{key}|{q}"] for q in ("v", "n", "uv", "t"))
            tex, tint = texture(mat)
            if tex in tiles:
                uv = uv / np.array(tiles[tex], np.float32)
                if tex not in average:
                    c = cv2.resize(cv2.imread(str(TEX / f"{tex}_diff.jpg")), (1, 1), interpolation=cv2.INTER_AREA)[0, 0, ::-1] / 255
                    average[tex] = np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
                col = average[tex] * tint
            else:
                col = np.array(PLAIN[mat][0])
            parts.append({"name": f"{f}|{mat}|{part}", "mat": mat, "v": (nv, nv + len(v)), "t": (nt, nt + len(t))})
            V.append(v), N.append(n), U.append(uv), T.append(t + nv), A.append(np.tile(col, (len(t), 1)))
            nv, nt = nv + len(v), nt + len(t)
    return {"still": nt if still is None else still, "parts": parts, "V": np.vstack(V).astype(np.float32), "N": np.vstack(N).astype(np.float32), "U": np.vstack(U).astype(np.float32), "T": np.vstack(T).astype(np.int32), "A": np.vstack(A).astype(np.float32)}


def start_points(V, N, T) -> np.ndarray:
    """Points just off each corner, moved slightly into its own face so that edges do not shade themselves."""
    c = V[T].mean(1)
    s, k = np.zeros_like(V, dtype=np.float64), np.zeros(len(V))
    for i in range(3):
        np.add.at(s, T[:, i], c)
        np.add.at(k, T[:, i], 1)
    d = s / np.maximum(k, 1)[:, None] - V
    L = np.linalg.norm(d, axis=1, keepdims=True)
    return (V + d / np.maximum(L, 1e-9) * np.minimum(.03, .35 * L) + N * .004).astype(np.float32)


def init(shared) -> None:
    from embreex import rtcore_scene
    from embreex.mesh_construction import TriangleMesh
    G.update(shared)
    G["scene"] = rtcore_scene.EmbreeScene()
    TriangleMesh(G["scene"], G["V"][G["T"][:G["still"]]])
    if G["still"] < len(G["T"]):
        G["movers"] = rtcore_scene.EmbreeScene()
        TriangleMesh(G["movers"], G["V"][G["T"][G["still"]:]])


def trace(P, d, moving) -> dict:
    """What each ray meets first. Only the moving things themselves see each other, so they leave no mark on the street."""
    q = G["scene"].run(P, d, query="INTERSECT", output=1)
    if moving:
        m = G["movers"].run(P, d, query="INTERSECT", output=1)
        near = (m["primID"] >= 0) & ((q["primID"] < 0) | (m["tfar"] < q["tfar"]))
        q = {k: np.where(near, m[k] + (G["still"] if k == "primID" else 0), q[k]) for k in ("primID", "tfar", "u", "v")}
    return q


def sky(d) -> np.ndarray:
    im = G["sky"]
    h, w = im.shape[:2]
    u = ((-np.arctan2(d[:, 1], d[:, 0]) / (2 * np.pi) + .5) * w).astype(int) % w
    v = np.clip((np.arccos(np.clip(d[:, 2], -1, 1)) / np.pi * h).astype(int), 0, h - 1)
    c = im[v, u]
    low = d[:, 2] < 0                                             # beyond the edge of the model: more sunlit town
    c[low] = G["far"]
    return c


def frames(n) -> tuple[np.ndarray, np.ndarray]:
    a = np.where(np.abs(n[:, 2:3]) < .9, np.array([[0, 0, 1.0]]), np.array([[1.0, 0, 0]]))
    t = np.cross(a, n)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    return t, np.cross(n, t)


def gather(job) -> tuple:
    lo, hi, k, glow = job
    P, n = G["P"][lo:hi], G["N"][lo:hi].astype(np.float64)
    t, b = frames(n)
    E, near, buried = np.zeros((hi - lo, 3)), np.zeros(hi - lo), np.zeros(hi - lo)
    i = np.arange(k) + .5
    r, ph = np.sqrt(i / k), 2 * np.pi * ((i * .6180339887) % 1)
    for x, y, z in zip(r * np.cos(ph), r * np.sin(ph), np.sqrt(1 - i / k), strict=True):
        d = (x * t + y * b + z * n).astype(np.float32)
        q = trace(P, d, lo >= G["fixed"])
        hit = q["primID"] >= 0
        c = np.empty((hi - lo, 3))
        c[~hit] = sky(d[~hit])
        p = q["primID"][hit]
        u, v = q["u"][hit, None], q["v"][hit, None]
        T = G["T"][p]
        front = (G["Ng"][p] * d[hit]).sum(1, keepdims=True) < 0
        c[hit] = (glow[T[:, 0]] * (1 - u - v) + glow[T[:, 1]] * u + glow[T[:, 2]] * v) * G["A"][p] / np.pi * front
        E += c
        buried[hit] += ~front[:, 0]
        near[hit] += np.clip(1 - q["tfar"][hit] / CLOSE, 0, 1)
    return lo, E * np.pi / k, near / k, buried / k


def sunny(job) -> tuple:
    lo, hi = job
    d = np.tile(G["sun"].astype(np.float32), (hi - lo, 1))
    return lo, (trace(G["P"][lo:hi], d, lo >= G["fixed"])["primID"] < 0).astype(np.float64)


def unbury(bad, tri, *fields, at=None) -> tuple:
    """Corners hidden inside other stonework see only darkness. Give them the light of their visible neighbours instead."""
    ok, out = ~bad, [f.astype(float).copy() for f in fields]
    a = np.concatenate([tri[:, i] for i in (0, 1, 2, 0, 1, 2)])
    b = np.concatenate([tri[:, i] for i in (1, 2, 0, 2, 0, 1)])
    for _ in range(12):
        use = ok[b] & ~ok[a]
        if not use.any():
            break
        w = np.bincount(a[use], minlength=len(ok))
        got = w > 0
        for f in out:
            for c in (range(f.shape[1]) if f.ndim > 1 else [slice(None)]):
                g = f[:, c] if f.ndim > 1 else f
                g[got] = np.bincount(a[use], g[b[use]], minlength=len(ok))[got] / w[got]
        ok |= got
    if at is not None and not ok.all():                                      # pieces with every corner hidden: nearest visible surface facing the same way
        from scipy.spatial import cKDTree
        seen = np.flatnonzero(~bad)
        _, j = cKDTree(at[seen]).query(at[~ok], workers=6)
        for f in out:
            f[~ok] = f[seen[j]]
    return tuple(out)


def bake(m: dict, rays: int) -> tuple:
    # corners that share place and direction get the same light, so work each out once
    moves = np.zeros(len(m["V"]), bool)
    moves[m["T"][m["still"]:]] = True
    key = np.c_[moves, np.round(m["V"] * 500), np.round(m["N"] * 40)].astype(np.int32)
    _, first, back = np.unique(key, axis=0, return_index=True, return_inverse=True)
    P = start_points(m["V"], m["N"], m["T"])
    s = json.loads((TEX / "sky.json").read_text())
    img = cv2.imread(str(TEX / "sky_light.hdr"), cv2.IMREAD_UNCHANGED)[..., ::-1].astype(np.float64)
    sun = np.array(s["sun"])
    esun = SUN_TO_SKY * s["sky_irradiance"] * SUN_COLOUR
    v = m["V"][m["T"]].astype(np.float64)
    ng = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])
    ng /= np.maximum(np.linalg.norm(ng, axis=1, keepdims=True), 1e-12)
    far = .2 / np.pi * (esun * sun[2] * .6 + s["sky_irradiance"])
    shared = {"V": m["V"], "T": m["T"], "A": m["A"], "Ng": ng, "N": m["N"][first] / np.linalg.norm(m["N"][first], axis=1, keepdims=True), "P": P[first], "sky": img, "sun": sun, "far": far, "still": m["still"], "fixed": int((~moves[first]).sum())}
    n = len(first)
    back = back.ravel()
    cuts = np.unique(np.r_[np.linspace(0, shared["fixed"], 57), np.linspace(shared["fixed"], n, 6)].astype(int))
    jobs = list(itertools.pairwise(cuts))
    lit, E, near, buried = np.zeros(n), np.zeros((n, 3)), np.zeros(n), np.zeros(n)
    tri = back[m["T"]]
    with get_context("spawn").Pool(7, init, (shared,)) as pool:
        for lo, q in pool.imap_unordered(sunny, jobs):
            lit[lo:lo + len(q)] = q
        direct = esun * (lit * np.maximum(shared["N"] @ sun, 0))[:, None]
        E[:] = .5 * s["sky_irradiance"]
        for k in (24, 48, rays):                                   # each round lets light bounce once more
            t0, glow = time.time(), (direct + E)[back].astype(np.float32)
            out = np.empty_like(E)
            for lo, e, a, c in pool.imap_unordered(gather, [(a, b, k, glow) for a, b in jobs]):
                out[lo:lo + len(e)], near[lo:lo + len(e)], buried[lo:lo + len(e)] = e, a, c
            E, near, lit = unbury(buried > .3, tri, out, near, lit, at=np.c_[shared["P"], shared["N"] * 1.5] if k == rays else None)
            print(f"  {n:,} points x {k} rays: {time.time() - t0:.0f} s, {(buried > .3).mean():.1%} hidden inside other pieces", flush=True)
    return E[back], lit[back], near[back], esun


def write_glb(m: dict, E, lit, near, path: Path) -> None:
    sys.path.insert(0, str(Path(__file__).parent))
    from materials import PLAIN, texture
    tiles = json.loads((TEX / "tiles.json").read_text())
    q = lambda x: np.round(np.clip(x, 0, 1) * 255).astype(np.uint8)
    light = np.c_[q(np.sqrt(E / E_SCALE)), q(lit)]
    dirt = np.c_[q(near), np.zeros((len(near), 3), np.uint8)]
    # the file's axes are x along the street, y up, z towards the south side
    pos = np.c_[m["V"][:, 0], m["V"][:, 2], -m["V"][:, 1]].astype(np.float32)
    nor = np.c_[m["N"][:, 0], m["N"][:, 2], -m["N"][:, 1]]
    nor = np.c_[np.round(np.clip(nor, -1, 1) * 127).astype(np.int8), np.zeros(len(nor), np.int8)]
    uv = np.c_[m["U"][:, 0], 1 - m["U"][:, 1]].astype(np.float32)
    blob, views, acc, meshes, nodes = bytearray(), [], [], [], []
    mats, tex, imgs, index, loaded = [], [], [], {}, {}

    def material(name: str) -> int:
        if name in index:
            return index[name]
        base, tint = texture(name)
        if base in tiles:
            if base not in loaded:
                loaded[base] = []
                for tag in ("diff", "rough", "nor"):
                    imgs.append({"uri": f"textures/{base}_{tag}.jpg"})
                    tex.append({"source": len(imgs) - 1, "sampler": 0})
                    loaded[base].append(len(tex) - 1)
            ids = loaded[base]
            g = {"name": name, "normalTexture": {"index": ids[2]}, "pbrMetallicRoughness": {"baseColorFactor": [*tint, 1], "baseColorTexture": {"index": ids[0]}, "metallicRoughnessTexture": {"index": ids[1]}, "metallicFactor": 0}}
        else:
            c, r, k = PLAIN[name]
            g = {"name": name, "pbrMetallicRoughness": {"baseColorFactor": [*c, 1], "roughnessFactor": r, "metallicFactor": k}}
        mats.append(g)
        index[name] = len(mats) - 1
        return index[name]

    def put(a: np.ndarray, ctype: int, kind: str, target: int, norm=False, **kw) -> int:
        while len(blob) % 4:
            blob.append(0)
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": a.nbytes, "target": target} | ({"byteStride": a.strides[0]} if target == 34962 else {}))
        blob.extend(a.tobytes())
        acc.append({"bufferView": len(views) - 1, "componentType": ctype, "count": len(a), "type": kind} | ({"normalized": True} if norm else {}) | kw)
        return len(acc) - 1

    total = 0
    for p in m["parts"]:
        a, b = p["v"]
        t = m["T"][p["t"][0]:p["t"][1]].ravel() - a
        rows = np.concatenate([pos[a:b].view(np.uint8).reshape(b - a, -1), nor[a:b].view(np.uint8).reshape(b - a, -1), uv[a:b].view(np.uint8).reshape(b - a, -1), light[a:b], dirt[a:b]], axis=1)
        _, first, back = np.unique(rows.view([("", np.uint8, rows.shape[1])]).ravel(), return_index=True, return_inverse=True)
        order = np.argsort(first)
        rank = np.empty(len(order), int)
        rank[order] = np.arange(len(order))
        keep, t = first[order] + a, rank[back.ravel()][t]
        total += len(keep)
        at = {"POSITION": put(pos[keep], 5126, "VEC3", 34962, min=pos[keep].min(0).tolist(), max=pos[keep].max(0).tolist()),
              "NORMAL": put(nor[keep], 5120, "VEC3", 34962, True), "TEXCOORD_0": put(uv[keep], 5126, "VEC2", 34962),
              "_BAKE": put(light[keep], 5121, "VEC4", 34962, True), "_DIRT": put(dirt[keep], 5121, "VEC4", 34962, True)}
        idx = put(t.astype(np.uint32), 5125, "SCALAR", 34963)
        meshes.append({"name": p["name"], "primitives": [{"attributes": at, "indices": idx, "material": material(p["mat"])}]})
        nodes.append({"mesh": len(meshes) - 1, "name": p["name"]})
    doc = {"asset": {"version": "2.0", "generator": "chronos"}, "extensionsUsed": ["KHR_mesh_quantization"], "extensionsRequired": ["KHR_mesh_quantization"], "scene": 0,
           "scenes": [{"nodes": list(range(len(nodes)))}], "nodes": nodes, "meshes": meshes, "materials": mats, "textures": tex, "images": imgs,
           "samplers": [{"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 10497}], "accessors": acc, "bufferViews": views, "buffers": [{"byteLength": len(blob)}]}
    j = json.dumps(doc).encode()
    j += b" " * (-len(j) % 4)
    blob += b"\0" * (-len(blob) % 4)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(struct.pack("<4sII", b"glTF", 2, 28 + len(j) + len(blob)) + struct.pack("<I4s", len(j), b"JSON") + j + struct.pack("<I4s", len(blob), b"BIN\0") + bytes(blob))
    print(f"{path.relative_to(ROOT)}: {len(blob) / 1e6:.0f} MB, {total:,} corners, {len(m['T']):,} triangles")


if __name__ == "__main__":
    mesh = load()
    E, lit, near, esun = bake(mesh, int(sys.argv[1]) if len(sys.argv) > 1 else 192)
    print("light on surfaces, 5/50/95/99.9%:", np.percentile(E.mean(1), [5, 50, 95, 99.9]).round(2))
    write_glb(mesh, E, lit, near, OUT / "scene.glb")
    (OUT / "light.json").write_text(json.dumps({"sun": json.loads((TEX / "sky.json").read_text())["sun"], "sun_light": esun.tolist(), "bake_scale": E_SCALE, "sky_light": json.loads((TEX / "sky.json").read_text())["sky_irradiance"]}))

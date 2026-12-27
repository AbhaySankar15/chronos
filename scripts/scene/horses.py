"""A harness horse: one smooth body grown round a simple skeleton, with a walk, a trot and two ways of standing.

The hooves are planned first and the legs bent to reach them, so a planted hoof stays where it is. Proportions are those of an
ordinary light draught horse, 1.6 m at the withers. The gaits follow the usual footfall order; no film was traced.
"""
import itertools

import numpy as np

STEPS = 16
LEGS = ["LF", "RF", "LH", "RH"]
BONES = ["body", "neck", "head", "tail", *[f"{b}{q}" for q in LEGS for b in ("up", "low", "hoof")]]
FRONT = {"top": (.47, .165, 1.04), "mid": (.49, .165, .53), "end": (.475, .165, .165), "toe": (.545, .165, .0)}
HIND = {"top": (-.50, .165, 1.16), "mid": (-.76, .165, .575), "end": (-.70, .165, .165), "toe": (-.63, .165, .0)}
NECK, HEAD, TAIL = np.array([.55, 0, 1.24]), np.array([1.10, 0, 1.83]), np.array([-.84, 0, 1.36])


def joints(leg: str) -> dict:
    return {k: np.array(v) * [1, 1 if leg[0] == "L" else -1, 1] for k, v in (FRONT if leg[1] == "F" else HIND).items()}


# lumps the body is grown from: bone, start, end, radius at each, how narrow across, how strongly it blends
def lumps() -> list:
    out = [("body", (.42, 0, 1.13), (-.10, 0, 1.10), .305, .325, .86, .10), ("body", (-.10, 0, 1.10), (-.52, 0, 1.20), .325, .285, .88, .10), ("body", (.30, 0, 1.36), (-.48, 0, 1.36), .15, .15, .8, .10),
           ("body", (.58, 0, 1.08), (.50, 0, 1.22), .20, .22, .95, .10), ("body", (-.62, 0, 1.22), (-.70, 0, 1.18), .24, .20, .95, .08),
           ("neck", (.52, 0, 1.28), (1.02, 0, 1.72), .235, .125, .58, .09), ("neck", (.62, 0, 1.44), (1.04, 0, 1.80), .10, .085, .5, .08),
           ("head", (1.08, 0, 1.80), (1.22, 0, 1.66), .115, .115, .74, .05), ("head", (1.20, 0, 1.70), (1.47, 0, 1.38), .10, .062, .78, .05), ("head", (1.44, 0, 1.40), (1.49, 0, 1.33), .064, .056, .95, .03)]
    for sg in (1, -1):
        out.append(("head", (1.10, sg * .055, 1.90), (1.125, sg * .075, 2.04), .030, .010, 1, .015))
    for q in LEGS:
        j, f = joints(q), q[1] == "F"
        sg = 1 if q[0] == "L" else -1
        if f:
            out += [("body", (.50, sg * .13, 1.24), (.56, sg * .15, 1.00), .15, .12, .8, .08), (f"up{q}", tuple(j["top"]), (.45, sg * .165, .82), .125, .088, .85, .07), (f"up{q}", (.45, sg * .165, .82), tuple(j["mid"]), .085, .056, .9, .04)]
        else:
            out += [("body", (-.56, sg * .12, 1.20), (-.50, sg * .15, 1.02), .20, .17, .75, .09), (f"up{q}", (-.52, sg * .16, 1.02), (-.47, sg * .17, .86), .175, .125, .75, .08), (f"up{q}", (-.50, sg * .17, .86), tuple(j["mid"]), .11, .050, .85, .05), (f"up{q}", tuple(j["mid"]), (-.80, sg * .165, .62), .048, .036, .9, .03)]
        e, t = j["end"], j["toe"]
        out += [(f"low{q}", tuple(j["mid"]), tuple(j["mid"] * .4 + e * .6), .056, .036, .9, .03), (f"low{q}", tuple(j["mid"] * .4 + e * .6), tuple(e), .036, .044, .95, .03), (f"hoof{q}", tuple(e), tuple(e * .35 + t * .65 + [0, 0, .03]), .044, .052, 1, .02)]
    return out


def field(p, parts) -> tuple:
    """Distance to the body's surface (roughly) at points p, and how much each bone owns them."""
    d, near = np.full(len(p), 9.0), np.full((len(p), len(BONES)), 9.0)
    for bone, a, b, ra, rb, flat, blend in parts:
        a, b = np.array(a, float), np.array(b, float)
        s = np.array([1, 1 / flat, 1])
        q, e = (p - a) * s, (b - a) * s
        t = np.clip(q @ e / (e @ e), 0, 1)
        r = np.linalg.norm(q - t[:, None] * e, axis=1) - (ra + (rb - ra) * t)
        h = np.clip(.5 + .5 * (d - r) / blend, 0, 1)
        d = d * (1 - h) + r * h - blend * h * (1 - h)
        i = BONES.index(bone)
        near[:, i] = np.minimum(near[:, i], r)
    w = np.exp(-(near - near.min(1, keepdims=True)) / .035)
    return d, w / w.sum(1, keepdims=True)


def surface(parts, cell=.02) -> tuple:
    """Turn the field into a mesh: one corner in each cell the surface crosses (surface nets)."""
    lo, hi = np.array([-1.05, -.42, -.02]), np.array([1.65, .42, 2.12])
    n = np.ceil((hi - lo) / cell).astype(int)
    ax = [lo[k] + cell * np.arange(n[k]) for k in range(3)]
    g = np.stack(np.meshgrid(*ax, indexing="ij"), -1).reshape(-1, 3)
    f = np.concatenate([field(q, parts)[0] for q in np.array_split(g, 8)]).reshape(n)
    s = f < 0
    corner = list(itertools.product((0, 1), repeat=3))
    cut = lambda c: tuple(slice(o, n[k] - 1 + o) for k, o in enumerate(c))
    count = sum(s[cut(c)].astype(int) for c in corner)
    cells = np.argwhere((count > 0) & (count < 8))
    idx = np.full(n - 1, -1)
    idx[tuple(cells.T)] = np.arange(len(cells))
    total, hits = np.zeros((len(cells), 3)), np.zeros(len(cells))
    for a, b in itertools.combinations(corner, 2):
        if sum(abs(x - y) for x, y in zip(a, b, strict=True)) != 1:
            continue
        fa, fb = f[tuple((cells + a).T)], f[tuple((cells + b).T)]
        x = (fa < 0) != (fb < 0)
        t = np.where(x, fa / np.where(x, fa - fb, 1), 0)
        total += x[:, None] * (np.array(a) + t[:, None] * (np.array(b) - np.array(a)))
        hits += x
    v = lo + cell * (cells + total / hits[:, None])
    faces = []
    for k in range(3):
        e = np.eye(3, dtype=int)
        i, j = (k + 1) % 3, (k + 2) % 3
        a = s[tuple(slice(1, n[q] - 1) if q != k else slice(0, n[q] - 1) for q in range(3))]
        b = s[tuple(slice(1, n[q] - 1) if q != k else slice(1, n[q]) for q in range(3))]
        for flip, m in ((False, a & ~b), (True, ~a & b)):
            c = np.argwhere(m) + (1 - e[k])
            q = np.stack([idx[tuple((c - di * e[i] - dj * e[j]).T)] for di, dj in ((1, 1), (0, 1), (0, 0), (1, 0))], 1)
            faces.append(q[:, ::-1] if flip else q)
    q = np.vstack(faces)
    return v, np.vstack([q[:, [0, 1, 2]], q[:, [0, 2, 3]]])


# ---- movement ----------------------------------------------------------------------------------------------------------
def turn(a) -> np.ndarray:
    """Rotation about the sideways axis; positive tips forward-pointing things up."""
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, 0, -s], [0, 1, 0], [s, 0, c]])


GAIT = {"walk": {"stride": 1.72, "on": .62, "lift": .09, "start": {"LH": 0, "LF": .25, "RH": .5, "RF": .75}, "bob": .012, "nod": 4, "neck": -7},
        "trot": {"stride": 2.35, "on": .42, "lift": .17, "start": {"LH": 0, "RF": 0, "RH": .5, "LF": .5}, "bob": .035, "nod": 1.5, "neck": 2}}


def reach(j, body, foot, tip, sign) -> dict:
    """Bend a leg so that its fetlock comes to a given place. sign says which way the middle joint points."""
    a, b = np.linalg.norm((j["mid"] - j["top"])[[0, 2]]), np.linalg.norm((j["end"] - j["mid"])[[0, 2]])
    top = body[0] @ j["top"] + body[1]
    d = (foot - top)[[0, 2]]
    L = min(np.linalg.norm(d), (a + b) * .9995)
    base = np.arctan2(d[1], d[0])
    k = sign * np.arccos(np.clip((a * a + L * L - b * b) / (2 * a * L), -1, 1))
    mid = top + a * np.array([np.cos(base + k), 0, np.sin(base + k)])
    end = top + L * np.array([np.cos(base), 0, np.sin(base)])
    ang = lambda p, q: np.arctan2((q - p)[2], (q - p)[0])
    up = ang(top, mid) - ang(j["top"], j["mid"])
    low = ang(mid, end) - ang(j["mid"], j["end"])
    return {"up": (turn(up), top - turn(up) @ j["top"]), "low": (turn(low), mid - turn(low) @ j["mid"]), "hoof": (turn(tip), end - turn(tip) @ j["end"])}


def stance(clip: str, t: float) -> dict:
    g = GAIT.get(clip)
    body = np.eye(3), np.zeros(3)
    nod = 0.0
    if g:
        body = turn(np.radians(.5) * np.sin(4 * np.pi * t)), np.array([0, 0, -.012 + g["bob"] * np.cos(4 * np.pi * (t - (.3 if clip == "trot" else .1)))])
        nod = g["neck"] + g["nod"] * np.cos(4 * np.pi * t)
    elif clip == "rest":
        nod = -20
    out = {"body": body}
    for q in LEGS:
        j = joints(q)
        x, z, tip = 0.0, 0.0, 0.0
        if g:
            p, S = (t - g["start"][q]) % 1, g["stride"] * g["on"]
            if p < g["on"]:                                                  # planted: moves back exactly as fast as the horse moves on
                x = S * (.5 - p / g["on"])
                tip = -np.radians(26) * np.clip((p / g["on"] - .82) / .18, 0, 1) ** 1.5
            else:
                w = (p - g["on"]) / (1 - g["on"])
                e = w * w * (3 - 2 * w)
                x = S * (-.5 + e)
                z = g["lift"] * np.sin(np.pi * w) ** 1.2 * (1.25 if q[1] == "F" else 1)
                tip = -np.radians(26 + 38 * np.sin(np.pi * min(1, w * 1.25))) * (1 - np.clip((w - .55) / .4, 0, 1))
        elif clip == "rest" and q == "RH":
            x, z, tip = .10, .035, -np.radians(24)
        pastern = turn(tip) @ (j["toe"] - j["end"])                          # keep the toe on the ground while the heel lifts
        foot = j["toe"] + [x, 0, z] - pastern if g is None or tip == 0 or z == 0 else j["end"] + [x, 0, z + .3 * abs(tip) * .1]
        r = reach(j, body, foot, tip, 1 if q[1] == "F" else -1)
        out |= {f"{b}{q}": r[b] for b in ("up", "low", "hoof")}
    n = turn(np.radians(nod))
    out["neck"] = body[0] @ n, body[1] + body[0] @ (NECK - n @ NECK)
    h = turn(np.radians(nod * .3 - (4 if clip == "rest" else 0)))
    at = out["neck"][0] @ HEAD + out["neck"][1]
    out["head"] = body[0] @ h @ n, at - body[0] @ h @ n @ HEAD
    w = turn(np.radians(-3 - (5 * np.sin(2 * np.pi * t) if g else 0) - (6 if clip == "trot" else 0)))
    out["tail"] = body[0] @ w, body[1] + body[0] @ (TAIL - w @ TAIL)
    return out


def weave(low: bool) -> dict:
    import fast_simplification
    from embreex import rtcore_scene
    from embreex.mesh_construction import TriangleMesh
    from people import ZONES, normals, shelter
    parts = lumps()
    v, t = surface(parts, .02)
    want = 1300 if low else 6500
    a, b = fast_simplification.simplify(v.astype(np.float32), t.astype(np.int32), 1 - want / len(t), agg=5)
    v, t = a.astype(float), b
    P, W, Z, C, T, n = [], [], [], [], [], 0

    def add(p, tri, w, zone, shade=1.0):
        nonlocal n
        p = np.asarray(p, float)
        if isinstance(w, str):
            w = np.tile(np.eye(len(BONES))[BONES.index(w)], (len(p), 1))
        P.append(p), W.append(w), Z.append(np.full(len(p), ZONES.index(zone))), C.append(np.broadcast_to(np.asarray(shade, float), len(p))), T.append(np.asarray(tri) + n)
        n += len(p)

    def tube(path, r, w, zone, shade=1.0, sides=None, flat=1.0, closed=False):
        """A strap or lock of hair along a path. flat squeezes it sideways."""
        p = np.asarray(path, float)
        sides = sides or (4 if low else 6)
        d = np.roll(p, -1, 0) - np.roll(p, 1, 0) if closed else np.gradient(p, axis=0)
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        ref = np.where(np.abs(d[:, 1:2]) < .9, [[0, 1.0, 0]], [[1.0, 0, 0]])
        x = ref - d * (d * ref).sum(1, keepdims=True)
        x /= np.linalg.norm(x, axis=1, keepdims=True)
        y = np.cross(d, x)
        q = np.linspace(0, 2 * np.pi, sides + 1)[:-1]
        r = np.broadcast_to(np.asarray(r, float), len(p))[:, None, None]
        g = p[:, None] + r * (flat * np.cos(q)[None, :, None] * x[:, None] + np.sin(q)[None, :, None] * y[:, None])
        h = len(p)
        i = (np.arange(h if closed else h - 1)[:, None] * sides + np.arange(sides)[None]).ravel()
        j = (np.arange(h if closed else h - 1)[:, None] * sides + (np.arange(sides)[None] + 1) % sides).ravel()
        N = h * sides
        tri = np.vstack([np.c_[i, j, (j + sides) % N], np.c_[i, (j + sides) % N, (i + sides) % N]])
        pts = g.reshape(-1, 3)
        if not closed:
            pts = np.vstack([pts, p[0], p[-1]])
            k = np.arange(sides)
            tri = np.vstack([tri, np.c_[(k + 1) % sides, k, np.full(sides, N)], np.c_[k + N - sides, (k + 1) % sides + N - sides, np.full(sides, N + 1)]])
        add(pts, tri, w if isinstance(w, str) else np.r_[np.repeat(w, sides, 0), w[:1], w[-1:]] if not closed else np.repeat(w, sides, 0), zone, shade)

    w = field(v, parts)[1]
    legs = np.clip((v[:, 2] - .25) / .45, 0, 1)                              # darker towards the feet, and hooves
    muzzle = np.linalg.norm(v - [1.50, 0, 1.36], axis=1)
    add(v, t, w, "skin", (.42 + .58 * legs) * np.where(v[:, 2] < .075, .45, 1) * (1 - .55 * np.exp(-(muzzle / .07) ** 2)))
    own = lambda p: field(np.asarray(p, float), parts)[1]

    def around(c, axis, r0=.8, k=None, off=.012, arc=(0, 2 * np.pi)):
        """Points on the skin all round a slice through c, square to axis."""
        k = k or (12 if low else 26)
        axis = np.asarray(axis, float) / np.linalg.norm(axis)
        y = np.array([0, 1.0, 0])
        x = np.cross(axis, y)
        full = abs(arc[1] - arc[0] - 2 * np.pi) < 1e-6
        out = []
        for q in np.linspace(*arc, k + 1)[:-1] if full else np.linspace(*arc, k):
            d = np.cos(q) * x + np.sin(q) * y
            s = np.linspace(.02, r0, 160)
            f = field(np.asarray(c) + s[:, None] * d, parts)[0]
            i = np.argmax(f > 0) if (f > 0).any() else 159
            out.append(np.asarray(c) + d * (s[i] + off))
        return np.array(out)

    for sg in (1, -1):                                                       # eyes and nostrils
        for c, r in (((1.215, sg * .083, 1.735), .021), ((1.485, sg * .043, 1.365), .012)):
            k = 6 if low else 10
            lat = np.linspace(-np.pi / 2, np.pi / 2, 5)[1:-1]
            g = np.array([[np.cos(a) * np.cos(b), np.sin(a) * np.cos(b), np.sin(b)] for b in lat for a in np.linspace(0, 2 * np.pi, k + 1)[:-1]]) * r + c
            tri = [q for i in range(2) for j in range(k) for q in ((i * k + j, i * k + (j + 1) % k, (i + 1) * k + (j + 1) % k), (i * k + j, (i + 1) * k + (j + 1) % k, (i + 1) * k + j))]
            add(g, tri, "head", "shoes")
    # mane and tail
    crest = np.array([[1.135, 0, 1.945], [1.04, 0, 1.925], [.93, 0, 1.845], [.80, 0, 1.725], [.67, 0, 1.60], [.56, 0, 1.52]])
    for off, dz, r in ((.0, .0, .045), (.045, -.07, .055), (.065, -.15, .045)):
        c = crest + [0, off, dz]
        tube(c, r * np.array([.7, 1, 1, 1, .9, .5]), own(crest), "hair", 1 - 2 * off, flat=.45)
    tube([[1.13, 0, 1.96], [1.19, 0, 1.90], [1.235, 0, 1.80]], [.03, .035, .012], "head", "hair", flat=.8)
    s = np.linspace(0, 1, 6 if low else 12)
    tube(np.c_[-.82 - .20 * s ** .6, 0 * s, 1.37 - .82 * s ** 1.15], .035 + .055 * np.sin(np.pi * np.clip(s * .85 + .1, 0, 1)), "tail", "hair", flat=.8, sides=6 if low else 9)
    # harness
    c = around([.60, 0, 1.24], [.80, 0, .60], off=.03)
    tube(c, .055, own(around([.60, 0, 1.24], [.80, 0, .60], off=0)), "shoes", 1.5, closed=True, sides=5 if low else 8)
    if not low:
        tube(around([.625, 0, 1.255], [.80, 0, .60], off=.07), .012, own(around([.60, 0, 1.24], [.80, 0, .60], off=0)), "extra", closed=True, sides=5)
    for x in (.24, -.40):
        tube(around([x, 0, 1.12], [1, 0, 0], off=.008), .018 if x > 0 else .014, "body", "shoes", closed=True)
    back = np.array([around([x, 0, 1.12], [1, 0, 0], arc=(np.pi - .01, np.pi + .01), k=2)[0] for x in np.linspace(.40, -.72, 7)])
    if back[0][2] < 1.2:
        back = np.array([around([x, 0, 1.12], [1, 0, 0], arc=(-.01, .01), k=2)[0] for x in np.linspace(.40, -.72, 7)])
    tube(back, .014, "body", "shoes")
    seat = around([-.45, 0, 1.02], [0, 0, 1], r0=.9, arc=(0, 2 * np.pi), k=12 if low else 28, off=.014)
    seat = seat[seat[:, 0] < -.30]
    seat = seat[np.argsort(np.arctan2(seat[:, 1], -seat[:, 0] - .45))]
    tube(seat, .02, own(seat - [0, 0, 0]) * 0 + np.eye(len(BONES))[0], "shoes")
    for sg in (1, -1):                                                       # traces back to the wagon, and the bridle
        tube([[.60, sg * .27, 1.12], [.24, sg * .345, 1.08], [-.40, sg * .335, 1.03], [-1.02, sg * .30, .82]], .013, "body", "shoes")
        tube([[1.12, sg * .07, 1.90], [1.21, sg * .098, 1.70], [1.40, sg * .075, 1.45]], .008, "head", "shoes")
        tube([[1.40, sg * .078, 1.44], [1.0, sg * .16, 1.58], [.56, sg * .22, 1.50]], .006, own([[1.40, 0, 1.44], [1.0, 0, 1.6], [.56, 0, 1.3]]), "shoes")
        q = np.array([[1.165, sg * .108, 1.775], [1.245, sg * .118, 1.735], [1.205, sg * .118, 1.66], [1.13, sg * .108, 1.70]])
        add(np.vstack([q, q + [0, sg * .006, 0]]), [[0, 1, 2], [0, 2, 3], [4, 6, 5], [4, 7, 6]] if sg > 0 else [[0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7]], "head", "shoes")
    for a, b in (([1.40, 0, 1.45], [.66, 0, -.75]), ([1.145, 0, 1.84], [-.35, 0, .94])):
        tube(around(a, b, r0=.3, k=8 if low else 16, off=.004), .008, "head", "shoes", closed=True)
    P, W, T = np.vstack(P), np.vstack(W), np.vstack(T)
    clips, out = {}, []
    for c in ("walk", "trot", "stand", "rest"):
        k = STEPS if c in GAIT else 1
        clips[c] = [len(out), k]
        for i in range(k):
            B, q = stance(c, i / k), np.zeros_like(P)
            for j, b in enumerate(BONES):
                m = np.flatnonzero(W[:, j] > 1e-4)
                q[m] += W[m, j, None] * (P[m] @ B[b][0].T + B[b][1])
            out.append(q / W[:, :].sum(1, keepdims=True))
    v = np.array(out)
    v[:, :, 2] -= v[clips["stand"][0]][:, 2].min()                           # hooves on the ground, not above it
    keep = np.linalg.norm(np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]), axis=1) > 1e-9
    T = T[keep]
    nn = np.array([normals(q, T) for q in v])
    s0 = clips["stand"][0]
    sc = rtcore_scene.EmbreeScene()
    TriangleMesh(sc, v[s0][T].astype(np.float32))
    TriangleMesh(sc, np.array([[[-9, -9, 0], [9, -9, 0], [9, 9, 0]], [[-9, -9, 0], [9, 9, 0], [-9, 9, 0]]], np.float32))
    return {"name": "horse", "low": low, "v": v, "n": nn, "t": T, "zone": np.concatenate(Z), "shade": np.concatenate(C), "open": shelter(sc, v[s0] + nn[s0] * .006, nn[s0], 48, .7), "stride": {c: g["stride"] for c, g in GAIT.items()}, "clips": clips}

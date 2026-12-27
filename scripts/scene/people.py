"""Passers-by for the street, dressed as the photographs of 1905 and 1906 show.

No figure is a real person. Body shapes come from MakeHuman's public-domain body model; the clothes are made here. Each figure
is a mesh with sixteen steps of a walk and a few standing and sitting poses, all worked out beforehand, so the browser only
has to blend between them.

usage: python scripts/scene/people.py      writes build/web/people.bin and people.json (about 15 s)
"""
import hashlib
import json
import subprocess
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import fast_simplification
import horses
import numpy as np
from scipy.spatial import ConvexHull, cKDTree

ROOT = Path(__file__).resolve().parents[2]
RAW, OUT = ROOT / "data/raw/software/makehuman", ROOT / "build/web"
SOURCE = "https://raw.githubusercontent.com/makehumancommunity/makehuman/a8bc2d54ff0ac92e78ff71431b1023eda42bf482/makehuman/data/"
SUMS = {
    "3dobjs/base.obj": "8e761e6624b8f54536409135d1636da63b32486a90d4897f84e121d144f6fb4c",
    "rigs/default.mhskel": "99f179bce0aa850b45d4191a1d0d234c5851f881c057439470ded3bddf729a24",
    "rigs/default_weights.mhw": "0f3641d651ae3d00ad6b4ccee43142edb109d3bd909d27d9e4139ef1beed8625",
    "targets/macrodetails/caucasian-female-old.target": "6560982486c4b1a7a0b1d82b0ad3f09770c16b4f87c8f949537dc9cfc941a0b0",
    "targets/macrodetails/caucasian-female-young.target": "118379f6e8ba9266247fdb8788a20e1df40a239f97ced0b9905bcbcc74f6e820",
    "targets/macrodetails/caucasian-male-child.target": "401b9b0349c88dc7aacb81e71f67daf747fecde0f7fd7f3f6e10fb2ce5586d1e",
    "targets/macrodetails/caucasian-male-old.target": "b0d2b1d58cba0358af59833740e70229265f7da1c20a11240f4123b7192cfd6d",
    "targets/macrodetails/caucasian-male-young.target": "70e228ba7164737dae664454394536fc5935fa48d333c1a97d77e2dc6eacc5f5",
    "targets/macrodetails/universal-female-old-averagemuscle-averageweight.target": "4ba5396ddabda448ece15650a566fbebfbb10239256ccb201e8f883429e12249",
    "targets/macrodetails/universal-female-young-averagemuscle-averageweight.target": "4ba5396ddabda448ece15650a566fbebfbb10239256ccb201e8f883429e12249",
    "targets/macrodetails/universal-male-child-averagemuscle-averageweight.target": "4ba5396ddabda448ece15650a566fbebfbb10239256ccb201e8f883429e12249",
    "targets/macrodetails/universal-male-old-averagemuscle-averageweight.target": "4ba5396ddabda448ece15650a566fbebfbb10239256ccb201e8f883429e12249",
    "targets/macrodetails/universal-male-young-averagemuscle-averageweight.target": "4ba5396ddabda448ece15650a566fbebfbb10239256ccb201e8f883429e12249",
    "targets/macrodetails/universal-male-young-averagemuscle-maxweight.target": "3e77ff5a07a9b870db5226507e1cf8a295f0e09c109fb72142770f5f50427b5e",
}
ZONES = ["skin", "hair", "coat", "legs", "shirt", "hat", "shoes", "extra"]
SCALE = 8000                                                    # steps in a metre in the stored places
WALK = 16                                                       # steps in one walking cycle (two paces)
POSES = ["stand", "rest", "sit"]


# ---- the body ----------------------------------------------------------------------------------------------------------
def fetch() -> None:
    for f, want in SUMS.items():
        p = RAW / f
        if not p.exists():
            p.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(["curl", "-sfL", "-m", "120", "-A", "historical-reconstruction-research/1.0", "-o", str(p), SOURCE + f], check=True)
        if hashlib.sha256(p.read_bytes()).hexdigest() != want:
            raise SystemExit(f"{p} does not match its checksum")


class Body:
    """A body of one kind, standing at the origin and facing +x, with y to its left, in metres."""

    def __init__(self, kind: str, height: float, weight: float = 0.0):
        v, faces, group = [], [], ""
        for line in (RAW / "3dobjs/base.obj").read_text().splitlines():
            if line.startswith("v "):
                v.append([float(q) for q in line.split()[1:4]])
            elif line.startswith("g "):
                group = line[2:].strip()
            elif line.startswith("f ") and group in ("body", "helper-l-eye", "helper-r-eye"):
                i = [int(q.split("/")[0]) - 1 for q in line.split()[1:]]
                faces.append(i if len(i) == 4 else [*i, i[2]])
        v = np.array(v)
        for n, k in ((f"caucasian-{kind}", 1), (f"universal-{kind}-averagemuscle-averageweight", 1), ("universal-male-young-averagemuscle-maxweight", weight)):
            if k:
                for line in (RAW / f"targets/macrodetails/{n}.target").read_text().splitlines():
                    if line[0] != "#" and line.strip():
                        a = line.split()
                        v[int(a[0])] += k * np.array(a[1:4], float)
        v = np.c_[v[:, 2], v[:, 0], v[:, 1]]
        v[:, 2] -= v[:13380, 2].min()
        self.v = v * height / v[:13380, 2].max()
        self.quads = np.array(faces)
        rig = json.loads((RAW / "rigs/default.mhskel").read_text())
        w = json.loads((RAW / "rigs/default_weights.mhw").read_text())["weights"]
        self.names = list(w)
        W = np.zeros((len(v), len(w)))
        for j, n in enumerate(self.names):
            q = np.array(w[n])
            W[q[:, 0].astype(int), j] = q[:, 1]
        self.W = W
        J = lambda n, end="head": self.v[rig["joints"][f"{n}____{end}"]].mean(0)
        self.J = J
        self.curl()
        self.at = {"pelvis": J("spine05"), "chest": J("spine03"), "head": J("neck02")}
        for s in "LR":
            self.at |= {f"uarm{s}": J(f"upperarm01.{s}"), f"larm{s}": J(f"lowerarm01.{s}"), f"hand{s}": J(f"wrist.{s}"), f"thigh{s}": J(f"upperleg01.{s}"), f"shin{s}": J(f"lowerleg01.{s}"), f"foot{s}": J(f"foot.{s}")}

    def curl(self) -> None:
        """Relax the straight fingers of the body model."""
        for s in "LR":
            line = self.J(f"finger2-1.{s}") - self.J(f"finger5-1.{s}")
            line /= np.linalg.norm(line)
            tip = self.J(f"finger3-3.{s}", "tail") - self.J(f"finger3-1.{s}")
            sg = 1 if np.cross(line, tip)[2] < 0 else -1                      # towards the palm, which faces down in the model
            for f in "2345":
                for k, a in ((3, 24), (2, 34), (1, 20)):
                    o = self.J(f"finger{f}-{k}.{s}")
                    w = np.clip(self.W[:, [n[:7] == f"finger{f}" and n[-1] == s and int(n[8]) >= k for n in self.names]].sum(1), 0, 1)
                    i = np.flatnonzero(w > .01)
                    self.v[i] += w[i, None] * ((self.v[i] - o) @ turn(line, sg * np.radians(a)).T - (self.v[i] - o))

    def share(self, *parts) -> np.ndarray:
        """How much of each corner belongs to bones whose names start with any of these."""
        return self.W[:, [any(n.startswith(p) for p in parts) for n in self.names]].sum(1)

    def cut(self, keep) -> tuple:
        """Part of the skin as triangles. keep marks the corners to keep, or the faces."""
        q = self.quads[keep if len(keep) == len(self.quads) else keep[self.quads].all(1)]
        t = np.vstack([q[:, [0, 1, 2]], q[:, [0, 2, 3]]])
        t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]
        used, t = np.unique(t, return_inverse=True)
        return self.v[used], t.reshape(-1, 3), used


BONES = ["pelvis", "chest", "head", *[f"{b}{s}" for s in "LR" for b in ("uarm", "larm", "hand", "thigh", "shin", "foot")]]
PARENT = {"chest": "pelvis", "head": "chest"} | {f"{a}{s}": b if b in ("chest", "pelvis") else f"{b}{s}" for s in "LR" for a, b in (("uarm", "chest"), ("larm", "uarm"), ("hand", "larm"), ("thigh", "pelvis"), ("shin", "thigh"), ("foot", "shin"))}


# ---- moving ------------------------------------------------------------------------------------------------------------
def turn(axis, a) -> np.ndarray:
    x, y, z = np.asarray(axis, float) / np.linalg.norm(axis)
    K = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + np.sin(a) * K + (1 - np.cos(a)) * K @ K


def between(a, b) -> np.ndarray:
    a, b = a / np.linalg.norm(a), b / np.linalg.norm(b)
    c = np.cross(a, b)
    s = np.linalg.norm(c)
    return np.eye(3) if s < 1e-8 else turn(c, np.arctan2(s, a @ b))


def curve(points, t) -> float:
    """A smooth repeating curve through (time, value) points."""
    p = np.array(points, float)
    x = np.r_[p[-1, 0] - 1, p[:, 0], p[0, 0] + 1]
    y = np.r_[p[-1, 1], p[:, 1], p[0, 1]]
    t %= 1
    i = np.clip(np.searchsorted(x, t, "right") - 1, 0, len(x) - 2)
    u = (t - x[i]) / (x[i + 1] - x[i])
    return y[i] + (y[i + 1] - y[i]) * (u * u * (3 - 2 * u))


# Joint angles of ordinary walking, in degrees, over one cycle starting as the heel lands (after Winter's gait measurements).
HIP = [(0, 29), (.12, 24), (.3, 5), (.5, -15), (.6, -8), (.75, 20), (.87, 31)]
KNEE = [(0, 4), (.14, 17), (.38, 4), (.5, 12), (.6, 38), (.72, 60), (.86, 26), (.96, 3)]
ANKLE = [(0, 2), (.07, -5), (.3, 6), (.46, 11), (.62, -16), (.75, -2), (.9, 1)]


def pose(name: str, t: float, how: dict) -> dict:
    """Directions for each limb: forward swing in degrees, and the way the arms hang."""
    k = how.get("stride", 1.0)
    if name == "walk":
        q = {f"{b}{s}": curve(c, t + o) for s, o in (("L", 0), ("R", .5)) for b, c in (("thigh", HIP), ("shin", KNEE), ("foot", ANKLE))}
        q = {b: a * (k if b[:4] != "foot" else 1) for b, a in q.items()}
        sw = np.cos(2 * np.pi * (t - .02)) * how.get("swing", 17)
        q |= {"uarmL": -sw + 3, "uarmR": sw + 3, "larmL": 16 + max(0, -sw) * .9, "larmR": 16 + max(0, sw) * .9, "twist": -6 * np.cos(2 * np.pi * t) * k, "lean": how.get("lean", 3), "sway": .018 * np.sin(2 * np.pi * t)}
    elif name == "sit":
        q = {"thighL": 84, "thighR": 82, "shinL": 74, "shinR": 68, "footL": 6, "footR": 0, "uarmL": 30, "uarmR": 34, "larmL": 62, "larmR": 58, "twist": 0, "lean": 6, "sway": 0}
    else:
        r = name == "rest"
        q = {"thighL": 6 if r else 1, "thighR": -2, "shinL": 12 if r else 2, "shinR": 1, "footL": 4 if r else 1, "footR": 2, "uarmL": 2, "uarmR": 4, "larmL": 14, "larmR": 18, "twist": 3 if r else -2, "lean": 0, "sway": -.03 if r else .012}
    for s in "LR":
        for b, a in how.get("hold" + s, {}).items():
            if name != "sit":
                q[f"{b}{s}"] = a + (q[f"{b}{s}"] * .25 if b == "uarm" else 0)
    return q


ON = .62                                                                     # share of the cycle a foot spends on the ground


def tread(body: Body, how: dict, sole: tuple, n: int) -> tuple[list, float]:
    """Plan where the feet go in a walk, so that a planted foot stays put: it lands on the heel, lies flat, and rolls off the toe.

    sole is (heel, toe): how far the shoe reaches behind and before the ankle. Returns, for each of n frames, the hip height and
    each ankle's (forward, up, pitch in degrees), and the length of a stride."""
    t = np.arange(n) / n
    poses = [pose("walk", x, how) for x in t]
    free = [move(body, q, how, False) for q in poses]
    h = body.at["footL"][2]
    tilt = np.array([q["thighL"] - q["shinL"] + q["footL"] for q in poses])
    ease = lambda x: np.clip(x, 0, 1) ** 2 * (3 - 2 * np.clip(x, 0, 1))
    down = t <= ON
    tilt = np.where(down, tilt * (1 - ease(t / .12) * (1 - ease((t - .34) / .14))), tilt)

    def roll(a) -> np.ndarray:
        """From the middle of a flat sole to the ankle, when the shoe is tipped by a degrees about its heel or toe."""
        p = np.array([sole[0] if a > 0 else sole[1], -h])
        c, s = np.cos(np.radians(a)), np.sin(np.radians(a))
        return np.array([p[0], 0]) - [c * p[0] - s * p[1], s * p[0] + c * p[1]]

    ankle = np.array([B["footL"][1][[0, 2]] for B in free])
    rolled = np.array([roll(a) for a in tilt])
    slope, start = np.polyfit(t[down], (ankle - rolled)[down, 0], 1)
    path = np.c_[start + slope * t, np.zeros(n)] + rolled
    last = np.flatnonzero(down)[-1]
    e = ease((t - t[last]) / (1 - t[last]))[:, None]
    path = np.where(down[:, None], path, ankle + (path - ankle)[last] * (1 - e) + (path - ankle)[0] * e)
    for i in np.flatnonzero(~down):                                          # clear the ground on the way through
        path[i, 1] = max(path[i, 1], .006 + max(roll(tilt[i])[1], h))
    feet = [{"L": (*path[i], tilt[i]), "R": (*path[(i + n // 2) % n], tilt[(i + n // 2) % n])} for i in range(n)]
    reach = sum(np.linalg.norm((body.at[f"{a}L"] - body.at[f"{b}L"])[[0, 2]]) for a, b in (("thigh", "shin"), ("shin", "foot"))) * .997
    top = [min(B["pelvis"][1][2], *(f[s][1] + np.sqrt(reach ** 2 - (f[s][0] - B[f"thigh{s}"][1][0]) ** 2) + B["pelvis"][1][2] - B[f"thigh{s}"][1][2] for s in "LR")) for B, f in zip(free, feet, strict=True)]
    top = np.minimum(top, (np.roll(top, 1) + 2 * np.array(top) + np.roll(top, -1)) / 4)
    return [(z, f) for z, f in zip(top, feet, strict=True)], float(-slope)


def plant(body: Body, B: dict, hips: float, feet: dict) -> dict:
    """Set the hips at a height and bend each leg so that its ankle comes to the planned place."""
    lift = np.array([0, 0, hips - B["pelvis"][1][2]])
    B = {b: (R, X + lift) for b, (R, X) in B.items()}
    ang = lambda v: np.arctan2(v[2], v[0])
    Y = np.array([0, 1.0, 0])
    for s, (x, z, tilt) in feet.items():
        u, w = body.at[f"shin{s}"] - body.at[f"thigh{s}"], body.at[f"foot{s}"] - body.at[f"shin{s}"]
        a, b = np.hypot(u[0], u[2]), np.hypot(w[0], w[2])
        hip = B[f"thigh{s}"][1]
        d = np.array([x - hip[0], 0, z - hip[2]])
        far = min(np.hypot(d[0], d[2]), (a + b) * .9999)
        bend = np.arccos(np.clip((a * a + far * far - b * b) / (2 * a * far), -1, 1))
        up = ang(d) + bend                                                   # the knee points forward
        knee = a * np.array([np.cos(up), 0, np.sin(up)])
        R1 = turn(Y, ang(u) - up)
        R2 = turn(Y, ang(w) - ang(far * d / np.hypot(d[0], d[2]) - knee))
        at = hip + R1 @ u
        B[f"thigh{s}"], B[f"shin{s}"], B[f"foot{s}"] = (R1, hip), (R2, at), (turn(Y, -np.radians(tilt)), at + R2 @ w)
    return B


def move(body: Body, q: dict, how: dict, sit: bool) -> dict:
    """Turn a pose into a rotation and a place for every bone. The lower foot is always set on the ground."""
    d = np.radians
    Y = np.array([0, 1.0, 0])
    R, X = {}, {}
    R["pelvis"] = turn([0, 0, 1], -d(q["twist"]) * .5)
    R["chest"] = turn([0, 0, 1], d(q["twist"])) @ turn(Y, d(q["lean"]))
    R["head"] = turn(Y, d(q["lean"] * .3 + how.get("nod", 0)))
    fwd = lambda a, side, out=0.0: np.array([np.sin(d(a)) * np.cos(d(out)), side * np.sin(d(out)), -np.cos(d(a)) * np.cos(d(out))])
    for s, side in (("L", 1), ("R", -1)):
        rest_u, rest_l = body.at[f"larm{s}"] - body.at[f"uarm{s}"], body.at[f"hand{s}"] - body.at[f"larm{s}"]
        out = how.get("out", 9)
        R[f"uarm{s}"] = R["chest"] @ between(rest_u, fwd(q[f"uarm{s}"], side, out))
        bent = R["chest"] @ fwd(q[f"uarm{s}"] + q[f"larm{s}"], side, how.get("in", 0) if q[f"larm{s}"] < 45 else -14)
        R[f"larm{s}"] = between(R[f"uarm{s}"] @ rest_l, bent) @ R[f"uarm{s}"]
        R[f"hand{s}"] = R[f"larm{s}"]
        R[f"thigh{s}"] = R["pelvis"] @ turn(Y, -d(q[f"thigh{s}"]))
        R[f"shin{s}"] = turn(Y, -d(q[f"thigh{s}"] - q[f"shin{s}"]))
        R[f"foot{s}"] = turn(Y, -d(q[f"thigh{s}"] - q[f"shin{s}"] + q[f"foot{s}"])) if not sit else np.eye(3)
    X["pelvis"] = body.at["pelvis"] + [0, q["sway"], 0]
    for b in BONES[1:]:
        p = PARENT[b]
        X[b] = X[p] + R[p] @ (body.at[b] - body.at[p])
    low = min((X[f"foot{s}"] + R[f"foot{s}"] @ (np.array(o) - body.at[f"foot{s}"]))[2] for s in "LR" for o in ([body.at[f"foot{s}"][0] - .06, 0, 0], [body.at[f"foot{s}"][0] + .13, 0, 0]))
    return {b: (R[b], X[b] - [0, 0, low]) for b in BONES}


# ---- cloth and shapes --------------------------------------------------------------------------------------------------
class Mesh:
    """Pieces with, for every corner, its place at rest, how far each bone carries it, its colour zone and a shade."""

    def __init__(self, body):
        self.body, self.p, self.w, self.z, self.c, self.t, self.n = body, [], [], [], [], [], 0

    def add(self, v, t, w, zone, shade=1.0) -> None:
        v = np.asarray(v, float)
        W = np.zeros((len(v), len(BONES)))
        for b, k in ({w: 1.0} if isinstance(w, str) else w).items():
            W[:, BONES.index(b)] = k
        self.p.append(v), self.w.append(W / np.maximum(W.sum(1, keepdims=True), 1e-9))
        self.z.append(np.full(len(v), ZONES.index(zone))), self.c.append(np.broadcast_to(np.asarray(shade, float), len(v)))
        self.t.append(np.asarray(t, int).reshape(-1, 3) + self.n)
        self.n += len(v)

    def rings(self, rows, w, zone, shade=1.0, caps=(False, False)) -> None:
        """Skin a tube over rings of points, each running anticlockwise seen from its far end."""
        rows = np.asarray(rows, float)
        h, k = rows.shape[:2]
        i = np.arange(h - 1)[:, None] * k + np.arange(k)[None]
        j = np.arange(h - 1)[:, None] * k + (np.arange(k)[None] + 1) % k
        t = np.vstack([np.c_[i.ravel(), j.ravel(), j.ravel() + k], np.c_[i.ravel(), j.ravel() + k, i.ravel() + k]])
        v = rows.reshape(-1, 3)
        flat = lambda x: x if isinstance(x, str) or np.ndim(x) == 0 else np.repeat(np.asarray(x, float), k) if np.ndim(x) == 1 else np.asarray(x, float).ravel()
        w = w if isinstance(w, str) else {b: flat(a) for b, a in w.items()}
        ends = []
        for on, row, flip in ((caps[0], 0, 1), (caps[1], h - 1, 0)):
            if on:
                c = len(v)
                v = np.vstack([v, rows[row].mean(0)])
                a, b = row * k + np.arange(k), row * k + (np.arange(k) + 1) % k
                ends.append(np.c_[b, a, np.full(k, c)] if flip else np.c_[a, b, np.full(k, c)])
                w = w if isinstance(w, str) else {n: (np.r_[a_, a_[row * k]] if np.ndim(a_) else a_) for n, a_ in w.items()}
                shade = shade if np.ndim(shade) == 0 else np.r_[flat(shade), flat(shade)[row * k]]
        self.add(v, np.vstack([t, *ends]), w, zone, flat(shade))

    def blob(self, centre, radii, w, zone, seg=10, rows=6, shade=1.0, axes=None) -> None:
        b = np.linspace(-np.pi / 2, np.pi / 2, rows + 1)[1:-1]
        a = np.linspace(0, 2 * np.pi, seg + 1)[:-1]
        q = np.array([[[np.cos(x) * np.cos(y), np.sin(x) * np.cos(y), np.sin(y)] for x in a] for y in b]) * radii
        q = q if axes is None else q @ np.asarray(axes)
        self.rings(q + centre, w, zone, shade, (True, True))

    def slab(self, outline, thick, w, zone, shade=1.0) -> None:
        """A thin piece from matching front points and a thickness vector per point."""
        a = np.asarray(outline, float)
        self.rings(np.stack([a, a + thick]), w, zone, shade, (True, True))


def skin(m: Mesh, keep, faces: int, zone, weights, shade=None, puff=0.0) -> None:
    """Take part of the body's own surface, simplified to a number of triangles."""
    v, t, used = m.body.cut(keep)
    if len(t) > faces:
        a, b = fast_simplification.simplify(v.astype(np.float32), t.astype(np.int32), 1 - faces / len(t), agg=4)
        near = used[cKDTree(v).query(a)[1]]
        v, t, used = a.astype(float), b, near
    if puff:
        v = v + normals(v, t) * puff
    m.add(v, t, weights if isinstance(weights, str) else {b: k[used] for b, k in weights.items()}, zone, 1.0 if shade is None else shade(v))


def torso(body: Body, z, ease, segs=20, bust=0.0) -> np.ndarray:
    """Radius of the body, wrapped as cloth would lie, at each height and direction. Returns heights x directions."""
    arms = body.share("upperarm02", "lowerarm", "wrist", "finger", "metacarpal") > .4
    lim = body.at["uarmL"][1] - .012
    pts = body.v[:13380][~arms[:13380] & (np.abs(body.v[:13380, 1]) < lim) & (body.share("head", "jaw", "neck02", "neck03", "oculi", "oris", "levator", "tongue")[:13380] < .3)]
    a = np.linspace(0, 2 * np.pi, segs + 1)[:-1]
    d = np.c_[np.cos(a), np.sin(a)]
    out = np.zeros((len(z), segs))
    for i, h in enumerate(z):
        q = pts[np.abs(pts[:, 2] - h) < .018 * body.v[:, 2].max() / 1.7][:, :2]
        if len(q) < 6:
            out[i] = out[i - 1]
            continue
        hull = q[ConvexHull(q).vertices]
        e = np.roll(hull, -1, 0) - hull
        den = d[:, None, 0] * e[None, :, 1] - d[:, None, 1] * e[None, :, 0]
        den = np.where(np.abs(den) < 1e-12, 1e-12, den)
        s = (hull[None, :, 0] * e[None, :, 1] - hull[None, :, 1] * e[None, :, 0]) / den
        u = (hull[None, :, 0] * d[:, None, 1] - hull[None, :, 1] * d[:, None, 0]) / den
        out[i] = np.where((s > 0) & (u >= -1e-6) & (u <= 1 + 1e-6), s, 0).max(1)
    return out + ease


def spread(z, body) -> dict:
    """Cloth on the trunk follows the hips low down and the chest higher up."""
    k = np.clip((z - body.at["pelvis"][2]) / (body.at["chest"][2] - body.at["pelvis"][2] + .06), 0, 1)
    return {"pelvis": 1 - k, "chest": k}


def limb(m: Mesh, a, b, c, radii, names, zone, segs=10, rows=9, stop=1.0, folds=.0, start=-.02, cuff=None) -> None:
    """A sleeve or trouser leg: a tube from a over the joint b towards c. radii are at the top, joint and end."""
    a, b, c = (np.asarray(q, float) for q in (a, b, c))
    L1, L2 = np.linalg.norm(b - a), np.linalg.norm(c - b) * stop
    s = np.unique(np.r_[[-.05, -.042, -.026] if start < -.03 else [], np.linspace(max(start, -.004), L1 - .04, rows // 2), L1 - .02, L1 + .02, np.linspace(L1 + .05, L1 + L2, rows // 2 + 1)])
    d1, d2 = (b - a) / np.linalg.norm(b - a), (c - b) / np.linalg.norm(c - b)
    ref = np.array([1.0, 0, 0])
    out, w = [], []
    ang = np.linspace(0, 2 * np.pi, segs + 1)[:-1]
    for i, q in enumerate(s):
        k = np.clip((q - L1 + .05) / .1, 0, 1)
        d = d1 * (1 - k) + d2 * k
        d /= np.linalg.norm(d)
        p = a + d1 * min(q, L1) + d2 * max(q - L1, 0)
        r = np.interp(q, *([-.05, -.042, -.026, -.004, .05, L1, L1 + L2], [radii[0] * .12, radii[0] * .48, radii[0] * .78, radii[0] * .94, radii[0], radii[1], radii[2]]) if start < -.03 else ([start, .05, L1, L1 + L2], [radii[0] * .82, radii[0], radii[1], radii[2]]))
        x = ref - d * (ref @ d)
        x /= np.linalg.norm(x)
        y = np.cross(d, x)
        wr = r * (1 + folds * np.sin(3 * ang + i * 2.1) + folds * 1.2 * (-1) ** i * (abs(q - L1) < .09))
        out.append(p + np.cos(ang)[:, None] * x * wr[:, None] + np.sin(ang)[:, None] * y * wr[:, None])
        w.append(k)
    w = np.array(w)
    m.rings(np.array(out), {names[0]: 1 - w, names[1]: w}, zone, 1.0, (True, True))
    if cuff:
        d, r0 = d2, radii[2]
        p = a + d1 * L1 + d2 * L2
        x = ref - d * (ref @ d)
        x /= np.linalg.norm(x)
        y = np.cross(d, x)
        e = lambda r, q: p + d * q + r * (np.cos(ang)[:, None] * x + np.sin(ang)[:, None] * y)
        m.rings([e(r0 * .8, -.02), e(r0 * .8, .014)], names[1], cuff, 1.0, (True, True))


def shoe(m: Mesh, s: str, low: bool, heel=.022, grow=1.0) -> None:
    b = m.body
    f = b.at[f"foot{s}"]
    toe = b.J(f"toe3-1.{s}")
    d = toe - f
    yaw = np.arctan2(d[1], d[0]) * .6
    n = 7 if low else 12
    #        x      half width  height
    prof = [(-.075, .020, .055), (-.060, .032, .085), (-.02, .036, .105), (.03, .036, .085), (.08, .042, .060), (.13, .044, .046), (.17, .036, .036), (.195, .016, .024)]
    rows = []
    a = np.linspace(0, 2 * np.pi, n + 1)[:-1]
    for x, w, h in prof:
        z0 = 0.0 if x < 0 or x > .05 else .012
        y, z = w * np.cos(a), z0 + (h - z0) * (.5 + .5 * np.sin(a)) ** .8
        q = np.c_[np.full(n, x), y, z] * grow
        rows.append(np.c_[f[0] + q[:, 0] * np.cos(yaw) - q[:, 1] * np.sin(yaw), f[1] + q[:, 0] * np.sin(yaw) + q[:, 1] * np.cos(yaw), q[:, 2]])
    m.rings(rows, f"foot{s}", "shoes", 1.0, (True, True))


def oval(centre, a, b, z, segs, tilt=0.0) -> np.ndarray:
    t = np.linspace(0, 2 * np.pi, segs + 1)[:-1]
    return np.c_[centre[0] + a * np.cos(t), centre[1] + b * np.sin(t), z + a * np.cos(t) * np.tan(tilt)]


# ---- outfits -----------------------------------------------------------------------------------------------------------
class Figure:
    def __init__(self, kind: str, how: dict, low: bool):
        self.how, self.low = how, low
        self.b = b = Body(how.get("body", "male-young"), how["height"], how.get("weight", 0.0))
        self.m = Mesh(b)
        self.drapes = []                                                     # (first corner, rings, corners per ring): cloth that the legs push outwards
        self.k = how["height"] / 1.72
        self.hang = move(b, pose("stand", 0, how), how, False)
        self.head()
        self.hands()
        (self.lady if how.get("skirt") else self.gent)()
        getattr(self, "hat_" + how["hat"])()
        for f in how.get("with", []):
            getattr(self, f)()

    # -- shared parts
    def head(self) -> None:
        b, m, low = self.b, self.m, self.low
        n = b.share("head", "jaw", "neck", "eye", "oculi", "oris", "levator", "risorius", "orbicularis", "temporalis", "special") > .5
        faces = n[b.quads].all(1)
        eyes = b.quads.min(1) >= 13380
        c = b.v[b.quads].mean(1)
        top, chin = b.v[:13380, 2].max(), b.J("jaw", "tail")[2]
        mid = b.J("head")
        self.top, self.brow = top, b.J("oculi01.L")[2]
        faces &= ~(eyes | (exposure(b.v, b.quads[~eyes], c, b.quads) < .1))
        ear = b.J("jaw")[2] + .02
        hair = faces & ((c[:, 2] > self.brow + .035) | ((c[:, 0] < mid[0] - .005) & (c[:, 2] > chin + .055))) & ~((np.abs(c[:, 1]) > .068 * self.k) & (c[:, 2] < ear + .05) & (c[:, 0] > mid[0] - .03))
        w = {"head": np.clip((b.v[:, 2] - b.at["head"][2] + .05) / .05, 0, 1)}
        w["chest"] = 1 - w["head"]
        brows = [np.linspace(b.J(f"oculi01.{s}", "tail"), b.J(f"oculi01.{s}") + [-.004, (.012 if s == "L" else -.012), -.001], 6) for s in "LR"]
        lip = b.J("oris05")

        def shade(v):
            d = np.min([np.linalg.norm(v - q, axis=1) for g in brows for q in g], 0)
            e = np.min([np.linalg.norm((v - b.J(f"eye.{s}")) * [.35, .8, 1.3], axis=1) for s in "LR"], 0)
            o = np.linalg.norm((v - lip) * [.5, .35, 1.2], axis=1)
            return (1 - .55 * np.exp(-(d / .0065) ** 2)) * (1 - .3 * np.exp(-(e / .012) ** 2)) * (1 - .25 * np.exp(-(o / .008) ** 2))

        skin(m, faces, 380 if low else 2500, "skin", w, shade)
        skin(m, hair, 90 if low else 420, "hair", w, None, .0065)
        for s in "LR":
            e = np.unique(b.quads[eyes][np.sign(b.v[b.quads[eyes][:, 0], 1]) == (1 if s == "L" else -1)])
            o, r = b.v[e].mean(0), np.ptp(b.v[e][:, 1]) / 2
            if low:
                m.blob(o, [r * .98] * 3, "head", "hair", 6, 4, .4)
            else:
                m.blob(o, [r] * 3, "head", "shirt", 12, 8, .62)
                m.blob(o + [r * .74, 0, 0], [r * .32, r * .5, r * .5], "head", "hair", 10, 6, .3)
        q = b.v[:13380][n[:13380] & (np.abs(b.v[:13380, 2] - self.brow - .03) < .012)]
        self.hc = np.array([(q[:, 0].max() + q[:, 0].min()) / 2, 0, self.brow + .028])
        self.ha, self.hb = np.ptp(q[:, 0]) / 2 + .004, np.ptp(q[:, 1]) / 2 + .003

    def hands(self) -> None:
        b = self.b
        for s in "LR":
            keep = (b.share("wrist", "metacarpal", "finger") > .35) & ((b.v[:, 1] > 0) == (s == "L"))
            skin(self.m, keep, 70 if self.low else 420, self.how.get("gloves", "skin"), f"hand{s}")

    def arms(self, r, zone, cuff=None, folds=.03) -> None:
        for s in "LR":
            a, e, h = (self.b.at[f"{q}{s}"] for q in ("uarm", "larm", "hand"))
            limb(self.m, a - [0, (.012 if s == "L" else -.012), .006], e, h, np.array(r) * self.k, (f"uarm{s}", f"larm{s}"), zone, 8 if self.low else 14, 6 if self.low else 14, .97, folds, -.05, cuff)

    def legs(self, r, zone, stop=.95, folds=.03) -> None:
        for s in "LR":
            limb(self.m, *(self.b.at[f"{q}{s}"] for q in ("thigh", "shin", "foot")), np.array(r) * self.k, (f"thigh{s}", f"shin{s}"), zone, 8 if self.low else 14, 6 if self.low else 14, stop, folds)

    def trunk(self, hem, ease, zone, fit=None, flare=.0, top=None, shade=1.0) -> None:
        """A coat or bodice from its hem to the neck. fit narrows it at the waist."""
        b, m, low = self.b, self.m, self.low
        neck = b.J("neck01")[2] + .022
        sh = b.at["uarmL"][2]
        z = np.r_[np.linspace(hem, sh - .02, 8 if low else 18), np.linspace(sh + .002, neck, 5 if low else 9)]
        k = 14 if low else 28
        r = torso(b, z, ease, k)
        waist = b.J("spine04")[2]
        if fit:
            r *= 1 - fit * np.exp(-((z - waist) / .07) ** 2)[:, None]
        else:                                                                # cloth hangs straight from the chest
            for i in range(len(z) - 2, -1, -1):
                if z[i] < sh - .1:
                    r[i] = np.maximum(r[i], r[i + 1] * .988)
        drop = np.clip((b.at["thighL"][2] + .05 - z) / .5, 0, 1)
        a = np.linspace(0, 2 * np.pi, k + 1)[:-1]
        r += (flare * drop)[:, None] * (1 + .18 * np.cos(7 * a))
        if fit:
            r += .022 * np.clip((waist - .02 - z) / .09, 0, 1)[:, None]      # clear of the skirt underneath
        if hasattr(self, "under"):
            zs, au, ru = self.under
            for i in np.flatnonzero(z < waist - .04):
                r[i] = np.maximum(r[i], .016 + np.interp(a, np.r_[au, 2 * np.pi], np.r_[q := [np.interp(z[i], zs, c) for c in ru.T], q[0]]))
        rows = np.stack([r * np.cos(a), r * np.sin(a), np.repeat(z[:, None], k, 1)], -1)
        first = m.n
        w = spread(z, b)
        m.rings(rows, w, zone, shade, (True, True))
        self.surface = (z, a, r)
        if hem < b.at["thighL"][2]:
            self.drapes.append((first, len(z), k))

    def front(self, y, z, off=0.0) -> np.ndarray:
        """The point on the front of the coat at some sideways place and height."""
        zz, a, r = self.surface
        i = np.clip(np.searchsorted(zz, z) - 1, 0, len(zz) - 2)
        u = np.clip((z - zz[i]) / (zz[i + 1] - zz[i]), 0, 1)
        q = r[i] * (1 - u) + r[i + 1] * u
        f = np.cos(a) > .2
        o = np.argsort(np.sin(a[f]) * q[f])
        return np.array([np.interp(y, (np.sin(a) * q)[f][o], (np.cos(a) * q)[f][o]) + off, y, z])

    def strip(self, left, right, zone, off, shade=1.0) -> None:
        """A flat piece lying on the front of the coat between two edges of (sideways, height) points."""
        A, B = ([self.front(y, z, off) for y, z in e] for e in (left, right))
        v = np.array([p for q in zip(A, B, strict=True) for p in q])
        t = [f for i in range(len(A) - 1) for f in ((2 * i, 2 * i + 1, 2 * i + 3), (2 * i, 2 * i + 3, 2 * i + 2))]
        n = np.cross(v[t[0][1]] - v[t[0][0]], v[t[0][2]] - v[t[0][0]])
        t = np.array(t)[:, ::-1] if n[0] < 0 else np.array(t)
        self.m.add(v, t, spread(v[:, 2], self.b), zone, shade)

    def collar(self, zone="shirt", h=.045, shade=1.0, open_front=False) -> None:
        b = self.b
        z0 = b.J("neck01")[2]
        q = b.v[:13380][(np.abs(b.v[:13380, 2] - z0 - .035) < .012) & (b.share("neck")[:13380] > .4)]
        c, r = [(q[:, 0].max() + q[:, 0].min()) / 2, 0], (np.ptp(q[:, 0]) / 2 + .007, np.ptp(q[:, 1]) / 2 + .007)
        n = 10 if self.low else 20
        rows = [oval(c, r[0] * f, r[1] * f, z0 + dz, n, -.12) for f, dz in ((1.1, .0), (1.0, .02), (1.0, h), (.93, h), (.9, .01))]
        self.m.rings(rows, "chest", zone, shade)
        self.nc = (c, r, z0)

    # -- clothes
    def gent(self) -> None:
        h, b, k = self.how, self.b, self.k
        long = h.get("coat") == "long"
        hem = b.at["shinL"][2] + .02 if long else b.at["thighL"][2] - (.115 if h.get("coat") != "short" else .04) * k
        for s in "LR":
            shoe(self.m, s, self.low, grow=k)
        self.legs((.098, .078, .062) if not h.get("knickers") else (.1, .085, .06), "legs", .93 if not h.get("knickers") else .2)
        if h.get("knickers"):
            self.legs((.075, .062, .042), "shoes", .95, 0)
        self.trunk(hem, .034 if long else .022, "coat", None, .05 if long else .012)
        self.arms((.078, .062, .05) if long else (.071, .056, .045), "coat", "shirt")
        self.collar()
        z1 = b.J("neck01")[2] + .012
        z0 = z1 - (.2 if h.get("coat") != "short" else .14) * k
        t = np.linspace(0, 1, 4 if self.low else 7)
        w = lambda q: (.004 + .046 * (1 - q) ** .8) * k                       # how far the coat stands open
        zz = z1 + (z0 - z1) * t
        self.strip([(-w(q), z) for q, z in zip(t, zz, strict=True)], [(w(q), z) for q, z in zip(t, zz, strict=True)], "shirt", .005)
        if not h.get("plain"):
            self.strip([(-.013 * k, z) for z in zz[:-1]], [(.013 * k, z) for z in zz[:-1]], "extra", .011)
        for sg in (-1, 1):                                                   # lapels
            lap = lambda q: w(q) + .046 * k * np.sin(np.pi * min(1, .25 + q * .75)) ** .7
            self.strip([(sg * w(q), z) for q, z in zip(t, zz, strict=True)], [(sg * lap(q), z) for q, z in zip(t, zz, strict=True)], "coat", .012, .8)
        if not self.low:
            for i in range(0 if h.get("brass") else 3):
                self.m.blob(self.front(0, z0 - (.02 + .09 * i) * k, .003), [.005, .009, .009], "chest" if i < 2 else "pelvis", "shoes", 6, 4)
            self.strip([(-.0015, z0), (-.0015, hem + .005)], [(.0015, z0), (.0015, hem + .005)], "shoes", .003)
        if h.get("brass"):                                                   # two rows of bright buttons and a badge: street railwaymen, 1902
            for sg in (-1, 1):
                for i in range(2 if self.low else 4):
                    self.m.blob(self.front(sg * .062 * k, z0 + (.03 - (.2 if self.low else .1) * i) * k, .004), [.007, .014, .014], "chest" if i < 2 else "pelvis", "extra", 5 if self.low else 8, 4)
            self.m.blob(self.front(.095 * k, z1 - .1 * k, .004), [.007, .02, .026], "chest", "extra", 5 if self.low else 8, 4, 1.1)
        c, r, zc = self.nc
        n = 10 if self.low else 20                                           # coat collar, high behind and open in front
        a = np.linspace(0, 2 * np.pi, n + 1)[:-1]
        rise = .034 * (.5 - .5 * np.cos(a)) ** .6
        self.m.rings([np.c_[c[0] + (r[0] + e) * np.cos(a), (r[1] + e) * np.sin(a), zc + .004 + dz + rise * f] for e, dz, f in ((.034, -.012, 0), (.02, 0, 1), (.012, 0, 1), (.012, -.01, 0))], "chest", "coat", .85)

    def lady(self) -> None:
        h, b, k = self.how, self.b, self.k
        jacket = h.get("coat") == "jacket"
        for s in "LR":
            shoe(self.m, s, self.low, grow=k * .88)
        waist = b.J("spine04")[2]
        # skirt
        n, rows = (16, 7) if self.low else (36, 14)
        z = np.r_[np.linspace(h.get("hem", .05), waist - .16, rows), waist - .1, waist - .05, waist + .005]
        a = np.linspace(0, 2 * np.pi, n + 1)[:-1]
        r = torso(b, np.maximum(z, waist - .2), .012, n)
        d = np.clip((waist - .1 - z) / (waist - .1), 0, 1)
        r += (h.get("full", .19) * d ** 1.25)[:, None] * (1 + .10 * np.cos(9 * a) * d[:, None] + .25 * np.maximum(0, -np.cos(a)))
        r[-3:] *= np.array([.98, .92, .88])[:, None]
        self.under = z, a, r
        first = self.m.n
        self.m.rings(np.stack([r * np.cos(a), r * np.sin(a), np.repeat(z[:, None], n, 1)], -1), "pelvis", "legs", np.interp(z, [0, .06, .061], [.8, .8, 1]))
        self.drapes.append((first, len(z), n))
        hem = {"jacket": waist - .13, "long": .55}.get(h.get("coat"), waist - .012)
        self.trunk(hem, .014 if jacket else .02 if h.get("coat") else .012, "coat", .15, .05 if h.get("coat") == "long" else .012 if jacket else 0)
        self.arms((.068, .056, .036) if h.get("coat") else (.078, .066, .032), "coat", None, .04)
        self.collar("shirt" if h.get("coat") else "coat", .055)
        z1 = b.J("neck01")[2] + .012
        t = np.linspace(0, 1, 4 if self.low else 7)
        if h.get("coat"):
            z0 = z1 - .15 * k
            zz = z1 + (z0 - z1) * t
            w = lambda q: (.003 + .04 * (1 - q)) * k
            self.strip([(-w(q), z) for q, z in zip(t, zz, strict=True)], [(w(q), z) for q, z in zip(t, zz, strict=True)], "shirt", .005)
            for sg in (-1, 1):
                self.strip([(sg * w(q), z) for q, z in zip(t, zz, strict=True)], [(sg * (w(q) + .04 * k * np.sin(np.pi * min(1, .3 + q * .7)) ** .7), z) for q, z in zip(t, zz, strict=True)], "coat", .012, .8)
        else:
            zz = z1 + (waist + .02 - z1) * t                                 # tucks down the front of the blouse, and a belt
            for y in (-.05, -.025, .025, .05):
                self.strip([(y * k - .002, q) for q in zz], [(y * k + .002, q) for q in zz], "coat", .003, .72)
            _, a, r = self.surface
            self.m.rings([np.c_[(r[0] + .006) * np.cos(a), (r[0] + .006) * np.sin(a), np.full(len(a), waist + dz)] for dz in (-.022, .014)], "pelvis", "extra")
        # hair puffed out round the face, with a knot behind
        c, top = self.hc, self.top
        self.m.rings([oval((c[0] - .012, 0), (self.ha + e) * 1.0, self.hb + e, z, 12 if self.low else 22, .12) for e, z in ((.004, self.brow + .012), (.022, self.brow + .03), (.026, self.brow + .055), (.012, top - .005), (-.03, top + .018))], "head", "hair", 1, (False, True))
        self.m.blob(c + [-self.ha - .012, 0, .0], [.04, .045, .045], "head", "hair", 8, 6)

    # -- hats. z is the height of the brim
    def crown(self, rows, zone="hat", shade=1.0, curl=0.0, lift=0.0, wave=0.0, back=0.0, grow=0.0) -> None:
        c, n = self.hc, 14 if self.low else 28
        a = np.linspace(0, 2 * np.pi, n + 1)[:-1]
        out = []
        for e, z, *k in rows:
            f = k[0] if k else 0.0                                           # how much of the brim's curl applies
            x, y = (self.ha + grow + e) * np.cos(a), (self.hb + grow + e) * np.sin(a)
            zz = c[2] + lift + z + f * (curl * np.sin(a) ** 2 + wave * np.cos(2 * a + .6)) - .07 * x
            out.append(np.c_[c[0] - back + x, y, zz])
        self.m.rings(out, "head", zone, shade, (False, True))

    def band(self, h=.028, lift=0.0, zone="hat", shade=.55, grow=0.0, back=0.0) -> None:
        self.crown([(.0075, .003), (.0095, .004), (.0095, h), (.0065, h + .001)], zone, shade, lift=lift, grow=grow, back=back)

    def hat_derby(self) -> None:
        self.crown([(.0, -.006), (.042, -.002, 1), (.047, .002, 1), (.043, .006, 1), (.007, .003), (.006, .05), (.002, .078), (-.014, .102), (-.036, .116), (-.06, .121)], curl=.016)
        self.band()

    def hat_soft(self) -> None:
        self.crown([(.0, -.005), (.056, -.003, 1), (.058, .001, 1), (.054, .003, 1), (.007, .003), (.005, .06), (-.004, .1), (-.014, .116), (-.03, .113), (-.052, .1)], curl=.018, wave=-.006)
        self.band(.034)

    def hat_peak(self) -> None:
        """The round stiff cap with a peak worn on the cable cars."""
        self.hat_cap([(.002, -.004), (.006, .0), (.006, .034), (.012, .037), (.013, .05), (.004, .062), (-.05, .066)])
        self.band(.03, .002, "shoes", 1.0)

    def hat_helmet(self) -> None:
        """A policeman's tall helmet, as in the film of 1903."""
        self.crown([(.0, -.008), (.034, -.012, 1), (.038, -.008, 1), (.032, -.002, 1), (.009, .006), (.01, .045), (.002, .085), (-.018, .118), (-.042, .136), (-.07, .142)], curl=-.004)
        self.band(.022, .002, "hat", .5)
        c = self.hc
        self.m.blob(c + [self.ha + .012, 0, .05], [.006, .02, .024], "head", "extra", 5 if self.low else 8, 4)

    def hat_cap(self, rows=None) -> None:
        c = self.hc
        self.crown(rows or [(.002, -.004), (.006, .004), (.012, .02), (.03, .038), (.028, .052), (-.005, .066), (-.05, .072)], back=.008)
        t = np.linspace(-1.05, 1.05, 5 if self.low else 9)
        inner = np.c_[c[0] + self.ha * np.cos(t), (self.hb + .004) * np.sin(t), np.full(len(t), c[2] + .004)]
        outer = np.c_[c[0] + (self.ha + .048 * np.cos(t * 1.35)) * np.cos(t), (self.hb + .012) * np.sin(t), c[2] - .014 * np.cos(t)]
        v = np.vstack([inner, outer, inner - [0, 0, .005], outer - [0, 0, .005]])
        n = len(t)
        f = [q for i in range(n - 1) for q in ((i, i + n, i + n + 1), (i, i + n + 1, i + 1), (i + 2 * n, i + 3 * n + 1, i + 3 * n), (i + 2 * n, i + 2 * n + 1, i + 3 * n + 1), (i + n, i + 3 * n, i + 3 * n + 1), (i + n, i + 3 * n + 1, i + n + 1))]
        self.m.add(v, f, "head", "hat", .8)

    def hat_wide(self) -> None:
        g = {"lift": .045, "back": .012}
        self.crown([(-.01, -.01), (.10, -.004, 1), (.108, .002, 1), (.10, .006, 1), (-.005, .004), (-.004, .05), (-.012, .066), (-.045, .072)], curl=.02, wave=.018, **g)
        self.band(.026, .045, "extra", 1.0, -.012, .012)
        rng = np.random.default_rng(5)
        c = self.hc
        for i in range(4 if self.low else 9):                                # flowers and a feather
            t = .4 + i * (.75 if self.low else .36)
            self.m.blob(c + [-.012 + (self.ha + .012) * np.cos(t), (self.hb + .012) * np.sin(t), .078 + .014 * rng.random()], [.026, .026, .022], "head", "extra", 5 if self.low else 8, 4, .8 + .35 * rng.random())
        q = np.linspace(0, 1, 5 if self.low else 9)
        mid = np.c_[c[0] + .05 - .24 * q, -self.hb - .01 + .03 * np.sin(3 * q), c[2] + .085 + .055 * np.sin(2.6 * q)]
        self.m.rings([p + np.array([[0, w * np.cos(x), .35 * w * np.sin(x)] for x in np.linspace(0, -2 * np.pi, 7)[:-1]]) for p, w in zip(mid, .012 + .026 * np.sin(np.pi * np.clip(q, .05, .95)), strict=True)], "head", "extra", .9, (True, True))

    def hat_small(self) -> None:
        self.crown([(-.01, -.008), (.045, .0, 1), (.05, .004, 1), (.044, .008, 1), (-.004, .004), (-.006, .055), (-.014, .06), (-.05, .061)], curl=.012, lift=.045, back=.01)
        self.band(.03, .045, "extra", 1.0, -.011, .01)

    # -- things carried and worn
    def moustache(self) -> None:
        p = self.b.J("oris05") + [.0035, 0, .0085]
        for sg in (-1, 1):
            t = sg * .42
            self.m.blob(p + [-.003, sg * .0135, -.001], [.0075, .0185, .0062], "head", "hair", 6 if self.low else 10, 4 if self.low else 6, .9, [[1, 0, 0], [0, np.cos(t), -abs(np.sin(t)) * sg], [0, abs(np.sin(t)) * sg, np.cos(t)]])

    def beard(self) -> None:
        self.m.blob(self.b.J("jaw", "tail") + [-.022, 0, -.012], [.042, .05, .05], "head", "hair", 8 if self.low else 14, 6 if self.low else 10)

    def held(self, side: str, build) -> None:
        """Something in the hand. It is drawn with the arm hanging, then carried back to the arm's place in the body model."""
        first, m = len(self.m.p), self.m
        R, X = self.hang[f"hand{side}"]
        build(X + R @ (self.b.J(f"finger3-1.{side}") - self.b.at[f"hand{side}"]) + np.array([.01, 0, -.02]))
        for i in range(first, len(m.p)):
            m.p[i] = (m.p[i] - X) @ R + self.b.at[f"hand{side}"]

    def bag(self) -> None:
        def build(p):
            n = 8
            t = np.linspace(0, 2 * np.pi, n + 1)[:-1] + np.pi / n
            sq = lambda a, b, z: np.c_[p[0] + a * np.sign(np.cos(t)) * np.abs(np.cos(t)) ** .5, p[1] + b * np.sign(np.sin(t)) * np.abs(np.sin(t)) ** .5, np.full(n, p[2] + z)]
            self.m.rings([sq(.10, .035, -.25), sq(.105, .04, -.2), (sq(.09, .025, -.09)), sq(.085, .008, -.075)], "handL", "shoes", 1.2, (True, True))
            for y in (-.008, .008):
                q = np.linspace(0, np.pi, 6)
                self.wire([p + [.06 * np.cos(x), y, -.08 + .08 * np.sin(x)] for x in q], .004, "handL", "shoes")
        self.held("L", build)

    def cane(self) -> None:
        def build(p):
            q = np.linspace(0, np.pi, 6)
            self.wire([p + [.03 + .03 * np.cos(np.pi - x) - .03, 0, .02 + .03 * np.sin(x)] for x in q[::-1]] + [[p[0] + .1, p[1] + .02, .02]], .008, "handR", "shoes")
        self.held("R", build)

    def parcel(self) -> None:
        def build(p):
            f = lambda x, y, z: p + np.array([x, y, z])
            self.m.rings([[f(-.13, -.05, z), f(.15, -.05, z), f(.15, .05, z), f(-.13, .05, z)] for z in (-.24, -.03)], "handL", "extra", 1, (True, True))
            self.wire([f(.01, 0, -.03), f(.01, 0, .01)], .004, "handL", "shoes")
        self.held("L", build)

    def paper(self) -> None:
        """An open newspaper held in front with both hands."""
        p = (self.hang["handL"][1] + self.hang["handR"][1]) / 2 + [.13, 0, .08]
        q = [(-.27, .05), (-.14, .0), (0, .035), (.14, 0), (.27, .05)]
        rows = np.linspace(-.2, .22, 4 if self.low else 22)
        v = np.array([[p[0] + x - .12 * dz, p[1] + y, p[2] + dz] for dz in rows for y, x in q])
        n = len(q)
        t = [f for j in range(len(rows) - 1) for i in range(j * n, j * n + n - 1) for f in ((i, i + 1, i + 1 + n), (i, i + 1 + n, i + n))]
        print_ = np.repeat(np.where(np.arange(len(rows)) % 2, .62, .9), n) if not self.low else .8
        R, X = self.hang["chest"]
        v = (v - X) @ R + self.b.at["chest"]
        self.m.add(v, t, "chest", "shirt", print_), self.m.add(v + [-.002, 0, 0], np.array(t)[:, ::-1], "chest", "shirt", print_)

    def papers(self) -> None:
        """A newsboy's bundle under his arm."""
        c = self.b.at["chest"] + [.02, .215 * self.k, .0]
        self.m.rings([c + np.array([[-.17, -.035, z], [.17, -.035, z], [.17, .035, z], [-.17, .035, z]]) for z in (-.13, .1)], "chest", "shirt", .75, (True, True))

    def wire(self, path, r, w, zone, shade=1.0) -> None:
        p = np.asarray(path, float)
        d = np.gradient(p, axis=0)
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        ref = np.array([0, 1.0, 0])
        a = np.linspace(0, 2 * np.pi, 6)[:-1]
        x = ref - d * (d @ ref)[:, None]
        x /= np.linalg.norm(x, axis=1, keepdims=True)
        y = np.cross(d, x)
        self.m.rings(p[:, None] + r * (np.cos(a)[None, :, None] * x[:, None] + np.sin(a)[None, :, None] * y[:, None]), w, zone, shade, (True, True))

    # -- all poses
    def frames(self) -> tuple:
        m, b, how = self.m, self.b, self.how
        P, W, T = np.vstack(m.p), np.vstack(m.w), np.vstack(m.t)
        want = [("walk", i / WALK) for i in range(WALK)] + [(n, 0) for n in POSES if n != "sit" or not how.get("skirt")]
        out = []
        shoe_ = P[(W[:, BONES.index("footL")] > .9) & (P[:, 2] < .012), 0] - b.at["footL"][0]
        steps, stride = tread(b, how, (shoe_.min(), shoe_.max()), WALK)
        for j, (name, t) in enumerate(want):
            B = move(b, pose(name, t, how), how, name == "sit")
            if name == "walk":
                B = plant(b, B, *steps[j])
            v = np.zeros_like(P)
            for c, n in enumerate(BONES):
                i = np.flatnonzero(W[:, c] > 0)
                R, X = B[n]
                v[i] += W[i, c, None] * ((P[i] - b.at[n]) @ R.T + X)
            for first, h, k in self.drapes:
                if name != "sit":
                    v[first:first + h * k] = self.push(v[first:first + h * k].reshape(h, k, 3), B).reshape(-1, 3)
            if name == "sit":
                v[:, 2] -= B["pelvis"][1][2] - .10                           # the seat is at height 0 for a driver
            out.append(v)
        return np.array(out), T, np.concatenate(m.z), np.concatenate(m.c), stride

    def push(self, g, B) -> np.ndarray:
        """Let the legs push a skirt or long coat outwards. Between the places where it is pushed the cloth hangs straight."""
        o = g.mean(1)
        d = g[:, :, :2] - o[:, None, :2]
        r = np.linalg.norm(d, axis=2)
        u = d / r[:, :, None]
        k = r.shape[1]
        far = np.zeros_like(r)
        for i in range(len(g)):
            z = o[i, 2]
            for s in "LR":
                hip, knee, foot = (B[f"{q}{s}"][1] for q in ("thigh", "shin", "foot"))
                toe = foot + B[f"foot{s}"][0] @ np.array([.15, 0, -.05])
                heel = foot + B[f"foot{s}"][0] @ np.array([-.05, 0, -.05])
                for a, c, ra, rc in ((hip, knee, .088, .072), (knee, foot, .072, .055), (toe, toe + [0, 0, .05], .045, .04), (heel, heel + [0, 0, .05], .04, .04)):
                    lo, hi = sorted((a[2], c[2]))
                    if not lo - .04 <= z <= hi + .04:
                        continue
                    q = np.clip((z - a[2]) / (c[2] - a[2] + 1e-9), 0, 1)
                    p, rr = (a + (c - a) * q)[:2] - o[i, :2], (ra + (rc - ra) * q) * self.k + .014
                    e = u[i] @ p
                    h = rr ** 2 - (p @ p - e ** 2)
                    hit = (h > 0) & (e > 0)
                    far[i, hit] = np.maximum(far[i, hit], e[hit] + np.sqrt(h[hit]))
            wide = np.max([np.roll(far[i], j) * np.cos(2 * np.pi * j / k) for j in range(-(k // 7), k // 7 + 1)], 0)
            far[i] = (np.roll(wide, 1) + 2 * wide + np.roll(wide, -1)) / 4
        z = o[:, 2]
        want = np.maximum(r, far * np.clip((B["thighL"][1][2] - z) / .1, 0, 1)[:, None])
        for i in range(1, len(g) - 1):                                       # a straight line from any point below to any above is the least the cloth reaches
            for a in range(i):
                for b in range(i + 1, len(g)):
                    q = (z[i] - z[a]) / (z[b] - z[a])
                    want[i] = np.maximum(want[i], (np.maximum(r[a], far[a]) * (1 - q) + r[b] * q) if z[a] > .12 or b == len(g) - 1 else 0)
        soft = want.copy()
        soft[1:-1] = (want[:-2] + 2 * want[1:-1] + want[2:]) / 4
        g[:, :, :2] = o[:, None, :2] + u * np.maximum(r, np.maximum(soft, far * .97))[:, :, None]
        return g


def exposure(v, quads, at, faces, rays=24, far=.35) -> np.ndarray:
    """Share of the outward view from each face that is open. Used to drop the inside of the mouth and nose."""
    from embreex import rtcore_scene
    from embreex.mesh_construction import TriangleMesh
    sc = rtcore_scene.EmbreeScene()
    TriangleMesh(sc, np.vstack([v[quads[:, [0, 1, 2]]], v[quads[:, [0, 2, 3]]]]).astype(np.float32))
    p = v[faces]
    n = np.cross(p[:, 2] - p[:, 0], p[:, 3] - p[:, 1])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    return shelter(sc, at + n * .0008, n, rays, far)


def shelter(sc, p, n, rays, far) -> np.ndarray:
    n = np.where(np.linalg.norm(n, axis=1, keepdims=True) > .5, n, [0, 0, 1.0])
    a = np.where(np.abs(n[:, 2:3]) < .9, np.array([[0, 0, 1.0]]), np.array([[1.0, 0, 0]]))
    t = np.cross(a, n)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    b = np.cross(n, t)
    i = np.arange(rays) + .5
    r, ph = np.sqrt(i / rays), np.pi * (1 + 5 ** .5) * i
    out = np.zeros(len(p))
    for x, y, z in zip(r * np.cos(ph), r * np.sin(ph), np.sqrt(1 - i / rays), strict=True):
        q = sc.run(p.astype(np.float32), (x * t + y * b + z * n).astype(np.float32), query="DISTANCE")
        out += np.clip(q / far, 0, 1)
    return out / rays


def normals(v, t) -> np.ndarray:
    """Smooth directions, averaged over faces by area."""
    c = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    n = np.stack([np.bincount(t.ravel(), np.repeat(c[:, k], 3), len(v)) for k in range(3)], 1)
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


def weave(job) -> dict:
    """One kind of figure at one level of detail, ready to write."""
    name, how, low = job
    from embreex import rtcore_scene
    from embreex.mesh_construction import TriangleMesh
    v, t, zone, shade, stride = Figure(name, how, low).frames()
    a = np.linalg.norm(np.cross(v[0][t[:, 1]] - v[0][t[:, 0]], v[0][t[:, 2]] - v[0][t[:, 0]]), axis=1)
    t = t[a > 1e-9]
    n = np.array([normals(q, t) for q in v])
    s, sc = v[WALK], rtcore_scene.EmbreeScene()
    TriangleMesh(sc, s[t].astype(np.float32))
    g = np.array([[[-9, -9, 0], [9, -9, 0], [9, 9, 0]], [[-9, -9, 0], [9, 9, 0], [-9, 9, 0]]], np.float32)
    TriangleMesh(sc, g)
    open_ = shelter(sc, s + n[WALK] * .004, n[WALK], 48, .45)
    return {"name": name, "low": low, "v": v, "n": n, "t": t, "zone": zone, "shade": shade, "open": open_, "stride": {"walk": stride}, "clips": {"walk": [0, WALK]} | {q: [WALK + i, 1] for i, q in enumerate(POSES[:len(v) - WALK])}}


KINDS = {
    "clerk": {"height": 1.71, "hat": "derby", "with": ["moustache"]},
    "suit": {"height": 1.73, "hat": "soft", "holdR": {"uarm": 8, "larm": 30}},
    "overcoat": {"height": 1.74, "hat": "derby", "coat": "long", "weight": .35, "with": ["moustache", "cane"], "swing": 11},
    "worker": {"height": 1.69, "hat": "cap", "coat": "short", "plain": True, "with": ["parcel"], "swing": 14},
    "driver": {"height": 1.70, "hat": "soft", "coat": "short", "plain": True, "with": ["moustache"]},
    "carman": {"height": 1.72, "hat": "peak", "coat": "short", "plain": True, "brass": True, "with": ["moustache"]},
    "police": {"height": 1.79, "hat": "helmet", "coat": "short", "plain": True, "brass": True, "weight": .2, "with": ["moustache"], "swing": 11},
    "reader": {"height": 1.70, "hat": "derby", "with": ["paper"], "holdL": {"uarm": 26, "larm": 72}, "holdR": {"uarm": 26, "larm": 72}, "nod": 16},
    "elder": {"body": "male-old", "height": 1.68, "hat": "soft", "coat": "long", "weight": .5, "with": ["moustache", "beard", "cane"], "stride": .8, "swing": 9, "lean": 6},
    "lady": {"body": "female-young", "height": 1.60, "hat": "wide", "skirt": True, "coat": "jacket", "with": ["bag"], "stride": .82, "swing": 10},
    "blouse": {"body": "female-young", "height": 1.58, "hat": "wide", "skirt": True, "holdR": {"uarm": 14, "larm": 58}, "stride": .82, "swing": 11, "full": .2},
    "matron": {"body": "female-old", "height": 1.57, "hat": "small", "skirt": True, "coat": "long", "with": ["bag"], "stride": .74, "swing": 9},
    "boy": {"body": "male-child", "height": 1.40, "hat": "cap", "coat": "short", "plain": True, "knickers": True, "with": ["papers"], "swing": 20},
}


def shrink(m: dict, faces: int = 420) -> dict:
    """A very light copy for the far distance: fewer triangles, whose corners are corners of the full figure and so move with it."""
    p = m["v"][m["clips"]["stand"][0]].astype(np.float32)
    v, t = fast_simplification.simplify(p, m["t"].astype(np.int32), target_count=faces, agg=5)
    used, t = np.unique(cKDTree(p).query(v)[1][t], return_inverse=True)
    t = t.reshape(-1, 3)
    t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]
    n = np.array([normals(q, t) for q in m["v"][:, used]])
    return m | {"v": m["v"][:, used], "n": n, "t": t, "zone": m["zone"][used], "shade": m["shade"][used], "open": m["open"][used], "low": "tiny"}


def main() -> None:
    fetch()
    jobs = [(n, h, low) for n, h in KINDS.items() for low in (False, True)]
    with ProcessPoolExecutor(6) as pool:
        made = [*pool.map(weave, jobs), *pool.map(horses.weave, [False, True])]
    made += [shrink(m) for m in made if m["low"]]
    blob, doc = bytearray(), {"zones": ZONES, "scale": 1 / SCALE, "kinds": {}}

    def put(a) -> list:
        while len(blob) % 4:
            blob.append(0)
        at = len(blob)
        blob.extend(a.tobytes())
        return [at, a.size]

    for m in made:
        f, k = m["v"].shape[:2]
        rec = {"corners": k, "frames": f, "triangles": len(m["t"]), "stride": {a: round(b, 3) for a, b in m["stride"].items()}, "clips": m["clips"], "height": round(float(m["v"][m["clips"]["stand"][0]][:, 2].max()), 3),
               "index": put(m["t"].astype(np.uint16)), "place": put(np.round(m["v"] * SCALE).astype(np.int16)), "normal": put(np.round(m["n"] * 127).astype(np.int8)),
               "look": put(np.c_[m["zone"], np.clip(m["shade"] * 200, 0, 255), m["open"] * 255].astype(np.uint8))}
        doc["kinds"].setdefault(m["name"], {})[{True: "low", False: "high"}.get(m["low"], m["low"])] = rec
        print(f"  {m['name']:9} { {True: 'far ', False: 'near'}.get(m['low'], m['low'])} {len(m['t']):5} triangles, height {rec['height']} m, {rec['stride']['walk']} m a stride")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "people.bin").write_bytes(blob)
    (OUT / "people.json").write_text(json.dumps(doc))
    print(f"build/web/people.bin: {len(blob) / 1e6:.1f} MB")


if __name__ == "__main__":
    main()

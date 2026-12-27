"""Build a street front from a list of measured parts (data/measurements/facades/fronts.yaml).

Lengths are metres. On a face, u runs from its left end to its right end as seen from outside, and z is height above the
pavement at the middle of the building. Parts that need their own shapes (oriels, mansards, turrets) are in specials.py.
"""
import zlib

import numpy as np
from call_building import lettering
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

from chronos.solid import Frame, Solid, arch, frame, ground, polygons, rect, ring

STEP = .17                          # the pavement stands this much above the street
PROFILES = {                        # share of the overhang, share of the height
    "string": [(0, 0), (.35, .1), (.35, .35), (1, .55), (1, .85), (0, 1)],
    "belt": [(0, 0), (.2, .04), (.2, .28), (.5, .42), (.62, .5), (1, .62), (1, .86), (.85, .94), (0, 1)],
    "cornice": [(0, 0), (.08, .03), (.12, .22), (.16, .4), (.32, .46), (.36, .58), (.86, .60), (.88, .78), (.96, .88), (1, .96), (0, 1)],
    "cap": [(0, 0), (1, .2), (1, .8), (.7, 1), (-.5, 1)], "plain": [(0, 0), (1, 0), (1, 1), (0, 1)],
    "eave": [(0, 0), (1, .12), (1, .5), (0, 1)],
}


class Kit:
    """One building being put together."""

    def __init__(self, name: str, spec: dict, gz):
        self.spec, self.s, self.gz = spec, Solid(), gz
        self.s.cell = spec.get("cell", 1.2)
        self.rng = np.random.default_rng(zlib.crc32(name.encode()))
        xs = [p[0] for p in spec["plan"]]
        self.z0 = float(gz((min(xs) + max(xs)) / 2)) + STEP
        self.faces = {k: self._face(*v["edge"]) for k, v in spec["faces"].items()}

    def _face(self, a, b) -> tuple[Frame, float]:
        a, b = np.array(a, float), np.array(b, float)
        w = float(np.linalg.norm(b - a))
        u = (b - a) / w
        return frame([*a, self.z0], [*u, 0], [u[1], -u[0], 0]), w

    def floor(self, f: Frame, u: float) -> float:
        """Height of the pavement next to the wall at u, which slopes along the street."""
        return float(self.gz(f.at(u, 0, 0)[0])) + STEP - self.z0

    def on(self, d: dict, default="front") -> tuple[Frame, float]:
        self.s.part = d.get("part", default)
        f, w = self.faces[d["of"]]
        return (f.shift(d=d["back"]), w) if "back" in d else (f, w)


def spots(at, w: float) -> list[float]:
    """Places along a face: a list, or evenly spaced {n, from, to} with an optional group around each place."""
    if isinstance(at, list):
        return at
    a, b = at.get("from", 0), at.get("to", w)
    c = np.linspace(a, b, at["n"]) if at.get("ends") else a + (np.arange(at["n"]) + .5) * (b - a) / at["n"]
    return [float(x + g) for i, x in enumerate(c) if i not in at.get("skip", []) for g in at.get("group", [0])]


def opening(kind: str, u, w, a, b) -> Polygon:
    if kind == "arch":
        return arch(u, w, a, b, 12)
    if kind == "segment":
        t = np.linspace(-1, 1, 9)
        return Polygon([(u - w / 2, a), (u + w / 2, a), *[(u - q * w / 2, b - .16 * w * q * q) for q in t]])
    return rect(u, w, a, b)


def panes(k: Kit, f: Frame, p: Polygon, depth: float, wood="woodwork", rail=.5, bars=0, blind=None) -> None:
    """Glass, frame and meeting rail of one window, in as few pieces as will still look right from the pavement."""
    s = k.s
    cell, part, s.cell = s.cell, s.part, 0.0
    u0, z0, u1, z1 = p.bounds
    t = min(.075, .1 * (u1 - u0))
    inner = p.buffer(-t, join_style="mitre")
    s.face(wood, f, p.buffer(.012, join_style="mitre").difference(inner), -depth + .03)
    if rail:
        m = z0 + (z1 - z0) * rail
        s.block(wood, f, u0 + t, u1 - t, m - .03, m + .03, -depth, -depth + .04)
    for i in range(bars):
        u = u0 + (u1 - u0) * (i + 1) / (bars + 1)
        s.block(wood, f, u - .025, u + .025, z0 + t, z1 - t, -depth, -depth + .035)
    b = k.rng.choice([0, 0, 0, .2, .3, .5, .5, .55, .8]) if blind is None else blind
    cut = z1 - (z1 - z0) * b
    for g in polygons(inner.intersection(box(u0, z0, u1, cut))):
        s.face("glass", f, g, -depth)
    if b:
        s.part = "blinds"
        for g in polygons(inner.intersection(box(u0, cut, u1, z1))):
            s.face("blind", f, g, -depth)
    s.cell, s.part = cell, part


def trims(k: Kit, f: Frame, p: Polygon, r: dict, mat: str) -> None:
    """Sill, surround, hood and keystone of one opening."""
    s = k.s
    cell, s.cell = s.cell, 0.0
    u0, z0, u1, z1 = p.bounds
    u, w = (u0 + u1) / 2, u1 - u0
    m = r.get("trim_mat", mat)
    if "trim" in r:
        t, o = r["trim"]
        s.extrude(m, f, ring(p, t).intersection(box(u0 - t, z0, u1 + t, z1 + 9)), 0, o)
    t = r.get("trim", [0])[0]
    if "sill" in r:
        h, o = r["sill"]
        s.block(m, f, u0 - .08 - t, u1 + .08 + t, z0 - h, z0, 0, o)
    if "hood" in r:
        kind, h, o = r["hood"]
        z = z1 + t + .04
        a, b = u0 - t - .12, u1 + t + .12
        if kind == "flat":
            s.block(m, f, a, b, z, z + h * .6, 0, o * .7)
            s.block(m, f, a - .06, b + .06, z + h * .6, z + h, 0, o)
        elif kind == "ped":
            s.extrude(m, f, Polygon([(a - .08, z), (b + .08, z), (u, z + h)]), 0, o)
        elif kind == "round":
            q = arch(u, w, z0, z1, 10)
            s.extrude(m, f, ring(q, h).intersection(box(a - 1, z1 - w / 2, b + 1, z1 + 9)), 0, o)
    if r.get("key"):
        s.extrude(m, f, Polygon([(u - .13, z1 - .04), (u + .13, z1 - .04), (u + .2, z1 + .42), (u - .2, z1 + .42)]), 0, .16)
    s.cell = cell


def shop(k: Kit, f: Frame, d: dict, u0: float, u1: float, door: bool, name: str | None = None) -> None:
    """One plate-glass shop bay: low panel, big pane, small lights above, sometimes a door set back in the middle."""
    s = k.s
    cell, s.cell = s.cell, 0.0
    g, top = k.floor(f, (u0 + u1) / 2), d["top"]
    wood, dp = d.get("wood", "woodwork"), .22
    tr = min(g + 2.75, top - .45)
    s.block(wood, f, u0, u1, tr - .05, tr + .07, -dp - .05, -dp + .07)
    n = max(2, round((u1 - u0) / 1.0))
    s.face("glass", f, box(u0, tr + .07, u1, top), -dp - .02)
    for u in np.linspace(u0, u1, n + 1)[1:-1]:
        s.block(wood, f, u - .025, u + .025, tr, top, -dp - .02, -dp + .03)
    um, hw = (u0 + u1) / 2, .62 if door else 0
    if door:
        q = f.shift(d=-.95)
        s.block(wood, q, um - hw, um + hw, g, g + .9, -.1, 0)
        s.face("glass", q, box(um - hw + .1, g + .9, um + hw - .1, tr), -.02)
        for sg in (-1, 1):
            s.block(wood, q, um + sg * (hw - .05) - .05, um + sg * (hw - .05) + .05, g, tr, -.1, .02)
            s.quad_facing("glass", f.at(um, g + 1.5, -.5), f.at(um + sg * hw, g + .5, -dp), f.at(um + sg * hw, g + .5, -.95), f.at(um + sg * hw, tr, -.95), f.at(um + sg * hw, tr, -dp))
            s.quad_facing(wood, f.at(um, g + 1.5, -.5), f.at(um + sg * hw, g - .3, -dp), f.at(um + sg * hw, g - .3, -.95), f.at(um + sg * hw, g + .5, -.95), f.at(um + sg * hw, g + .5, -dp))
        s.quad_facing("whitewash", f.at(um, g + 1, -.5), f.at(um - hw, tr, -dp), f.at(um + hw, tr, -dp), f.at(um + hw, tr, -.95), f.at(um - hw, tr, -.95))
        s.quad_facing("marble", f.at(um, g + 1, -.5), f.at(um - hw, g + .01, 0), f.at(um + hw, g + .01, 0), f.at(um + hw, g + .01, -.95), f.at(um - hw, g + .01, -.95))
    for a, b in ((u0, um - hw), (um + hw, u1)) if door else ((u0, u1),):
        s.block(wood, f, a, b, g - .6, g + .5, -dp - .05, -dp + .1)
        s.face("glass", f, box(a, g + .5, b, tr - .05), -dp - .02)
        for u in (a + .03, b - .03):
            s.block(wood, f, u - .03, u + .03, g + .5, tr, -dp - .02, -dp + .05)
    if d.get("goods", True):
        for a, b in ((u0, um - hw), (um + hw, u1)) if door else ((u0, u1),):
            if b - a > .5:
                display(k, f, a + .08, b - .08, g + .52, tr - .08, -dp - .012)
        made_up = not name and d.get("made_up_names") and k.rng.random() < .7
        if name or made_up:                                                # name board across the lights, or on the band above
            s.part = "shop_names" if made_up else "boards"
            ink, mat = [("gilt", "paint_black"), ("paint_cream", "paint_green"), ("gilt", "paint_red"), ("paint_black", "paint_cream"), ("paint_white", "paint_blue")][k.rng.integers(5)]
            z0, z1, q = top - min(.62, top - tr - .12) - .04, top - .02, f.shift(d=-dp + .03)
            if "fascia" in d:
                (z0, z1), q = (g + z for z in d["fascia"][:2]), f.shift(d=d["fascia"][2])
            s.block(mat, q, u0, u1, z0, z1, 0, .05)
            word, h, face = name or TRADES[k.rng.integers(len(TRADES))], (z1 - z0) * .54, ["DejaVu Sans", "DejaVu Serif"][k.rng.integers(2)]
            t = lettering(word, um, z0 + (z1 - z0) * .23, h, None, face)
            if name and t.bounds[2] - t.bounds[0] > (u1 - u0) * .92:       # long names are drawn smaller
                h *= (u1 - u0) * .92 / (t.bounds[2] - t.bounds[0])
                t = lettering(word, um, (z0 + z1 - h) / 2, h, None, face)
            if t.bounds[2] - t.bounds[0] < (u1 - u0) * .94:
                s.extrude(ink, q, t, .05, .065)
            s.part = "shopfronts"
    s.cell = cell


TRADES = ["CIGARS", "DRUGS", "HATTER", "SHOES", "JEWELER", "LUNCH", "TAILOR", "OPTICIAN", "TICKETS", "STATIONER", "FURNISHINGS", "GLOVES", "CANDIES", "BARBER", "FLORIST", "CLOTHING", "BAKERY", "UMBRELLAS", "WATCHES", "MILLINERY", "SPORTING GOODS", "COFFEE & TEA"]


def display(k: Kit, f: Frame, a, b, z0, z1, d) -> None:
    """Goods seen through a shop window: a cloth at the back, a shelf, and rows of boxes, hats and bottles."""
    s, r = k.s, k.rng
    h = z1 - z0
    s.face(r.choice(["shown_dark", "shown_green", "shown_red", "shown_pale"]), f, box(a, z0, b, z0 + h * r.uniform(.5, .72)), d)
    for z, hh in ((z0, h * .3), (z0 + h * .36, h * .24)):
        s.face("shown_wood", f, box(a, z - .03, b, z), d + .004)
        u = a + r.uniform(.03, .15)
        while u < b - .16:
            w, t = r.uniform(.07, .24), r.uniform(.3, 1) * hh
            m = r.choice(["shown_wood", "shown_pale", "shown_red", "shown_gilt", "shown_green", "shown_white", "shown_dark"])
            if u + w < b:
                kind = r.integers(3)
                q = box(u, z, u + w, z + t) if kind == 0 else arch(u + w / 2, w, z, z + max(t, w), 6) if kind == 1 else box(u, z, u + w, z + t * .35).union(box(u + w * .3, z, u + w * .7, z + t))
                s.face(m, f, q, d + .003)
            u += w + r.uniform(.02, .14)


def awning(k: Kit, f: Frame, d: dict) -> None:
    s = k.s
    cell, s.cell = s.cell, .9
    s.part = "awnings"
    (a, b), z, o, drop = d["u"], d["z"], d["out"], d.get("drop", 1.0)
    n = max(1, round((b - a) / .42)) if d.get("stripe") else 1
    for i in range(n):
        q0, q1 = a + (b - a) * i / n, a + (b - a) * (i + 1) / n
        m = (d["stripe"] if i % 2 else d.get("mat", "canvas")) if d.get("stripe") else d.get("mat", "canvas")
        A, B, C, D = f.at(q0, z, .05), f.at(q1, z, .05), f.at(q1, z - drop, o), f.at(q0, z - drop, o)
        E, F = f.at(q1, z - drop - .25, o), f.at(q0, z - drop - .25, o)
        for quad in ((D, C, B, A), (F, E, C, D)):
            s.quad(m, *quad)
            s.quad(m, *quad[::-1])
    for u in (a + .04, b - .04):
        s.tube("iron", [f.at(u, z - drop, .02), f.at(u, z - drop, o)], .015, sides=4)
    s.cell = cell


def sign(k: Kit, d: dict) -> None:
    s = k.s
    f, _ = k.on(d, "signs")
    cell, s.cell = s.cell, 1.2
    o = d.get("out", .04)
    if "blade" in d:                                                         # stands out from the wall and is read along the street
        a, b = d["blade"]
        z0, z1 = d["z"]
        mid, t = f.at(d["u"], 0, 0), .06
        for sg in (-1, 1):
            g = Frame(mid + f.u * sg * t, -sg * f.n, sg * f.u)
            u0, u1 = sorted((-sg * a, -sg * b))
            if d.get("mat"):
                s.extrude(d["mat"], g, box(u0, z0, u1, z1), -t, 0)
            put(s, g, d, (u0 + u1) / 2, z0, z1, u1 - u0)
        for z in (z0 + .3, (z0 + z1) / 2, z1 - .3):
            s.tube("iron", [f.at(d["u"], z, 0), f.at(d["u"], z, a + .05)], .025, sides=4)
    else:
        (u0, u1), (z0, z1) = d["u"], d["z"]
        if d.get("mat"):
            s.block(d["mat"], f, u0, u1, z0, z1, 0, o)
        if d.get("frame"):
            s.extrude(d["frame"], f, box(u0, z0, u1, z1).difference(box(u0 + .09, z0 + .09, u1 - .09, z1 - .09)), 0, o + .04)
        put(s, f.shift(d=o), d, (u0 + u1) / 2, z0, z1, u1 - u0)
    s.cell = cell


def put(s, f, d, u, z0, z1, w) -> None:
    """Write the words of a sign, one line or a downward column of letters."""
    lines = d.get("text")
    if not lines:
        return
    lines = list(lines) if d.get("column") else [lines] if isinstance(lines, str) else lines
    cell, s.cell = s.cell, 0.0
    n, m = len(lines), d.get("margin", .16)
    h = (z1 - z0) / n
    for i, t in enumerate(lines):
        if t.strip():
            g = lettering(t, u, z1 - (i + 1) * h + h * m, h * (1 - 2 * m), None)
            if g.bounds[2] - g.bounds[0] > w * .92 or d.get("fit"):
                g = lettering(t, u, z1 - (i + 1) * h + h * m, h * (1 - 2 * m), w * .9)
            s.extrude(d.get("ink", "paint_white"), f, g, 0, .025)
    s.cell = cell


def build(name: str, spec: dict, gz) -> Kit:
    import specials
    k = Kit(name, spec, gz)
    s, top = k.s, spec["height"]
    chain = {tuple(map(tuple, np.round(v["edge"], 3).tolist())) for v in spec["faces"].values()}
    for fn, d in spec.get("before", []):                                     # specials that must cut the walls first
        getattr(specials, fn)(k, **d)
    for key, d in spec["faces"].items():
        f, w = k.faces[key]
        part, depth, mat = d.get("part", "front"), d.get("depth", .34), d.get("wall", spec["wall"])
        s.part = part
        wins, holes = [], [box(*c) if isinstance(c, (list, tuple)) else c for c in d.get("cut", [])]
        for r in d.get("rows", []):
            for j in range(r.get("repeat", 1)):
                a, b = (q + j * r.get("pitch", 0) for q in r["z"])
                wins += [(opening(r.get("shape", "rect"), u, r["w"], a, b), r) for u in spots(r["at"], w)]
        shops = [(q, d["shops"]) for q in d["shops"]["bays"]] if "shops" in d else []
        holes += [p for p, _ in wins] + [box(a, -3, b, c["top"]) for (a, b), c in shops]
        h1 = d.get("top", top)
        body = box(0, -2.2, w, h1).difference(unary_union(holes)) if holes else box(0, -2.2, w, h1)
        for z0, z1, m, o in d.get("zones", [[-2.2, h1, mat, 0]]):
            s.extrude(m, f, body.intersection(box(0, z0, w, z1)), -depth, o)
        for p, r in wins:
            s.part = r.get("part", part)
            fw = f.shift(d=r.get("out", 0))
            panes(k, fw, p, r.get("depth", depth * .75), r.get("wood", spec.get("wood", "woodwork")), r.get("rail", .5), r.get("bars", 0), r.get("blind"))
            trims(k, fw, p, r, spec.get("trim", mat))
        for i, ((a, b), c) in enumerate(shops):
            s.part = "shopfronts"
            shop(k, f, c, a, b, c.get("doors", "all") == "all" or i in c["doors"], c.get("named", {}).get(i))
        cut = unary_union(holes) if holes else Polygon()
        for r in d.get("rustic", []):
            s.part = part
            (a, b), (u0, u1) = r["z"], r.get("u", [0, w])
            n = max(1, round((b - a) / r["course"]))
            cell, s.cell = s.cell, 0
            for i in range(n):
                za, zb = a + (b - a) * i / n + .025, a + (b - a) * (i + 1) / n - .025
                for p in polygons(box(u0, za, u1, zb).difference(cut)):
                    s.extrude(r.get("mat", mat), f, p, 0, r.get("out", .07))
            s.cell = cell
    # walls nobody photographed: plain, from the ground to the roof
    pts = [tuple(np.round(p, 3).tolist()) for p in spec["plan"]]
    for i, a in enumerate(pts):
        b = pts[(i + 1) % len(pts)]
        if (a, b) not in chain and np.hypot(b[0] - a[0], b[1] - a[1]) > .05:
            f, w = k._face(a, b)
            s.part, cell, s.cell = "side", s.cell, 2.4
            s.extrude(spec.get("blank", "brick_common"), f, box(-.012, -2.2, w + .012, top), -.3, .012)        # just proud, to cover the ends of the front wall
            s.cell = cell
    if spec.get("roof", True):
        s.part, cell, s.cell = "roof", s.cell, 3.0
        s.face("roof", ground(k.z0), Polygon(pts), top - .02)
        s.cell = cell
    for d in spec.get("bands", []):
        s.part = d.get("part", "front")
        a, b = d["z"]
        names = d["of"] if isinstance(d["of"], list) else [d["of"]]
        if "u" in d:
            f, _ = k.faces[names[0]]
            plan = [f.at(u, 0, d.get("back", 0))[:2] for u in d["u"]]
        else:
            plan = [k.faces[names[0]][0].at(0, 0, 0)[:2]] + [k.faces[n][0].at(k.faces[n][1], 0, 0)[:2] for n in names]
        for j in range(d.get("repeat", 1)):
            dz = k.z0 + j * d.get("pitch", 0)
            s.moulding(d.get("mat", spec.get("trim", spec["wall"])), plan, [(o * d["out"], a + dz + (b - a) * t) for o, t in PROFILES[d.get("prof", "string")]], closed=False)
    for d in spec.get("blocks", []):
        cell = s.cell
        for side in d["of"] if isinstance(d["of"], list) else [d["of"]]:
            f, w = k.on({**d, "of": side})
            if not d.get("big"):
                s.cell = 0
            (z0, z1), (d0, d1) = d["z"], d["d"]
            for j in range(d.get("repeat", 1)):
                dz = j * d.get("pitch", 0)
                for u in spots(d["at"], w):
                    s.block(d.get("mat", spec.get("trim", spec["wall"])), f, u - d["w"] / 2, u + d["w"] / 2, z0 + dz, z1 + dz, d0, d1, bevel=d.get("bevel", 0))
        s.cell = cell
    for d in spec.get("awnings", []):
        awning(k, k.on(d)[0], d)
    for d in spec.get("signs", []):
        sign(k, d)
    for x, y, w, dp, h in spec.get("stacks", []):
        s.part, cell, s.cell = "roof", s.cell, 0
        g = frame([x, y - dp / 2, k.z0], [1, 0, 0], [0, -1, 0])
        s.block("brick_common", g, -w / 2, w / 2, top - .3, top + h, -dp, 0)
        s.block("brick_common", g, -w / 2 - .08, w / 2 + .08, top + h, top + h + .2, -dp - .08, .08)
        s.cell = cell
    for fn, d in spec.get("after", []):
        getattr(specials, fn)(k, **d)
    return k


def footprint(spec: dict):
    return Polygon(spec["plan"])


__all__ = ["Kit", "awning", "build", "footprint", "opening", "panes", "shop", "spots", "trims"]

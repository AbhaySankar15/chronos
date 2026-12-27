"""Geometry of the Call Building from data/measurements/facades/call.yaml."""
import itertools

import numpy as np
from shapely.affinity import affine_transform
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

from chronos.solid import Frame, Solid, arch, frame, polygons, rect, ring

FT = 0.3048
RNG = np.random.default_rng(1906)


def build(spec: dict, line_y: float, z0: float = 0.0) -> Solid:
    """`line_y` is the south building line; the building stands on ground at height z0."""
    s, L, k = Solid(), spec["levels"], spec["height_scale"] * FT
    s.cell = 0.6
    W, D = spec["width_ft"] * FT, spec["depth_ft"] * FT
    x0 = spec["west_end_station_m"]
    x1, y1 = x0 + W, line_y
    y0 = y1 - D
    h = lambda ft: ft * k
    faces = {
        "north": (frame([x1, y1, z0], [-1, 0, 0], [0, 1, 0]), W), "east": (frame([x1, y0, z0], [0, 1, 0], [1, 0, 0]), D),
        "west": (frame([x0, y1, z0], [0, -1, 0], [-1, 0, 0]), D), "south": (frame([x0, y0, z0], [1, 0, 0], [0, -1, 0]), W),
    }
    plan = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    ctx = {"s": s, "L": L, "h": h, "spec": spec}

    for side, (f, w) in faces.items():
        c = w / 2
        ctx["offs"] = offs = [o * FT for o in spec["front_offsets_ft" if side in ("north", "south") else "window_offsets_ft"]]
        main = side in ("north", "east")
        shaft = {"west": "west_side", "south": "south_side"}.get(side, "shaft")
        crown = "south_side" if side == "south" else "crown"
        # -- plain shaft, floors 5-11 -------------------------------------------------------------------------
        sh = L["shaft"]
        lo = L["belt_2"][1] if main else 0
        wins = [(c + o, sh["first_head"] + i * sh["pitch"] - sh["height"], sh["first_head"] + i * sh["pitch"], i)
                for i in range(sh["floors"]) for o in offs]
        holes = [rect(u, sh["width"] * FT, h(a if not (main and i == 0) else 70.2), h(b)) for u, a, b, i in wins]
        if not main:                                     # floors 1-4: plain openings on the party walls
            holes += [rect(c + o, 5.6 * FT, h(a), h(b)) for a, b in ((14, 22), (27.5, 35.5), (41, 48.6), (55, 63.4)) for o in offs]
        if main:                                         # floor 4 has framed windows of its own
            fw = L["fourth_windows"]
            holes += [rect(c + o, fw["width"] * FT, h(fw["sill"]), h(fw["head"])) for o in offs]
        s.part = shaft
        s.extrude("ashlar", f, box(0, h(lo), w, h(L["string_a"][0])).difference(unary_union(holes)), -0.42, 0)
        for (u, a, b, i), p in zip(wins, holes, strict=False):
            window(ctx, f, p, shaft)
            sill = p.bounds[1]
            s.part = shaft
            s.extrude("stone", f, ring(p, 0.17).intersection(box(0, sill, w, 1e3)), 0, 0.07, bevel=0.02)
            s.block("stone", f, u - 1.24, u + 1.24, sill - 0.2, sill, 0, 0.2, bevel=0.03)
        for p in holes[len(wins):]:
            window(ctx, f, p, "base" if main else shaft)
        if main:
            fourth_floor(ctx, f, c, w)
            base(ctx, f, c, w, side)
        crown_floors(ctx, f, c, w, crown)
        s.part = "ornament"
        sheltered_ornament(ctx, f, c, w)

    # -- mouldings that run right round the building ------------------------------------------------------------
    def run(part, z, prof, mat="stone"):
        s.part = part
        a, b = (h(q) for q in z)
        s.moulding(mat, plan, [(o, z0 + a + (b - a) * t) for o, t in prof])

    front = [(x1, y0), (x1, y1), (x0, y1)]
    s.part = "base"
    for z, prof in ((L["belt_1"], BELT), (L["belt_2"], FRIEZE)):
        a, b = (h(q) for q in z)
        s.moulding("stone", front, [(o, z0 + a + (b - a) * t) for o, t in prof], closed=False)
    run("crown", L["string_a"], STRING)
    run("crown", L["string_b"], STRING)
    run("crown", L["cornice"], CORNICE, "terracotta")
    run("crown", L["attic_cornice"], ATTIC_CORNICE, "terracotta")
    for f, w in faces.values():
        s.part = "crown"
        a, b = (h(q) for q in L["cornice"])
        n = 25 if w == W else 23
        for i in range(n):                                              # brackets under the great cornice
            u = (i + 0.5) * (w + 2.4) / n - 1.2
            s.block("terracotta", f, u - 0.17, u + 0.17, a + (b - a) * .45, a + (b - a) * .62, 0.5, 1.62, bevel=0.03)
        m = int(w / 0.36)
        for i in range(m):
            u = (i + 0.5) * w / m
            s.block("terracotta", f, u - 0.1, u + 0.1, a + (b - a) * .24, a + (b - a) * .38, 0.2, 0.42)
        balustrade(ctx, f, w)
    s.part = "crown"
    r = z0 + h(L["balustrade"][0])
    s.quad("roof", (x0, y0, r), (x1, y0, r), (x1, y1, r), (x0, y1, r))
    dome(ctx, (x0 + x1) / 2, (y0 + y1) / 2, z0)
    q = spec["corner_turrets"]["inset"] * FT
    for cx in (x0 + q, x1 - q):
        for cy in (y0 + q, y1 - q):
            turret(ctx, cx, cy, z0)
    entrance(ctx, faces["north"][0], W / 2)
    return s


def footprint(spec: dict, line_y: float):
    """What a walker cannot pass through: the walls, less the entrance recess, plus the column pedestals."""
    W, D, x0, e = spec["width_ft"] * FT, spec["depth_ft"] * FT, spec["west_end_station_m"], spec["entrance"]
    c = x0 + W / 2
    p = box(x0, line_y - D, x0 + W, line_y + .26).difference(box(c - 3.0, line_y - 2.6, c + 3.0, line_y + 1))
    return unary_union([p, *(box(c + sg * e["half_spacing"] * FT - 1.02, line_y - .3, c + sg * e["half_spacing"] * FT + 1.02, line_y + e["projection"] * FT + 1) for sg in (-1, 1))])


# profiles: (outward metres, fraction of height)
STRING = [(0, 0), (0.10, 0.06), (0.10, 0.22), (0.22, 0.30), (0.26, 0.45), (0.50, 0.62), (0.56, 0.66), (0.56, 0.86), (0.48, 0.92), (0, 1)]
BELT = [(0, 0), (0.12, 0.05), (0.12, 0.25), (0.28, 0.40), (0.34, 0.50), (0.62, 0.62), (0.70, 0.68), (0.70, 0.86), (0.60, 0.93), (0, 1)]
FRIEZE = [(0, 0), (0.18, 0.04), (0.22, 0.14), (0.12, 0.20), (0.12, 0.66), (0.22, 0.72), (0.30, 0.82), (0.34, 0.86), (0.34, 0.96), (0, 1)]
CORNICE = [(0, 0), (0.10, 0.02), (0.14, 0.12), (0.20, 0.22), (0.20, 0.40), (0.46, 0.44), (0.52, 0.62), (1.70, 0.63), (1.74, 0.66),
           (1.74, 0.80), (1.86, 0.88), (1.96, 0.94), (1.96, 0.985), (0, 1)]
ATTIC_CORNICE = [(0, 0), (0.10, 0.05), (0.10, 0.28), (0.22, 0.36), (0.30, 0.46), (0.66, 0.58), (0.72, 0.62), (0.72, 0.82), (0.62, 0.90), (0, 1)]


def lettering(text: str, u: float, z: float, height: float, width: float | None = None, family: str = "DejaVu Sans"):
    """Plain bold capitals as flat shapes, centred on u and sitting on z."""
    from matplotlib.font_manager import FontProperties
    from matplotlib.textpath import TextPath
    path = TextPath((0, 0), text, size=100, prop=FontProperties(family=family, weight="bold"))
    g = Polygon()
    for q in path.to_polygons():
        if len(q) > 3:
            g = g.symmetric_difference(Polygon(q).buffer(0))
    x0, y0, x1, y1 = g.bounds
    ky = height / (y1 - y0)
    kx = width / (x1 - x0) if width else ky
    return affine_transform(g, [kx, 0, 0, ky, u - kx * (x0 + x1) / 2, z - ky * y0]).simplify(height / 200)


def window(ctx, f: Frame, p: Polygon, part: str, depth=0.40, blind=None) -> None:
    """A double-hung sash: wooden frame, two panes, sometimes a roller blind behind the glass."""
    s = ctx["s"]
    s.part = part
    u0, z0, u1, z1 = p.bounds
    fr = 0.085
    inner = p.buffer(-fr, join_style="mitre")
    s.extrude("woodwork", f, p.difference(inner), -depth - 0.04, -depth + 0.05)
    mid = (z0 + z1) / 2
    upper = inner.intersection(box(u0, mid, u1, z1))
    lower = inner.intersection(box(u0, z0, u1, mid))
    s.extrude("woodwork", f, upper.difference(upper.buffer(-0.055, join_style="mitre")), -depth - 0.02, -depth + 0.02)
    s.extrude("woodwork", f, lower.difference(lower.buffer(-0.06, join_style="mitre")), -depth - 0.06, -depth - 0.02)
    b = RNG.choice([0, 0, .25, .45, .5, .5, .55, .75, .95]) if blind is None else blind
    cut = z1 - (z1 - z0) * b
    for q, d in ((upper, -depth), (lower, -depth - 0.04)):
        for g in polygons(q.intersection(box(u0, z0, u1, cut))):
            s.face("glass", f, g, d)
        for g in polygons(q.intersection(box(u0, cut, u1, z1))):
            s.part = "blinds"
            s.face("blind", f, g, d)
            s.part = part


def column(s, mat, x, y, zb, zt, r, flutes=0, base=True, capital=True, lower=None) -> None:
    H = zt - zb
    cap = min(2.3 * r, H * .22) if capital else 0
    b = 0.55 * r if base else 0
    if base:
        s.lathe(mat, (x, y), [(1.42 * r, zb), (1.42 * r, zb + .2 * b), (1.36 * r, zb + .42 * b), (1.14 * r, zb + .5 * b),
                              (1.12 * r, zb + .66 * b), (1.24 * r, zb + .8 * b), (1.1 * r, zb + .96 * b), (r, zb + b)], seg=24)
    t = np.linspace(0, 1, 7)
    s.lathe(mat, (x, y), [(r * (1 - .14 * q ** 2), zb + b + (H - b - cap) * q) for q in t], seg=24 if not flutes else flutes * 4,
            flutes=flutes, flute_depth=.07 if flutes else 0)
    if capital:
        z = zt - cap
        rr = .86 * r
        s.lathe(mat, (x, y), [(rr, z - .06 * cap), (1.12 * rr, z - .03 * cap), (1.12 * rr, z + .01 * cap), (rr, z + .04 * cap), (1.0 * rr, z + .5 * cap),
                              (1.18 * rr, z + .8 * cap), (1.36 * rr, z + .88 * cap)], seg=20)
        for tier, (n, a0, zz, ht, out) in enumerate(((8, 0, z, .48 * cap, .34 * r), (8, np.pi / 8, z + .22 * cap, .52 * cap, .44 * r))):
            for i in range(n):                            # curled leaves
                a = a0 + i * 2 * np.pi / n
                d, t2 = np.array([np.cos(a), np.sin(a), 0]), np.array([-np.sin(a), np.cos(a), 0])
                c = np.array([x, y, 0])
                pr = [(rr * 1.02, 0), (rr * 1.1, .35), (rr * 1.18, .7), (rr * 1.02 + out, .95), (rr * 1.02 + out * 1.15, .84)]
                wd = [.30 * r, .34 * r, .30 * r, .2 * r, .08 * r]
                for (p0, q0), (p1, q1), w0, w1 in zip(pr[:-1], pr[1:], wd[:-1], wd[1:], strict=True):
                    A, B = c + d * p0 + [0, 0, zz + q0 * ht], c + d * p1 + [0, 0, zz + q1 * ht]
                    s.quad(mat, A - t2 * w0, A + t2 * w0, B + t2 * w1, B - t2 * w1)
                    s.quad(mat, B - t2 * w1, B + t2 * w1, A + t2 * w0, A - t2 * w0)
        for i in range(4):                                # corner scrolls
            a = np.pi / 4 + i * np.pi / 2
            d = np.array([np.cos(a), np.sin(a), 0])
            s.ellipsoid(mat, np.array([x, y, z + .8 * cap]) + d * rr * 1.5, (.24 * r, .16 * r, .24 * r),
                        axes=[d, [-d[1], d[0], 0], [0, 0, 1]], seg=10, rows=6)
        g = frame([x, y, 0], [1, 0, 0], [0, -1, 0])
        s.block(mat, g, -1.28 * r, 1.28 * r, zt - .12 * cap, zt, -1.28 * r, 1.28 * r, bevel=.02)


def fourth_floor(ctx, f, c, w) -> None:
    s, L, h = ctx["s"], ctx["L"], ctx["h"]
    q = L["fourth_windows"]
    a, b = h(L["fourth_hood"][0]), h(L["fourth_hood"][1])
    for o in ctx["offs"]:
        u = c + o
        p = rect(u, q["width"] * FT, h(q["sill"]), h(q["head"]))
        s.part = "base"
        for sg in (-1, 1):
            e = u + sg * 1.24
            s.block("stone", f, e - .19, e + .19, h(55.4), a, 0, .22, bevel=.03)
            s.block("stone", f, e - .25, e + .25, a - .32, a, 0, .32, bevel=.03)
        s.extrude("stone", f, ring(p, .12), 0, .1, bevel=.02)
        pl = [f.at(u - 1.62, 0, 0)[:2], f.at(u + 1.62, 0, 0)[:2]]
        prof = [(0, 0), (.26, .03), (.26, .30), (.36, .42), (.62, .60), (.68, .64), (.68, .84), (.56, .95), (0, 1)]
        s.moulding("stone", pl, [(x, f.origin[2] + a + (b - a) * t) for x, t in prof], closed=False)
        s.block("stone", f, u - 1.4, u + 1.4, b, h(70.2), 0, .30, bevel=.04)


def base(ctx, f, c, w, side) -> None:
    """Rusticated floors 1-3 on the street fronts."""
    s, L, h, offs = ctx["s"], ctx["L"], ctx["h"], ctx["offs"]
    g, t2, t3 = L["ground_arch"], L["second_windows"], L["third_windows"]
    north = side == "north"
    ground = [arch(c + o, (g["width"] if not north else 6.4) * FT, h(.8), h(g["crown"])) for o in (offs if not north else (offs[0], offs[-1]))]
    second = [rect(c + o, t2["width"] * FT, h(t2["sill"]), h(t2["head"])) for o in (offs if not north else (offs[0], offs[-1]))]
    third = [arch(c + o, t3["width"] * FT, h(t3["sill"]), h(t3["crown"])) for o in offs]
    door = [arch(c, 20 * FT, 0, h(30), seg=24)] if north else []
    cut = unary_union(ground + second + third + door)
    s.part = "base"
    wall = box(0, 0, w, h(L["belt_2"][0])).difference(cut)
    s.extrude("stone", f, wall, -.55, 0)
    course = h(ctx["spec"]["stone_course_ft"])
    # stone courses stand proud with a groove between them; joints near arches follow the courses
    for lo, hi in ((L["plinth_top"], L["belt_1"][0]), (L["belt_1"][1], L["belt_2"][0])):
        n = round((h(hi) - h(lo)) / course)
        st = (h(hi) - h(lo)) / n
        for i in range(n):
            a = h(lo) + i * st
            for p in polygons(box(0, a + .035, w, a + st - .035).difference(cut.buffer(.001))):
                s.extrude("stone", f, p, 0, .11, bevel=.035)
    s.part = "base"
    for p in polygons(box(-.18, 0, w + .18, h(L["plinth_top"])).difference(unary_union(ground + door).buffer(.02))):
        s.extrude("granite", f, p, 0, .26, bevel=.04)
    for p in second:
        window(ctx, f, p, "base", depth=.45)
        s.block("stone", f, p.bounds[0] - .15, p.bounds[2] + .15, p.bounds[1] - .22, p.bounds[1], 0, .24, bevel=.03)
    for p in third:
        window(ctx, f, p, "base", depth=.45)
        s.block("stone", f, p.bounds[0] - .15, p.bounds[2] + .15, p.bounds[1] - .2, p.bounds[1], 0, .26, bevel=.03)
        keystone(s, f, p)
    for i, p in enumerate(ground):
        s.part = "base"
        keystone(s, f, p)
        shopfront(ctx, f, p, door=(i in (1, 3)) if not north else True)


def keystone(s, f, p) -> None:
    u = (p.bounds[0] + p.bounds[2]) / 2
    z = p.bounds[3]
    s.extrude("stone", f, Polygon([(u - .2, z - .08), (u + .2, z - .08), (u + .3, z + .6), (u - .3, z + .6)]), 0, .26, bevel=.04)


def shopfront(ctx, f, p, door) -> None:
    s, h = ctx["s"], ctx["h"]
    s.part = "shopfronts"
    u0, z0, u1, z1 = p.bounds
    inner = p.buffer(-.10, join_style="mitre")
    d = -.42
    s.extrude("woodwork", f, p.difference(inner), d - .06, d + .08)
    tr = h(11.2)
    s.block("woodwork", f, u0, u1, tr, tr + .16, d - .05, d + .12, bevel=.02)
    for g in polygons(inner.intersection(box(u0, tr, u1, z1))):
        s.face("glass", f, g, d)
    for u in np.linspace(u0, u1, 4)[1:-1]:
        s.block("woodwork", f, u - .03, u + .03, tr, z1 - .12, d - .03, d + .05)
    um = (u0 + u1) / 2
    if door:
        dw = min(1.05, (u1 - u0) / 2 - .12)
        for sg in (-1, 1):
            a, b = sorted((um + sg * .015, um + sg * dw))
            q = box(a, z0, b, tr)
            pane = box(a + .14, z0 + .95, b - .14, tr - .16)
            s.extrude("woodwork", f, q.difference(pane), d - .05, d + .01, bevel=.01)
            s.face("glass", f, pane, d - .02)
            s.block("woodwork", f, a + .16, b - .16, z0 + .2, z0 + .8, d, d + .04, bevel=.02)
            s.ellipsoid("brass", f.at(um + sg * .09, z0 + 1.05, d + .06), (.03, .03, .03), seg=8, rows=6)
        s.block("woodwork", f, u0 + .05, um - dw, z0, tr, d - .05, d + .02)
        s.block("woodwork", f, um + dw, u1 - .05, z0, tr, d - .05, d + .02)
    else:
        s.block("woodwork", f, u0, u1, z0, z0 + .62, d - .1, d + .1, bevel=.03)
        s.face("glass", f, box(u0 + .1, z0 + .62, u1 - .1, tr), d)
        s.block("woodwork", f, um - .03, um + .03, z0 + .62, tr, d - .03, d + .05)


def crown_floors(ctx, f, c, w, part) -> None:
    """Floors 12-15: columned recess, frieze floor under the cornice, and the colonnade above it."""
    s, L, h, offs = ctx["s"], ctx["L"], ctx["h"], ctx["offs"]
    lg = L["loggia"]
    hw = lg["half_width"] * FT
    side = [rect(c + o, 6 * FT, h(a), h(b)) for a, b in ((160.9, 169.6), (173.3, 182.6)) for o in (offs[0], offs[-1])]
    recess = box(c - hw, h(lg["bottom"]), c + hw, h(lg["top"]))
    s.part = part
    s.extrude("ashlar", f, box(0, h(L["string_a"][1]), w, h(L["string_b"][0])).difference(unary_union([*side, recess])), -.5, 0)
    for p in side:
        window(ctx, f, p, part)
        s.part = part
        s.extrude("stone", f, ring(p, .17).intersection(box(0, p.bounds[1], w, 1e3)), 0, .07, bevel=.02)
        s.block("stone", f, p.bounds[0] - .3, p.bounds[2] + .3, p.bounds[1] - .2, p.bounds[1], 0, .2, bevel=.03)
    # back wall of the recess with three arches over three tripartite windows
    pitch = 2 * hw / 3
    arches = [arch(c + (i - 1) * pitch, 7.6 * FT, h(172.6), h(181.6), 18) for i in range(3)]
    low = [rect(c + (i - 1) * pitch, 4.6 * FT, h(160.9), h(169.0)) for i in range(3)]
    s.part = part
    bk = f.shift(d=-1.05)
    s.extrude("stone", bk, recess.difference(unary_union(arches + low)), -.35, 0)
    s.block("stone", bk, c - hw, c + hw, h(169.6), h(172.4), 0, .22, bevel=.04)
    mid = f.at(c, (h(lg["bottom"]) + h(lg["top"])) / 2, -.5)
    for sg in (-1, 1):                                                     # cheeks of the recess
        s.quad_facing("stone", mid, f.at(c + sg * hw, h(lg["bottom"]), 0), f.at(c + sg * hw, h(lg["bottom"]), -1.05), f.at(c + sg * hw, h(lg["top"]), -1.05), f.at(c + sg * hw, h(lg["top"]), 0))
    s.quad_facing("stone", mid, f.at(c - hw, h(lg["bottom"]), 0), f.at(c + hw, h(lg["bottom"]), 0), f.at(c + hw, h(lg["bottom"]), -1.05), f.at(c - hw, h(lg["bottom"]), -1.05))
    s.quad_facing("stone", mid, f.at(c - hw, h(lg["top"]), -1.05), f.at(c + hw, h(lg["top"]), -1.05), f.at(c + hw, h(lg["top"]), 0), f.at(c - hw, h(lg["top"]), 0))
    for a, b in zip(arches, low, strict=True):
        window(ctx, bk, a, part, depth=.2)
        window(ctx, bk, b, part, depth=.2)
        s.part = part
        s.extrude("stone", bk, ring(a, .24).intersection(box(0, h(172.6), w, 1e3)), 0, .14, bevel=.03)
        u = (a.bounds[0] + a.bounds[2]) / 2
        for sg in (-1, 1):
            p = bk.at(u + sg * 1.02, 0, .16)
            column(s, "stone", p[0], p[1], f.origin[2] + h(160.4), f.origin[2] + h(169.6), .12)
            p = bk.at(u + sg * 1.36, 0, .16)
            column(s, "stone", p[0], p[1], f.origin[2] + h(172.4), f.origin[2] + h(177.0), .11)
    for i in (-.5, .5):                                                    # two great columns, carved below
        p = f.at(c + i * pitch, 0, -.32)
        zb, zc, zt = (f.origin[2] + h(q) for q in (160.3, 168.2, 184.5))
        s.part = "ornament"
        carved_drum(s, "stone", p[0], p[1], zb, zc, .46, around=4, fine=False)
        s.part = part
        column(s, "stone", p[0], p[1], zc, zt, .41, base=False)
    # floor 14: windows between carved panels
    q = L["frieze_floor"]
    win = [rect(c + o, 6 * FT, h(q["window"][0]), h(q["window"][1])) for o in offs]
    s.extrude("stone", f, box(0, h(q["bottom"]), w, h(q["top"])).difference(unary_union(win)), -.45, 0)
    for p in win:
        window(ctx, f, p, part)
        s.part = part
        u = (p.bounds[0] + p.bounds[2]) / 2
        for sg in (-1, 1):
            s.block("stone", f, u + sg * 1.16 - .17, u + sg * 1.16 + .17, h(188.6), h(197.6), 0, .16, bevel=.03)
        s.block("stone", f, u - 1.4, u + 1.4, h(188.2), h(189.8), 0, .2, bevel=.03)
    # floor 15: corner windows and a seven-bay colonnade
    q = L["attic"]
    cw = [rect(c + o, 5.6 * FT, h(q["window"][0]), h(q["window"][1])) for o in (offs[0], offs[-1])]
    rec = box(c - hw, h(206.2), c + hw, h(216.6))
    s.extrude("ashlar", f, box(0, h(q["bottom"]), w, h(q["top"])).difference(unary_union([*cw, rec])), -.45, .12)
    for p in cw:
        window(ctx, f, p, part, blind=0)
        s.part = "signs"
        u = (p.bounds[0] + p.bounds[2]) / 2
        s.extrude("paint_white", f, lettering("CAFÉ", u, (p.bounds[1] + p.bounds[3]) / 2 + .22, .62, 1.3), -.40, -.385)
        s.part = part
    st = 2 * hw / 7
    small = [rect(c - hw + (i + .5) * st, st - .55, h(207.4), h(215.6)) for i in range(7)]
    bk = f.shift(d=-.75)
    s.part = part
    s.extrude("stone", bk, rec.difference(unary_union(small)), -.3, 0)
    for p in small:
        window(ctx, bk, p, part, depth=.15)
    s.part = part
    for i in range(1, 7):
        p = f.at(c - hw + i * st, 0, -.28)
        column(s, "stone", p[0], p[1], f.origin[2] + h(206.2), f.origin[2] + h(216.6), .23)
    mid = f.at(c, h(211), -.3)
    for z in (h(206.2), h(216.6)):
        s.quad_facing("stone", mid, f.at(c - hw, z, .12), f.at(c + hw, z, .12), f.at(c + hw, z, -.75), f.at(c - hw, z, -.75))
    for sg in (-1, 1):
        s.quad_facing("stone", mid, f.at(c + sg * hw, h(206.2), .12), f.at(c + sg * hw, h(206.2), -.75), f.at(c + sg * hw, h(216.6), -.75), f.at(c + sg * hw, h(216.6), .12))


def carved_drum(s, mat, x, y, z0, z1, r, around=5, fine=True) -> None:
    """Scrolling foliage in low relief. The film shows dense leafy carving; the exact pattern here is a stand-in."""
    s.lathe(mat, (x, y), [(r * 1.22, z0), (r * 1.22, z0 + .1), (r * 1.06, z0 + .17), (r * 1.02, z0 + .25), (r * 1.02, z1 - .24), (r * 1.2, z1 - .14), (r * 1.2, z1)], seg=32)
    size = 2 * np.pi * r / around / 2 * .92
    rows = max(2, round((z1 - z0 - .45) / (2 * size)))
    st = (z1 - z0 - .45) / rows
    for i in range(rows):
        for j in range(around):
            a0 = (j + .5 * (i % 2)) * 2 * np.pi / around
            scroll(s, mat, x, y, r * 1.02, a0, z0 + .22 + (i + .5) * st, size, 1 if (i + j) % 2 else -1, fine)


def scroll(s, mat, x, y, r, a0, z, w, hand, fine=True) -> None:
    """One spiral stem with leaves, wrapped on a cylinder of radius r."""
    def at(u, v, lift):
        a = a0 + u / r
        return np.array([x + (r + lift) * np.cos(a), y + (r + lift) * np.sin(a), z + v])
    n = 26 if fine else 14
    t = np.linspace(0, 1, n)
    ang, rad = hand * (t * 3.1 * np.pi + .6), w * (1 - .82 * t)
    s.tube(mat, np.array([at(q * np.cos(g), q * np.sin(g), .012) for q, g in zip(rad, ang, strict=True)]), np.linspace(.036, .02, n), sides=6 if fine else 4)
    d = np.array([np.cos(a0), np.sin(a0), 0])
    s.ellipsoid(mat, at(0, 0, .01), (.06, .075, .075), axes=[d, [-d[1], d[0], 0], [0, 0, 1]], seg=8, rows=5)
    for q in ((.02, .11, .20, .30, .40, .52, .66) if fine else (.05, .3, .55)):    # leaves springing outwards from the stem
        g, k = hand * (q * 3.1 * np.pi + .6), w * (1 - .82 * q) + w * .16
        a = a0 + k * np.cos(g) / r
        d, e = np.array([np.cos(a), np.sin(a), 0]), np.array([-np.sin(a), np.cos(a), 0])
        h2 = g + hand * .9
        ax = e * np.cos(h2) + np.array([0, 0, np.sin(h2)])
        s.ellipsoid(mat, at(k * np.cos(g), k * np.sin(g), .006), (.05, w * .17, w * .36), axes=[d, np.cross(ax, d), ax], seg=6, rows=4)


def sheltered_ornament(ctx, f, c, w) -> None:
    """Oval shields in scrolled frames between the windows of floor 14."""
    s, h, offs = ctx["s"], ctx["h"], ctx["offs"]
    mids = [(offs[i] + offs[i + 1]) / 2 for i in range(4)]
    edge = (w / 2 + offs[0] - 1.35) / 2
    for u in [c + m for m in mids] + [edge, w - edge]:
        a, b = h(188.6), h(197.4)
        m = (a + b) / 2
        s.block("stone", f, u - .62, u + .62, a, b, 0, .10, bevel=.03)
        s.ellipsoid("terracotta", f.at(u, m, .16), (.34, .62, .24), axes=[f.u, [0, 0, 1], f.n], seg=20, rows=12)
        s.torus("terracotta", f, u, m, .44, .76, .11, .17, seg=28, sides=8)
        for zq, sc in ((b - .34, 1), (a + .34, -1)):
            for sg in (-1, 1):
                s.torus("terracotta", f, u + sg * .32, zq, .17, .17, .085, .2, seg=14, sides=8)
            s.ellipsoid("terracotta", f.at(u, zq + sc * .06, .22), (.17, .26, .18), axes=[f.u, [0, 0, 1], f.n], seg=12, rows=8)
        for sg in (-1, 1):
            s.ellipsoid("terracotta", f.at(u + sg * .53, m, .13), (.09, .4, .11), axes=[f.u, [0, 0, 1], f.n], seg=8, rows=8)


def balustrade(ctx, f, w) -> None:
    s, L, h = ctx["s"], ctx["L"], ctx["h"]
    a, b = (h(q) for q in L["balustrade"])
    s.part = "crown"
    s.block("stone", f, -.1, w + .1, a, a + .2, -.35, .1, bevel=.02)
    s.block("stone", f, -.14, w + .14, b - .2, b, -.4, .14, bevel=.04)
    posts = np.linspace(0, w, 12)
    for u in posts:
        s.block("stone", f, max(u - .28, 0), min(u + .28, w), a + .2, b - .2, -.3, .06, bevel=.02)
    for u0, u1 in itertools.pairwise(posts):
        n = int((u1 - u0 - .56) / .26)
        for i in range(n):
            u = u0 + .28 + (i + .5) * (u1 - u0 - .56) / n
            p = f.at(u, 0, -.12)
            z, H = f.origin[2] + a + .2, b - a - .4
            s.lathe("stone", p, [(.07, z), (.05, z + .1 * H), (.095, z + .35 * H), (.045, z + .7 * H), (.06, z + .85 * H), (.075, z + H)], seg=8)


def dome(ctx, cx, cy, z0) -> None:
    s, L, h = ctx["s"], ctx["L"], ctx["h"]
    Zf = lambda q: z0 + h(q)
    dr, R = L["drum"], L["drum"]["radius"] * FT
    s.part = "dome"
    # drum: a round wall with three windows on each side, the middle one wide
    seg, zlo, zhi = 144, Zf(L["balustrade"][0]), Zf(dr["top"])
    wz = Zf(dr["window"][0]), Zf(dr["window"][1])
    ang = lambda width: width / R
    wins = [(q * np.pi / 2 + o, wd) for q in range(4) for o, wd in ((0, 2.75), (np.radians(27), 1.75), (-np.radians(27), 1.75))]
    inside = lambda a: next((True for c, wd in wins if abs((a - c + np.pi) % (2 * np.pi) - np.pi) < ang(wd) / 2), False)
    edges = np.unique(np.round(np.r_[np.linspace(-np.pi, np.pi, seg + 1),
                                     [(c + sg * ang(wd) / 2 + np.pi) % (2 * np.pi) - np.pi for c, wd in wins for sg in (-1, 1)]], 6))
    P = lambda a, z, r=R: np.array([cx + r * np.cos(a), cy + r * np.sin(a), z])
    for a, b in itertools.pairwise(edges):
        hole = inside((a + b) / 2)
        for lo, hi in ((zlo, wz[0]), (wz[0], wz[1]), (wz[1], zhi)):
            if hole and lo == wz[0]:
                s.quad("glass", P(a, lo, R - .35), P(b, lo, R - .35), P(b, hi, R - .35), P(a, hi, R - .35))
                for z in (lo, hi):
                    s.quad_facing("stone", P((a + b) / 2, (lo + hi) / 2, R - .1), P(a, z), P(b, z), P(b, z, R - .35), P(a, z, R - .35))
            else:
                n = lambda t: np.array([np.cos(t), np.sin(t), 0])
                v = np.array([P(a, lo), P(b, lo), P(b, hi), P(a, hi)])
                s.add("ashlar", v, [n(a), n(b), n(b), n(a)], [[a * R, lo], [b * R, lo], [b * R, hi], [a * R, hi]], [[0, 1, 2], [0, 2, 3]])
    for c, wd in wins:
        for sg in (-1, 1):
            a = c + sg * ang(wd) / 2
            s.quad_facing("stone", P(c, sum(wz) / 2, R - .1), P(a, wz[0]), P(a, wz[0], R - .35), P(a, wz[1], R - .35), P(a, wz[1]))
            t = c + sg * (ang(wd) / 2 + .02)
            g = tangent(cx, cy, R, t)
            s.block("stone", g, -.22, .22, wz[0] - .3, wz[1] + .35, -.05, .14, bevel=.03)
        g = tangent(cx, cy, R - .35, c)
        s.block("woodwork", g, -wd / 2, wd / 2, (wz[0] + wz[1]) / 2 - .05, (wz[0] + wz[1]) / 2 + .05, -.02, .05)
        s.block("woodwork", g, -.04, .04, wz[0], wz[1], -.02, .05)
    a, b = (Zf(q) for q in L["drum_cornice"])
    s.lathe("terracotta", (cx, cy), [(R, a), (R + .10, a + .05), (R + .10, a + .5), (R + .28, a + .62), (R + .34, a + .85), (R + .72, a + 1.0), (R + .78, a + 1.08),
                                     (R + .78, a + 1.42), (R + .66, a + 1.55), (R + .3, a + 1.62), (R + .25, b - .12), (R + .1, b)], seg=144)
    # shell
    pr = np.array([(r * FT, Zf(z)) for r, z in L["dome"]])
    from scipy.interpolate import PchipInterpolator
    rz = PchipInterpolator(pr[:, 1], pr[:, 0])
    zz = np.linspace(pr[0, 1], pr[-1, 1], 28)
    s.lathe("terracotta", (cx, cy), [(float(rz(z)), z) for z in zz], seg=144)
    for i in range(12):                                                     # broad ribs: raised edges, beads, scales
        a = (i + .5) * np.pi / 6
        d, t = np.array([np.cos(a), np.sin(a), 0]), np.array([-np.sin(a), np.cos(a), 0])
        wd = lambda z: .26 + .36 * (float(rz(z)) - 3.2) / 6.2
        for off, half, lift in ((0, 1.0, .10), (-.84, .16, .19), (.84, .16, .19)):
            pts = [(np.array([cx, cy, z]) + d * (float(rz(z)) - .05) + t * off * wd(z), wd(z) * half) for z in zz]
            for (p, w0), (q, w1) in itertools.pairwise(pts):
                o = np.cross(t, q - p)
                o = -o / np.linalg.norm(o) * (lift + .05)
                if o @ d < 0:
                    o = -o
                A, B, C, E = p - t * w0, p + t * w0, q + t * w1, q - t * w1
                s.quad("terracotta", A + o, B + o, C + o, E + o)
                s.quad("terracotta", B, C, C + o, B + o)
                s.quad("terracotta", E, A, A + o, E + o)
        n = 30
        for q in range(n):
            z = zz[0] + .3 + (zz[-1] - zz[0] - .6) * q / (n - 1)
            for sg in (-1, 1):
                p = np.array([cx, cy, z]) + d * (float(rz(z)) + .15) + t * sg * wd(z) * .84
                s.ellipsoid("terracotta", p, (.085, .085, .085), seg=6, rows=4)
            if q % 2 == 0 and q < n - 1:
                p = np.array([cx, cy, z + .13]) + d * (float(rz(z + .13)) + .06)
                s.ellipsoid("terracotta", p, (wd(z) * .42, .07, .2), axes=[t, d, [0, 0, 1]], seg=10, rows=6)
    for row, (zc, r) in enumerate(L["round_windows"]):
        for i in range(12):
            dormer(s, cx, cy, i * np.pi / 6, Zf(zc), r * FT, lambda q: float(rz(np.clip(q, zz[0], zz[-1]))), row)
    lantern(ctx, cx, cy, z0)


def tangent(cx, cy, r, a) -> Frame:
    """Wall plane touching a round building at angle a."""
    return frame([cx + r * np.cos(a), cy + r * np.sin(a), 0], [-np.sin(a), np.cos(a), 0], [np.cos(a), np.sin(a), 0])


def dormer(s, cx, cy, a, z, r, rz, row) -> None:
    """Window standing out from the sloping shell: a moulded ring on the lowest row, a pointed cowl on the two above."""
    s.part = "dome"
    out = rz(z - r * (1.45 if row else 1.7)) + (.16 if row else .12)
    g = tangent(cx, cy, out, a)
    if row == 0:
        th = np.linspace(0, 2 * np.pi, 33)[:-1]
        hole = Polygon([(r * np.cos(q), z + r * np.sin(q)) for q in th])
        R1, b = r * 1.55, z - r * 1.62
        body = Polygon([(-R1, b), (R1, b), (R1, z)] + [(R1 * np.cos(q), z + R1 * np.sin(q)) for q in np.linspace(0, np.pi, 17)[1:-1]] + [(-R1, z)])
        back = rz(z + R1) - out - .2
        s.extrude("terracotta", g, body.difference(hole), back, 0, bevel=.02)
        s.torus("terracotta", g, 0, z, r * 1.40, r * 1.40, .13, .02, seg=32, sides=8)
        s.torus("terracotta", g, 0, z, r * 1.10, r * 1.10, .08, .01, seg=32, sides=8)
        s.face("glass", g, hole, -.34)
        s.block("terracotta", g, -.03, .03, z - r, z + r, -.33, -.27)
        s.block("terracotta", g, -R1 * 1.42, R1 * 1.42, b - .18, b + .02, back, .16, bevel=.03)
        for sg in (-1, 1):                                                  # consoles either side
            u = sg * R1 * 1.24
            s.block("terracotta", g, u - .2, u + .2, b, z - r * .28, back, .04, bevel=.03)
            s.torus("terracotta", g, u, z - r * .62, .13, .15, .07, .06, seg=14, sides=6)
            s.ellipsoid("terracotta", g.at(u, z - r * .1, -.04), (.2, .2, .22), axes=[g.u, g.n, [0, 0, 1]], seg=10, rows=6)
        spray(s, g, 0, z + R1 + .02, .34)
        return
    # onion-shaped opening
    prof = [(0, 1.75), (.13, 1.42), (.42, 1.12), (.78, .78), (.98, .38), (1.0, 0), (.9, -.42), (.66, -.76), (.34, -.95)]
    hole = Polygon([(u * r, z + q * r) for u, q in prof] + [(-u * r, z + q * r) for u, q in prof[:0:-1]])
    k = 1.24
    shell = [(u * r * k + (.02 if u else 0), z + q * r * (1.2 if q > 0 else 1.05)) for u, q in prof[:7]]
    b = z - 1.22 * r
    body = Polygon([*shell, (1.16 * r, b), (-1.16 * r, b), *[(-u, q) for u, q in shell[:0:-1]]])
    tip = z + 1.75 * 1.2 * r
    back = rz(min(tip, z + 2.0 * r)) - out - .25
    s.extrude("terracotta", g, body.difference(hole), back, 0, bevel=.02)
    s.extrude("terracotta", g, ring(hole, .09 * r + .02).intersection(body), 0, .06, bevel=.015)
    s.face("glass", g, hole, -.24)
    s.block("terracotta", g, -1.62 * r, 1.62 * r, b - .17, b + .03, back, .15, bevel=.03)
    for sg in (-1, 1):
        for q, (du, dz, w) in enumerate(((1.36, -.86, .2), (1.24, -.45, .15))):
            s.ellipsoid("terracotta", g.at(sg * du * r, z + dz * r, .0), (w, w * .8, w * 1.25), axes=[g.u, g.n, [0, 0, 1]], seg=10, rows=6)
    s.ellipsoid("terracotta", g.at(0, tip + .04, -.05), (.1, .1, .2), axes=[g.u, g.n, [0, 0, 1]], seg=8, rows=6)


def spray(s, g, u, z, w) -> None:
    """Leaf cluster crowning an arch."""
    for a, l in ((0, 1.0), (.6, .8), (-.6, .8), (1.15, .6), (-1.15, .6)):
        c, q = np.cos(a), np.sin(a)
        ax = g.u * q + g.v * c
        s.ellipsoid("terracotta", g.at(u, z, .02) + ax * w * .55 * l, (w * .16, w * .28, w * .55 * l), axes=[np.cross(g.n, ax), g.n, ax], seg=8, rows=6)


def lantern(ctx, cx, cy, z0) -> None:
    s, L, h = ctx["s"], ctx["L"]["lantern"], ctx["h"]
    Zf = lambda q: z0 + h(q)
    o = {"seg": 8, "smooth": False, "start": np.pi / 8}
    s.part = "dome"
    zb, z1, z2 = Zf(L["base"]), Zf(L["columns"][0]), Zf(L["columns"][1])
    s.lathe("terracotta", (cx, cy), [(3.3, zb - .3), (3.2, zb + .1), (2.6, zb + .35), (2.5, zb + .7), (2.95, zb + .9), (3.0, zb + 1.15), (2.45, zb + 1.3), (2.3, z1), (0, z1)], **o)
    s.lathe("glass", (cx, cy), [(1.15, z1), (1.15, z2)], **o)
    ap = 1.95 * np.cos(np.pi / 8)
    for i in range(8):
        a = np.pi / 8 + i * np.pi / 4
        g = tangent(cx, cy, ap, i * np.pi / 4)
        hw = 1.95 * np.sin(np.pi / 8)
        s.extrude("terracotta", g, box(-hw, z1, hw, z2).difference(arch(0, .92, z1 - .01, z2 - .3, 12)), -.32, 0, bevel=.01)
        column(s, "terracotta", cx + 2.0 * np.cos(a), cy + 2.0 * np.sin(a), z1, z2, .19)
        s.ellipsoid("terracotta", (cx + 2.95 * np.cos(a), cy + 2.95 * np.sin(a), zb + 1.0), (.2, .2, .3), seg=8, rows=6)
    a, b = (Zf(q) for q in L["cornice"])
    s.lathe("terracotta", (cx, cy), [(0, a), (2.2, a), (2.25, a + .3), (2.55, a + .45), (3.0, a + .75), (3.05, a + 1.0), (2.6, a + 1.1), (2.3, a + 1.2), (2.25, b), (2.0, b)], **o)
    H = Zf(L["cap"]) - b
    prof = [(2.02, 0), (2.0, .1), (1.86, .28), (1.6, .46), (1.22, .64), (.8, .82), (.55, .93), (.5, 1.0)]
    s.lathe("terracotta", (cx, cy), [(r, b + H * t) for r, t in prof], **o)
    for i in range(8):
        a = np.pi / 8 + i * np.pi / 4
        s.tube("terracotta", [(cx + (r + .02) * np.cos(a), cy + (r + .02) * np.sin(a), b + H * t) for r, t in prof], .06, sides=6)
        g = tangent(cx, cy, 2.12, i * np.pi / 4)
        z, r = b + .85, .42
        pr = [(0, 2.0), (.14, 1.6), (.5, 1.1), (.9, .55), (1, 0), (.85, -.6), (.6, -.85)]
        hole = Polygon([(u * r, z + q * r) for u, q in pr] + [(-u * r, z + q * r) for u, q in pr[:0:-1]])
        s.extrude("terracotta", g, hole.buffer(.13, join_style="mitre", mitre_limit=2).difference(hole), -.75, .04, bevel=.015)
        s.face("dark", g, hole, -.16)
    c0 = Zf(L["cap"])
    s.lathe("terracotta", (cx, cy), [(.5, c0 - .1), (.72, c0), (.74, c0 + .1), (.62, c0 + .14), (.62, c0 + .5), (.76, c0 + .56), (.78, c0 + .72), (.5, c0 + .82), (.2, c0 + 1.0), (0, c0 + 1.0)], seg=16)
    top = Zf(ctx["L"]["flagpole_top"])
    zt = c0 + .95
    s.tube("pole", [(cx, cy, zt), (cx, cy, (zt + top) / 2), (cx, cy, top)], [.11, .09, .05], sides=10)
    s.ellipsoid("pole", (cx, cy, zt + 2.1), (.2, .2, .17), seg=12, rows=8)
    s.ellipsoid("brass", (cx, cy, top), (.13, .13, .13), seg=10, rows=6)


def turret(ctx, cx, cy, z0) -> None:
    """Small eight-sided corner turret with its own ribbed cap."""
    s, h, t = ctx["s"], ctx["h"], ctx["spec"]["corner_turrets"]
    Zf = lambda q: z0 + h(q)
    s.part = "dome"
    o = {"seg": 8, "smooth": False, "start": np.pi / 8}
    R = 1.55
    zb = Zf(t["foot"])
    s.lathe("stone", (cx, cy), [(R + .25, Zf(221.6)), (R + .25, zb + .3), (R, zb + .4)], **o)
    ap = R * np.cos(np.pi / 8)
    za, zc = zb + .4, Zf(236.0)
    for i in range(8):
        g = tangent(cx, cy, ap, i * np.pi / 4)
        hw = R * np.sin(np.pi / 8)
        p = arch(0, .66, za + .35, zc - .75, 10)
        s.extrude("stone", g, box(-hw, za, hw, zc).difference(p), -.3, 0)
        s.face("glass", g, p, -.22)
        s.extrude("stone", g, ring(p, .1).intersection(box(-9, za + .35, 9, 1e4)), 0, .06, bevel=.015)
        a = np.pi / 8 + i * np.pi / 4
        column(s, "stone", cx + (R + .1) * np.cos(a), cy + (R + .1) * np.sin(a), za, zc, .13)
    s.lathe("terracotta", (cx, cy), [(R, zc), (R + .2, zc + .05), (R + .22, zc + .3), (R + .5, zc + .5), (R + .56, zc + .56), (R + .56, zc + .78), (R + .42, zc + .86),
                                     (R + .05, zc + .95), (R + .02, zc + 1.75), (R + .12, zc + 1.8), (R + .12, zc + 1.95), (R - .02, zc + 2.0)], **o)
    for i in range(8):
        g = tangent(cx, cy, (R + .035) * np.cos(np.pi / 8), i * np.pi / 4)
        s.torus("terracotta", g, 0, zc + 1.35, .17, .17, .045, .01, seg=14, sides=6)
        s.face("dark", g, Polygon([(.15 * np.cos(q), zc + 1.35 + .15 * np.sin(q)) for q in np.linspace(0, 2 * np.pi, 15)[:-1]]), .012)
    zd, zt = zc + 2.0, Zf(t["top"]) - .55
    H = zt - zd
    prof = [(R - .02, 0), (R + .03, .1), (R - .02, .25), (1.38, .42), (1.12, .62), (.75, .82), (.3, .96), (.12, 1)]
    s.lathe("terracotta", (cx, cy), [(r, zd + H * q) for r, q in prof], seg=32)
    for i in range(8):
        a = np.pi / 8 + i * np.pi / 4
        s.tube("terracotta", [(cx + (r + .02) * np.cos(a), cy + (r + .02) * np.sin(a), zd + H * q) for r, q in prof], .06, sides=6)
    s.lathe("terracotta", (cx, cy), [(.12, zt), (.1, zt + .2)], seg=10)
    s.ellipsoid("terracotta", (cx, cy, zt + .38), (.22, .22, .22), seg=12, rows=8)


def entrance(ctx, f, c) -> None:
    """Triumphal-arch entrance on Market Street."""
    s, h, e = ctx["s"], ctx["h"], ctx["spec"]["entrance"]
    zz = f.origin[2]
    hs, pr = e["half_spacing"] * FT, e["projection"] * FT
    r = .46
    for sg in (-1, 1):
        u = c + sg * hs
        s.part = "entrance"
        for w, d1, z0, z1, m in ((1.02, pr + 1.0, 0, .35, "granite"), (.86, pr + .86, .35, h(e["column_foot"]) - .3, "granite"), (.98, pr + .96, h(e["column_foot"]) - .3, h(e["column_foot"]), "granite")):
            s.block(m, f, u - w, u + w, z0, z1, 0, d1, bevel=.04)
        for d, rr in ((pr, r), (.62, r * .96)):
            p = f.at(u, 0, d)
            s.part = "ornament"
            carved_drum(s, "stone", p[0], p[1], zz + h(e["column_foot"]) + .02, zz + h(e["carved_to"]), rr * 1.06)
            s.part = "entrance"
            column(s, "stone", p[0], p[1], zz + h(e["carved_to"]), zz + h(e["capital"][1]), rr, base=False)
        # entablature breaks forward over each pair
        a, b = h(e["cornice"][0]), h(e["cornice"][1])
        for q0, q1, w in ((0, .10, .56), (.10, .21, .60), (.21, .26, .68), (.26, .56, .56)):
            s.block("stone", f, u - w, u + w, a + (b - a) * q0, a + (b - a) * q1, 0, pr + w - .06, bevel=.012)
        crest(s, f, u - .56, u + .56, pr + .5, zz, a + (b - a) * .48, b)
        # block, scrolled bracket and lamp above
        s.block("stone", f, u - .66, u + .66, b, h(44.4), 0, pr + .55, bevel=.05)
        s.block("stone", f, u - .74, u + .74, h(44.4), h(44.4) + .16, 0, pr + .63, bevel=.03)
        p = f.at(u, 0, pr - .15)
        z, z2 = zz + h(44.4) + .16, zz + h(48.6)
        s.part = "ornament"
        s.lathe("stone", p, [(.72, z), (.72, z + .12), (.62, z + .2), (.5, z + .55), (.36, z2 - .3), (.26, z2 - .1), (.32, z2), (.0, z2)], seg=20)
        for tier, (n, zq, rr, sz) in enumerate(((6, .36, .58, .26), (5, .82, .43, .2))):
            for i in range(n):
                scroll(s, "stone", p[0], p[1], rr, (i + .5 * tier) * 2 * np.pi / n, z + zq, sz, 1 if i % 2 else -1)
        s.part = "entrance"
        zg = zz + h(54.0)
        s.lathe("iron", p, [(.24, z2), (.22, z2 + .08), (.13, z2 + .16), (.105, z2 + .6), (.12, zg - .78), (.21, zg - .7), (.21, zg - .62), (.13, zg - .56), (.24, zg - .44), (.26, zg - .36)], seg=16)
        s.ellipsoid("globe", (p[0], p[1], zg), (.43, .43, .43), seg=24, rows=16)
        s.lathe("iron", p, [(.2, zg + .37), (.16, zg + .44), (.05, zg + .5), (.05, zg + .62), (0, zg + .66)], seg=12)
    # lintel and parapet between the two pairs
    a, b = h(e["cornice"][0]), h(e["cornice"][1])
    s.part = "entrance"
    for q0, q1, w in ((0, .10, .92), (.10, .21, .96), (.21, .26, 1.04), (.26, .56, .92)):
        s.block("stone", f, c - hs, c + hs, a + (b - a) * q0, a + (b - a) * q1, 0, w, bevel=.012)
    crest(s, f, c - hs + .5, c + hs - .5, .92, zz, a + (b - a) * .48, b, ends=False)
    s.block("stone", f, c - hs + .66, c + hs - .66, b, b + .22, .35, .85, bevel=.02)
    s.block("stone", f, c - hs + .66, c + hs - .66, h(43.6) - .18, h(43.6), .3, .9, bevel=.03)
    n = 22
    for i in range(n):
        u = c - hs + .66 + (i + .5) * (2 * hs - 1.32) / n
        p = f.at(u, 0, .6)
        z, H = zz + b + .22, h(43.6) - .18 - b - .22
        s.lathe("stone", p, [(.08, z), (.055, z + .1 * H), (.11, z + .38 * H), (.05, z + .72 * H), (.08, z + H)], seg=10)
    # deep arch with panelled soffit
    p = arch(c, 20 * FT, 0, h(30), 24)
    s.extrude("stone", f, ring(p, .55).intersection(box(0, .0, 99, 99)), 0, .3, bevel=.05)
    keystone(s, f.shift(d=.3), p)
    dp = 2.6
    rim = np.array(p.exterior.coords)
    for (u0, z0), (u1, z1) in itertools.pairwise(rim):
        if max(z0, z1) < .01:
            continue
        s.quad_facing("stone", f.at(c, 3, -1.5), f.at(u0, z0, -.5), f.at(u1, z1, -.5), f.at(u1, z1, -dp), f.at(u0, z0, -dp))
    s.quad_facing("marble", f.at(c, 3, -1.5), f.at(p.bounds[0], .01, 0), f.at(p.bounds[2], .01, 0), f.at(p.bounds[2], .01, -dp), f.at(p.bounds[0], .01, -dp))
    # doorway: three pairs of bronze doors under a glazed lunette
    s.part = "doorway"
    g = f.shift(d=-dp)
    tr = 3.35
    hw = 20 * FT / 2
    s.block("marble", g, c - hw, c + hw, tr, tr + .5, -.1, .22, bevel=.05)
    lun = p.intersection(box(0, tr + .5, 99, 99))
    s.extrude("bronze", g, lun.difference(lun.buffer(-.14, join_style="mitre")), -.05, .1)
    s.face("glass", g, lun, 0)
    for t in np.linspace(c - hw, c + hw, 7)[1:-1]:
        for q in polygons(lun.intersection(box(t - .04, 0, t + .04, 99))):
            s.extrude("bronze", g, q, 0, .08)
    for zq in (tr + 2.0, tr + 3.5):
        for q in polygons(lun.intersection(box(0, zq - .04, 99, zq + .04))):
            s.extrude("bronze", g, q, 0, .08)
    st = 2 * hw / 3
    for i in range(3):
        a0 = c - hw + i * st
        for u in (a0, a0 + st):
            s.block("marble", g, u - .16, u + .16, 0, tr, -.1, .2, bevel=.03)
        for j in range(2):
            q0 = a0 + .18 + j * (st - .36) / 2
            q1 = q0 + (st - .36) / 2 - .01
            pane = box(q0 + .14, 1.05, q1 - .14, tr - .22)
            s.extrude("bronze", g, box(q0, .02, q1, tr).difference(pane), -.06, .02, bevel=.01)
            s.face("glass", g, pane, -.02)
            s.block("bronze", g, q0 + .15, q1 - .15, .22, .88, .0, .06, bevel=.02)
            e0 = q1 - .07 if j == 0 else q0 + .07
            s.tube("brass", [g.at(e0, 1.0, .1), g.at(e0, 1.25, .13), g.at(e0, 1.5, .1)], .02, sides=6)


def crest(s, f, u0, u1, d, zz, a, b, ends=True) -> None:
    """Cornice with a deep overhang, dentils below it, running round a projecting block (or straight between two)."""
    prof = [(0, 0), (.05, .03), (.05, .16), (.16, .2), (.16, .36), (.24, .42), (.74, .5), (.8, .54), (.8, .76), (.9, .86), (.94, .93), (0, 1)]
    pl = [f.at(u0, 0, 0)[:2], f.at(u0, 0, d)[:2], f.at(u1, 0, d)[:2], f.at(u1, 0, 0)[:2]] if ends else [f.at(u0, 0, d)[:2], f.at(u1, 0, d)[:2]]
    s.moulding("stone", pl, [(o, zz + a + (b - a) * t) for o, t in prof], closed=False)
    s.quad_facing("stone", f.at((u0 + u1) / 2, b + 9, 0), f.at(u0, b, d), f.at(u0, b, 0), f.at(u1, b, 0), f.at(u1, b, d))
    z0, z1 = a + (b - a) * .22, a + (b - a) * .35
    for u in np.arange(u0 + .08, u1, .2):
        s.block("stone", f, u - .05, u + .05, z0, z1, d + .1, d + .26)
    if ends:
        for sg, u in ((-1, u0), (1, u1)):
            g = Frame(f.at(u, 0, 0), sg * -f.n if sg > 0 else f.n, sg * f.u)
            for v in np.arange(.1, d, .2):
                v = -v if sg > 0 else v
                s.block("stone", g, v - .05, v + .05, z0, z1, .1, .26)

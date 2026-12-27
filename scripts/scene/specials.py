"""Parts that belong to one or two buildings: recessed galleries, oriels, tile roofs, gables, turrets, portals."""
import itertools

import numpy as np
from call_building import column, tangent
from fronts import opening, panes, trims
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

from chronos.solid import arch, frame, ground, polygons, ring


def _cut(k, of, shape) -> None:
    k.spec["faces"][of].setdefault("cut", []).append(shape)


def recess(k, of, u, z, depth=1.5, mat="plaster", windows=(), columns=(), r=.2, col="stone", part="front", wall=.34, flutes=0) -> None:
    """A gallery set back behind the wall, with openings in its back wall and columns along its front."""
    s, (f, _) = k.s, k.faces[of]
    s.part = part
    (u0, u1), (z0, z1) = u, z
    bk = f.shift(d=-depth)
    holes = [opening(q.get("shape", "rect"), c, q["w"], *q["z"]) for q in windows for c in q["at"]]
    s.extrude(mat, bk, box(u0, z0, u1, z1).difference(unary_union(holes)) if holes else box(u0, z0, u1, z1), -.2, 0)
    for p in holes:
        panes(k, bk, p, .15)
    mid = f.at((u0 + u1) / 2, (z0 + z1) / 2, -(depth + wall) / 2)
    for a, b in (((u0, z0), (u0, z1)), ((u1, z0), (u1, z1)), ((u0, z0), (u1, z0)), ((u0, z1), (u1, z1))):
        s.quad_facing(mat, mid, f.at(*a, -wall), f.at(*b, -wall), f.at(*b, -depth), f.at(*a, -depth))
    for c in columns:
        p = f.at(c, 0, -r * 1.35)
        column(s, col, p[0], p[1], k.z0 + z0, k.z0 + z1, r, flutes=flutes)


def cartouche(k, of, at, z, rx=.5, ry=.6, mat="plaster", part="ornament") -> None:
    """Oval window in a frame of scrolls and leaves. Size and place are measured; the carving is simplified."""
    s, (f, _) = k.s, k.faces[of]
    ax = [f.u, [0, 0, 1], f.n]
    for u in at:
        s.part = part
        t = np.linspace(0, 2 * np.pi, 25)[:-1]
        s.face("glass", f, Polygon([(u + rx * np.cos(a), z + ry * np.sin(a)) for a in t]), .03)
        s.torus(mat, f, u, z, rx * 1.12, ry * 1.12, .12, .05, seg=20, sides=6)
        s.torus(mat, f, u, z, rx * 1.55, ry * 1.5, .10, .02, seg=20, sides=6)
        for sg in (-1, 1):
            for dz, w, h in ((-1.25, .34, .22), (-.55, .2, .42), (.45, .2, .42), (1.2, .32, .24), (1.65, .18, .3)):
                s.ellipsoid(mat, f.at(u + sg * rx * (1.75 - .35 * abs(dz)), z + dz * ry, .05), (w, h, .17), axes=ax, seg=8, rows=6)
            s.torus(mat, f, u + sg * rx * 1.35, z - ry * 1.75, .2, .2, .08, .08, seg=12, sides=6)
        s.ellipsoid(mat, f.at(u, z + ry * 1.75, .1), (.3, .34, .2), axes=ax, seg=10, rows=6)
        s.block(mat, f, u - rx * 2.1, u + rx * 2.1, z - ry * 2.25, z - ry * 2.0, 0, .3)


def skirt(k, profile, mat, of=None, part="roof", top="roof") -> None:
    """A sloping roof that follows the walls: profile is [(outwards, height), ...] from the eaves up."""
    s = k.s
    s.part = part
    c = np.array(k.spec["plan"], float)
    n = len(c)
    e = np.roll(c, -1, 0) - c
    L = np.linalg.norm(e, axis=1)
    e /= L[:, None]
    nrm = np.c_[e[:, 1], -e[:, 0]]
    m = nrm + np.roll(nrm, 1, 0)
    m /= np.maximum((m * nrm).sum(1, keepdims=True), .2)
    pr = np.array(profile, float)
    v = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pr, axis=0), axis=1))]
    for i in range(n):
        j = (i + 1) % n
        for (o0, z0), (o1, z1), v0, v1 in zip(pr[:-1], pr[1:], v[:-1], v[1:], strict=True):
            q = [np.r_[c[a] + m[a] * o, z + k.z0] for a, o, z in ((i, o0, z0), (j, o0, z0), (j, o1, z1), (i, o1, z1))]
            u = [float((p[:2] - c[i]) @ e[i]) for p in q]
            s.quad(mat, *q, uv=np.c_[u, [v0, v0, v1, v1]])
    if top:
        s.face(top, ground(k.z0), Polygon(c + m * pr[-1, 0]), pr[-1, 1])


def gable(k, of, u, w, z0, shoulder, neck, top, mat, windows=(), roundel=None, back=3.0, part="roof", out=.05, finial=True) -> None:
    """A stone dormer: straight below the shoulder, curving in to a narrow neck, with a half-round crown."""
    s, (f, _) = k.s, k.faces[of]
    s.part = part
    nw, zn = neck
    t = np.linspace(0, 1, 8)
    side = [(w / 2 - (w / 2 - nw / 2) * (1 - (1 - q) ** 1.7), shoulder + (zn - shoulder) * q) for q in t]
    a = np.linspace(0, np.pi, 11)
    crown = [(nw / 2 * 1.12 * np.cos(q), zn + (top - zn) * np.sin(q)) for q in a]
    right = [(u + x, z) for x, z in side]
    p = Polygon([(u - w / 2, z0), (u + w / 2, z0), *right, *[(u + x, z) for x, z in crown], *[(2 * u - x, z) for x, z in right[::-1]]])
    holes = [opening(q.get("shape", "rect"), u + c, q["w"], *q["z"]) for q in windows for c in q["at"]]
    if roundel:
        zc, r = roundel
        holes.append(Polygon([(u + r * np.cos(q), zc + r * np.sin(q)) for q in np.linspace(0, 2 * np.pi, 21)[:-1]]))
    g = f.shift(d=out)
    s.extrude(mat, g, p.difference(unary_union(holes)) if holes else p, -back, 0)
    for h in holes[:len(holes) - bool(roundel)]:
        panes(k, g, h, .28)
    if roundel:
        s.face("glass", g, holes[-1], -.2)
        s.torus(mat, g, u, roundel[0], roundel[1] * 1.12, roundel[1] * 1.12, .09, .02, seg=20, sides=6)
    rim = np.array([*right, *[(u + x, z) for x, z in crown], *[(2 * u - x, z) for x, z in right[::-1]]])
    s.tube(mat, [g.at(a, b, .02) for a, b in rim], min(.13, .03 * w), sides=6)
    for sg in (-1, 1):
        r = min(.3, .055 * w)
        s.torus(mat, g, u + sg * (w / 2 - r * .3), shoulder - r * .3, r, r, r * .45, .03, seg=14, sides=6)
    if finial:
        post(k, *g.at(u, 0, -.4)[:2], top, 1.5, mat)


def post(k, x, y, z, h, mat="copper") -> None:
    """Turned finial."""
    q = k.z0 + z
    k.s.lathe(mat, (x, y), [(.16, q - .3), (.16, q), (.09, q + .1 * h), (.2, q + .28 * h), (.07, q + .45 * h), (.12, q + .55 * h), (.03, q + .7 * h), (0, q + h)], seg=8)


def cresting(k, z, inset, h=.8, mat="copper") -> None:
    """Pierced ridge railing round the flat top of a mansard."""
    s = k.s
    s.part, cell, s.cell = "roof", s.cell, 0
    p = Polygon(k.spec["plan"]).buffer(-inset, join_style="mitre")
    c = np.array(p.exterior.coords)
    c = c[::-1] if not p.exterior.is_ccw else c
    for a, b in itertools.pairwise(c):
        f, w = k._face(a, b)
        s.block(mat, f, 0, w, z, z + .1, -.1, 0)
        s.block(mat, f, 0, w, z + h - .08, z + h, -.1, 0)
        for i in range(int(w / .5)):
            u = (i + .5) * w / int(w / .5)
            s.torus(mat, f, u, z + h / 2, .2, h * .4, .035, -.05, seg=10, sides=4)
        post(k, *a, z + h, 1.6, mat)
    s.cell = cell


def arcade(k, of, at, w, z0, crown, floors, lights=2, mat=None, depth=.55, inner=None, part="front") -> None:
    """A tall round-headed recess holding one group of windows per floor, as on the Chronicle Building."""
    s = k.s
    mat = mat or k.spec["wall"]
    for u in at:
        _cut(k, of, arch(u, w, z0, crown, 16))
    k.later = [*getattr(k, "later", []), (of, at, w, z0, crown, floors, lights, mat, inner or mat, depth, part)]
    del s


def finish_arcades(k) -> None:
    s = k.s
    for of, at, w, z0, crown, floors, lights, mat, inner, depth, part in getattr(k, "later", []):
        f, _ = k.faces[of]
        for u in at:
            s.part = part
            shape = arch(u, w, z0, crown, 16)
            in1 = arch(u, w - .56, z0, crown - .28, 16)
            s.extrude(mat, f, shape.difference(in1), -depth, -.2)                      # second, smaller step of the arch
            lw = (w - .56 - .22 * (lights - 1)) / lights
            wins = []
            for a, b in floors:
                for i in range(lights):
                    c = u - (w - .56) / 2 + lw / 2 + i * (lw + .22)
                    p = box(c - lw / 2 + .04, a, c + lw / 2 - .04, b).intersection(in1.buffer(-.04))
                    wins += [q for q in polygons(p) if q.area > .2]
            bk = f.shift(d=-depth + .1)
            s.extrude(inner, bk, in1.difference(unary_union(wins)), -.3, 0)
            for p in wins:
                panes(k, bk, p, .2)
            cell, s.cell = s.cell, 0
            for a, _b in floors[1:]:
                s.block(inner, bk, u - w / 2 + .3, u + w / 2 - .3, a - .18, a - .02, 0, .12)
            s.extrude(mat, f, ring(arch(u, w, z0, crown, 16), .2).intersection(box(u - w, crown - w / 2, u + w, crown + 1)), 0, .07)
            s.cell = cell


def bay(k, of, at, w, out, z, floors, front=.5, mat=None, part="front", band=.12, win=(.74, .5), shape="rect", trim=None, foot=True, cap=.5) -> None:
    """Three-sided bay window running up several floors."""
    s, (f, _) = k.s, k.faces[of]
    mat = mat or k.spec["wall"]
    trim = trim or k.spec.get("trim", mat)
    z0, z1 = z
    for u in at:
        q = [f.at(u + a, 0, d)[:2] for a, d in ((-w / 2, 0), (-w * front / 2, out), (w * front / 2, out), (w / 2, 0))]
        s.part = part
        for i in range(3):
            g, gw = k._face(q[i], q[i + 1])
            ww = gw * win[i % 2 == 0]
            holes = [opening(shape, gw / 2, ww, a, b) for a, b in floors]
            s.extrude(mat, g, box(0, z0, gw, z1).difference(unary_union(holes)), -.2, 0)
            for p in holes:
                panes(k, g, p, .13)
        plan = [f.at(u - w / 2, 0, 0)[:2], *q[1:3], f.at(u + w / 2, 0, 0)[:2]]
        cell, s.cell = s.cell, 0
        for a, b in floors:
            for zz, h, o in ((a, .12, band), (b + .22, .14, band * 1.2)):
                s.moulding(trim, plan, [(0, k.z0 + zz - h), (o, k.z0 + zz - h * .7), (o, k.z0 + zz), (0, k.z0 + zz)], closed=False)
        if foot:
            s.moulding(trim, plan, [(-out * .7, k.z0 + z0 - .7), (-.1, k.z0 + z0 - .15), (band * 1.4, k.z0 + z0 - .1), (band * 1.4, k.z0 + z0 + .1), (0, k.z0 + z0 + .15)], closed=False)
        if cap:
            s.moulding(trim, plan, [(0, k.z0 + z1 - cap), (band, k.z0 + z1 - cap * .8), (band * 2.6, k.z0 + z1 - cap * .4), (band * 2.6, k.z0 + z1), (0, k.z0 + z1)], closed=False)
        s.face("roof", ground(k.z0), Polygon(plan[::1]).buffer(0), z1)
        s.cell = cell


def voussoirs(k, of, at, w, z, crown, mat, size=(.62, .95), n=11, out=.13, part="front") -> None:
    """Heavy wedge blocks round an arch, alternately long and short, with a carved keystone."""
    s, (f, _) = k.s, k.faces[of]
    s.part, cell, s.cell = part, s.cell, 0
    r = w / 2
    zc = crown - r
    for u in at:
        for i in range(n):
            a0, a1 = np.pi * i / n + .02, np.pi * (i + 1) / n - .02
            L = r + size[i % 2]
            t = np.linspace(a0, a1, 4)
            p = Polygon([*[(u + r * np.cos(a), zc + r * np.sin(a)) for a in t], *[(u + L * np.cos(a), zc + L * np.sin(a)) for a in t[::-1]]])
            s.extrude(mat, f, p, 0, out * (1.6 if i == n // 2 else 1), bevel=.02)
        for q, rr in ((.25, .26), (.62, .2), (-.02, .16)):
            s.ellipsoid(mat, f.at(u, crown + q, .3), (rr, rr * 1.1, .16), axes=[f.u, [0, 0, 1], f.n], seg=8, rows=6)
    s.cell = cell


def portal(k, of, u, w, z, mat="granite", part="entrance", name=None) -> None:
    """Bank doorway: two piers with scrolled brackets, an entablature and a broken pediment."""
    s, (f, _) = k.s, k.faces[of]
    s.part, cell, s.cell = part, s.cell, .8
    g, (z0, z1, z2) = k.floor(f, u), z
    for sg in (-1, 1):
        c = u + sg * (w / 2 + .3)
        s.block(mat, f, c - .34, c + .34, g - .5, z0, 0, .42, bevel=.03)
        s.block(mat, f, c - .24, c + .24, z0 - .9, z0, .42, .78, bevel=.04)
        s.torus(mat, f, c, z0 - .75, .14, .2, .08, .74, seg=12, sides=6)
    s.block(mat, f, u - w / 2 - .7, u + w / 2 + .7, z0, z1, 0, .5, bevel=.03)
    s.block(mat, f, u - w / 2 - .85, u + w / 2 + .85, z1, z1 + .22, 0, .85, bevel=.03)
    for sg in (-1, 1):
        a = u + sg * (w / 2 + .85)
        b = u + sg * .55
        s.extrude(mat, f, Polygon([(a, z1 + .22), (b, z2 - .25), (b, z2), (a, z1 + .5)][::sg]), 0, .8, bevel=.03)
    s.ellipsoid(mat, f.at(u, z1 + .75, .35), (.55, .6, .25), axes=[f.u, [0, 0, 1], f.n], seg=14, rows=8)
    q = f.shift(d=-1.1)
    s.part = "doorway"
    s.block("bronze", q, u - w / 2, u + w / 2, g, z0, -.1, 0)
    for sg in (-1, 1):
        s.face("glass", q, box(*sorted((u + sg * .1, u + sg * (w / 2 - .15)))[:1], g + .8, sorted((u + sg * .1, u + sg * (w / 2 - .15)))[1], z0 - .5), .01)
        s.quad_facing(mat, f.at(u, g + 1.5, -.7), f.at(u + sg * w / 2, g - .3, -.34), f.at(u + sg * w / 2, g - .3, -1.1), f.at(u + sg * w / 2, z0, -1.1), f.at(u + sg * w / 2, z0, -.34))
    s.quad_facing("marble", f.at(u, g + 1, -.5), f.at(u - w / 2, g + .02, 0), f.at(u + w / 2, g + .02, 0), f.at(u + w / 2, g + .02, -1.1), f.at(u - w / 2, g + .02, -1.1))
    s.quad_facing(mat, f.at(u, g + 1, -.5), f.at(u - w / 2, z0, -.34), f.at(u + w / 2, z0, -.34), f.at(u + w / 2, z0, -1.1), f.at(u - w / 2, z0, -1.1))
    if name:
        from call_building import lettering
        s.part, s.cell = "signs", 0
        s.extrude("bronze", f, lettering(name, u, z0 + (z1 - z0) * .3, (z1 - z0) * .4, w * .95), .5, .53)
    s.cell = cell


def capitals(k, of, at, w, z, mat="sandstone", part="ornament", out=.2) -> None:
    """Leafy capitals on flat pilasters."""
    s, (f, _) = k.s, k.faces[of]
    s.part, cell, s.cell = part, s.cell, 0
    a, b = z
    h = b - a
    ax = [f.u, [0, 0, 1], f.n]
    for u in at:
        s.block(mat, f, u - w / 2 - .06, u + w / 2 + .06, a - .12, a, 0, out + .06)
        s.block(mat, f, u - w / 2 - .16, u + w / 2 + .16, b - .16 * h, b, 0, out + .22)
        n = max(3, round(w / .34))
        for row, (zz, hh) in enumerate(((a + .22 * h, .26 * h), (a + .48 * h, .26 * h))):
            for i in range(n - row):
                c = u - w / 2 + (i + .5 + .5 * row) * w / n
                s.ellipsoid(mat, f.at(c, zz, out + .05 + .05 * row), (.45 * w / n, hh, .13), axes=ax, seg=6, rows=5)
        for sg in (-1, 1):
            s.torus(mat, f, u + sg * w * .46, b - .3 * h, .13 * h, .13 * h, .05 * h, out + .1, seg=10, sides=5)
    s.cell = cell


def colonnettes(k, of, at, z, r=.14, d=.12, mat="sandstone", part="front") -> None:
    f, _ = k.faces[of]
    k.s.part = part
    for u in at:
        p = f.at(u, 0, d)
        column(k.s, mat, p[0], p[1], k.z0 + z[0], k.z0 + z[1], r)


def turret(k, x, y, r, z, dome, mat, roof="copper", windows=(), part="roof") -> None:
    """Round corner turret with arched lights and a ribbed bell dome."""
    s = k.s
    s.part = part
    Z = lambda q: k.z0 + q
    z0, z1 = z
    s.lathe(mat, (x, y), [(r * .55, Z(z0 - 1.0)), (r, Z(z0 - .1)), (r + .12, Z(z0)), (r + .12, Z(z0 + .15)), (r, Z(z0 + .2)), (r, Z(z1 - .5)), (r + .15, Z(z1 - .4)), (r + .32, Z(z1 - .15)), (r + .32, Z(z1)), (r * .9, Z(z1 + .05))], seg=24)
    for a, b in windows:
        for i in range(8):
            g = tangent(x, y, r + .015, i * np.pi / 4)
            p = arch(0, r * .46, Z(a), Z(b), 8)
            s.face("glass", g, p, 0)
            s.extrude(mat, g, ring(p, .09), -.05, .07)
            s.block(mat, g, -r * .32, r * .32, Z(a) - .1, Z(a), -.05, .12)
    h = dome
    pr = [(r * .98, 0), (r * 1.04, .08), (r * .98, .22), (r * .8, .38), (r * .56, .52), (r * .34, .64), (r * .17, .74), (r * .09, .82), (r * .14, .86), (r * .05, .9), (0, 1)]
    s.lathe(roof, (x, y), [(q, Z(z1) + h * t) for q, t in pr], seg=24)
    for i in range(12):
        a = i * np.pi / 6
        s.tube(roof, [(x + (q + .02) * np.cos(a), y + (q + .02) * np.sin(a), Z(z1) + h * t) for q, t in pr[:8]], .035, sides=4)


def round_tower(k, x, y, r, z, floors, mat, roof="slate", dome=5.0, lantern=3.0, columns=12, part="front") -> None:
    """Round corner of several floors: columns between tall windows, a cornice at each floor, a swelling dome and a small lantern on top."""
    s = k.s
    s.part, cell, s.cell = part, s.cell, 0
    trim = k.spec.get("trim", mat)
    Z = lambda q: k.z0 + q
    z0, z1 = z
    s.lathe(mat, (x, y), [(r * .82, Z(z0)), (r * .9, Z(z0 + .05)), (r * .9, Z(z1))], seg=36)
    for a, b in floors:
        s.lathe(trim, (x, y), [(r * .9, Z(a - .75)), (r + .1, Z(a - .7)), (r + .1, Z(a - .2)), (r + .02, Z(a - .15)), (r * .9, Z(a - .1))], seg=36)
        s.lathe(trim, (x, y), [(r * .9, Z(b + .2)), (r + .06, Z(b + .25)), (r + .06, Z(b + .5)), (r + .35, Z(b + .72)), (r + .35, Z(b + .85)), (r * .9, Z(b + .95))], seg=36)
        for i in range(columns):
            t = 2 * np.pi * i / columns
            c = (x + (r - .06) * np.cos(t), y + (r - .06) * np.sin(t))
            s.lathe(trim, c, [(.2, Z(a - .12)), (.2, Z(a + .05)), (.13, Z(a + .1)), (.115, Z(b - .1)), (.19, Z(b + .12)), (.19, Z(b + .22))], seg=8)
            g = tangent(x, y, r * .9 + .02, t + np.pi / columns)
            w = 2 * np.pi * r * .9 / columns * .66
            p = arch(0, w, Z(a), Z(b), 8)
            s.face("glass", g, p, 0)
            s.extrude("woodwork", g, p.difference(p.buffer(-.05)), -.02, .03)
            s.block("woodwork", g, -w / 2, w / 2, Z((a + b) / 2) - .03, Z((a + b) / 2) + .03, -.02, .03)
    s.part = "roof"
    h = dome
    pr = [(r * .5, -.01), (r + .5, 0), (r + .5, .04), (r * .98, .08), (r * .95, .26), (r * 1.12, .3), (r * 1.12, .33), (r * .93, .36), (r * .86, .5), (r * .7, .68), (r * .5, .84), (r * .36, .96), (r * .4, 1), (r * .3, 1.02)]
    s.lathe(roof, (x, y), [(q, Z(z1) + h * t) for q, t in pr], seg=28)
    for i in range(8):                                                       # round windows in the dome, and its ribs
        t = i * np.pi / 4
        g = tangent(x, y, r * .97, t)
        s.torus(trim, g, 0, Z(z1) + h * .17, r * .2, r * .2, .06, .02, seg=16, sides=5)
        s.face("glass", g, Polygon([(r * .2 * np.cos(q), Z(z1) + h * .17 + r * .2 * np.sin(q)) for q in np.linspace(0, 2 * np.pi, 17)[:-1]]), .015)
        s.tube(trim, [(x + (q + .03) * np.cos(t + .39), y + (q + .03) * np.sin(t + .39), Z(z1) + h * v) for q, v in pr[7:13]], .06, sides=5)
    top, q = Z(z1) + h, r * .3
    s.lathe(trim, (x, y), [(q, top), (q * .8, top + .1), (q * .8, top + lantern * .4), (q * 1.25, top + lantern * .44), (q * 1.25, top + lantern * .48), (q * .7, top + lantern * .55), (q * .3, top + lantern * .75), (.05, top + lantern * .8), (.05, top + lantern), (0, top + lantern)], seg=12)
    s.cell = cell


def dormers(k, of, at, w, z, h, back=1.6, mat=None, part="roof") -> None:
    """Small windows with pointed caps standing in a steep roof."""
    s, (f, _) = k.s, k.faces[of]
    s.part, cell, s.cell = part, s.cell, 0
    m = mat or k.spec.get("trim", k.spec["wall"])
    for u in at:
        p = Polygon([(u - w / 2, z), (u + w / 2, z), (u + w / 2, z + h * .66), (u, z + h), (u - w / 2, z + h * .66)])
        o = arch(u, w * .5, z + .35, z + h * .62, 8)
        s.extrude(m, f.shift(d=-.2), p.difference(o), -back, 0)
        s.face("glass", f.shift(d=-.2), o, -.12)
        s.extrude(m, f.shift(d=-.2), Polygon([(u - w * .62, z + h * .62), (u, z + h * .98), (u + w * .62, z + h * .62), (u + w * .62, z + h * .7), (u, z + h * 1.08), (u - w * .62, z + h * .7)]), -back, .14)
        post(k, *f.at(u, 0, -.25)[:2], z + h * 1.02, .8, m)
    s.cell = cell


def shed(k, x, y, deck, wall, posts, part="shed") -> None:
    """Covered way over the pavement in front of the unfinished Monadnock: posts, planked deck, boarded parapet, braces."""
    s = k.s
    s.part, cell, s.cell = part, s.cell, 1.2
    (x0, x1), (y0, y1) = x, y                                              # y0 is at the wall, y1 at the kerb
    s.block("timber", frame([x1, y1, k.z0], [-1, 0, 0], [0, 1, 0]), 0, x1 - x0, deck, deck + .22, y0 - y1, 0)
    n = 6
    for f, L in ((frame([x1, y1, k.z0], [-1, 0, 0], [0, 1, 0]), x1 - x0), (frame([x0, y1, k.z0], [0, -1, 0], [-1, 0, 0]), y1 - y0), (frame([x1, y0, k.z0], [0, 1, 0], [1, 0, 0]), y1 - y0)):
        for i in range(n):
            a = deck + .22 + (wall - deck - .22) * i / n
            s.block("plank", f, 0, L, a + .01, a + (wall - deck - .22) / n - .01, -.05, .03 * (i % 2))
        s.quad("plank", f.at(L, deck + .2, -.05), f.at(0, deck + .2, -.05), f.at(0, wall, -.05), f.at(L, wall, -.05))
    s.cell = 0
    for i in range(posts):
        px = x0 + .15 + (x1 - x0 - .3) * i / (posts - 1)
        for py in (y1 - .15, y0 + .5):
            g = frame([px, py, k.z0], [-1, 0, 0], [0, 1, 0])
            lo = float(k.gz(px)) + .17 - k.z0
            s.block("plank", g, -.13, .13, lo - .2, deck, -.13, .13, closed=True)
            if py > y0 + 1 and i < posts - 1:                               # slanting braces up to the deck
                s.tube("plank", [(px - .1, py, k.z0 + deck - 1.5), (px + 1.5, py, k.z0 + deck)], .07, sides=4)
    yy = [y1 - .15, y1 - 2.2]
    s.tube("plank", [(x0 + .1, yy[0], k.z0 + 1.6), (x0 + .1, yy[1], k.z0 + deck)], .09, sides=4)
    s.tube("plank", [(x0 + .1, y0 + .5, k.z0 + 1.6), (x0 + .1, y0 + 2.6, k.z0 + deck)], .09, sides=4)
    s.part = part
    for _ in range(26):                                                     # building materials stacked on the deck
        c = np.array([k.rng.uniform(x0 + 1, x1 - 2), k.rng.uniform(y0 + .5, y1 - .6)])
        L, a = k.rng.uniform(1.5, 4), k.rng.uniform(-.25, .25)
        z = k.z0 + deck + .3 + k.rng.uniform(0, 1.9)
        d = np.array([np.cos(a), np.sin(a), 0]) * L / 2
        s.tube(k.rng.choice(["plank", "timber", "canvas"]), [np.r_[c, z] - d, np.r_[c, z + .15] + d], k.rng.uniform(.06, .16), sides=4)
    s.cell = cell


def far_poles(s, gz, places) -> None:
    """Telegraph poles with cross-arms, as on Third Street in 1902."""
    for x, y, h in places:
        z = float(gz(x)) + .17
        s.tube("timber", [(x, y, z - .3), (x, y, z + h)], [.17, .11], sides=8)
        for i in range(5):
            f = frame([x, y, z], [1, 0, 0], [0, -1, 0])
            s.block("timber", f, -1.2, 1.2, z * 0 + h - .5 - i * .62, h - .39 - i * .62, .1, .2)
            for u in (-1.1, -.75, -.4, .4, .75, 1.1):
                s.lathe("insulator", f.at(u, 0, .15)[:2], [(.035, z + h - .39 - i * .62), (.045, z + h - .3 - i * .62), (0, z + h - .24 - i * .62)], seg=6)


def flag(k, x, y, z, h, part="roof") -> None:
    k.s.part = part
    k.s.tube("pole", [(x, y, k.z0 + z - .5), (x, y, k.z0 + z + h * .5), (x, y, k.z0 + z + h)], [.1, .08, .045], sides=8)
    k.s.ellipsoid("gilt", (x, y, k.z0 + z + h), (.12, .12, .12), seg=8, rows=6)


def stack(k, x, y, z, r, h, part="roof") -> None:
    """Round iron boiler chimney."""
    k.s.part = part
    q = k.z0 + z
    k.s.lathe("brick_common", (x, y), [(r * 1.5, q - .2), (r * 1.5, q + 1.4), (r, q + 1.5), (r * .96, q + h - .5), (r * 1.12, q + h - .4), (r * 1.12, q + h), (r * .8, q + h), (r * .8, q + h - 1)], seg=20)


def roof_sign(k, a, b, z, h, text, part="signs") -> None:
    """Letters on an open iron frame above the roof."""
    s = k.s
    f, w = k._face(a, b)
    s.part, cell, s.cell = part, s.cell, 0
    from call_building import lettering
    for i, t in enumerate(text):
        hh = h / len(text)
        for sg, g in ((1, f), (-1, k._face(b, a)[0])):
            if sg > 0:
                s.extrude("paint_white", g, lettering(t, w / 2, z + h - (i + 1) * hh + .15, hh * .72, w * .96), -.03, .03)
            for c in np.linspace(0, w, 6):
                s.tube("iron", [g.at(c, z - 1.4, 0), g.at(c, z + h, 0)], .03, sides=4)
    for i in range(len(text) + 1):
        s.tube("iron", [f.at(0, z + i * h / len(text), 0), f.at(w, z + i * h / len(text), 0)], .03, sides=4)
    s.cell = cell


def pierced(k, of, u, w, z, n, mat, out=.25, part="ornament") -> None:
    """Row of small arched holes in a parapet."""
    s, (f, _) = k.s, k.faces[of]
    s.part, cell, s.cell = part, s.cell, 0
    a, b = z
    holes = [arch(u - w / 2 + (i + .5) * w / n, w / n * .62, a + .12 * (b - a), b - .2 * (b - a), 6) for i in range(n)]
    s.extrude(mat, f, box(u - w / 2, a, u + w / 2, b).difference(unary_union(holes)), out - .15, out)
    s.cell = cell


def balusters(k, of, z, step=.32, posts=8, mat=None, inset=0.0, part="front") -> None:
    """Balustrade with square posts; the small balusters are plain squares, seen only from far below."""
    s = k.s
    mat = mat or k.spec.get("trim", k.spec["wall"])
    for name in of if isinstance(of, list) else [of]:
        f, w = k.faces[name]
        s.part, cell, s.cell = part, s.cell, 0
        a, b = z
        s.block(mat, f, 0, w, a, a + .18, -.35, 0)
        s.block(mat, f, 0, w, b - .18, b, -.4, .05)
        n = max(1, round(w / posts)) if w > posts / 2 else 1
        for i in range(n + 1):
            u = min(max(i * w / n, .22), w - .22)
            s.block(mat, f, u - .22, u + .22, a + .18, b - .18, -.33, 0)
        for i in range(int(w / step)):
            u = (i + .5) * w / int(w / step)
            s.block(mat, f, u - .06, u + .06, a + .18, b - .18, -.22, -.1)
        s.cell = cell


def doors(k, of, at, w, h, mat="woodwork", part="shopfronts") -> None:
    s, (f, _) = k.s, k.faces[of]
    s.part, cell, s.cell = part, s.cell, 0
    for u in at:
        g = k.floor(f, u)
        s.block(mat, f, u - w / 2, u + w / 2, g, g + h, 0, .05)
        for sg in (-1, 1):
            s.block(mat, f, u + sg * w / 4 - w * .17, u + sg * w / 4 + w * .17, g + .3, g + h - .3, .05, .09)
    s.cell = cell


def ball(k, of, u, z, r, part="ornament", mat=None) -> None:
    """Round ornament on a parapet, on a short neck."""
    f, _ = k.faces[of]
    c = f.at(u, z, -.3)
    k.s.part = part
    m = mat or k.spec.get("trim", k.spec["wall"])
    k.s.lathe(m, c[:2], [(r * .8, c[2] - .05), (r * .8, c[2] + r * .15), (r * .35, c[2] + r * .3), (r * .35, c[2] + r * .5)], seg=12)
    k.s.ellipsoid(m, (c[0], c[1], c[2] + r * 1.35), (r, r, r), seg=14, rows=9)


def pediments(k, of, at, w, z, h, out, mat=None, part="front") -> None:
    """Small three-cornered caps over windows or bays."""
    s, (f, _) = k.s, k.faces[of]
    s.part, cell, s.cell = part, s.cell, 0
    m = mat or k.spec.get("trim", k.spec["wall"])
    for u in at:
        s.extrude(m, f, Polygon([(u - w / 2, z), (u + w / 2, z), (u + w / 2, z + .18), (u, z + h), (u - w / 2, z + .18)]), 0, out)
        s.extrude(m, f, Polygon([(u - w * .3, z + .2), (u + w * .3, z + .2), (u, z + h * .72)]), out, out + .05)
    s.cell = cell


def pavilion(k, of, u, z, riser, slope, inset, back=12.0, mat="slate", crest=1.1, out=1.0, part="roof") -> None:
    """A raised corner or centre: a wall and cornice standing above the main one, then a steep roof with an iron railing."""
    s, (f, _) = k.s, k.faces[of]
    m = k.spec.get("trim", k.spec["wall"])
    s.part, cell, s.cell = part, s.cell, 1.6
    a, b = u
    s.block(m, f, a, b, z, z + riser, -back, 0)
    g = z + riser
    s.block(m, f, a - out * .5, b + out * .5, g - .75, g - .45, -back - out * .5, out * .55)
    s.block(m, f, a - out, b + out, g - .45, g, -back - out, out)
    lo = [(a - out * .4, -back - out * .4), (b + out * .4, -back - out * .4), (b + out * .4, out * .4), (a - out * .4, out * .4)]
    hi = [(a + inset, -back + inset), (b - inset, -back + inset), (b - inset, -inset), (a + inset, -inset)]
    mid = f.at((a + b) / 2, g, -back / 2)
    top = [f.at(q[0], g + slope, q[1]) for q in hi]
    for i in range(4):
        j = (i + 1) % 4
        p, q = f.at(lo[i][0], g, lo[i][1]), f.at(lo[j][0], g, lo[j][1])
        s.quad_facing(mat, mid + 9 * ((p + q) / 2 - mid), p, q, top[j], top[i])      # facing outwards
    s.quad_facing("roof", mid + np.array([0, 0, 50.0]), *top)
    s.cell = 0
    for i in range(4):
        p, q = top[i], top[(i + 1) % 4]
        n = max(2, int(np.linalg.norm(q - p) / 1.1))
        up = np.array([0, 0, 1.0])
        s.tube("iron", [p + up * crest, q + up * crest], .03, sides=4)
        s.tube("iron", [p + up * crest * .5, q + up * crest * .5], .025, sides=4)
        for t in np.linspace(0, 1, n + 1):
            s.tube("iron", [p + (q - p) * t, p + (q - p) * t + up * (crest + .25)], .022, sides=4)
    s.cell = cell


def horseshoe(k, of, u, z, h, out=.4, part="ornament") -> None:
    """A big horseshoe hung out over a door."""
    f, _ = k.faces[of]
    t = np.linspace(-.72 * np.pi, .72 * np.pi, 25)
    a = lambda r: [(u + r * .42 * h * np.sin(q), z + h * .52 + r * .48 * h * np.cos(q)) for q in t]
    k.s.part = part
    k.s.extrude("paint_white", f, Polygon(a(1.0) + a(.62)[::-1]), out, out + .08)
    for sg in (-1, 1):
        k.s.tube("iron", [f.at(u + sg * .2, z + h * .9, 0), f.at(u + sg * .2, z + h * .9, out)], .02, sides=4)


__all__ = ["trims"]


def fire_escape(k, of, u, z, pitch, n, out=1.0, part="side") -> None:
    """Iron landings one above another with a railing, joined by steep stairs. The pale band at each floor is on the wall itself."""
    s, (f, _) = k.s, k.faces[of]
    s.part, cell, s.cell = part, s.cell, 0
    a, b = u
    for i in range(n):
        g = z + i * pitch
        s.block("sandstone", f, a, b, g - .3, g, -.05, .1)
        s.block("iron", f, a + .3, b - .6, g - .04, g + .02, .1, out)
        rail = [(a + .3, .1), (a + .3, out), (b - .6, out), (b - .6, .1)]
        for h in (.5, 1.0):
            s.tube("iron", [f.at(q, g + h, d) for q, d in rail], .02, sides=4)
        for q in np.linspace(a + .3, b - .6, 9):
            s.tube("iron", [f.at(q, g, out), f.at(q, g + 1.0, out)], .015, sides=4)
        if i:
            for d in (out - .55, out - .08):
                s.tube("iron", [f.at(a + .8, g, d), f.at(a + 3.6, g - pitch, d)], .035, sides=4)
            for t in np.linspace(.06, .94, 12):
                s.tube("iron", [f.at(a + .8 + 2.8 * t, g - pitch * t, out - .55), f.at(a + .8 + 2.8 * t, g - pitch * t, out - .08)], .02, sides=4)
    s.cell = cell

"""Road, tracks, kerbs, pavements, posts, and plain stand-ins for buildings not yet modelled."""
import numpy as np
from shapely.geometry import LineString, Polygon, box
from shapely.ops import unary_union

from chronos.solid import Solid, frame, ground, polygons

X0, X1 = -170.0, 215.0


def build(st: dict, table: list, provenance: dict, gz, call_y: float) -> tuple[Solid, dict]:
    s, g = Solid(), ground()
    half, ky, k = st["width_m"] / 2, st["kerb_y"], .17
    third = st["third_street"]
    a, b, ins = third["west_line"], third["east_line"], third["kerb_inset"]
    # pavements: long strips with a rounded corner at Third, and the open gore at Geary and Kearny
    far = 95.0
    corner = lambda q: q.buffer(-2.4).buffer(2.4)
    south = [corner(box(X0 - 9, -half - far, a + ins, -ky)), corner(box(b - ins, -half - far, X1 + 9, -ky))]
    north = [corner(box(X0 - 9, ky, 5.5, half + far)), corner(Polygon([(38, ky), (X1 + 9, ky), (X1 + 9, half + far), (75, half + far), (30, 27.5)]))]
    walks = unary_union([p.intersection(box(X0, -half - far, X1, half + far)) for p in south + north])
    # shallow roadway camber is ignored; the street's slope is applied at the end
    road = box(X0, -half - far, X1, half + far).difference(walks)
    tr = st["tracks"]
    zone = box(X0, -tr["setts_half_width"], X1, tr["setts_half_width"])
    cross = [bezier((-24.3 + o, -half - far), (-24.3 + o, -20), (-24.3 + o, 14), (12 + o * 1.1, 34), (40 + o * 1.15, 110)) for o in (-1.65, 1.65)]
    czone = unary_union([LineString(c).buffer(1.25, cap_style="flat") for c in cross]).intersection(road)
    lines = [(np.array([[X0, y], [X1, y]]), True) for y in tr["centres_y"]] + [(c, False) for c in cross]
    steel, dark = [], []
    for c, slot in lines:
        ln = LineString(c)
        for o in (-tr["gauge_m"] / 2, tr["gauge_m"] / 2):
            sgn = 1 if o > 0 else -1
            steel += [ln.parallel_offset(abs(o), "left" if o > 0 else "right").buffer(.028, cap_style="flat")]
            dark += [ln.parallel_offset(abs(o) - .050, "left" if o > 0 else "right").buffer(.022, cap_style="flat")]
            steel += [ln.parallel_offset(abs(o) - .086, "left" if o > 0 else "right").buffer(.014, cap_style="flat")]
            del sgn
        if slot:
            steel += [ln.parallel_offset(.036, d).buffer(.022, cap_style="flat") for d in ("left", "right")]
            dark += [ln.buffer(.014, cap_style="flat")]
    steel, dark = unary_union(steel).intersection(road), unary_union(dark).intersection(road)
    steel = steel.difference(dark)
    sett = unary_union([zone, czone]).intersection(road).difference(steel).difference(dark)
    s.part = "paving"
    lay(s, g, "setts", sett, 0)
    lay(s, g, "asphalt", road.difference(zone).difference(czone).difference(steel).difference(dark), 0)
    s.part = "tracks"
    lay(s, g, "steel", steel, .004)
    lay(s, g, "dark", dark, -.03)
    s.part = "kerbs"
    inner = walks.buffer(-.18, join_style="mitre")
    edge = walks.difference(inner)
    s.cell = 1.0
    for p in polygons(edge):
        for q in strips(p):
            s.extrude("granite", g, q, -.05, k)
    s.cell = 0.0
    s.part = "paving"
    lay(s, g, "pavement", inner, k)
    for x in np.arange(X0, X1, 1.83):                                       # scored joints in the pavement
        for q in polygons(LineString([(x, -half - far), (x, half + far)]).buffer(.006).intersection(inner).intersection(box(X0, -half, X1, half))):
            s.face("joint", g, q, k + .0015)
    for y in np.r_[np.arange(ky + 1.4, half, 1.83), -np.arange(ky + 1.4, half, 1.83)]:
        for q in polygons(LineString([(X0, y), (X1, y)]).buffer(.006).intersection(inner)):
            for r in strips(q):
                s.face("joint", g, r, k + .0015)
    posts(s, st, k)
    drape(s, gz)
    s.cell = 2.0
    solids = masses(s, table, provenance, gz, half, call_y)
    s.cell = 0.0
    return s, {"pavement": [outline(p) for p in polygons(walks)], "step": k, "solid": solids,
                   "round": [[*q[:2], .24] for q in st["posts"]["poles"]] + [[x, ky + .55, .2] for x in st["posts"]["lamps_x"]] + [[*st["posts"]["clock"], .38]]}


def outline(p) -> dict:
    r = lambda c: [[round(x, 3), round(y, 3)] for x, y in list(c.coords)[:-1]]
    return {"outer": r(p.exterior), "holes": [r(h) for h in p.interiors]}


def bezier(p0, p1, p2, p3, p4, n=90):
    t = np.linspace(0, 1, n)[:, None]
    P = [np.array(p, float) for p in (p0, p1, p2, p3, p4)]
    c = [1, 4, 6, 4, 1]
    return sum(c[i] * (1 - t) ** (4 - i) * t ** i * P[i] for i in range(5))


def strips(p, step=12.0):
    x0, _, x1, _ = p.bounds
    for x in np.arange(np.floor(x0 / step) * step, x1, step):
        yield from polygons(p.intersection(box(x, -999, x + step, 999)))


NEAR = box(-125, -34, 25, 30)                # finer tiles where people will stand


def lay(s, g, mat, shape, z) -> None:
    for s.cell, part in ((1.0, shape.intersection(NEAR)), (5.0, shape.difference(NEAR))):
        for p in polygons(part):
            for q in strips(p):
                s.face(mat, g, q, z)
    s.cell = 0.0


def drape(s: Solid, gz) -> None:
    """Lift everything so far onto the street's slope."""
    for V, _, _, _ in s.data.values():
        for v in V:
            v[:, 2] += gz(v[:, 0])


def posts(s, st, k) -> None:
    ky = st["kerb_y"]
    for x in st["posts"]["lamps_x"]:
        lamp(s, x, ky + .55, k)
    x, y = st["posts"]["clock"]
    clock(s, x, y, k)
    for x, y, top in st["posts"]["poles"]:
        pole(s, x, y, k, top)


def lamp(s, x, y, z) -> None:
    """Slim iron post with a four-sided glass lantern; the film shows the post, its height and a bright lantern."""
    s.part = "posts"
    s.lathe("ironwork", (x, y), [(.17, z), (.17, z + .1), (.135, z + .16), (.13, z + .62), (.085, z + .74), (.09, z + .8), (.06, z + .86), (.048, z + 2.4), (.075, z + 2.46), (.05, z + 2.52),
                                 (.045, z + 2.62), (.12, z + 2.68), (.13, z + 2.71), (0, z + 2.71)], seg=14)
    s.tube("ironwork", [(x - .3, y, z + 2.36), (x, y, z + 2.36), (x + .3, y, z + 2.36)], .016, sides=6)
    o = {"seg": 4, "smooth": False, "start": np.pi / 4}
    b, c = z + 2.72, z + 3.14
    s.lathe("lantern", (x, y), [(.135, b), (.235, c)], **o)
    s.lathe("ironwork", (x, y), [(.27, c), (.27, c + .03), (.12, c + .17), (.12, c + .22), (.06, c + .27), (0, c + .33)], **o)
    s.lathe("ironwork", (x, y), [(.235, c), (.27, c)], **o)
    for i in range(4):
        a = np.pi / 4 + i * np.pi / 2
        s.tube("ironwork", [(x + .137 * np.cos(a), y + .137 * np.sin(a), b), (x + .237 * np.cos(a), y + .237 * np.sin(a), c)], .011, sides=4)


def clock(s, x, y, z) -> None:
    """Two-faced street clock. Size and place from the film; case details are typical of the date."""
    s.part = "posts"
    s.lathe("ironwork", (x, y), [(.36, z), (.36, z + .14), (.27, z + .24), (.25, z + .95), (.3, z + 1.02), (.17, z + 1.12), (.11, z + 1.3), (.095, z + 2.4), (.16, z + 2.5), (.12, z + 2.6), (.13, z + 2.75)], seg=20)
    zc, r = z + 3.15, .5
    g = frame([x, y, 0], [0, -1, 0], [-1, 0, 0])                             # one face looks up the street, one down
    th = np.linspace(0, 2 * np.pi, 41)[:-1]
    disc = lambda q: Polygon([(q * np.cos(t), zc + q * np.sin(t)) for t in th])
    for f in (g, frame([x, y, 0], [0, 1, 0], [1, 0, 0])):
        s.extrude("ironwork", f, disc(r).difference(disc(r - .07)), 0, .17, bevel=.02)
        s.face("dial", f, disc(r - .07), .12)
        for i in range(12):
            a = i * np.pi / 6
            c, q = np.cos(a), np.sin(a)
            n = np.array([-q, c])
            p0, p1 = np.array([c, q]) * .31, np.array([c, q]) * .40
            w = .018 if i % 3 else .028
            s.face("dark", f, Polygon([tuple(p0 + n * w + [0, zc]), tuple(p1 + n * w + [0, zc]), tuple(p1 - n * w + [0, zc]), tuple(p0 - n * w + [0, zc])]).buffer(0), .124)
        for turn, ln, w in ((3 + 10 / 60, .22, .02), (2, .33, .013)):           # ten past three, from the shadows
            a = np.pi / 2 - turn * np.pi / 6
            c, q = np.cos(a), np.sin(a)
            n = np.array([-q, c]) * w
            d = np.array([c, q])
            pts = [-d * .06 + n, d * ln + n * .4, d * ln - n * .4, -d * .06 - n]
            s.face("dark", f, Polygon([(e[0], e[1] + zc) for e in pts]).buffer(0), .128)
    s.lathe("ironwork", (x, y), [(.12, zc + r - .02), (.16, zc + r + .06), (.05, zc + r + .16), (.09, zc + r + .26), (0, zc + r + .4)], seg=14)


def pole(s, x, y, z, top) -> None:
    s.part = "posts"
    s.tube("timber", [(x, y, z), (x, y, z + top * .5), (x, y, z + top)], [.19, .16, .12], sides=14)
    s.lathe("whitewash", (x, y), [(.197, z), (.192, z + 1.5), (.0, z + 1.5)], seg=14)
    s.lathe("ironwork", (x, y), [(.15, z + top), (.16, z + top + .06), (.07, z + top + .12), (.1, z + top + .24), (0, z + top + .36)], seg=12)


def masses(s, table, prov, gz, half, call_y) -> list:
    """Plain boxes at mapped size; deliberately featureless so they cannot be mistaken for finished buildings."""
    s.part = "stand-ins"
    solids = []
    for b in table:
        if b["id"] == "call":
            continue
        a0, a1 = b["station_m"]
        sg = -1 if b["side"] == "south" else 1
        h = next(c["value"] for c in prov[b["id"]]["claims"] if c["attribute"] == "height")
        ring = b.get("plan") or [[a0, 0], [a1, 0], [a1, b["depth_m"]], [a0, b["depth_m"]]]
        p = Polygon([(x, sg * (half + o)) for x, o in ring])
        z = float(gz(np.array((a0 + a1) / 2)))
        s.extrude("standin", ground(z), p.buffer(-.02, join_style="mitre"), -.6, h, bevel=.05)
        solids += [outline(q) for q in polygons(p)]
    # low wooden buildings behind the Call Building along Third, from the 1905 map (2 storeys, 25 ft)
    p = box(-59, call_y - 70 * .3048 - 24, -36.14, call_y - 70 * .3048 - .05)
    s.extrude("standin", ground(float(gz(np.array(-48.0)))), p, -.6, 7.6, bevel=.05)
    return [*solids, outline(p)]

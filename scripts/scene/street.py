"""Road, tracks, kerbs, pavements, lamps, clock and poles."""
import numpy as np
from shapely.geometry import LineString, Polygon, box
from shapely.ops import unary_union

from chronos.solid import Solid, frame, ground, polygons

X0, X1 = -262.0, 215.0


def build(st: dict, gz) -> tuple[Solid, dict]:
    s, g = Solid(), ground()
    half, ky, k = st["width_m"] / 2, st["kerb_y"], .17
    third = st["third_street"]
    a, b, ins = third["west_line"], third["east_line"], third["kerb_inset"]
    # pavements: long strips with a rounded corner at Third, the open gores at Geary and Kearny and at O'Farrell and Grant, and an island
    far = 95.0
    corner = lambda q: q.buffer(-2.4).buffer(2.4)
    south = [corner(box(X0 - 9, -half - far, a + ins, -ky)), corner(box(b - ins, -half - far, X1 + 9, -ky))]
    north = [corner(Polygon([(-131, ky), (5.5, ky), (5.5, half + far), (-82.8, half + far), (-140.7, 28), (-143, 24.5)])),
             corner(Polygon([(-155.5, 30.4), (-99.5, half + far), (-275, half + far)])),                         # O'Farrell Street at Grant Avenue
             corner(Polygon([(X0 - 9, ky), (-166.5, ky), (-165, 15), (-167.5, 23.5), (-274, 98), (X0 - 9, 98)])),       # the Phelan Building's point
             corner(Polygon([(38, ky), (X1 + 9, ky), (X1 + 9, half + far), (75, half + far), (30, 27.5)]))]
    i0, i1, j0, j1 = st["island"]["box"]
    north.append(corner(box(i0, j0, i1, j1)))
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
    return s, {"pavement": [outline(p) for p in polygons(walks)], "step": k, "solid": [],
                   "round": [[*q[:2], .24] for q in st["posts"]["poles"]] + [[x, ky + .55, .2] for x in st["posts"]["lamps_x"]] + [[*q, .26] for q in (st["posts"]["clock"], *st["posts"]["clusters"])] + [[*st["fountain"]["at"], 1.8]] + [[*q, .42] for q in st["island"]["lamps"]] + [[*q[:2], .22] for q in st["posts"]["wire_poles"]]}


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


NEAR = box(-200, -34, 25, 30)                # finer tiles where people will stand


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
    for x, y in st["posts"]["clusters"]:
        cluster(s, x, y, k)
    for x, y in st["island"]["lamps"]:
        globe(s, x, y, k)
    fountain(s, *st["fountain"]["at"], 0.0)
    for x, y, top in st["posts"]["wire_poles"]:
        wires(s, x, y, k, top)
    x, y = st["posts"]["clock"]
    clock(s, x, y, k)
    for x, y, top in st["posts"]["poles"]:
        pole(s, x, y, k, top)


def lamp(s, x, y, z) -> None:
    """White-painted post with a small lantern. The film shows the post, its height and a bright spot on top."""
    s.part = "posts"
    s.lathe("whitewash", (x, y), [(.12, z), (.12, z + .1), (.085, z + .16), (.08, z + .9), (.055, z + 2.5), (.08, z + 2.56), (.05, z + 2.62), (.1, z + 2.68), (.1, z + 2.71), (0, z + 2.71)], seg=14)
    o = {"seg": 4, "smooth": False, "start": np.pi / 4}
    b, c = z + 2.72, z + 3.08
    s.lathe("lantern", (x, y), [(.115, b), (.2, c)], **o)
    s.lathe("ironwork", (x, y), [(.23, c), (.23, c + .03), (.10, c + .14), (.10, c + .18), (.05, c + .22), (0, c + .27)], **o)
    s.lathe("ironwork", (x, y), [(.2, c), (.23, c)], **o)
    for i in range(4):
        a = np.pi / 4 + i * np.pi / 2
        s.tube("ironwork", [(x + .117 * np.cos(a), y + .117 * np.sin(a), b), (x + .202 * np.cos(a), y + .202 * np.sin(a), c)], .010, sides=4)


def cluster(s, x, y, z) -> None:
    """Ornate iron post with one large globe over four small ones, 3.7 m high, as at the kerb by number 734 in the film."""
    s.part = "posts"
    s.lathe("ironwork", (x, y), [(.24, z), (.24, z + .12), (.17, z + .2), (.16, z + .7), (.09, z + .82), (.11, z + .9), (.065, z + .98), (.05, z + 2.35), (.09, z + 2.42), (.055, z + 2.5), (.045, z + 3.05), (.13, z + 3.1), (.13, z + 3.14), (0, z + 3.14)], seg=16)
    ball = lambda cx, cy, cz, r: s.lathe("globe", (cx, cy), [(r * np.sin(t), cz - r * np.cos(t)) for t in np.linspace(0, np.pi, 9)], seg=16)
    ball(x, y, z + 3.36, .24)
    s.lathe("ironwork", (x, y), [(.09, z + 3.57), (.10, z + 3.6), (.03, z + 3.68), (0, z + 3.78)], seg=10)
    for i in range(4):
        a = np.pi / 4 + i * np.pi / 2
        c, q = np.cos(a), np.sin(a)
        s.tube("ironwork", [(x, y, z + 2.45), (x + .2 * c, y + .2 * q, z + 2.38), (x + .36 * c, y + .36 * q, z + 2.46), (x + .38 * c, y + .38 * q, z + 2.6)], .018, sides=6)
        ball(x + .38 * c, y + .38 * q, z + 2.74, .13)


def fountain(s, x, y, z) -> None:
    """Lotta's Fountain, 7.3 m high in 1906. Its outline follows a photograph published in 1902; the cast ornament is simplified."""
    s.part = "fountain"
    m, sq = "bronze", {"seg": 4, "smooth": False, "start": np.pi / 4}
    s.lathe("granite", (x, y), [(1.75, z), (1.75, z + .16), (1.5, z + .16), (1.5, z + .3), (0, z + .3)], seg=8, smooth=False)
    s.lathe(m, (x, y), [(.62, z + .3), (.5, z + .42), (.42, z + .6), (.5, z + .8), (.95, z + .9), (.98, z + .98), (.7, z + 1.0)], seg=20)
    s.lathe(m, (x, y), [(.8, z + .95), (.8, z + 1.6), (1.12, z + 1.66), (1.12, z + 1.78), (.86, z + 1.82), (.84, z + 2.6), (1.0, z + 2.66), (.98, z + 2.78), (.55, z + 2.95)], **sq)
    for i in range(4):                                                       # a basin, a lion's head and a round-topped panel on each side
        a = i * np.pi / 2
        c, q = np.cos(a), np.sin(a)
        s.lathe(m, (x + .95 * c, y + .95 * q), [(.05, z + .62), (.2, z + .7), (.32, z + .84), (.34, z + .9), (.28, z + .9), (0, z + .78)], seg=14)
        s.ellipsoid(m, (x + .62 * c, y + .62 * q, z + 1.3), (.17, .17, .2), seg=12, rows=8)
        g = frame([x + .6 * c, y + .6 * q, z], [-q, c, 0], [c, q, 0])
        panel = Polygon([(-.3, 1.95), (.3, 1.95), *[(.3 * np.cos(t), 2.3 + .3 * np.sin(t)) for t in np.linspace(0, np.pi, 11)]])
        s.extrude(m, g, panel.buffer(.09).difference(panel), -.05, .07)
        s.extrude(m, g, Polygon([(-.72, 2.72), (.72, 2.72), (.5, 2.95), (0, 3.12), (-.5, 2.95)]), -.05, .1)
    s.lathe(m, (x, y), [(.5, z + 2.9), (.42, z + 3.06), (.4, z + 3.4), (.5, z + 3.48), (.5, z + 3.55), (.34, z + 3.6), (.34, z + 4.05), (.45, z + 4.12), (.4, z + 4.17), (.38, z + 4.4), (.46, z + 4.48), (.36, z + 4.52), (.43, z + 4.74),
                        (.54, z + 4.8), (.54, z + 4.86), (.38, z + 4.95), (.2, z + 5.12), (.16, z + 5.2), (.3, z + 5.45), (.3, z + 5.75), (.2, z + 5.9), (.36, z + 5.98), (.2, z + 6.12), (.07, z + 6.3), (.06, z + 6.85), (0, z + 7.3)], seg=22)
    for i in range(16):                                                      # flutes on the shaft
        a = i * np.pi / 8
        s.tube(m, [(x + .35 * np.cos(a), y + .35 * np.sin(a), z + 3.62), (x + .35 * np.cos(a), y + .35 * np.sin(a), z + 4.03)], .035, sides=5)
    for r, h in ((.2, 6.45), (.15, 6.75)):
        for sg in ((1, 0), (0, 1)):
            s.tube(m, [(x - sg[0] * r, y - sg[1] * r, z + h), (x + sg[0] * r, y + sg[1] * r, z + h)], .025, sides=5)
    for sg in (-1, 1):                                                       # two lamp arms, along the street
        s.tube(m, [(x + sg * .3, y, z + 4.85), (x + sg * .62, y, z + 5.3), (x + sg * .95, y, z + 5.42), (x + sg * 1.15, y, z + 5.3), (x + sg * 1.15, y, z + 5.12)], .03, sides=6)
        s.lathe("ironwork", (x + sg * 1.15, y), [(.2, z + 4.98), (.2, z + 5.03), (.08, z + 5.12), (.08, z + 5.28), (0, z + 5.32)], seg=12)
        s.lathe("globe", (x + sg * 1.15, y), [(.17 * np.sin(t), z + 4.83 - .17 * np.cos(t)) for t in np.linspace(0, np.pi, 9)], seg=14)
    for i in range(8):                                                       # stone posts round it
        a = (i + .5) * np.pi / 4
        s.lathe("granite", (x + 2.9 * np.cos(a), y + 2.9 * np.sin(a)), [(.16, z), (.15, z + .78), (.06, z + .92), (0, z + .92)], seg=8, smooth=False)


def globe(s, x, y, z) -> None:
    """Tall lamp with one big globe on a white plinth, as on the traffic island in the film."""
    s.part = "island"
    s.lathe("whitewash", (x, y), [(.42, z), (.36, z + .5), (.27, z + .85), (.33, z + .95), (0, z + .97)], seg=18)
    s.lathe("ironwork", (x, y), [(.12, z + .95), (.08, z + 1.2), (.065, z + 3.5), (.1, z + 3.6), (.2, z + 3.72), (.07, z + 3.8), (.15, z + 3.95), (0, z + 3.96)], seg=14)
    s.lathe("globe", (x, y), [(.29 * np.sin(t), z + 4.2 - .29 * np.cos(t)) for t in np.linspace(0, np.pi, 11)], seg=18)
    s.lathe("ironwork", (x, y), [(.09, z + 4.47), (.02, z + 4.56), (0, z + 4.7)], seg=8)


def wires(s, x, y, z, top) -> None:
    """Telegraph pole with cross-arms."""
    s.part = "wire_poles"
    s.tube("timber", [(x, y, z), (x, y, z + top * .5), (x, y, z + top)], [.19, .16, .12], sides=12)
    s.lathe("whitewash", (x, y), [(.196, z), (.19, z + 2.4), (0, z + 2.4)], seg=12)
    for i in range(4):
        h = z + top - .5 - i * .62
        s.block("timber", frame([x, y, 0], [0, -1, 0], [-1, 0, 0]), -1.2, 1.2, h - .06, h + .06, -.2, -.1, closed=True)
        for v in np.linspace(-1.1, 1.1, 6):
            s.lathe("insulator", (x + .15, y + v), [(.03, h + .06), (.045, h + .1), (.03, h + .19), (0, h + .2)], seg=6)


def clock(s, x, y, z) -> None:
    """Two-faced street clock. Place, slim post, eight-sided case and dark dial from the film; the rest is typical of the date."""
    s.part = "posts"
    s.lathe("ironwork", (x, y), [(.2, z), (.2, z + .12), (.13, z + .2), (.12, z + .8), (.15, z + .86), (.07, z + .96), (.06, z + 2.45), (.12, z + 2.52), (.08, z + 2.6), (.14, z + 2.72), (.14, z + 2.8)], seg=18)
    zc, r = z + 3.3, .48
    g = frame([x, y, 0], [0, -1, 0], [-1, 0, 0])                             # one face looks up the street, one down
    th = np.linspace(0, 2 * np.pi, 41)[:-1]
    disc = lambda q: Polygon([(q * np.cos(t), zc + q * np.sin(t)) for t in th])
    case = Polygon([(.55 * np.cos(t), zc + .55 * np.sin(t)) for t in np.linspace(0, 2 * np.pi, 9)[:-1] + np.pi / 8])
    for f in (g, frame([x, y, 0], [0, 1, 0], [1, 0, 0])):
        s.extrude("ironwork", f, case.difference(disc(r - .07)), 0, .17, bevel=.02)
        s.face("dial_dark", f, disc(r - .07), .12)
        for i in range(12):
            a = i * np.pi / 6
            c, q = np.cos(a), np.sin(a)
            n = np.array([-q, c])
            p0, p1 = np.array([c, q]) * .31, np.array([c, q]) * .40
            w = .018 if i % 3 else .028
            s.face("dial", f, Polygon([tuple(p0 + n * w + [0, zc]), tuple(p1 + n * w + [0, zc]), tuple(p1 - n * w + [0, zc]), tuple(p0 - n * w + [0, zc])]).buffer(0), .124)
        for turn, ln, w in ((3 + 10 / 60, .22, .02), (2, .33, .013)):           # ten past three, from the shadows
            a = np.pi / 2 - turn * np.pi / 6
            c, q = np.cos(a), np.sin(a)
            n = np.array([-q, c]) * w
            d = np.array([c, q])
            pts = [-d * .06 + n, d * ln + n * .4, d * ln - n * .4, -d * .06 - n]
            s.face("dial", f, Polygon([(e[0], e[1] + zc) for e in pts]).buffer(0), .128)
    s.lathe("ironwork", (x, y), [(.2, zc + r - .02), (.22, zc + r + .06), (.08, zc + r + .14), (.1, zc + r + .24), (0, zc + r + .36)], seg=14)


def pole(s, x, y, z, top) -> None:
    s.part = "posts"
    s.tube("timber", [(x, y, z), (x, y, z + top * .5), (x, y, z + top)], [.14, .12, .10], sides=14)
    s.lathe("whitewash", (x, y), [(.146, z), (.143, z + 1.5), (.0, z + 1.5)], seg=14)
    s.lathe("ironwork", (x, y), [(.12, z + top), (.13, z + top + .06), (.06, z + top + .12), (.085, z + top + .22), (0, z + top + .32)], seg=12)

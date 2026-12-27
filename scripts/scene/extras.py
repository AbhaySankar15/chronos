"""Everything round the measured block: plain neighbours, the distant street, and standing vehicles."""
import itertools

import fronts
import numpy as np
from call_building import lettering
from shapely.geometry import Polygon, box
from specials import far_poles
from street import X0

from chronos.solid import Frame, Solid, arch, frame, ground

TYPICAL = {"level": "hypothetical", "sources": [], "note": "A plain neighbour so that the street does not end in empty space. Only the heights nearest Third follow the film loosely."}

NAMED = {"level": "inferred", "sources": ["directory-1905", "telephone-1905"], "note": "Traders listed at 757-785 Market Street in the 1905 city and telephone directories. Which front each had is worked out from the house numbers, and how the boards looked is a guess."}

LOTS = {"level": "inferred", "sources": ["sanborn1905-v2_p133-134", "hecht-562"], "note": "The width is the lot's, from the 1905 map, and the height follows a 1905 photograph loosely. The windows are typical."}


def neighbour(plan, streets, h, wall, trim, shape="rect", seed=0, awn=False, pitch=2.7, names=None) -> dict:
    """A typical front of 1890-1905 with shops below and rows of windows above. `streets` numbers the edges that face a street."""
    floors = max(1, int((h - 5.2) / 3.7))
    step = (h - 1.6 - 5.0) / floors
    spec = {"name": "neighbour", "plan": plan, "height": h, "wall": wall, "trim": trim, "cell": 2.4, "faces": {}, "bands": [], "awnings": [], "blocks": []}
    for j, i in enumerate(streets):
        a, b = plan[i], plan[(i + 1) % len(plan)]
        w = float(np.hypot(b[0] - a[0], b[1] - a[1]))
        n, m = max(2, round((w - .8) / pitch)), max(1, round(w / 5))
        key = f"f{j}"
        spec["faces"][key] = {"edge": [a, b], "depth": .28,
                              "rows": [{"z": [5.4, 5.4 + min(2.3, step * .62)], "w": 1.15, "at": {"n": n, "from": .4, "to": w - .4}, "repeat": floors, "pitch": step, "shape": shape,
                                        "sill": [.14, .14], "hood": ["flat", .18, .18] if shape != "arch" else ["round", .18, .12]}],
                              "shops": {"top": 3.7, "bays": [[w * q / m + .35, w * (q + 1) / m - .35] for q in range(m)], "doors": list(range(seed % 2, m, 2)), **({"named": names} if names and j == 0 else {"made_up_names": True}), "wood": ["paint_green", "paint_black", "paint_brown"][seed % 3]}}
        spec["bands"] += [{"of": key, "z": [h - 1.1, h], "out": .8, "prof": "cornice"}, {"of": key, "z": [3.8, 4.6], "out": .4, "prof": "cornice"}]
        if floors > 2:
            spec["bands"].append({"of": key, "z": [5.0 + step, 5.0 + step + .3], "out": .2, "prof": "string"})
        if awn and j == 0:
            spec["awnings"] = [{"of": key, "u": [w * q / m + .3, w * (q + 1) / m - .3], "z": 3.65, "out": 2.2, "drop": 1.0, "mat": ["canvas", "canvas_dark"][(q + seed) % 2]} for q in range(m) if (q + seed) % 3]
    return spec


def rows(y0, y1, x0, x1) -> list:                                           # anticlockwise from above, starting at the north-east
    return [[x1, y1], [x0, y1], [x0, y0], [x1, y0]]


def neighbours() -> dict:
    S = lambda x0, x1, d=30: rows(-18.5 - d, -18.5, x0, x1)                  # fronts on edge 0
    W = lambda y0, y1, d=30: [[-37.64, y1], [-37.64 - d, y1], [-37.64 - d, y0], [-37.64, y0]]          # west side of Third: edge 3
    E = lambda y0, y1, d=30: [[-12.5 + d, y1], [-12.5, y1], [-12.5, y0], [-12.5 + d, y0]]              # east side of Third: edge 1
    lot = lambda x1, x0, h, *a, **k: neighbour(S(x0, x1), [0], h, *a, **k)               # west of the photographed fronts: real lots, guessed fronts
    b = {"s-w1": lot(-205.3, -220.5, 16.0, "grey_paint", "white_paint", "segment", 1, True, names={0: "THE DEFENDER", 1: "LINCOLN TRUST CO.", 2: "CALIFORNIA DAIRY KITCHEN"}), "s-w2": lot(-220.5, -228.1, 14.0, "brick_common", "stone", "rect", 2, names={0: "ASHBOURNE HOUSE", 1: "KREDO & CO.  REAL ESTATE"}),
         "s-w3": lot(-228.1, -236.0, 15.0, "cream_paint", "white_paint", "arch", 3, True, names={0: "PENNY AUDITORIUM", 1: "SWAN  THE PAINTER"}), "s-w4": lot(-236.0, -251.3, 11.5, "white_paint", "white_paint", "rect", 4, True, 1.7, names={0: "MIDWAY PLAISANCE", 1: "FAIR PHONOGRAPH PARLOR", 2: "J. McCARTHY  LIQUORS"}),
         "s-w5": lot(-251.3, -259.2, 12.0, "brick_dark", "stone", "segment", 5, names={0: "THE TONOPAH", 1: "S. CAMPBELL  CIGARS"}), "s-w6": lot(-259.2, -272.3, 12.0, "ochre_paint", "white_paint", "rect", 6, True, names={0: "I. JONAS  TAILOR", 2: "P. FRIEDMAN  SHOES"}),
         "s-w7": lot(-272.3, -282.0, 13.5, "brick_common", "sandstone", "segment", 7, names={0: "PALMS RESTAURANT"}), "s-w8": lot(-282.0, -289.2, 14.5, "grey_paint", "white_paint", "rect", 8, True, names={0: "P. McARDLE  LIQUORS"}),
         "o-1": neighbour([[-156.5, 35.9], [-134.1, 69.0], [-166.9, 91.8], [-189.3, 58.7]], [0, 3], 19.0, "brick_pressed", "sandstone", "segment", 1, True),
         "o-2": neighbour([[-189.7, 59.0], [-167.3, 92.1], [-208.0, 120.6], [-230.7, 87.5]], [3], 15.0, "cream_paint", "white_paint", "rect", 2),
         "g-e1": neighbour([[-127.2, 41.6], [-105.0, 41.6], [-105.0, 70.6], [-107.6, 70.6]], [3], 14.5, "brick_common", "stone", "rect", 3, True),
         "s-e1": neighbour(S(184, 217, 60), [0, 1], 24.5, "cream_paint", "white_paint", "segment", 1), "n-e1": neighbour([[201, 18.5], [217, 18.5], [217, 60], [186, 60]], [0, 3], 45.0, "sandstone", "sandstone", "arch", 2),
         "t-w1": neighbour(W(-64.0, -40.4), [3], 8.2, "brown_paint", "ochre_paint", "rect", 3, True), "t-w2": neighbour(W(-88, -64.0), [3], 13.4, "brick_common", "stone", "segment", 1), "t-w3": neighbour(W(-114, -88), [3], 11.0, "grey_paint", "white_paint", "rect", 2),
         "t-e1": neighbour(E(-70, -46.5), [1], 15.0, "brick_pressed", "stone", "segment", 2), "t-e2": neighbour(E(-92, -70), [1], 10.5, "cream_paint", "white_paint", "rect", 4, True), "t-e3": neighbour(E(-114, -92), [1], 14.0, "brick_common", "stone", "arch", 1),
         "a-1": neighbour(rows(-114, -68.9, 27, 62), [2], 16.0, "brick_common", "stone"),
         "k-e1": neighbour([[47.3, 44.2], [78, 44.2], [100, 114], [97.1, 114]], [3], 17.0, "brick_buff", "stone", "rect", 2),
         "k-w1": neighbour([[-40, 53], [16.5, 53], [39.2, 85], [-40, 85]], [0, 1], 16.0, "brick_common", "sandstone", "segment", 1), "k-w2": neighbour([[-40, 86], [39.9, 86], [59.8, 114], [-40, 114]], [1], 12.0, "cream_paint", "white_paint", "rect", 3),
         "g-1": neighbour([[-66, 36.6], [-40, 38.6], [-40, 60], [-66, 60]], [1], 14.0, "brick_dark", "stone"),
         "b-1": neighbour([[-104, 46], [-72, 46], [-72, 62], [-104, 62]], [0], 27.0, "white_paint", "white_paint", "rect", 1)}
    film = {"level": "inferred", "sources": ["film-prelinger-4k"], "note": "Height and window rhythm loosely follow the film; everything else is typical of the date."}
    for k, v in b.items():
        v["evidence"] = {p: (LOTS if k.startswith("s-w") and p == "front" else film if k in ("b-1", "s-e1", "n-e1") and p == "front" else TYPICAL) for p in ("front", "side", "roof", "blinds", "shopfronts", "shop_names", "awnings")} | ({"boards": NAMED} if k.startswith("s-w") else {})
    return b


EMPORIUM, FOURTH = (-407.0, -483.0, 42.2), (-316.0, -380.0, 29.2)             # near corner, far corner, height: metres, from the 1905 photograph


def emporium(s, gz) -> None:
    """Two blocks beyond Fourth Street that close the view west: a plain one on the corner, and the Emporium as photographed in 1902."""
    keep = s.part
    s.part = "fourth_corner"
    x0, x1, h = FOURTH
    f, w = frame([x0, -18.5, float(gz(x0)) + .17], [-1, 0, 0], [0, 1, 0]), x0 - x1
    s.block("stone", f, 0, w, -4, h, -40, 0)
    s.block("stone", f, -1.0, w + 1.0, h - 1.6, h, 0, 1.0)
    for i in range(18):
        for j in range(5):
            s.face("glass", f, box((i + .5) * w / 18 - .7, 6.8 + j * 3.9, (i + .5) * w / 18 + .7, 9.2 + j * 3.9), .03)
    s.face("glass", f, box(1, .5, w - 1, 4.6), .03)
    s.part = "emporium"
    x0, x1, h = EMPORIUM
    w, n = x0 - x1, 17
    p, k = w / n, h / 41
    f = frame([x0, -18.5, float(gz(x0)) + .17], [-1, 0, 0], [0, 1, 0])
    s.block("sandstone", f, 0, w, -4, h - 2.2 * k, -60, 0)
    s.block("sandstone", f, 0, w, h - 2.2 * k, h, -.6, 0)                    # parapet over the cornice
    for z0, z1, out in ((36.6, 38.4, 1.5), (31.8, 32.8, .7), (18.6, 19.4, .6), (13.2, 14.2, .6)):
        s.block("sandstone", f, -out, w + out, z0 * k, z1 * k, 0, out)
    for i in range(n):
        u = (i + .5) * p
        for q in (-1.35, 0, 1.35):                                           # three small windows to each opening at the top
            s.face("glass", f, box(u + q - .42, 33.2 * k, u + q + .42, 36.0 * k), .03)
        for z0, z1 in ((20.0, 22.8), (28.2, 31.0)):
            s.face("glass", f, box(u - .8, z0 * k, u + .8, z1 * k), .03)
        s.face("glass", f, arch(u, 1.7, 23.8 * k, 27.2 * k, 6), .03)
        s.face("glass", f, box(u - .85, 14.9 * k, u + .85, 18.0 * k), .03)
        s.block("sandstone", f, u - p / 2 - .45, u - p / 2 + .45, 19.4 * k, 31.8 * k, 0, .45)       # tall half-columns through three floors
        if i not in (0, 7, 8, 9, n - 1):
            s.face("glass", f, box(u - p / 2 + .35, 8.4 * k, u + p / 2 - .35, 12.8 * k), .03)
            s.face("glass", f, box(u - p / 2 + .35, .6, u + p / 2 - .35, 7.4 * k), .03)
    s.block("sandstone", f, 7 * p, 10 * p, 0, 13.2 * k, 0, .5)               # the great arched entrance
    s.face("dark", f, arch(8.5 * p, 7.2, .1, 11.2 * k, 10), .53)
    for u in (.5 * p, (n - .5) * p):
        s.face("dark", f, arch(u, 2.6, .1, 6.2 * k, 8), .03)
    s.part = keep


def distant(gz, north) -> tuple[Solid, dict]:
    """Market Street running on to the Ferry Building, and back towards the west, as plain shapes for the eye to rest on."""
    s, rng = Solid(), np.random.default_rng(7)
    s.part, s.cell = "far_street", 7.0                                       # light is stored at corners, and the corners of touching blocks are in the dark
    xs = np.r_[np.arange(215, 1200, 35.0), 1200]
    for a, b in zip(np.r_[xs[:-1], np.arange(-705, X0, 35)], np.r_[xs[1:], np.r_[np.arange(-670, X0, 35), X0]], strict=True):
        za, zb = (float(gz(q)) - .02 for q in (a, b))
        for y0, y1, m, dz in ((-10.4, -2.75, "asphalt", 0), (-2.75, 2.75, "setts", .01), (2.75, 10.4, "asphalt", 0), (-19, -10.4, "pavement", .15), (10.4, north + .5, "pavement", .15)):
            s.quad(m, (a, y0, za + dz), (b, y0, zb + dz), (b, y1, zb + dz), (a, y1, za + dz))
        if abs(a) < 420:                                                     # the tracks carry on
            for y in (-1.9, 1.9):
                for o, w, m in ((-.75, .035, "steel"), (.75, .035, "steel"), (-.036, .022, "steel"), (.036, .022, "steel"), (0, .014, "dark")):
                    s.quad(m, (a, y + o - w, za + .03), (b, y + o - w, zb + .03), (b, y + o + w, zb + .03), (a, y + o + w, za + .03))
    walls = ["sandstone", "brick_common", "cream_paint", "brick_pressed", "grey_paint", "brick_buff", "stone"]
    for side in (-1, 1):
        for x0, x1 in ((219, 1165), (FOURTH[1], EMPORIUM[0]), (EMPORIUM[1], -690)) if side < 0 else ((219, 1165), (X0 - 4, -690)):
            x, d = x0, np.sign(x1 - x0)
            while (x1 - x) * d > 0:
                w = abs(x1 - x) if x1 == EMPORIUM[0] else rng.uniform(14, 34)          # the gap before the Emporium is filled exactly
                h = float(np.clip(rng.normal(19, 7), 9, 38)) * (.75 if abs(x) > 800 else 1)
                a, b = sorted((x, x + d * w))
                z = float(gz((a + b) / 2))
                f = frame([b, -18.5, z], [-1, 0, 0], [0, 1, 0]) if side < 0 else frame([a, north, z], [1, 0, 0], [0, -1, 0])
                m = rng.choice(walls)
                s.block(m, f, 0, w, -4, h, -24, 0)
                s.block(m, f, -.1, w + .1, h - .9, h, 0, .7)
                n, k = max(2, int(w / 3)), max(1, int((h - 5) / 3.8))
                if abs(a) < 700:
                    for i in range(n):
                        for j in range(k):
                            u, v = (i + .5) * w / n, 5.2 + j * (h - 6.4) / k
                            s.face("glass", f, box(u - .6, v, u + .6, v + 2.1), .02)
                    s.face("glass", f, box(.5, .4, w - .5, 3.4), .02)
                x += d * (w + (18 if rng.random() < .13 else 0))
    emporium(s, gz)
    # Third Street and Kearny Street running on out of sight
    a = np.array([11.4, 16.0]) / np.hypot(11.4, 16.0)
    ways = [(np.array([-25.1, -113.0]), np.array([0, -1.0]), 12.55), (np.array([80.5, 113.0]) - a * 0, a, 11.5)]
    for c, d, half in ways:
        z, nrm = float(gz(c[0])), np.array([-d[1], d[0]])
        e = c + d * 520
        for w0, w1, m, dz in ((-half + 4.6, half - 4.6, "asphalt", -.02), (-half, -half + 4.6, "pavement", .13), (half - 4.6, half, "pavement", .13)):
            q = [np.r_[c + nrm * w0, z + dz], np.r_[c + nrm * w1, z + dz], np.r_[e + nrm * w1, z + dz], np.r_[e + nrm * w0, z + dz]]
            s.quad(m, *(q if np.cross(q[1] - q[0], q[3] - q[0])[2] > 0 else q[::-1]))
        for sg in (-1, 1):
            t = 1.0
            while t < 500:
                w, h = rng.uniform(12, 26), float(np.clip(rng.normal(13, 4), 7, 24))
                p0, p1 = c + nrm * sg * half + d * t, c + nrm * sg * half + d * (t + w)
                if sg * np.cross(np.r_[d, 0], [0, 0, 1.0])[:2] @ nrm > 0:
                    p0, p1 = p1, p0
                u = (p1 - p0) / w
                f = frame([*p0, z], [*u, 0], [u[1], -u[0], 0])
                m = rng.choice(walls)
                s.block(m, f, 0, w, -2, h, -18, 0)
                s.block(m, f, -.1, w + .1, h - .8, h, 0, .6)
                for i in range(max(2, int(w / 3))):
                    for j in range(max(1, int((h - 5) / 3.7))):
                        x = (i + .5) * w / max(2, int(w / 3))
                        s.face("glass", f, box(x - .6, 5 + j * 3.7, x + .6, 7.1 + j * 3.7), .02)
                s.face("glass", f, box(.5, .4, w - .5, 3.3), .02)
                t += w
    s.cell = 0.0
    far_poles(s, gz, [(-16.6, y, 11.0) for y in range(-52, -330, -34)])
    s.part = "ferry"
    z = float(gz(1200))
    for x, w, h, y in ((1215, 45, 14, 0), (1215, 45, 11, 60), (1215, 45, 11, -60)):
        s.block("sandstone", frame([x, y, z], [0, -1, 0], [-1, 0, 0]), -w, w, -2, h, -30, 0)
    for i in range(28):
        s.face("glass", frame([1215, 0, z], [0, -1, 0], [-1, 0, 0]), arch(-94 + i * 7, 4.2, 2, 9.4, 8), .05)
    f = frame([1213, 0, z], [0, -1, 0], [-1, 0, 0])
    s.block("sandstone", f, -5, 5, 0, 48, -10, 0)
    for zz in (22, 28, 34):
        s.face("glass", f, box(-1, zz, 1, zz + 3.4), .05)
    s.face("dial", f, Polygon([(3.4 * np.cos(a), 43 + 3.4 * np.sin(a)) for a in np.linspace(0, 2 * np.pi, 25)[:-1]]), .1)
    for r, a, b in ((4.4, 48, 56), (3.6, 56, 62), (2.6, 62, 67)):
        s.lathe("sandstone", (1218, 0), [(r + .6, z + a), (r + .6, z + a + .6), (r, z + a + .7), (r, z + b - .5), (r + .5, z + b)], seg=16)
    s.lathe("sandstone", (1218, 0), [(2.4, z + 67), (1.6, z + 70), (.3, z + 72), (0, z + 74.7)], seg=16)
    return s, {"distant|far_street": {**TYPICAL, "note": "Simple shapes only. The street's line and slope are real; the buildings are not."},
               "distant|emporium": {"level": "corroborated", "sources": ["hecht-562", "souvenir-1902"], "note": "The Emporium, 825-855 Market Street. Its ends and height are measured from a photograph of 1905 (good to about 15 m along the street and 3 m in height), and its length agrees with the house numbers. The front follows a photograph published in 1902; its 17 bays are counted by eye."},
               "distant|fourth_corner": {"level": "observed", "sources": ["hecht-562"], "note": "The block on the far corner of Fourth Street. Its ends and height come from the 1905 photograph; the windows are typical."},
               "distant|ferry": {"level": "observed", "sources": ["film-prelinger-4k"], "note": "The Ferry Building tower closes the view in the film. Its place is mapped; its shape here is very simple."}}


def wheel(s, c, r, axis, mat="paint_red", spokes=12) -> None:
    """Spoked wagon wheel standing upright; `axis` points along the axle."""
    c, ax = np.array(c, float), np.array(axis, float)
    u = np.cross([0, 0, 1.0], ax)
    f = Frame(c, u, ax)
    s.torus("iron", f, 0, 0, r - .03, r - .03, .035, 0, seg=24, sides=5)
    s.torus(mat, f, 0, 0, r - .09, r - .09, .035, 0, seg=24, sides=5)
    for i in range(spokes):
        a = i * 2 * np.pi / spokes
        s.tube(mat, [f.at(.08 * np.cos(a), .08 * np.sin(a), 0), f.at((r - .09) * np.cos(a), (r - .09) * np.sin(a), 0)], .018, sides=4)
    s.tube(mat, [c - ax * .14, c + ax * .14], .085, sides=8)


def boxes(s, f, mat, parts) -> None:
    for u0, u1, z0, z1, d0, d1 in parts:
        s.block(mat, f, u0, u1, z0, z1, d0, d1, closed=True)


def sweep(s, mat, o, us, section) -> None:
    """Skin over a row of cross-sections; `section(u)` lists (sideways, up) from the right-hand side of the car to the left."""
    o = np.array(o, float)
    rows = [[o + [u, v, w] for v, w in section(u)] for u in us]
    for p, q in itertools.pairwise(rows):
        for i in range(len(p) - 1):
            s.quad(mat, p[i], q[i], q[i + 1], p[i + 1])


def cable_car(s, x, y, z, number, text, paint="paint_hayes", to="PARK") -> None:
    """Market Street cable car: closed middle, open ends, raised roof with vents. Sizes are typical; look and number are from the film."""
    s.part = "cable_car"
    f = frame([x, y, z], [1, 0, 0], [0, -1, 0])                               # u along the street, d towards the south
    L, W, zf, zr = 4.3, 1.12, .78, 2.95
    both = lambda *q: boxes(s, f, *q)
    both("paint_black", [(-3.0, 3.0, .32, .5, -.8, .8)])
    both("paint_brown", [(-L, L, zf - .14, zf, -W, W)])
    for sg in (-1, 1):
        g = frame([x, y + sg * -W, z], [sg, 0, 0], [0, -sg, 0])
        win = [box(-2.55 + i * .73, 1.62, -2.55 + i * .73 + .6, 2.55) for i in range(7)]
        side = box(-2.7, zf, 2.7, zr - .12)
        for q in win:
            side = side.difference(q)
        s.extrude("paint_cream", g, side.intersection(box(-3, 1.55, 3, 3)), -.07, 0)
        s.extrude(paint, g, side.intersection(box(-3, 0, 3, 1.55)), -.07, 0)
        s.block("gilt", g, -2.65, 2.65, 1.44, 1.47, 0, .008)
        for q in win:
            s.face("glass", g, q, -.04)
        s.extrude("gilt", g, lettering(text, 0, 1.10, .2, 4.4), 0, .006)
        for q in (-3.45, 3.45):                                                # benches facing outwards on the open ends
            s.block("plank", g, q - .62, q + .62, zf, zf + .42, -.55, -.12)
            s.block("plank", g, q - .62, q + .62, zf + .42, zf + .95, -.6, -.55)
    for sg in (-1, 1):                                                         # ends
        e = frame([x + sg * L, y, z], [0, sg, 0], [sg, 0, 0])
        s.block("paint_white", e, -W, W, zf - .05, 1.72, -.06, 0)
        s.block("paint_brown", e, -W, W, 1.72, 1.80, -.09, .03)
        s.extrude("paint_black", e, lettering(str(number), .68, 1.12, .24), 0, .006)
        s.extrude("brass", e, Polygon([(.17 * np.cos(a), 1.3 + .17 * np.sin(a)) for a in np.linspace(0, 6.283, 17)[:-1]]), 0, .1, bevel=.02)
        s.face("lantern", e, Polygon([(.13 * np.cos(a), 1.3 + .13 * np.sin(a)) for a in np.linspace(0, 6.283, 17)[:-1]]), .105)
        s.block("paint_black", e, -W * .9, W * .9, .26, .32, -.75, .32, closed=True)     # guard board, hung from the platform
        for c in (-.8, 0, .8):
            s.tube("iron", [e.at(c, zf - .1, -.05), e.at(c, .3, .28)], .022, sides=5)
            s.tube("iron", [e.at(c, zf - .1, -.6), e.at(c, .3, -.6)], .022, sides=5)
        s.block("paint_white", e, -.98, -.28, 1.0, 1.52, 0, .03)
        for t, v in ((to, 1.3), ("FERRIES", 1.07)):
            s.extrude("paint_black", e, lettering(t, -.63, v, .15, .6 if len(t) > 5 else .42), .03, .036)
        for c in (-1.05, -.36, .36, 1.05):
            s.block("paint_cream", e, c - .035, c + .035, 1.8, zr, -.07, 0)
        for a, b in ((-1.0, -.41), (-.31, .31), (.41, 1.0)):
            s.face("glass", e, box(a, 1.86, b, 2.82), -.03)
            s.face("glass", Frame(e.at(0, 0, -.03), -e.u, -e.n), box(-b, 1.86, -a, 2.82), 0)
        h = frame([x + sg * 2.7, y, z], [0, sg, 0], [sg, 0, 0])                # wall between the closed middle and the open end
        s.extrude(paint, h, box(-W, zf, W, zr).difference(box(-.38, zf, .38, 2.7)), -.05, 0)
        s.face("dark", h, box(-.38, zf, .38, 2.7), -.04)
        for c in (-W + .05, W - .05):
            for q in (2.95, L - .1):
                s.tube("brass", [(x + sg * q, y + c, z + zf), (x + sg * q, y + c, z + zr)], .02, sides=6)
    both("paint_cream", [(-L - .25, L + .25, zr, zr + .09, -W - .14, W + .14)])
    # curved lower roof, and a raised middle that dips down to meet it at both ends, as on car 172 in the film
    dip = lambda u, a, b: np.clip((b - abs(u)) / (b - a), 0, 1) ** .5
    us = np.r_[-np.linspace(L + .2, 3.0, 9), np.linspace(-2.4, 2.4, 5), np.linspace(3.0, L + .2, 9)]
    sweep(s, "canvas", (x, y, z), us, lambda u: [(v * (W + .05), zr + .12 + .16 * (1 - v * v) * dip(u, 3.6, L + .5)) for v in np.linspace(-1, 1, 9)])
    sweep(s, "canvas", (x, y, z), us, lambda u: [(v * .62, zr + .12 + (.36 + .1 * (1 - v * v)) * dip(u, 3.1, L + .2)) for v in np.linspace(-1, 1, 9)])
    for sg in (-1, 1):
        sweep(s, "paint_cream", (x, y, z), us, lambda u, sg=sg: [(sg * .60, zr + .1 + .36 * dip(u, 3.1, L + .2) * t) for t in ((0, 1) if sg > 0 else (1, 0))][::-1])
    for sg in (-1, 1):
        g = frame([x, y - sg * .60, z], [sg, 0, 0], [0, -sg, 0])
        for i in range(8):
            s.face("glass", g, box(-2.7 + i * .68, zr + .2, -2.7 + i * .68 + .52, zr + .4), .012)
    for q in (-2.4, 0, 2.4):
        s.lathe("canvas", (x + q, y), [(.1, z + zr + .5), (.1, z + zr + .66), (.22, z + zr + .68), (.02, z + zr + .84)], seg=10)
    for q in (-2.2, -1.2, 1.2, 2.2):
        for sg in (-1, 1):
            c = np.array([x + q, y + sg * .72, z + .33])
            s.tube("iron", [c - [0, .05, 0], c + [0, .05, 0]], .33, sides=16)
            g = Frame(c + [0, sg * .05, 0], np.array([-sg, 0, 0.0]), np.array([0, sg, 0.0]))
            s.face("iron", g, Polygon([(.33 * np.cos(a), .33 * np.sin(a)) for a in np.linspace(0, 6.283, 17)[:-1]]), 0)


def wagon(s, x, y, z, kind) -> dict:
    """A horse-drawn vehicle facing along the street. Types seen in the film and in photographs of 1905; sizes typical.

    Returns what the browser needs to move it: where the axles, horses and riders are, measured from the middle of the wagon."""
    s.part = "wagons"
    ux, uy, o = np.array([1.0, 0, 0]), np.array([0, 1.0, 0]), np.array([x, y, z])
    f = Frame(o, ux, -uy)
    big, W, L = {"buggy": (.55, .52, .95), "dray": (.58, .92, 2.1), "van": (.58, .80, 1.55), "express": (.62, .82, 1.65)}[kind]
    body, wheelc = {"express": ("paint_green", "paint_red"), "dray": ("plank", "paint_red"), "buggy": ("paint_black", "paint_cream"), "van": ("paint_brown", "paint_yellow")}[kind]
    zf = big + .28
    axles = []
    for i, (u, r) in enumerate(((L * .72, big * .82), (-L * .62, big))):
        s.part = f"axle{i}"
        for sg in (-1, 1):
            wheel(s, o + ux * u + uy * sg * (W + .12) + [0, 0, r], r, uy * sg, wheelc)
        s.tube("iron", [o + ux * u + uy * (W + .1) + [0, 0, r], o + ux * u - uy * (W + .1) + [0, 0, r]], .035, sides=6)
        axles.append([u, r])
    s.part = "wagons"
    boxes(s, f, body, [(-L, L, zf, zf + .08, -W, W)])
    for u, r in ((L * .72, big * .82), (-L * .62, big)):                      # springs between axle and floor
        for sg in (-1, 1):
            s.tube("iron", [o + ux * (u + q) + uy * sg * W * .7 + [0, 0, r + .06 + .14 * (1 - (q / .42) ** 2)] for q in np.linspace(-.42, .42, 7)], .02, sides=5)
            s.tube("iron", [o + ux * (u + q) + uy * sg * W * .7 + [0, 0, zf - .12 * (1 - (q / .42) ** 2)] for q in np.linspace(-.42, .42, 7)], .02, sides=5)
    team = 2 if kind == "dray" else 1
    seat = [L * .72, 0, zf + .68]
    if kind == "buggy":
        boxes(s, f, "paint_black", [(-L, L * .5, zf + .08, zf + .32, -W, W), (L * .5, L * .56, zf + .08, zf + .62, -W, W)])
        boxes(s, f, "leather", [(-L * .8, -L * .1, zf + .32, zf + .55, -W * .9, W * .9), (-L * .9, -L * .74, zf + .55, zf + 1.05, -W * .9, W * .9)])
        seat = [-L * .42, 0, zf + .56]
    elif kind == "dray":
        boxes(s, f, "plank", [(L * .80, L * .97, zf + .52, zf + .58, -.45, .45)])
        for sg in (-1, 1):
            s.tube("iron", [o + ux * L * .9 + uy * sg * .4 + [0, 0, zf], o + ux * L * .88 + uy * sg * .4 + [0, 0, zf + .55]], .025, sides=5)
            for u in np.linspace(-L + .1, L * .6, 6):
                s.tube("iron", [o + ux * u + uy * sg * (W - .03) + [0, 0, zf], o + ux * u + uy * sg * (W - .03) + [0, 0, zf + .55]], .02, sides=5)
            s.tube("iron", [o + ux * (-L + .1) + uy * sg * (W - .03) + [0, 0, zf + .5], o + ux * L * .6 + uy * sg * (W - .03) + [0, 0, zf + .5]], .012, sides=5)
        rng = np.random.default_rng(3)
        for u in np.arange(-L + .45, L * .55, .64):                             # barrels
            for v in (-.45, .2):
                h, r = rng.uniform(.7, .85), .28
                q = o + ux * u + uy * (v + rng.uniform(0, .2))
                s.lathe("plank", q[:2], [(r * .82, z + zf + .08), (r * .97, z + zf + .08 + h * .28), (r, z + zf + .08 + h * .5), (r * .97, z + zf + .08 + h * .72), (r * .82, z + zf + .08 + h), (r * .76, z + zf + .08 + h), (r * .76, z + zf + .04 + h), (0, z + zf + .04 + h)], seg=14)
                for t in (.14, .3, .7, .86):
                    s.lathe("iron", q[:2], [(r * (.88 + .1 * np.sin(np.pi * t)) + .008, z + zf + .06 + h * t), (r * (.88 + .1 * np.sin(np.pi * t)) + .008, z + zf + .1 + h * t)], seg=14)
        seat = [L * .885, 0, zf + .59]
    elif kind == "van":
        top = zf + 1.75
        for sg in (-1, 1):
            g = Frame(o + uy * sg * W, ux * -sg, uy * sg)
            shape = Polygon([(-L, zf), (L * .52, zf), (L * .52, zf + .55), (L, zf + .62), (L * .98, top), (-L, top)])
            shape = shape if sg < 0 else Polygon([(-a, b) for a, b in shape.exterior.coords])
            door = box(L * .56, zf + .72, L * .9, top - .18)
            door = door if sg < 0 else box(-L * .9, zf + .72, -L * .56, top - .18)
            s.extrude("paint_brown", g, shape.difference(door), -.04, 0)
            s.extrude("gilt", g, lettering("DELIVERY", (-.22 if sg < 0 else .22) * L, zf + 1.02, .26, 1.7), 0, .006)
            for a, b in ((zf + .08, zf + .11), (top - .16, top - .13)):
                s.block("paint_yellow", g, *((-L, L * .5) if sg < 0 else (-L * .5, L)), a, b, 0, .008)
        boxes(s, f, "paint_brown", [(-L, -L + .04, zf + .08, top, -W, W), (L * .5, L * .53, zf + .5, zf + .62, -W, W), (L * .96, L, zf + .08, zf + .62, -W, W)])
        boxes(s, f, "paint_yellow", [(-L - .01, -L, zf + .2, top - .25, -.02, .02)])
        t = np.linspace(-1, 1, 9)
        for (a, b) in itertools.pairwise(t):
            q = lambda v, u: o + ux * u + uy * v * (W + .06) + [0, 0, top + .13 * (1 - v * v)]
            s.quad("canvas", q(a, -L - .05), q(a, L * 1.12), q(b, L * 1.12), q(b, -L - .05))
            s.quad("canvas", q(b, -L - .05), q(b, L * 1.12), q(a, L * 1.12), q(a, -L - .05))
        boxes(s, f, "leather", [(L * .56, L * .84, zf + .5, zf + .58, -W * .9, W * .9)])
        seat = [L * .66, .3, zf + .58]
    else:
        boxes(s, f, body, [(-L, L, zf + .08, zf + .5, W - .05, W), (-L, L, zf + .08, zf + .5, -W, -W + .05), (-L, -L + .05, zf + .08, zf + .5, -W, W), (L - .05, L, zf + .08, zf + .62, -W, W)])
        boxes(s, f, "plank", [(L * .62, L * .88, zf + .62, zf + .68, -W, W)])
        for sg in (-1, 1):
            s.extrude("gilt", Frame(o + uy * sg * W, ux * -sg, uy * sg), lettering("EXPRESS", 0, zf + .2, .2, 1.6), 0, .006)
        t = np.linspace(0, np.pi, 11)
        sec = [(W * 1.04 * np.cos(a), zf + .5 + 1.35 * np.sin(a) ** .8) for a in t]
        for (a, za), (b, zb) in itertools.pairwise(sec):
            for u0, u1 in itertools.pairwise(np.linspace(-L, L * .5, 9)):
                sag = lambda u: .05 * np.sin((u + L) / (1.5 * L) * 4 * np.pi) ** 2
                Q = [o + ux * u + uy * v + [0, 0, w - sag(u)] for u, v, w in ((u0, a, za), (u1, a, za), (u1, b, zb), (u0, b, zb))]
                s.quad("canvas", *Q)
                s.quad("canvas", *Q[::-1])
        s.face("canvas", Frame(o - ux * (L - .1), -uy, -ux), Polygon([(-v, w) for v, w in sec]), 0)
        s.face("canvas", Frame(o - ux * (L - .1), uy, ux), Polygon([(v, w) for v, w in sec]), 0)
    # shafts or pole, crossbars, and reins from the driver's hands to the harness
    hx = L + (1.42 if kind != "buggy" else 1.15)
    ys = (-.58, .58) if team == 2 else (0,)
    base = o + [0, 0, big * .95]
    if team == 2:
        s.tube(wheelc, [base + ux * L * .7, o + ux * (hx + .9) + [0, 0, .98]], .045, sides=6)
        s.tube("plank", [base + ux * (L + .1) - uy * .95, base + ux * (L + .1) + uy * .95], .035, sides=6)
        s.tube("plank", [o + ux * (hx + .85) - uy * .55 + [0, 0, 1.0], o + ux * (hx + .85) + uy * .55 + [0, 0, 1.0]], .03, sides=6)
    else:
        for sg in (-1, 1):
            s.tube(wheelc, [base + ux * L * .75 + uy * sg * .42, base + ux * (L + .25) + uy * sg * .42 + [0, 0, .12], o + ux * (hx - .5) + uy * sg * .41 + [0, 0, 1.02], o + ux * (hx + .45) + uy * sg * .36 + [0, 0, 1.08]], .03, sides=6)
        s.tube(wheelc, [base + ux * (L + .22) - uy * .42 + [0, 0, .11], base + ux * (L + .22) + uy * .42 + [0, 0, .11]], .03, sides=6)
    for h in ys:
        for sg in (-1, 1):
            s.tube("leather", [o + [seat[0] + .47, seat[1] + sg * .06, seat[2] + .30], o + [L + .6, h * .8 + sg * .12, 1.62], o + [hx + .50, h + sg * .20, 1.56]], .007, sides=4)
    return {"kind": "wagon", "back": -L - .15, "front": hx + 1.6 if kind != "buggy" else hx + 1.55, "half": W + .28 if team == 1 else 1.05, "axles": axles, "horses": [[hx, h] for h in ys],
            "riders": [[*seat, 0, "driver"]] + ([[seat[0], -.32, seat[2], 0, "any"]] if kind == "van" else [])}


def motor(s, x, y, z) -> dict:
    """An open motor car of about 1904 with a rear-entrance body. Several pass through the film; the make is not known."""
    s.part = "motor"
    o = np.array([x, y, z])
    f = frame(o, [1, 0, 0], [0, -1, 0])
    at = lambda u, v, w: o + [u, v, w]
    red, seatm = "paint_red", "leather"
    axles = []
    for i, u in enumerate((1.12, -1.02)):
        s.part = f"axle{i}"
        for sg in (-1, 1):
            wheel(s, at(u, sg * .68, .40), .37, [0, sg, 0], "paint_cream", 10)
            s.torus("dark", Frame(at(u, sg * .68, .40), np.array([1.0, 0, 0]), np.array([0, sg, 0.0])), 0, 0, .365, .365, .045, 0, seg=24, sides=7)
        s.tube("iron", [at(u, -.66, .40), at(u, .66, .40)], .03, sides=6)
        axles.append([u, .40])
    s.part = "motor"
    for sg in (-1, 1):
        s.tube("iron", [at(-1.45, sg * .36, .52), at(1.5, sg * .36, .52)], .035, sides=6)
        for u in (1.12, -1.02):                                               # mudguards
            q = np.linspace(.25, np.pi - .1, 9)
            for a, b in itertools.pairwise(q):
                P = [at(u + .47 * np.cos(t), sg * (.68 + d), .42 + .47 * np.sin(t)) for t, d in ((a, -.12), (a, .12), (b, .12), (b, -.12))]
                s.quad("paint_black", *P)
                s.quad("paint_black", *P[::-1])
        s.block("paint_black", f, -.55, .65, .44, .47, *sorted((sg * .55, sg * .82)), closed=True)
    # bonnet with a brass front, body tub, seats
    sec = lambda w, h: [(-w, .55), (-w, .55 + h * .7), (-w * .6, .55 + h), (w * .6, .55 + h), (w, .55 + h * .7), (w, .55)]
    for a, b in itertools.pairwise(sec(.34, .52)):
        s.quad(red, at(.72, a[0], a[1]), at(.72, b[0], b[1]), at(1.42, b[0] * .92, b[1] - .04), at(1.42, a[0] * .92, a[1] - .04))
    s.extrude("brass", frame(at(1.42, 0, 0), [0, 1, 0], [1, 0, 0]), Polygon([(a * .95, b - .03) for a, b in sec(.34, .52)]), 0, .05)
    s.face("dark", frame(at(1.42, 0, 0), [0, 1, 0], [1, 0, 0]), Polygon([(a * .78, .62 + (b - .55) * .78) for a, b in sec(.34, .52)]), .052)
    boxes(s, f, red, [(-1.45, .74, .55, .66, -.55, .55), (.66, .74, .66, 1.16, -.52, .52), (-.32, -.24, .66, 1.05, -.55, .55)])
    for sg in (-1, 1):
        g = Frame(at(0, sg * .56, 0), np.array([-sg, 0, 0.0]), np.array([0, sg, 0.0]))
        side = Polygon([(-1.5, .6), (.35, .6), (.35, .9), (.22, 1.0), (-.1, 1.02), (-.32, 1.18), (-.42, 1.02), (-.95, 1.05), (-1.42, 1.32), (-1.55, 1.28)])
        s.extrude(red, g, side if sg < 0 else Polygon([(-a, b) for a, b in side.exterior.coords]), -.05, 0)
        s.lathe("brass", at(1.30, sg * .47, 0)[:2], [(.0, z + .86), (.09, z + .88), (.1, z + .98), (.06, z + 1.06), (.02, z + 1.12), (0, z + 1.12)], seg=12)
        s.tube("iron", [at(1.30, sg * .32, .86), at(1.30, sg * .47, .88)], .015, sides=5)
    boxes(s, f, seatm, [(-.28, .22, .82, .98, -.5, .5), (-.38, -.28, .98, 1.36, -.5, .5), (-1.4, -.92, .82, 1.0, -.5, .5), (-1.5, -1.38, 1.0, 1.5, -.5, .5)])
    boxes(s, f, red, [(-1.55, -1.48, .55, 1.42, -.52, .52)])
    s.tube("brass", [at(.68, .24, .8), at(.38, .24, 1.22)], .018, sides=6)
    c = at(.37, .24, 1.23)
    s.tube("woodwork", [c + .19 * (np.cos(t) * np.array([0, 1.0, 0]) + np.sin(t) * np.array([.815, 0, .58])) for t in np.linspace(0, 2 * np.pi, 21)], .015, sides=6)
    return {"kind": "motor", "back": -1.7, "front": 1.65, "half": .85, "axles": axles, "horses": [], "riders": [[-.05, .25, .97, 0, "driver"], [-.05, -.25, .97, 0, "any"], [-1.12, .02, .99, 0, "any"]]}


def traffic(gz) -> tuple[dict, dict, dict]:
    """Every kind of vehicle once, each at a spot of its own where its light is worked out. The browser makes copies and drives them."""
    out, info = {}, {}
    Z = lambda x: float(gz(x))
    for x, y, n, line in ((-3.0, 1.9, 34, ("HAIGHT ST.  FERRIES & PARK", "paint_haight")), (96.0, -1.9, 117, ("HAYES ST.  FERRIES & PARK", "paint_hayes")), (-128.0, 1.9, 61, ("VALENCIA ST.  FERRIES", "paint_valencia", "VALENCIA"))):
        s = Solid()
        cable_car(s, x, y, Z(x), n, *line)
        sides = [[u, sg * .42, 1.21, sg * 90, "any"] for u in (-3.8, -3.15, 3.15, 3.8) for sg in (-1, 1)]
        out[f"go-car{n}"] = s
        info[f"go-car{n}"] = {"kind": "cable", "home": [x, y, Z(x)], "back": -4.6, "front": 4.6, "half": 1.25, "axles": [], "horses": [], "riders": sides + [[3.35, 0, .79, 0, "stand"], [-2.95, 0, .79, 180, "stand"]]}
    for x, y, k in ((-71.0, -5.4, "van"), (34.0, 5.4, "dray"), (14.0, -5.4, "buggy"), (-96.0, 5.4, "express"), (62.0, -5.4, "motor")):
        s = Solid()
        d = motor(s, x, y, Z(x)) if k == "motor" else wagon(s, x, y, Z(x), k)
        out[f"go-{k}"], info[f"go-{k}"] = s, d | {"home": [x, y, Z(x)]}
    note = {"cable": {"level": "inferred", "sources": ["film-prelinger-4k", "loc-2002698585", "sfmta-rainbow"], "note": "Cars like this fill the film; number 34 is legible there and 117 in a 1905 photograph. Each line had its own colour: bright red for Haight, dark green for Hayes, sky blue for Valencia. Which line these numbers ran on, the lettering, their timing and exact sizes are guesses."},
            "wagon": {"level": "inferred", "sources": ["film-prelinger-4k", "hecht-562"], "note": "Delivery vans, covered express wagons, flat drays and buggies are common in the film and in a 1905 photograph. This one's place, colours and lettering are invented."},
            "motor": {"level": "inferred", "sources": ["film-prelinger-4k"], "note": "Several open motor cars pass through the film. The make is not known, so the shape is a typical one of about 1904, and its place is invented."}}
    ev = {f"{n}|{p}": note[info[n]["kind"]] for n, s in out.items() for p in {q for _, q in s.data}}
    return out, info, ev


__all__ = ["distant", "fronts", "ground", "neighbours", "traffic"]

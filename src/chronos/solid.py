"""Small geometry kit for building facades: flat pieces with holes, mouldings, turned shapes.

World axes are metres: x along the street, y to the left of it, z up. Every triangle belongs to a (material, part)
pair, so a part of a building can be traced back to its evidence.
"""
from __future__ import annotations

import itertools
from collections import defaultdict
from dataclasses import dataclass, field

import mapbox_earcut as earcut
import numpy as np
import shapely
from shapely.geometry import MultiPolygon, Polygon, box
from shapely.ops import unary_union

Z = np.array([0, 0, 1.0])


@dataclass
class Frame:
    """A wall plane. `u` runs left to right seen from outside, `n` points outwards."""
    origin: np.ndarray
    u: np.ndarray
    n: np.ndarray
    v: np.ndarray = field(default_factory=lambda: Z.copy())        # upwards; along the ground for paving

    def at(self, u, z, d) -> np.ndarray:
        u, z, d = np.broadcast_arrays(*(np.asarray(a, float) for a in (u, z, d)))
        return self.origin + u[..., None] * self.u + z[..., None] * self.v + d[..., None] * self.n

    def shift(self, u=0.0, z=0.0, d=0.0) -> Frame:
        return Frame(self.at(u, z, d), self.u, self.n, self.v)


def frame(origin, u, n) -> Frame:
    """A wall plane. Seen from outside, u runs to the right, so u x up must equal the outward direction n."""
    u, n = np.asarray(u, float), np.asarray(n, float)
    if np.cross(u, Z) @ n < 0.99:
        raise ValueError("wall plane is inside out: u should run to the right as seen from outside")
    return Frame(np.asarray(origin, float), u, n)


def ground(z: float = 0.0) -> Frame:
    """The street as a drawing plane: u is x, the second axis is y, and pieces are pushed upwards."""
    return Frame(np.array([0, 0, z]), np.array([1.0, 0, 0]), Z.copy(), np.array([0, 1.0, 0]))


def arch(uc: float, w: float, z0: float, z1: float, seg: int = 14) -> Polygon:
    """An opening with a round head: centre, width, sill and crown height."""
    r = w / 2
    a = np.linspace(0, np.pi, seg + 1)
    return Polygon([(uc - r, z0), (uc + r, z0), *zip(uc + r * np.cos(a), z1 - r + r * np.sin(a), strict=True)])


def rect(uc: float, w: float, z0: float, z1: float) -> Polygon:
    return box(uc - w / 2, z0, uc + w / 2, z1)


def polygons(g) -> list[Polygon]:
    if g.is_empty:
        return []
    if isinstance(g, Polygon):
        return [g]
    return [p for p in (g.geoms if hasattr(g, "geoms") else []) if isinstance(p, Polygon) and p.area > 1e-6]


def tiles(p: Polygon, cell: float) -> list[Polygon]:
    """Cut a shape along a regular grid. Neighbouring tiles share their corner points, so no gaps open up."""
    x0, y0, x1, y1 = p.bounds
    if not cell or max(x1 - x0, y1 - y0) <= 1.3 * cell:
        return [p]
    xs, ys = (np.arange(np.floor(a / cell), np.ceil(b / cell - 1e-9)) * cell for a, b in ((x0, x1), (y0, y1)))
    gx, gy = np.meshgrid(xs, ys)
    cells = shapely.box(gx.ravel(), gy.ravel(), gx.ravel() + cell, gy.ravel() + cell)
    shapely.prepare(p)
    inside = shapely.contains_properly(p, cells)
    cut = shapely.intersection(p, cells[~inside & shapely.intersects(p, cells)])
    return [*cells[inside], *(q for g in cut for q in polygons(g))]


def ring(p: Polygon, width: float) -> Polygon | MultiPolygon:
    """A flat border of the given width around a shape, with square corners."""
    return p.buffer(width, join_style="mitre").difference(p)


class Solid:
    def __init__(self):
        self.data = defaultdict(lambda: ([], [], [], []))     # (material, part) -> vertices, normals, uvs, triangles
        self.count = defaultdict(int)
        self.part = "part"
        self.cell = 0.0               # split anything larger than this, so light stored at corners can vary across it

    # -- basic pieces -------------------------------------------------------------------------------------------
    def add(self, mat: str, v, n, uv, tri) -> None:
        key = (mat, self.part)
        V, N, U, T = self.data[key]
        V.append(np.asarray(v, float).reshape(-1, 3))
        N.append(np.asarray(n, float).reshape(-1, 3))
        U.append(np.asarray(uv, float).reshape(-1, 2))
        T.append(np.asarray(tri, int).reshape(-1, 3) + self.count[key])
        self.count[key] += len(V[-1])

    def quad(self, mat: str, a, b, c, d, uv=None) -> None:
        """Corners anticlockwise seen from the front."""
        p = np.array([a, b, c, d], float)
        n = np.cross(p[2] - p[0], p[3] - p[1])
        k = np.linalg.norm(n)
        if k < 1e-10:
            return
        n /= k
        uv = planar_uv(p, n) if uv is None else np.asarray(uv, float)
        nu = nv = 1
        if self.cell:
            e = np.linalg.norm(np.roll(p, -1, 0) - p, axis=1)
            nu, nv = (max(1, int(np.ceil(max(q) / self.cell - .2))) for q in ((e[0], e[2]), (e[1], e[3])))
        if nu * nv == 1:
            self.add(mat, p, np.tile(n, (4, 1)), uv, [[0, 1, 2], [0, 2, 3]])
            return
        s, t = (q.ravel()[:, None] for q in np.meshgrid(np.linspace(0, 1, nu + 1), np.linspace(0, 1, nv + 1)))
        w = np.hstack([(1 - s) * (1 - t), s * (1 - t), s * t, (1 - s) * t])
        i = (np.arange(nu)[None] + (nu + 1) * np.arange(nv)[:, None]).ravel()
        self.add(mat, w @ p, np.tile(n, (len(w), 1)), w @ uv,
                 np.vstack([np.c_[i, i + 1, i + nu + 2], np.c_[i, i + nu + 2, i + nu + 1]]))

    def quad_facing(self, mat: str, target, a, b, c, d) -> None:
        """A quad turned so that it faces a given point, for the insides of recesses."""
        n = np.cross(np.subtract(c, a), np.subtract(d, b))
        self.quad(mat, *((a, b, c, d) if n @ (np.asarray(target) - a) > 0 else (d, c, b, a)))

    def face(self, mat: str, f: Frame, shape, d: float) -> None:
        """A flat shape on the wall plane, possibly with holes."""
        for p in (q for g in polygons(shape) for q in tiles(g, self.cell)):
            rings = [np.array(r.coords)[:-1] for r in (p.exterior, *p.interiors)]
            v = np.vstack(rings)
            t = earcut.triangulate_float64(v, np.cumsum([len(r) for r in rings]).astype(np.uint32)).reshape(-1, 3)
            e1, e2 = v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]
            flip = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0] < 0
            t[flip] = t[flip][:, ::-1]
            w = f.at(v[:, 0], v[:, 1], d)
            self.add(mat, w, np.tile(f.n, (len(v), 1)), planar_uv(w, f.n), t)

    def extrude(self, mat: str, f: Frame, shape, d0: float, d1: float, bevel: float = 0.0) -> None:
        """Push a shape out from depth d0 to d1. Holes get side walls too, which makes window reveals."""
        for p in polygons(shape):
            top = p
            if bevel:
                top = p.buffer(-bevel, join_style="mitre")
                if not isinstance(top, Polygon) or top.is_empty or len(top.interiors) != len(p.interiors) \
                        or len(top.exterior.coords) != len(p.exterior.coords):
                    top, bevel = p, 0.0
            for r, outer in ((p.exterior, True), *((i, False) for i in p.interiors)):
                c = np.array(r.coords)
                if (_area(c) > 0) != outer:
                    c = c[::-1]
                e = d1 - bevel
                for (u0, z0), (u1, z1) in itertools.pairwise(c):
                    self.quad(mat, f.at(u0, z0, e), f.at(u0, z0, d0), f.at(u1, z1, d0), f.at(u1, z1, e))
            if bevel:
                self._bevel(mat, f, p, bevel, d1)
            self.face(mat, f, top, d1)

    def _bevel(self, mat, f, p, b, d1) -> None:
        for r, outer in ((p.exterior, True), *((i, False) for i in p.interiors)):
            c = np.array(r.coords)[:-1]
            if (_area(np.vstack([c, c[:1]])) > 0) != outer:
                c = c[::-1]
            t = np.roll(c, -1, 0) - c
            t /= np.linalg.norm(t, axis=1, keepdims=True)
            nrm = np.c_[-t[:, 1], t[:, 0]]                          # points into the solid
            m = nrm + np.roll(nrm, 1, 0)
            m /= np.maximum((m * nrm).sum(1, keepdims=True), 0.2)
            q = c + b * m
            for i in range(len(c)):
                j = (i + 1) % len(c)
                self.quad(mat, f.at(*q[i], d1), f.at(*c[i], d1 - b), f.at(*c[j], d1 - b), f.at(*q[j], d1))

    def block(self, mat: str, f: Frame, u0, u1, z0, z1, d0, d1, bevel=0.0, closed=False) -> None:
        """A box standing out from a wall. Its back is left open unless `closed`, since walls usually hide it."""
        self.extrude(mat, f, box(u0, z0, u1, z1), d0, d1, bevel=bevel)
        if closed:
            self.face(mat, Frame(f.at(0, 0, d0), -f.u, -f.n), box(-u1, z0, -u0, z1), 0)

    # -- mouldings and turned shapes ----------------------------------------------------------------------------
    def moulding(self, mat: str, plan, profile, closed: bool = True, outward: float = 1.0) -> None:
        """Sweep a profile [(out, z), ...] along a plan outline, mitred at corners. Plan is anticlockwise from above."""
        c = np.asarray(plan, float)
        n = len(c)
        e = np.roll(c, -1, 0) - c
        e /= np.maximum(np.linalg.norm(e, axis=1, keepdims=True), 1e-12)
        nrm = np.c_[e[:, 1], -e[:, 0]] * outward
        if closed:
            m = nrm + np.roll(nrm, 1, 0)
        else:
            nrm[-1] = nrm[-2]
            m = nrm + np.vstack([nrm[:1], nrm[:-1]])
        m /= np.maximum((m * nrm).sum(1, keepdims=True), 0.2)
        pr = np.asarray(profile, float)
        for i in range(n if closed else n - 1):
            j = (i + 1) % n
            for (o0, z0), (o1, z1) in itertools.pairwise(pr):
                a = np.r_[c[i] + m[i] * o0, z0]
                b = np.r_[c[j] + m[j] * o0, z0]
                cc = np.r_[c[j] + m[j] * o1, z1]
                d = np.r_[c[i] + m[i] * o1, z1]
                self.quad(mat, a, b, cc, d)
        if not closed:
            for i, s in ((0, -1), (n - 1, 1)):
                fan = np.array([np.r_[c[i] + m[i] * o, z] for o, z in pr])
                k = np.vstack([fan, np.r_[c[i], pr[-1][1]][None], np.r_[c[i], pr[0][1]][None]])
                t = np.array([[0, a, a + 1] for a in range(1, len(k) - 1)])
                nn = np.r_[e[min(i, n - 2)] * s, 0]
                got = np.cross(k[1] - k[0], k[2] - k[0])
                if got @ nn < 0:
                    t = t[:, ::-1]
                self.add(mat, k, np.tile(nn, (len(k), 1)), planar_uv(k, nn), t)

    def lathe(self, mat: str, centre, profile, seg: int = 32, start: float = 0.0, sweep: float = 2 * np.pi,
              smooth: bool = True, crease: float = 35.0, flutes: int = 0, flute_depth: float = 0.0) -> None:
        """Turn a profile [(radius, z), ...] about a vertical axis."""
        pr = np.asarray(profile, float)
        a = start + np.linspace(0, sweep, seg + 1)
        rmax = max(pr[:, 0].max(), 1e-6)
        ca, sa = np.cos(a), np.sin(a)
        dirs = np.diff(pr, axis=0)
        ln = np.maximum(np.linalg.norm(dirs, axis=1, keepdims=True), 1e-12)
        pn = np.c_[dirs[:, 1], -dirs[:, 0]] / ln
        rip = 1 - flute_depth * np.abs(np.sin(a * flutes / 2)) if flutes else np.ones_like(a)
        for k in range(len(pr) - 1):
            n0 = n1 = pn[k]
            if smooth:
                lim = np.cos(np.radians(crease))
                if k > 0 and pn[k] @ pn[k - 1] > lim:
                    n0 = pn[k] + pn[k - 1]
                if k < len(pn) - 1 and pn[k] @ pn[k + 1] > lim:
                    n1 = pn[k] + pn[k + 1]
            n0, n1 = n0 / np.linalg.norm(n0), n1 / np.linalg.norm(n1)
            r0, r1 = pr[k, 0] * rip, pr[k + 1, 0] * rip
            v = np.vstack([np.c_[r0 * ca, r0 * sa, np.full_like(a, pr[k, 1])],
                           np.c_[r1 * ca, r1 * sa, np.full_like(a, pr[k + 1, 1])]]) + np.r_[centre, 0][:3]
            if smooth:
                nn = np.vstack([np.c_[n0[0] * ca, n0[0] * sa, np.full_like(a, n0[1])],
                                np.c_[n1[0] * ca, n1[0] * sa, np.full_like(a, n1[1])]])
                uv = np.vstack([np.c_[a * rmax, np.full_like(a, pr[k, 1])], np.c_[a * rmax, np.full_like(a, pr[k + 1, 1])]])
                i = np.arange(seg)
                t = np.vstack([np.c_[i, i + 1, i + seg + 2], np.c_[i, i + seg + 2, i + seg + 1]])
                self.add(mat, v, nn, uv, t)
            else:
                for i in range(seg):
                    self.quad(mat, v[i], v[i + 1], v[i + seg + 2], v[i + seg + 1])

    def torus(self, mat: str, f: Frame, uc, zc, ru, rz, tube, d, seg=28, sides=8) -> None:
        """An oval ring lying on the wall plane."""
        a, b = np.linspace(0, 2 * np.pi, seg + 1), np.linspace(0, 2 * np.pi, sides + 1)
        A, B = np.meshgrid(a, b, indexing="ij")
        nu, nz = np.cos(A) * np.cos(B), np.sin(A) * np.cos(B)
        v = f.at(uc + np.cos(A) * ru + nu * tube, zc + np.sin(A) * rz + nz * tube, d + np.sin(B) * tube)
        n = nu[..., None] * f.u + nz[..., None] * Z + np.sin(B)[..., None] * f.n
        self._grid(mat, v, n)

    def ellipsoid(self, mat: str, centre, radii, axes=None, seg=20, rows=12) -> None:
        a, b = np.meshgrid(np.linspace(0, 2 * np.pi, seg + 1), np.linspace(-np.pi / 2, np.pi / 2, rows + 1), indexing="ij")
        u = np.stack([np.cos(a) * np.cos(b), np.sin(a) * np.cos(b), np.sin(b)], -1)
        axes = np.eye(3) if axes is None else np.asarray(axes, float)
        r = np.asarray(radii, float)
        n = (u / r) @ axes
        self._grid(mat, np.asarray(centre, float) + (u * r) @ axes, n / np.linalg.norm(n, axis=-1, keepdims=True))

    def tube(self, mat: str, path, radius, sides=8) -> None:
        """A round bar along a 3D path; radius may vary."""
        p = np.asarray(path, float)
        r = np.broadcast_to(np.asarray(radius, float), len(p))
        t = np.gradient(p, axis=0)
        t /= np.linalg.norm(t, axis=1, keepdims=True)
        axes = np.array([[0, 0, 1.0], [1.0, 0, 0], [0, 1.0, 0]])             # the first that no part of the path runs along, else the best
        along = np.abs(t @ axes.T).max(0)
        ref = axes[np.argmax(along < 0.9) if (along < 0.9).any() else np.argmin(along)]
        b = np.linspace(0, 2 * np.pi, sides + 1)
        V, N = [], []
        for q, k, tt in zip(p, r, t, strict=True):
            s = np.cross(tt, ref)
            s /= np.linalg.norm(s)
            w = np.cross(tt, s)
            n = np.cos(b)[:, None] * s + np.sin(b)[:, None] * w
            V.append(q + n * k)
            N.append(n)
        self._grid(mat, np.array(V), np.array(N))

    def _grid(self, mat, v, n) -> None:
        h, w = v.shape[:2]
        i = (np.arange(h - 1)[:, None] * w + np.arange(w - 1)[None]).ravel()
        t = np.vstack([np.c_[i, i + w, i + w + 1], np.c_[i, i + w + 1, i + 1]])
        V, N = v.reshape(-1, 3), n.reshape(-1, 3)
        g = np.cross(V[t[:, 1]] - V[t[:, 0]], V[t[:, 2]] - V[t[:, 0]])
        if (g * N[t].mean(1)).sum() < 0:
            t = t[:, ::-1]
        d1 = np.r_[0, np.cumsum(np.linalg.norm(np.diff(v[:, 0], axis=0), axis=1))]
        d2 = np.r_[0, np.cumsum(np.linalg.norm(np.diff(v[min(h // 2, h - 1)], axis=0), axis=1))]
        self.add(mat, V, N, np.stack(np.broadcast_arrays(d1[:, None], d2[None]), -1), t)

    # -- output -------------------------------------------------------------------------------------------------
    def merged(self) -> dict:
        """All pieces joined by material and part, without triangles that have no area (such as at the tip of a cone)."""
        out = {}
        for k, d in self.data.items():
            v, n, uv, t = (np.vstack(x) for x in d)
            a = np.linalg.norm(np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]), axis=1)
            out[k] = v, n, uv, t[a > 1e-9]
        return out

    def move(self, x: float = 0.0, y: float = 0.0, z: float = 0.0) -> None:
        """Shift everything built so far."""
        for d in self.data.values():
            d[0][:] = [v + [x, y, z] for v in d[0]]

    def triangles(self) -> int:
        return sum(len(d[3]) for d in self.merged().values())

    def save(self, path) -> None:
        out = {}
        for i, ((mat, part), (v, n, uv, t)) in enumerate(self.merged().items()):
            out |= {f"{i}|{mat}|{part}|v": v.astype(np.float32), f"{i}|{mat}|{part}|n": n.astype(np.float32),
                    f"{i}|{mat}|{part}|uv": uv.astype(np.float32), f"{i}|{mat}|{part}|t": t.astype(np.int32)}
        np.savez(path, **out)


def _area(c: np.ndarray) -> float:
    return 0.5 * float((c[:-1, 0] * c[1:, 1] - c[1:, 0] * c[:-1, 1]).sum())


def planar_uv(p: np.ndarray, n: np.ndarray) -> np.ndarray:
    """Texture coordinates in metres, projected along the axis the face looks along."""
    k = int(np.argmax(np.abs(n)))
    return p[:, [1, 2]] if k == 0 else p[:, [0, 2]] if k == 1 else p[:, [0, 1]]


__all__ = ["Frame", "Solid", "arch", "box", "frame", "ground", "polygons", "rect", "ring", "tiles", "unary_union"]

"""Look at the model from many places on the street and count surfaces seen from behind. Those would be holes in the browser.

usage: python scripts/scene/check_faces.py       exits with an error if any one piece accounts for more than 0.05% of them.
Thin leaves such as awnings, wagon covers and sign letters always give a few.
"""
import sys
from collections import Counter

import bake
import numpy as np


def main() -> int:
    from embreex import rtcore_scene
    from embreex.mesh_construction import TriangleMesh
    m = bake.load()
    v = m["V"][m["T"]].astype(np.float64)
    ng = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])
    # thin leaves are drawn twice, once for each side; meeting either copy is fine
    _, idx, cnt = np.unique(np.round(v.mean(1) * 2000).astype(np.int64), axis=0, return_inverse=True, return_counts=True)
    two_sided = cnt[idx.ravel()] > 1
    scene = rtcore_scene.EmbreeScene()
    TriangleMesh(scene, m["V"][m["T"]])
    starts = np.array([p["t"][0] for p in m["parts"]])
    rng = np.random.default_rng(3)
    bad, where, total = Counter(), {}, 0
    for x, y, z in [(-24, -6, 1.7), (-86, -6, 1.7), (-47.6, -9, 1.7), (-47.6, -16.5, 1.7), (-22, -30, 1.7), (-52, 14, 1.7), (-70, 5, 40), (-10, -5, 60), (-47, 10, 95), (-90, -40, 90), (-47, -75, 80), (10, -40, 75),
                    (5, 5, 1.7), (60, -6, 1.7), (110, 5, 1.7), (175, 0, 1.7), (22, 24, 1.7), (-110, 5, 1.7), (-25, -60, 1.7), (30, -13.5, 1.7), (100, 0, 70)]:
        d = rng.normal(size=(150000, 3))
        d[:, 2] = np.abs(d[:, 2]) * (1 if z < 5 else -.4)
        aim = (np.array([-47.5, -29, 45 if z < 5 else 60]) if x < 0 else np.array([[60, 30, 20], [60, -25, 20], [150, 25, 25], [0, -30, 18]][int(abs(x)) % 4])) - [x, y, z]
        d[::2] = aim / np.linalg.norm(aim) + .45 * rng.normal(size=(75000, 3))
        d = (d / np.linalg.norm(d, axis=1, keepdims=True)).astype(np.float32)
        q = scene.run(np.tile(np.array([[x, y, z]], np.float32), (len(d), 1)), d, query="INTERSECT", output=1)
        h = q["primID"] >= 0
        p = q["primID"][h]
        back = ((ng[p] * d[h]).sum(1) > 0) & ~two_sided[p]
        total += int(h.sum())
        for i, pr, t, dd in zip(np.searchsorted(starts, p[back], "right") - 1, p[back], q["tfar"][h][back], d[h][back], strict=True):
            n = m["parts"][i]["name"]
            bad[n] += 1
            where.setdefault(n, []).append((*(np.array([x, y, z]) + t * dd).round(1).tolist(), *(ng[pr] / np.linalg.norm(ng[pr])).round(1).tolist()))
    share = sum(bad.values()) / total
    print(f"{sum(bad.values())} of {total:,} sight lines ({share:.3%}) meet a surface from behind")
    for n, c in bad.most_common(12):
        print(f"  {n:28} {c:6}  place and direction, e.g. {[p for p, _ in Counter(where[n]).most_common(3)]}")
    return int(max(bad.values(), default=0) / total > 5e-4)


if __name__ == "__main__":
    sys.exit(main())

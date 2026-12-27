"""Gather what the browser needs into build/web: textures, sky, evidence, historical views, and three.js."""
import hashlib
import json
import shutil
import subprocess
import tarfile
from pathlib import Path

import cv2
import numpy as np
from textures import noise

from chronos.acquire import load_catalog

ROOT = Path(__file__).resolve().parents[2]
SRC, OUT = ROOT / "build/scene", ROOT / "build/web"
THREE = ("0.188.0", "19a8af9aa8006a772177925cc37a95d8163a1f05a3909b180c8b86ecc1c534089516aac9263814b5947ec1f08d3487e859bee9146708e67cb0cdf7b2bc26a662")
# film frames kept for checking the result: none of them is in data/measurements/frames_used.json
CHECK = [f"prelinger_{n:06}" for n in (5960, 6042, 6125, 6207, 6252, 6282, 6485, 6545, 6635, 6725, 6800, 6905, 7010, 7100, 7212, 7340)] + [f"loc_{n:06}" for n in (4694, 4753, 4827, 4899, 5098, 5166, 5232)]
BEHIND = {"hecht_1905": ["n-756", "n-764", "n-780"], "west_side": ["phelan"]}         # taken from upstairs windows; these would block the view
VIEWS = ["hecht_1905", "loc_005002", "prelinger_006320", "prelinger_006560", "prelinger_006762", "west_side", "portrait"]


def three() -> None:
    """three.js (MIT licence), pinned and checked, so the walk-through works without internet afterwards."""
    ver, want = THREE
    tgz = ROOT / f"data/raw/software/three-{ver}.tgz"
    if not tgz.exists():
        tgz.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["curl", "-sfL", "-m", "180", "-o", str(tgz), f"https://registry.npmjs.org/three/-/three-{ver}.tgz"], check=True)
    if hashlib.sha512(tgz.read_bytes()).hexdigest() != want:
        raise SystemExit(f"{tgz} does not match its checksum")
    keep = {f"package/{p}": p.split("/")[-1] if "build" in p or p == "LICENSE" else p.replace("examples/jsm/", "") for p in
            ("LICENSE", "build/three.module.js", "build/three.core.js", "examples/jsm/loaders/GLTFLoader.js", "examples/jsm/loaders/HDRLoader.js",
             "examples/jsm/utils/BufferGeometryUtils.js", "examples/jsm/utils/SkeletonUtils.js")}
    with tarfile.open(tgz) as t:
        for src, dst in keep.items():
            p = OUT / "three" / dst
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(t.extractfile(src).read())


def main() -> None:
    (OUT / "views").mkdir(parents=True, exist_ok=True)
    three()
    shutil.copytree(ROOT / "build/textures", OUT / "textures", dirs_exist_ok=True)
    n = np.dstack([noise(512, b, 40 + i) for i, b in enumerate((1.9, 1.3, .8))])      # blotches, mottling, speckle
    cv2.imwrite(str(OUT / "textures/grime.png"), np.clip(127.5 + 45 * n, 0, 255).astype(np.uint8))
    for f in ("walk.json", "names.json"):
        shutil.copy(SRC / f, OUT / f)
    titles = {i["id"]: f"{i['title']} ({i['archive'].split(',')[0].split(' (')[0]})" for i in load_catalog()}
    ev = json.loads((SRC / "evidence.json").read_text())
    for e in ev.values():
        e["sources"] = [titles[s] for s in e["sources"]]
    (OUT / "evidence.json").write_text(json.dumps(ev))
    cams = json.loads((SRC / "cameras.json").read_text())
    allc = {c["name"]: c for c in cams["photos"] + cams["film"] + cams["extra"]}
    views = []
    for v in VIEWS:
        if v not in allc or not (ROOT / allc[v]["image"]).exists():        # needs `chronos acquire`, `frames` and `sfm`, or a picture that is not public
            print("left out of the comparison, no picture here:", v)
            continue
        c = dict(allc[v])
        im = cv2.imread(str(ROOT / c["image"]), 0)
        k = min(1, 1800 / max(im.shape))
        cv2.imwrite(str(OUT / f"views/{v}.jpg"), cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 86])
        c["label"] = {"loc": "1906 film, Library of Congress scan", "pre": "1906 film, Internet Archive scan", "wes": "Photograph, 1900, Library of Congress 2015647623", "por": "Photograph, 1900, Library of Congress 2018645151", "hec": "Photograph by T. E. Hecht, March 1905"}[v[:3]]
        c["image"] = f"views/{v}.jpg"
        if v in BEHIND:
            c["hide"] = BEHIND[v]
        views.append(c)
    (OUT / "views.json").write_text(json.dumps({"compare": views, "eye": cams["extra"], "check": [c for c in cams["film"] if c["name"] in (*CHECK, "prelinger_006297")] + [allc["north_1902"]]}))
    print("packaged", len(views), "historical views")


if __name__ == "__main__":
    main()

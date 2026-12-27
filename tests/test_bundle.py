import json
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/scene"))
import bundle


def test_download_keeps_every_byte_and_leaves_private_pictures_out(tmp_path):
    for f in ("web/index.html", "web/app.js", "web/crowd.js", "LICENSE", "build/web/scene.glb", "build/web/views/loc.jpg", "build/web/views/hecht_1905.jpg", "build/web/views/stale.jpg"):
        p = tmp_path / f
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(f.encode() * 50)
    views = {"compare": [{"name": "loc", "image": "views/loc.jpg"}, {"name": "hecht_1905", "image": "views/hecht_1905.jpg"}], "eye": [], "check": []}
    (tmp_path / "build/web/views.json").write_text(json.dumps(views))
    names = bundle.pack(tmp_path, tmp_path / "out/x.zip")
    assert not [n for n in names if "hecht" in n or "stale" in n]
    with zipfile.ZipFile(tmp_path / "out/x.zip") as z:
        top = bundle.NAME
        assert z.read(f"{top}/scene/scene.glb") == (tmp_path / "build/web/scene.glb").read_bytes()
        assert [v["name"] for v in json.loads(z.read(f"{top}/scene/views.json"))["compare"]] == ["loc"]
        compile(z.read(f"{top}/start.py"), "start.py", "exec")
        assert f"{top}/LICENSE" in names

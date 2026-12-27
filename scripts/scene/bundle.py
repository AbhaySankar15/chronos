"""Pack the built walk-through into one zip that anybody can download and open.

usage: chronos bundle     (after chronos scene)     writes build/release/market-street-1906.zip
Files are stored byte for byte, so nothing loses quality. Pictures that may not be passed on are left out.
"""
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PRIVATE = {"hecht_1905"}                    # the library asks for permission before its scans are reused
NAME = "market-street-1906"
START = '''"""Open the walk-through in a browser. Needs Python 3 and nothing else: python3 start.py"""
import functools
import http.server
import webbrowser
from pathlib import Path


class Handler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, ".js": "text/javascript", ".glb": "model/gltf-binary", ".hdr": "application/octet-stream"}

    def log_message(self, *a):
        pass


class Server(http.server.ThreadingHTTPServer):
    request_queue_size = 128
    daemon_threads = True


handler = functools.partial(Handler, directory=str(Path(__file__).resolve().parent))
for port in range(8906, 8926):
    try:
        server = Server(("127.0.0.1", port), handler)       # this computer only
        break
    except OSError:
        continue
else:
    raise SystemExit("No free port between 8906 and 8925.")
url = f"http://127.0.0.1:{port}/"
print(f"Market Street, April 1906: {url}\\nUse Chrome. Press Ctrl+C here to stop.")
webbrowser.open(url)
try:
    server.serve_forever()
except KeyboardInterrupt:
    pass
'''
READ = """MARKET STREET AT THIRD, SAN FRANCISCO, APRIL 1906

To open it: in a terminal, go to this folder and run

    python3 start.py          (on Windows: py start.py)

It opens in your browser. It has been tested in Chrome on a Mac with an M3 chip; it needs a keyboard and mouse.

W A S D and mouse   walk and look; hold Shift to go faster
E                   colour everything by how it is known; point at something to read why
P                   take the people and traffic away, or bring them back
C                   stand where the old camera stood and compare
Esc                 menu

The people and traffic are invented. Most colours, shop windows, doors and backs of buildings are guesses. Press E to see which.

Credits
Film: "A Trip Down Market Street Before the Fire", 1906, Library of Congress (public domain); second scan from Prelinger Archives, via the Internet Archive.
Photographs of 1900: Library of Congress 2015647623 and 2018645151, no known restrictions.
Building plots: 1905 Sanborn atlas, San Francisco Public Library, scanned by the David Rumsey Map Collection. No map image is included.
Some modern building outlines: (c) OpenStreetMap contributors, ODbL.
Textures and sky: Poly Haven, CC0. Body shapes: MakeHuman, CC0. Drawing: three.js, MIT (scene/three/LICENSE).
"""


def public(views: dict) -> dict:
    """The list of comparison pictures without those that may not be passed on."""
    return {**views, "compare": [v for v in views["compare"] if v["name"] not in PRIVATE]}


def pack(root: Path, out: Path) -> list[str]:
    """Write the zip and return the names in it."""
    built = root / "build/web"
    views = public(json.loads((built / "views.json").read_text()))
    shown = {v["image"] for v in views["compare"]}
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for f in ("index.html", "app.js", "crowd.js"):
            z.write(root / "web" / f, f"{NAME}/{f}")
        for p in sorted(built.rglob("*")):
            rel = p.relative_to(built).as_posix()
            if not p.is_file() or p.name.startswith(".") or rel == "views.json" or (rel.startswith("views/") and rel not in shown):
                continue
            z.write(p, f"{NAME}/scene/{rel}")
        z.writestr(f"{NAME}/scene/views.json", json.dumps(views))
        z.writestr(f"{NAME}/start.py", START)
        z.writestr(f"{NAME}/README.txt", READ)
        z.write(root / "LICENSE", f"{NAME}/LICENSE")
        return z.namelist()


def main() -> int:
    if not (ROOT / "build/web/scene.glb").exists():
        print("The scene has not been built yet. Run: chronos scene")
        return 1
    out = ROOT / f"build/release/{NAME}.zip"
    names = pack(ROOT, out)
    print(f"{out}: {len(names)} files, {out.stat().st_size / 1e6:.0f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())

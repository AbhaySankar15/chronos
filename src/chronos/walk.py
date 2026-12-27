"""Serve the walk-through to a browser on this computer only."""
from __future__ import annotations

import functools
import http.server
import webbrowser
from pathlib import Path
from typing import ClassVar


class Handler(http.server.SimpleHTTPRequestHandler):
    extensions_map: ClassVar[dict] = {**http.server.SimpleHTTPRequestHandler.extensions_map, ".js": "text/javascript", ".glb": "model/gltf-binary", ".hdr": "application/octet-stream"}

    def __init__(self, *a, root: Path, **k):
        self.root = root
        super().__init__(*a, directory=str(root / "web"), **k)

    def translate_path(self, path: str) -> str:
        """/scene/... is the generated data in build/web; everything else is the viewer in web/."""
        if path.startswith("/scene/"):
            self.directory = str(self.root / "build/web")
            path = path[len("/scene"):]
        else:
            self.directory = str(self.root / "web")
        return super().translate_path(path)

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def log_message(self, *a) -> None:
        pass


class Server(http.server.ThreadingHTTPServer):
    request_queue_size = 128                       # the browser asks for some thirty files at once
    daemon_threads = True


def server(root: Path, port: int) -> Server:
    make = functools.partial(Handler, root=root)
    for p in range(port, port + 20):
        try:
            return Server(("127.0.0.1", p), make)
        except OSError:
            continue
    raise OSError(f"no free port from {port} to {port + 19}")


def serve(root: Path, port: int = 8906, browser: bool = True) -> int:
    if not (root / "build/web/scene.glb").exists():
        print("The scene has not been built yet. Run: chronos scene")
        return 1
    s = server(root, port)
    url = f"http://127.0.0.1:{s.server_address[1]}/"
    print(f"Market Street, April 1906: {url}\nPress Ctrl+C to stop.")
    if browser:
        webbrowser.open(url)
    try:
        s.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        s.server_close()
    return 0

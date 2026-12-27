import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest
import yaml

from chronos.acquire import load_catalog
from chronos.walk import server

ROOT = Path(__file__).resolve().parents[1]
FILM = {"film-loc-00694408", "film-prelinger-4k"}


def claims():
    call = yaml.safe_load((ROOT / "data/measurements/facades/call.yaml").read_text())
    street = yaml.safe_load((ROOT / "data/measurements/street.yaml").read_text())
    yield from call["evidence"].items()
    for k, v in street.items():
        if k.endswith("evidence"):
            yield k, v
        elif isinstance(v, dict) and "evidence" in v:
            yield k, v["evidence"]


@pytest.mark.parametrize("name,claim", list(claims()))
def test_every_part_says_how_it_is_known(name, claim):
    known = {i["id"] for i in load_catalog()}
    assert claim["note"] and set(claim["sources"]) <= known
    # two scans of one film count once, and so do two scans of one photograph
    independent = {"film" if s in FILM else s.removesuffix("-master") for s in claim["sources"]}
    need = {"corroborated": 2, "observed": 1, "inferred": 1, "hypothetical": 0}[claim["level"]]
    assert len(independent) >= need


def test_server_serves_viewer_and_nothing_outside(tmp_path):
    (tmp_path / "web").mkdir()
    (tmp_path / "build/web").mkdir(parents=True)
    (tmp_path / "web/index.html").write_text("viewer")
    (tmp_path / "build/web/walk.json").write_text("{}")
    (tmp_path / "secret.txt").write_text("no")
    s = server(tmp_path, 18906)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{s.server_address[1]}"
    get = lambda p: urllib.request.urlopen(base + p, timeout=5).read()
    try:
        assert s.server_address[0] == "127.0.0.1"
        assert get("/") == b"viewer" and get("/scene/walk.json") == b"{}"
        for p in ("/secret.txt", "/../secret.txt", "/scene/../../secret.txt", "/scene/%2e%2e/%2e%2e/secret.txt"):
            with pytest.raises(urllib.error.HTTPError):
                get(p)
    finally:
        s.shutdown()
        s.server_close()

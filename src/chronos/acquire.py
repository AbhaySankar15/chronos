"""Download evidence listed in data/catalog/evidence.yaml and verify it against SHA256SUMS."""
from __future__ import annotations

import hashlib
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
AGENT = "Mozilla/5.0 (chronos historical reconstruction)"


def load_catalog(path: Path | None = None) -> list[dict]:
    return yaml.safe_load((path or ROOT / "data/catalog/evidence.yaml").read_text())["evidence"]


def checksums(path: Path | None = None) -> dict[str, str]:
    lines = (path or ROOT / "data/catalog/SHA256SUMS").read_text().splitlines()
    return {name: digest for digest, name in (ln.split(maxsplit=1) for ln in lines if ln.strip())}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def fetch(item: dict, sums: dict[str, str], raw: Path) -> tuple[str, str]:
    """Return (id, status). An existing file is never overwritten, even when it does not match."""
    dest = raw / item["file"]
    want = sums.get(item["file"])
    if not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        part = dest.with_suffix(dest.suffix + ".part")
        req = urllib.request.Request(item["download_url"], headers={"User-Agent": AGENT})
        with urllib.request.urlopen(req, timeout=60) as r, open(part, "wb") as f:
            while chunk := r.read(1 << 20):
                f.write(chunk)
        part.rename(dest)
    if want is None:
        return item["id"], "present, no checksum recorded"
    return item["id"], "ok" if sha256(dest) == want else "CHECKSUM MISMATCH"


def acquire(raw: Path | None = None, workers: int = 4, include_optional: bool = False) -> list[tuple[str, str]]:
    items = [i for i in load_catalog() if i.get("download_url") and (include_optional or not i.get("optional"))]
    sums = checksums()

    def safe(i):
        try:
            return fetch(i, sums, raw or ROOT / "data/raw")
        except (OSError, KeyError, ValueError) as e:  # report it; keep the other downloads going
            return i["id"], f"FAILED: {e}"

    with ThreadPoolExecutor(workers) as ex:
        return list(ex.map(safe, items))

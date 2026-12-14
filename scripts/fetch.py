#!/usr/bin/env python3
"""Download pinned raw sources into data/raw/ and verify their SHA-256.

Usage: python scripts/fetch.py [--force]

Files that already exist with the right checksum are skipped. A checksum
mismatch is an error: either the upstream file changed (update sources.json
deliberately) or the download is corrupt.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCES = ROOT / "scripts" / "sources.json"
RAW = ROOT / "data" / "raw"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch(src: dict, force: bool) -> Path:
    dest = RAW / src["path"]
    if dest.exists() and not force and sha256(dest) == src["sha256"]:
        print(f"  ok      {src['id']} (cached)")
        return dest
    print(f"  fetch   {src['id']} <- {src['url']}")
    tmp = dest.with_suffix(dest.suffix + ".part")
    with urllib.request.urlopen(src["url"], timeout=120) as r, tmp.open("wb") as f:
        while chunk := r.read(1 << 20):
            f.write(chunk)
    got = sha256(tmp)
    if got != src["sha256"]:
        tmp.unlink()
        raise SystemExit(
            f"checksum mismatch for {src['id']}: expected {src['sha256']}, got {got}"
        )
    tmp.replace(dest)
    return dest


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--force", action="store_true", help="re-download even if cached")
    args = ap.parse_args()
    RAW.mkdir(parents=True, exist_ok=True)
    sources = json.loads(SOURCES.read_text())["sources"]
    print(f"Fetching {len(sources)} sources into {RAW.relative_to(ROOT)}/")
    for src in sources:
        fetch(src, args.force)
    return 0


if __name__ == "__main__":
    sys.exit(main())

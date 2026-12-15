#!/usr/bin/env python3
"""Download points of interest for the Bengaluru area from OpenStreetMap (Overpass API).

Writes data/raw/osm_poi_bengaluru.json (raw Overpass JSON) and a small
.meta.json next to it with the query, bounding box and OSM data timestamp.

Unlike the boundary files this is live data, so it is not checksum-pinned: each
run gets the current OSM state, and the OSM timestamp is recorded instead.

Usage: python scripts/fetch_poi.py [--optional] [--force]
  --optional  exit 0 (with a warning) if no Overpass server can be reached,
              so local builds without internet still work; the map then has no POIs
"""
from __future__ import annotations

import argparse
import functools
import json
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

# Print immediately, so progress shows up in CI logs while a slow query runs.
print = functools.partial(print, flush=True)  # noqa: A001

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
OUT = RAW / "osm_poi_bengaluru.json"
META = RAW / "osm_poi_bengaluru.meta.json"
CATEGORIES = ROOT / "scripts" / "poi_categories.json"
PINS = RAW / "pin_boundaries_bengaluru.geojson"

ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]
BUFFER_DEG = 0.01  # ~1 km around the PIN polygons
USER_AGENT = "pincode-atlas (https://github.com/ravid-dev/pincode-atlas)"
SERVER_TIMEOUT_S = 180  # Overpass gives up on the query after this
CLIENT_TIMEOUT_S = 200  # we give up waiting for one server after this
ATTEMPTS_PER_SERVER = 2


def bbox_from_pins() -> tuple[float, float, float, float]:
    """(south, west, north, east) around all Bengaluru PIN polygons."""
    gj = json.loads(PINS.read_text())
    xs, ys = [], []

    def walk(c):
        if isinstance(c[0], (int, float)):
            xs.append(c[0])
            ys.append(c[1])
        else:
            for x in c:
                walk(x)

    for f in gj["features"]:
        walk(f["geometry"]["coordinates"])
    return (round(min(ys) - BUFFER_DEG, 4), round(min(xs) - BUFFER_DEG, 4),
            round(max(ys) + BUFFER_DEG, 4), round(max(xs) + BUFFER_DEG, 4))


def build_query(categories: list[dict], bbox: tuple[float, float, float, float]) -> str:
    b = ",".join(str(v) for v in bbox)
    # Group regexes by key so each key is queried once: nwr["amenity"~"^(a|b)$"]
    by_key: dict[str, list[str]] = {}
    for cat in categories:
        for key, rx in cat["match"]:
            by_key.setdefault(key, []).append(rx.strip("^$"))
    parts = [f'nwr["{k}"~"^({"|".join(sorted(set(v)))})$"]({b});' for k, v in sorted(by_key.items())]
    # "out center" gives ways and relations a single point at their centre.
    return f"[out:json][timeout:{SERVER_TIMEOUT_S}];({''.join(parts)});out center tags;"


def post(endpoint: str, query: str, timeout: int = CLIENT_TIMEOUT_S) -> dict:
    data = urllib.parse.urlencode({"data": query}).encode()
    req = urllib.request.Request(endpoint, data=data, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--optional", action="store_true", help="don't fail if Overpass is unreachable")
    ap.add_argument("--force", action="store_true", help="re-download even if fetched today")
    args = ap.parse_args()

    if not PINS.exists():
        raise SystemExit("missing PIN boundaries: run scripts/fetch.py first")
    if OUT.exists() and META.exists() and not args.force:
        fetched = json.loads(META.read_text()).get("fetched_at", "")
        if fetched[:10] == datetime.now(timezone.utc).date().isoformat():
            print(f"  ok      osm_poi (fetched today, {fetched})")
            return 0

    categories = json.loads(CATEGORIES.read_text())["categories"]
    bbox = bbox_from_pins()
    query = build_query(categories, bbox)
    errors = []
    for endpoint in ENDPOINTS:
        for attempt in range(1, ATTEMPTS_PER_SERVER + 1):
            try:
                print(f"  fetch   osm_poi <- {endpoint} (attempt {attempt})")
                t0 = time.time()
                result = post(endpoint, query)
                if "elements" not in result:
                    raise ValueError(f"no elements in response: {str(result)[:200]}")
                RAW.mkdir(parents=True, exist_ok=True)
                OUT.write_text(json.dumps(result))
                META.write_text(json.dumps({
                    "endpoint": endpoint,
                    "bbox_south_west_north_east": bbox,
                    "query": query,
                    "osm_timestamp": result.get("osm3s", {}).get("timestamp_osm_base"),
                    "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    "elements": len(result["elements"]),
                }, indent=2))
                print(f"  ok      osm_poi: {len(result['elements'])} elements in {time.time() - t0:.0f}s, "
                      f"OSM data as of {result.get('osm3s', {}).get('timestamp_osm_base')}")
                return 0
            except Exception as e:  # network errors, 429/504 from busy servers, bad JSON
                errors.append(f"{endpoint}: {e}")
                print(f"  failed  {endpoint}: {e}")
                time.sleep(10 * attempt)
    msg = "could not fetch POIs from any Overpass server:\n  " + "\n  ".join(errors)
    if args.optional:
        print(f"  WARNING {msg}\n  continuing without POIs", file=sys.stderr)
        return 0
    raise SystemExit(msg)


if __name__ == "__main__":
    sys.exit(main())

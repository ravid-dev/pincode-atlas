#!/usr/bin/env python3
"""Extract Bengaluru hospitals from the National Health Portal hospital directory.

The full directory (~30,000 facilities, ~10 MB) is published by the Ministry of
Health and Family Welfare on data.gov.in as "National Hospital Directory with Geo
Code and additional parameters", under the Government Open Data Licence - India
(GODL). Downloading it needs a (free) data.gov.in sign-in, so CI cannot fetch it;
instead this script makes a small, reviewable extract that is committed to the repo.

Usage:
  python scripts/extract_nhp_hospitals.py path/to/hospital_directory.csv

Writes data/reference/nhp_hospitals_bengaluru.csv and prints the SHA-256 of the
input so the exact source file is recorded in data/reference/README.md.

Only facility-level fields are kept. Contact persons, personal emails and phone
numbers are dropped.
"""
from __future__ import annotations

import hashlib
import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "reference" / "nhp_hospitals_bengaluru.csv"

# Rough Bengaluru box, used only to judge whether a record's coordinates are plausible
BBOX = (12.60, 77.25, 13.40, 78.00)  # south, west, north, east
# The directory uses the city centre as a fallback when geocoding failed
FALLBACK_POINTS = {(12.9716, 77.5946)}


def parse_coords(s: str) -> tuple[float | None, float | None]:
    m = re.match(r"\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)", str(s))
    if not m:
        return None, None
    lat, lon = float(m[1]), float(m[2])
    return (lat, lon) if (lat, lon) != (0.0, 0.0) else (None, None)


def clean(s) -> str | None:
    s = re.sub(r"\s+", " ", str(s)).strip()
    return None if s in ("", "0", "nan", "NA") else s


def main() -> int:
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    src = Path(sys.argv[1])
    digest = hashlib.sha256(src.read_bytes()).hexdigest()
    d = pd.read_csv(src, dtype=str, low_memory=False, encoding_errors="replace")

    is_blr = d["District"].fillna("").str.contains("Bangalore|Bengaluru", case=False) & (
        d["State"].fillna("").str.strip().str.lower() == "karnataka"
    )
    b = d[is_blr].copy()

    coords = b["Location_Coordinates"].map(parse_coords)
    b["lat"] = coords.map(lambda c: c[0])
    b["lon"] = coords.map(lambda c: c[1])
    in_box = b["lat"].between(BBOX[0], BBOX[2]) & b["lon"].between(BBOX[1], BBOX[3])
    fallback = [(round(la, 4), round(lo, 4)) in FALLBACK_POINTS if pd.notna(la) else False
                for la, lo in zip(b["lat"], b["lon"])]
    b["coords_ok"] = in_box & ~pd.Series(fallback, index=b.index)

    pin = b["Pincode"].fillna("").str.extract(r"(\d{6})", expand=False)
    out = pd.DataFrame({
        "nhp_sr_no": b["Sr_No"].astype(int),
        "name": b["Hospital_Name"].map(clean),
        "category": b["Hospital_Category"].map(clean),
        "care_type": b["Hospital_Care_Type"].map(clean),
        "system_of_medicine": b["Discipline_Systems_of_Medicine"].map(clean),
        "address": b["Address_Original_First_Line"].map(clean),
        "district": b["District"].map(clean),
        "pincode": pin,
        "lat": b["lat"].round(6),
        "lon": b["lon"].round(6),
        "coords_ok": b["coords_ok"],
    }).dropna(subset=["name"]).sort_values("nhp_sr_no")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(OUT, index=False)
    print(f"source sha256: {digest}")
    print(f"wrote {len(out)} Bengaluru hospitals to {OUT.relative_to(ROOT)}: "
          f"{out['coords_ok'].sum()} with usable coordinates, {out['pincode'].notna().sum()} with a PIN code")
    return 0


if __name__ == "__main__":
    sys.exit(main())

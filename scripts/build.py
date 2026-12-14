#!/usr/bin/env python3
"""Build the Bengaluru pilot dataset from data/raw/ into data/build/.

Outputs (all static files, no database server):
  pins.parquet             GeoParquet: one row per PIN polygon
  wards_198.parquet        GeoParquet: BBMP 198 wards (2009 delimitation) with delimitation-census population
  wards_243.parquet        GeoParquet: BBMP 243 wards (2022)
  pin_ward_overlap.parquet Which wards each PIN overlaps, with area shares
  pins.json                Small lookup index: PIN -> office, area, centre, wards, rough population estimate
  bengaluru.pmtiles        Vector tiles with layers: pins, wards_198, wards_243

Usage: python scripts/build.py [--no-tiles]
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import geopandas as gpd
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
BUILD = ROOT / "data" / "build"

WGS84 = "EPSG:4326"
METRIC = "EPSG:32643"  # UTM zone 43N: metres, good for area in Karnataka

# Overlaps smaller than this are digitising slivers, not real shared area.
MIN_SHARE_OF_PIN = 0.005  # 0.5% of the PIN's area
MIN_OVERLAP_KM2 = 0.01


# The 2014 source names carry internal notes ("(Good)", "MDG", office grades like
# SO/HO, a stray PIN) and mixed casing. clean_office_name() strips those; the raw
# name is kept in office_name_raw.
_NOISE = re.compile(
    r"\(?\bgood\b\)?|\bmdg\b|\bpost office\b|\bp\.?o\b\.?|\bs\.?o\b\.?|\bh\.?o\b\.?|\b\d{6}\b",
    re.IGNORECASE,
)
_KEEP_UPPER = {"BSK", "HSR", "HAL", "BIAL", "GPO", "MSRIT", "RMV", "RVV", "KG", "GKVK", "JC", "RT", "DR", "HKP",
               "II", "III", "IIND", "VI", "CV", "DK", "JP"}
# Spelling fixes for obvious typos in the source (raw name is preserved).
_FIXES = {"Aduogdi": "Adugodi", "Carmelram": "Carmelaram", "Gargens": "Gardens", "Arbic": "Arabic",
          "Koramangla": "Koramangala", "Jay Nagar": "Jayanagar", "Agram": "Agaram", "H A Form": "HA Farm",
          "Rajajinagar New": "Rajajinagar", "St.thomas": "St. Thomas", "G K V K": "GKVK",
          "R M V IIND": "RMV 2nd", "White Field": "Whitefield"}


def clean_office_name(raw: str) -> str:
    s = _NOISE.sub(" ", raw)
    s = re.sub(r"[()]", " ", s)
    s = re.sub(r"\s+", " ", s).strip(" .-")
    words = []
    for w in s.split(" "):
        up = w.upper().rstrip(".")
        if up in _KEEP_UPPER or len(up) == 1:
            words.append(up)
        elif re.fullmatch(r"\d+(st|nd|rd|th)", w, re.IGNORECASE):
            words.append(w.lower())
        else:
            words.append(w[:1].upper() + w[1:].lower())
    s = " ".join(words)
    for bad, good in _FIXES.items():
        s = re.sub(rf"\b{re.escape(bad)}\b", good, s)
    return s


def load_pins() -> gpd.GeoDataFrame:
    g = gpd.read_file(RAW / "pin_boundaries_bengaluru.geojson").to_crs(WGS84)
    raw = g["area_name"].str.strip()
    out = gpd.GeoDataFrame(
        {
            "pin": g["pin_code"].astype(int).astype(str).str.zfill(6),
            "office_name": raw.map(clean_office_name),
            "office_name_raw": raw,
            "source": "pin_boundaries_bengaluru",
        },
        geometry=g.geometry.make_valid(),
        crs=WGS84,
    )
    return _add_metrics(out)


def load_wards_198() -> gpd.GeoDataFrame:
    g = gpd.read_file(RAW / "wards_bbmp_198.geojson").to_crs(WGS84)
    out = gpd.GeoDataFrame(
        {
            "ward_no": g["WARD_NO"].astype(int),
            "ward_name": g["WARD_NAME"].str.strip(),
            "assembly_constituency": g["ASS_CONST1"].str.strip(),
            "population_delim": g["POP_TOTAL"].astype("Int64"),
        },
        geometry=g.geometry.make_valid(),
        crs=WGS84,
    )
    return _add_metrics(out)


def load_wards_243() -> gpd.GeoDataFrame:
    g = gpd.read_file(RAW / "wards_bbmp_243.geojson").to_crs(WGS84)
    out = gpd.GeoDataFrame(
        {
            "ward_no": g["KGISWardNo"].astype(int),
            "ward_name": g["KGISWardName"].str.strip(),
            "lgd_ward_code": g["LGD_WardCode"].astype("Int64"),
        },
        geometry=g.geometry.make_valid(),
        crs=WGS84,
    )
    return _add_metrics(out)


def _add_metrics(g: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    g = g.copy()
    g["area_km2"] = (g.to_crs(METRIC).area / 1e6).round(4)
    pt = g.geometry.representative_point()  # always inside the polygon, unlike centroid
    g["label_lon"] = pt.x.round(6)
    g["label_lat"] = pt.y.round(6)
    return g


def overlaps(pins: gpd.GeoDataFrame, wards: gpd.GeoDataFrame, ward_set: str) -> pd.DataFrame:
    p = pins[["pin", "area_km2", "geometry"]].rename(columns={"area_km2": "pin_area_km2"}).to_crs(METRIC)
    w = wards[["ward_no", "ward_name", "area_km2", "geometry"]].rename(columns={"area_km2": "ward_area_km2"}).to_crs(METRIC)
    x = gpd.overlay(p, w, how="intersection", keep_geom_type=True)
    x["overlap_km2"] = x.area / 1e6
    x["share_of_pin"] = x["overlap_km2"] / x["pin_area_km2"]
    x["share_of_ward"] = x["overlap_km2"] / x["ward_area_km2"]
    x = x[(x["share_of_pin"] >= MIN_SHARE_OF_PIN) & (x["overlap_km2"] >= MIN_OVERLAP_KM2)]
    x["ward_set"] = ward_set
    cols = ["pin", "ward_set", "ward_no", "ward_name", "overlap_km2", "share_of_pin", "share_of_ward"]
    return pd.DataFrame(x[cols]).round({"overlap_km2": 4, "share_of_pin": 4, "share_of_ward": 4})


def population_estimate(ov: pd.DataFrame, wards_198: gpd.GeoDataFrame) -> pd.DataFrame:
    """Area-weighted population per PIN, from BBMP 198-ward population counts.

    The ward counts are the census figures used for the ward delimitation (they sum
    to ~5.8M, matching Census 2001 rather than Census 2011's ~8.4M), so treat the
    result as relative density between PINs, not a current headcount.

    Assumes people are spread evenly within each ward -- a rough first estimate,
    to be replaced by gridded population (WorldPop) later. Only covers the part of
    each PIN inside BBMP, reported as bbmp_coverage.
    """
    o = ov[ov["ward_set"] == "bbmp_198"].merge(
        wards_198[["ward_no", "population_delim"]], on="ward_no"
    )
    o["pop_part"] = o["population_delim"].astype(float) * o["share_of_ward"]
    est = o.groupby("pin").agg(
        population_est=("pop_part", "sum"), bbmp_coverage=("share_of_pin", "sum")
    )
    est["population_est"] = est["population_est"].round(-2).astype(int)
    est["bbmp_coverage"] = est["bbmp_coverage"].clip(upper=1).round(3)
    return est.reset_index()


def write_lookup(pins: gpd.GeoDataFrame, ov: pd.DataFrame, path: Path) -> None:
    wards = (
        ov.sort_values("share_of_pin", ascending=False)
        .groupby(["pin", "ward_set"])
        .apply(
            lambda d: [
                {"no": int(r.ward_no), "name": r.ward_name, "share": round(float(r.share_of_pin), 3)}
                for r in d.itertuples()
            ],
            include_groups=False,
        )
    )
    out = {}
    for r in pins.sort_values("pin").itertuples():
        rec = {
            "office": r.office_name,
            "area_km2": float(r.area_km2),
            "centre": [float(r.label_lon), float(r.label_lat)],
        }
        if pd.notna(r.population_est):
            rec["population_est"] = int(r.population_est)
            rec["bbmp_coverage"] = float(r.bbmp_coverage)
        for ws in ("bbmp_198", "bbmp_243"):
            if (r.pin, ws) in wards.index:
                rec[f"wards_{ws}"] = wards.loc[(r.pin, ws)]
        out[r.pin] = rec
    path.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))


def build_tiles(layers: dict[str, gpd.GeoDataFrame], out: Path) -> None:
    if not shutil.which("tippecanoe"):
        print("  skip    bengaluru.pmtiles (tippecanoe not installed)")
        return
    tmp = BUILD / "_tiles"
    tmp.mkdir(exist_ok=True)
    args = ["tippecanoe", "-o", str(out), "--force", "-Z", "8", "-z", "14",
            "--detect-shared-borders", "--coalesce-densest-as-needed", "--quiet"]
    for name, g in layers.items():
        f = tmp / f"{name}.geojson"
        g.to_file(f, driver="GeoJSON")
        args += ["-L", f"{name}:{f}"]
    subprocess.run(args, check=True)
    shutil.rmtree(tmp)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--no-tiles", action="store_true", help="skip PMTiles")
    args = ap.parse_args()
    missing = [p for p in ("pin_boundaries_bengaluru.geojson", "wards_bbmp_198.geojson", "wards_bbmp_243.geojson") if not (RAW / p).exists()]
    if missing:
        raise SystemExit(f"missing raw files {missing}: run scripts/fetch.py first")
    BUILD.mkdir(parents=True, exist_ok=True)

    pins, w198, w243 = load_pins(), load_wards_198(), load_wards_243()
    ov = pd.concat([overlaps(pins, w198, "bbmp_198"), overlaps(pins, w243, "bbmp_243")], ignore_index=True)
    pins = pins.merge(population_estimate(ov, w198), on="pin", how="left")
    pins["population_est"] = pins["population_est"].astype("Int64")

    pins.to_parquet(BUILD / "pins.parquet")
    w198.to_parquet(BUILD / "wards_198.parquet")
    w243.to_parquet(BUILD / "wards_243.parquet")
    ov.to_parquet(BUILD / "pin_ward_overlap.parquet", index=False)
    write_lookup(pins, ov, BUILD / "pins.json")
    print(f"  wrote   {len(pins)} PINs, {len(w198)} + {len(w243)} wards, {len(ov)} PIN-ward overlaps")

    if not args.no_tiles:
        tile_cols = {"pins": ["pin", "office_name", "area_km2", "population_est", "geometry"],
                     "wards_198": ["ward_no", "ward_name", "population_delim", "geometry"],
                     "wards_243": ["ward_no", "ward_name", "geometry"]}
        build_tiles({"pins": pins[tile_cols["pins"]], "wards_198": w198[tile_cols["wards_198"]],
                     "wards_243": w243[tile_cols["wards_243"]]}, BUILD / "bengaluru.pmtiles")

    for f in sorted(BUILD.iterdir()):
        if f.is_file():
            print(f"  {f.stat().st_size / 1024:8.1f} KB  {f.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

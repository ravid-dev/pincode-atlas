#!/usr/bin/env python3
"""Build the Bengaluru pilot dataset from data/raw/ into data/build/.

Outputs (all static files, no database server):
  pins.parquet             GeoParquet: one row per PIN polygon
  wards_198.parquet        GeoParquet: BBMP 198 wards (2009 delimitation) with delimitation-census population
  wards_243.parquet        GeoParquet: BBMP 243 wards (2022)
  pin_ward_overlap.parquet Which wards each PIN overlaps, with area shares
  pins.json                Small lookup index: PIN -> office, area, centre, wards, rough population estimate, POI counts
  poi.parquet              GeoParquet: OpenStreetMap points of interest with the PIN each falls in (if fetched);
                           hospitals also carry their match against the official NHP hospital registry
  registry_hospitals_not_in_osm.csv
                           Official registry hospitals that no OSM hospital matched
  poi_categories.json      POI category ids, labels, colours and counts, for the map
  bengaluru.pmtiles        Vector tiles with layers: pins, wards_198, wards_243, poi

Usage: python scripts/build.py [--no-tiles]
"""
from __future__ import annotations

import argparse
import json
import os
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


POI_RAW = RAW / "osm_poi_bengaluru.json"
NHP_HOSPITALS = ROOT / "data" / "reference" / "nhp_hospitals_bengaluru.csv"
POI_CATEGORIES = ROOT / "scripts" / "poi_categories.json"
POI_MINZOOM = 11  # POIs only go into tiles from this zoom; the map shows them from here too


def load_categories() -> list[dict]:
    return json.loads(POI_CATEGORIES.read_text())["categories"]


def categorise(tags: dict, categories: list[dict]) -> str | None:
    """First category whose (key, regex) matches the element's tags, else None."""
    for cat in categories:
        for key, rx in cat["match"]:
            if key in tags and re.search(rx, tags[key]):
                return cat["id"]
    return None


def parse_overpass(raw: dict, categories: list[dict]) -> gpd.GeoDataFrame:
    """Overpass JSON -> one row per categorised element, as points."""
    rows = []
    for e in raw.get("elements", []):
        tags = e.get("tags") or {}
        cat = categorise(tags, categories)
        if cat is None:
            continue
        if e["type"] == "node":
            lon, lat = e.get("lon"), e.get("lat")
        else:  # ways and relations come with a centre from "out center"
            lon, lat = (e.get("center") or {}).get("lon"), (e.get("center") or {}).get("lat")
        if lon is None or lat is None:
            continue
        postcode = re.sub(r"\s", "", tags.get("addr:postcode", ""))
        rows.append({
            "osm_id": f"{e['type']}/{e['id']}",
            "category": cat,
            "name": (tags.get("name:en") or tags.get("name") or "").strip() or None,
            "brand": tags.get("brand") or None,
            "operator": tags.get("operator") or None,
            "addr_postcode": postcode if re.fullmatch(r"\d{6}", postcode) else None,
            "lon": float(lon),
            "lat": float(lat),
        })
    df = pd.DataFrame(rows, columns=["osm_id", "category", "name", "brand", "operator", "addr_postcode", "lon", "lat"])
    df = df.drop_duplicates("osm_id")
    return gpd.GeoDataFrame(df, geometry=gpd.points_from_xy(df["lon"], df["lat"]), crs=WGS84)


def assign_pins(poi: gpd.GeoDataFrame, pins: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Add the PIN polygon each POI falls in (None if outside all of them) and flag
    POIs whose own addr:postcode tag disagrees with that PIN."""
    j = gpd.sjoin(poi, pins[["pin", "geometry"]], how="left", predicate="within")
    j = j[~j.index.duplicated(keep="first")].drop(columns="index_right")
    j["pin"] = j["pin"].astype("string")
    j["postcode_mismatch"] = j["addr_postcode"].notna() & j["pin"].notna() & (j["addr_postcode"] != j["pin"])
    return gpd.GeoDataFrame(j, geometry="geometry", crs=WGS84)


def load_poi(pins: gpd.GeoDataFrame) -> gpd.GeoDataFrame | None:
    if not POI_RAW.exists():
        return None
    poi = parse_overpass(json.loads(POI_RAW.read_text()), load_categories())
    return assign_pins(poi, pins)


def verify_hospitals(poi: gpd.GeoDataFrame, pins: gpd.GeoDataFrame) -> tuple[gpd.GeoDataFrame, pd.DataFrame | None]:
    """Match OSM hospitals against the official NHP registry extract (if present)."""
    if not NHP_HOSPITALS.exists():
        return poi, None
    import registry_match  # local module in scripts/

    reg = pd.read_csv(NHP_HOSPITALS, dtype={"pincode": str})
    h = poi[poi["category"] == "hospital"]
    matched, unmatched = registry_match.match(
        pd.DataFrame(h[["osm_id", "name", "lat", "lon", "pin", "addr_postcode"]]), reg)
    cols = [c for c in matched.columns if c.startswith("registry_")]
    poi = poi.merge(matched[["osm_id", *cols]], on="osm_id", how="left")
    # Registry entries nobody matched: where are they (by their own coordinates, if usable)?
    u = unmatched.copy()
    ok = u["coords_ok"].astype(bool)
    pts = gpd.GeoDataFrame(u[ok], geometry=gpd.points_from_xy(u.loc[ok, "lon"], u.loc[ok, "lat"]), crs=WGS84)
    within = gpd.sjoin(pts, pins[["pin", "geometry"]], how="left", predicate="within")
    within = within[~within.index.duplicated()]
    u["pin_by_location"] = within["pin"].reindex(u.index)
    return gpd.GeoDataFrame(poi, geometry="geometry", crs=WGS84), u


def write_poi_geojson(poi: gpd.GeoDataFrame, path: Path) -> None:
    """Points with a tippecanoe minzoom, so dense POIs never crowd low-zoom tiles."""
    feats = []
    for r in poi.itertuples():
        props = {"category": r.category, "osm_id": r.osm_id}
        for k in ("name", "brand", "operator", "pin", "registry_status", "registry_name"):
            v = getattr(r, k)
            if v is not None and not pd.isna(v):
                props[k] = str(v)
        feats.append({"type": "Feature", "tippecanoe": {"minzoom": POI_MINZOOM},
                      "geometry": {"type": "Point", "coordinates": [round(r.lon, 6), round(r.lat, 6)]},
                      "properties": props})
    path.write_text(json.dumps({"type": "FeatureCollection", "features": feats}))


def write_lookup(pins: gpd.GeoDataFrame, ov: pd.DataFrame, path: Path,
                 poi_counts: pd.DataFrame | None = None) -> None:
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
        if poi_counts is not None and r.pin in poi_counts.index:
            rec["poi"] = {k: int(v) for k, v in poi_counts.loc[r.pin].items() if v}
        out[r.pin] = rec
    path.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))


def build_tiles(layers: dict[str, gpd.GeoDataFrame], out: Path, poi: gpd.GeoDataFrame | None = None) -> None:
    if not shutil.which("tippecanoe"):
        print("  skip    bengaluru.pmtiles (tippecanoe not installed)")
        return
    tmp = BUILD / "_tiles"
    tmp.mkdir(exist_ok=True)
    # -r1 keeps every point at every zoom it appears in (default would thin them out)
    args = ["tippecanoe", "-o", str(out), "--force", "-Z", "8", "-z", "14", "-r1",
            "--detect-shared-borders", "--coalesce-densest-as-needed", "--quiet"]
    for name, g in layers.items():
        f = tmp / f"{name}.geojson"
        g.to_file(f, driver="GeoJSON")
        args += ["-L", f"{name}:{f}"]
    if poi is not None and len(poi):
        f = tmp / "poi.geojson"
        write_poi_geojson(poi, f)
        args += ["-L", f"poi:{f}"]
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

    poi = load_poi(pins)
    categories = load_categories()
    poi_counts = None
    registry_unmatched = None
    if poi is not None:
        poi, registry_unmatched = verify_hospitals(poi, pins)
    if poi is None:
        if os.environ.get("POI_REQUIRED"):
            raise SystemExit(f"POI_REQUIRED is set but {POI_RAW.relative_to(ROOT)} is missing: run scripts/fetch_poi.py")
        print("  note    no POI file; building without points of interest")
        for f in ("poi.parquet",):
            (BUILD / f).unlink(missing_ok=True)
    else:
        poi.to_parquet(BUILD / "poi.parquet")
        poi_counts = (poi.dropna(subset=["pin"]).groupby(["pin", "category"]).size()
                      .unstack(fill_value=0).reindex(columns=[c["id"] for c in categories], fill_value=0))
        if "registry_status" in poi:
            conf = poi[(poi["registry_status"] == "confirmed")].dropna(subset=["pin"]).groupby("pin").size()
            poi_counts["hospital_confirmed"] = conf.reindex(poi_counts.index, fill_value=0)
        if registry_unmatched is not None:
            registry_unmatched.to_csv(BUILD / "registry_hospitals_not_in_osm.csv", index=False)
    totals = poi["category"].value_counts() if poi is not None else pd.Series(dtype=int)
    cat_json = [{"id": c["id"], "label": c["label"], "colour": c["colour"], "count": int(totals.get(c["id"], 0))}
                for c in categories]
    if poi is not None and "registry_status" in poi:
        # Tell the map that hospitals were checked, and how they came out.
        vc = poi.loc[poi["category"] == "hospital", "registry_status"].value_counts()
        for c in cat_json:
            if c["id"] == "hospital":
                c["registry"] = {k: int(v) for k, v in vc.items()}
    (BUILD / "poi_categories.json").write_text(json.dumps(cat_json, ensure_ascii=False))

    pins.to_parquet(BUILD / "pins.parquet")
    w198.to_parquet(BUILD / "wards_198.parquet")
    w243.to_parquet(BUILD / "wards_243.parquet")
    ov.to_parquet(BUILD / "pin_ward_overlap.parquet", index=False)
    write_lookup(pins, ov, BUILD / "pins.json", poi_counts)
    print(f"  wrote   {len(pins)} PINs, {len(w198)} + {len(w243)} wards, {len(ov)} PIN-ward overlaps"
          + (f", {len(poi)} POIs ({poi['pin'].notna().sum()} inside a PIN)" if poi is not None else ""))

    if not args.no_tiles:
        tile_cols = {"pins": ["pin", "office_name", "area_km2", "population_est", "geometry"],
                     "wards_198": ["ward_no", "ward_name", "population_delim", "geometry"],
                     "wards_243": ["ward_no", "ward_name", "geometry"]}
        build_tiles({"pins": pins[tile_cols["pins"]], "wards_198": w198[tile_cols["wards_198"]],
                     "wards_243": w243[tile_cols["wards_243"]]}, BUILD / "bengaluru.pmtiles", poi)

    for f in sorted(BUILD.iterdir()):
        if f.is_file():
            print(f"  {f.stat().st_size / 1024:8.1f} KB  {f.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

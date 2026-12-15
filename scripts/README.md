# Data pipeline

Turns pinned open data into static files the map and library read directly. There is no database server: the "database" is a set of files.

```
make            # fetch + build + validate
make test       # unit tests
```

Requirements: Python 3.11+, `pip install -r requirements.txt`, and [tippecanoe](https://github.com/felt/tippecanoe) on your PATH for the vector tiles (`brew install tippecanoe` on macOS).

## Steps

| Script | Does | Writes |
|---|---|---|
| `fetch.py` | Downloads every source in `sources.json` at a pinned commit and checks its SHA-256 | `data/raw/` |
| `fetch_poi.py` | Downloads places (hospitals, pharmacies, schools, supermarkets, petrol pumps, EV charging) from OpenStreetMap's Overpass API for the Bengaluru area; categories in `poi_categories.json` | `data/raw/osm_poi_bengaluru.json` |
| `build.py` | Cleans and normalises, computes areas, PIN↔ward overlaps and a population estimate, builds tiles | `data/build/` |
| `extract_nhp_hospitals.py` | One-off: turns a downloaded national hospital directory CSV into the Bengaluru extract in `data/reference/` | `data/reference/nhp_hospitals_bengaluru.csv` |
| `registry_match.py` | Library used by `build.py`: matches OSM hospitals to registry entries by name, distance and PIN | (no files) |
| `validate.py` | Integrity, PIN overlaps, BBMP coverage, comparison with the published BBMP/PIN map | `data/reports/bengaluru_validation.md` |

`data/raw/` and `data/build/` are not committed; anyone can regenerate them in seconds.

## Outputs (`data/build/`)

| File | Format | Contents |
|---|---|---|
| `bengaluru.pmtiles` | PMTiles (vector, z8–14) | Layers `pins`, `wards_198`, `wards_243`, and `poi` (from zoom 11) for the map |
| `pins.parquet` | GeoParquet | `pin`, `office_name` (cleaned), `office_name_raw` (as in source), `area_km2`, `label_lon/lat`, `population_est`, `bbmp_coverage`, geometry |
| `wards_198.parquet` | GeoParquet | BBMP 198 wards (2009 delimitation) with `population_delim` |
| `wards_243.parquet` | GeoParquet | BBMP 243 wards (2022 delimitation) |
| `pin_ward_overlap.parquet` | Parquet | `pin`, `ward_set`, `ward_no`, `ward_name`, `overlap_km2`, `share_of_pin`, `share_of_ward` |
| `pins.json` | JSON | Instant lookup keyed by PIN: office, area, centre, overlapping wards with shares, population estimate, place counts per category |
| `poi.parquet` | GeoParquet | `osm_id`, `category`, `name`, `brand`, `operator`, `addr_postcode`, `pin` (polygon it falls in), `postcode_mismatch`, geometry |
| `registry_hospitals_not_in_osm.csv` | CSV | Registry hospitals that matched no OSM hospital, with the PIN their coordinates fall in |
| `poi_categories.json` | JSON | Category ids, labels, colours and counts for the map |

All coordinates are WGS84 (EPSG:4326). Areas are computed in UTM 43N (EPSG:32643).

## Caveats

- **PIN boundaries date from 2014.** Newer PINs (for example 560109) are missing, and some boundaries will have changed. See the validation report.
- **Population is a rough relative estimate.** Ward counts are the delimitation-census figures (sum ≈ 5.8M, consistent with Census 2001, not 2011's ≈ 8.4M), spread evenly over each ward's area. Use it to compare PINs, not as a headcount. Gridded population (WorldPop) will replace it.
- **Overlaps under 0.5% of a PIN's area or 0.01 km² are dropped** as digitising slivers.
- **Places are live OpenStreetMap data,** fetched fresh on each build (not checksum-pinned; the OSM timestamp is recorded in `data/raw/osm_poi_bengaluru.meta.json`). Coverage depends on what volunteers have mapped, so counts are a floor, not a census. If the download fails locally the build continues without places; CI sets `POI_REQUIRED=1` so a failed download fails the build and the last good site stays up.
- **Hospital verification:** each OSM hospital gets `registry_status` (`confirmed`, `possible`, `not_in_registry`, `unnamed`) plus the matched registry name, score, distance and basis. A registry entry is a candidate if it is within 1.5 km (when its coordinates are trustworthy) or shares a PIN; names are compared after dropping generic words, and a name that is only part of the other ("Manipal" vs "Manipal Old Airport Road") is never better than `possible`. On a simulated test against the real registry, 96% of true pairs were confirmed and no made-up name was.
- **Licence:** the boundary inputs are CC BY-SA 2.5 India, so the built data files are shared under the same licence with attribution. The code is MIT.

## Querying the outputs

The Parquet files work with DuckDB, pandas, QGIS or DuckDB-WASM in the browser:

```sql
-- Which wards does 560034 (Koramangala) overlap?
SELECT ward_set, ward_no, ward_name, round(share_of_pin * 100) AS pct
FROM 'data/build/pin_ward_overlap.parquet'
WHERE pin = '560034' ORDER BY ward_set, pct DESC;
```

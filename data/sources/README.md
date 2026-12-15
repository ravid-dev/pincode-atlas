# Data sources

Every layer must come from an openly licensed source. Record the source, licence, date fetched and any processing here before adding a layer.

## In use (Bengaluru pilot)

Pinned by commit and SHA-256 in [`scripts/sources.json`](../../scripts/sources.json).

| Layer | Source | Licence | Notes |
|---|---|---|---|
| PIN boundaries, Bengaluru (101 PINs) | Department of Posts / NIC post-office utility (2014), via [datameet/PincodeBoundary](https://github.com/datameet/PincodeBoundary) | CC BY-SA 2.5 India | Dated: newer PINs missing. See `data/reports/bengaluru_validation.md` |
| BBMP wards, 198 (2009 delimitation) | BBMP, via [datameet/Municipal_Spatial_Data](https://github.com/datameet/Municipal_Spatial_Data) | CC BY-SA 2.5 India | Includes delimitation-census population per ward |
| BBMP wards, 243 (2022 delimitation) | KSRSAC, via [datameet/Municipal_Spatial_Data](https://github.com/datameet/Municipal_Spatial_Data) | CC BY-SA 2.5 India | |

| Places: hospitals, pharmacies, schools, supermarkets, petrol pumps, EV charging | [OpenStreetMap](https://www.openstreetmap.org) via the Overpass API, fetched at build time (`scripts/fetch_poi.py`) | ODbL 1.0 | Live data; tag mapping in `scripts/poi_categories.json`. Attribution: © OpenStreetMap contributors |

| Official hospital registry (for checking OSM hospitals) | National Health Portal hospital directory (MoHFW) via data.gov.in; Bengaluru extract committed as `data/reference/nhp_hospitals_bengaluru.csv` | GODL-India | Needs a data.gov.in sign-in to download, so it is a committed snapshot, not fetched in CI. data.gov.in shows it as updated on 11/08/2026 (11 August 2026); the snapshot was downloaded on 15 Dec 2026. 424 of 1,082 Bengaluru entries lack coordinates, and the stated PIN matches the entry's location only ~60% of the time |

Because these inputs are share-alike, the built data files (`data/build/`) are shared under CC BY-SA 2.5 India with the attribution above, except the places data (`poi.parquet` and the `poi` tile layer), which is shared under the ODbL as OpenStreetMap requires.

## Planned

| Layer | Source | Licence | Notes |
|---|---|---|---|
| PIN code boundaries | Department of Posts — "Delivery Post Office Pincode Boundary" GeoJSON (data.gov.in / AIKosh); Datameet mirrors | GODL-India | Some official links have returned 404; keep a checksummed mirror |
| DIGIPIN | India Post open-source encoder/decoder — github.com/INDIAPOST-gov/digipin | Open source (check repo licence) | Pure function of lat/long (4 m × 4 m grid, 10-char code). Port to browser JS + Python; works offline, no API calls |
| DIGIPIN (reference UI) | "Know Your DIGIPIN" — dac.indiapost.gov.in/mydigipin/home | Government portal | Use only to cross-check our encoder output; do not scrape |
| PIN boundaries (official, current) | India Post "Know Your PIN Code" portal (GNSS-based PIN boundary demarcation) | Check terms | Investigate whether boundaries are downloadable. If view-only, use for validation, not copying |
| PIN text lookup (reference) | postalpincode.in API (api.postalpincode.in/pincode/{PIN}) | No stated licence | Cross-check only — not a dependency. Prefer the All India Pincode Directory on data.gov.in (GODL-India) as the bundled source |
| Ward boundaries (Bengaluru) | BBMP / GBA ward GeoJSON via Datameet and OpenCity | Check per file | Track the post-2025 GBA reorganisation |
| Points of interest | Overture Maps Places | CDLA-Permissive-2.0 | Primary POI source |
| Points of interest | OpenStreetMap via Overpass (`amenity=atm`, `pharmacy`, `hospital`, `charging_station`, `school`, `bank`) | ODbL | Attribution + share-alike for derived DB |
| Bank branches | RBI branch master data | Government open data | Needs geocoding |
| Hospitals | ABDM Health Facility Registry; PM-JAY empanelled hospitals | Check terms | Needs geocoding |
| Pharmacies | Jan Aushadhi Kendra list | Government open data | Needs geocoding |
| Schools | UDISE+ | Check terms | Some records include coordinates |
| EV chargers | BEE / ministry public lists, operator data | Check terms | |
| Population | WorldPop / Meta high-resolution population grids | CC BY 4.0 | Aggregate to PIN polygons |

## Not allowed

- Google Maps / Places data (terms prohibit scraping, storage and use on non-Google maps)
- Any scraped data whose terms prohibit redistribution

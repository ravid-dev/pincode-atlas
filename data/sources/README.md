# Data sources

Every layer must come from an openly licensed source. Record the source, licence, date fetched and any processing here before adding a layer.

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

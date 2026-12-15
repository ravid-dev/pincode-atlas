# Roadmap

## Phase 0 — Foundations
- [x] Pinned, checksummed fetch of Bengaluru PIN boundaries and BBMP wards (`scripts/fetch.py`)
- [ ] Add the all-India PIN boundary GeoJSON (data.gov.in) to `sources.json`
- [x] Validate Bengaluru PIN polygons against the published BBMP/PIN overlay map (`scripts/validate.py`)
- [x] Pipeline: GeoJSON → GeoParquet + PMTiles + JSON lookup (`scripts/build.py`)
- [ ] Replace ward-based population with gridded population (WorldPop)
- [x] Port India Post's DIGIPIN encode/decode to browser JS, tested against the official reference (`web/src/digipin.js`)
- [ ] DIGIPIN port to Python
- [ ] Bundle the All India Pincode Directory (data.gov.in) for offline PIN → post office lookup
- [ ] Check whether "Know Your PIN Code" boundaries are downloadable; otherwise use them for validation

## Phase 1 — Bengaluru MVP
- [x] MapLibre map with PIN polygons and labels (`web/`)
- [x] Ward layer overlay (BBMP 198 + 243 wards; GBA corporations still to add)
- [x] Click-to-inspect: PIN, post office, DIGIPIN, wards
- [x] Search by PIN and DIGIPIN
- [ ] Search by locality name
- [x] GitHub Pages deploy (`.github/workflows/pages.yml`)
- [x] Places layer from OpenStreetMap: hospitals, pharmacies, schools, supermarkets, petrol pumps, EV charging, with counts per PIN
- [x] Verify hospitals against the official National Health Portal directory
- [ ] Verify the other categories against official lists (EV chargers, petrol pumps, Jan Aushadhi pharmacies, UDISE+ schools)
- [ ] One POI layer: ATMs + bank branches (Overture + OSM)

## Phase 2 — Location intelligence
- [ ] Population estimates per PIN
- [ ] Upload-your-own CSV (in-browser), coverage and gap view per PIN
- [x] More layers: hospitals, pharmacies, schools, supermarkets, petrol pumps, EV chargers (OSM)
- [ ] Export results as CSV/GeoJSON

## Phase 3 — National + library
- [ ] All-India PIN coverage
- [ ] `pincode-atlas` npm and PyPI packages: point→PIN, PIN→polygon, DIGIPIN helpers (offline)
- [ ] Geocoded open datasets of government lists (RBI branches, Jan Aushadhi, HFR)

## Later
- Hosted API with SLAs for businesses
- Custom site-selection reports

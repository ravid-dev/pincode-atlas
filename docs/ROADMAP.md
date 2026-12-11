# Roadmap

## Phase 0 — Foundations
- [ ] Mirror PIN boundary GeoJSON with checksums
- [ ] Validate Bengaluru PIN polygons against the published BBMP/PIN overlay map
- [ ] Pipeline: GeoJSON → PMTiles
- [ ] Port India Post's DIGIPIN encode/decode to browser JS + Python, with tests against the official reference
- [ ] Bundle the All India Pincode Directory (data.gov.in) for offline PIN → post office lookup
- [ ] Check whether "Know Your PIN Code" boundaries are downloadable; otherwise use them for validation

## Phase 1 — Bengaluru MVP
- [ ] MapLibre map with PIN polygons and labels
- [ ] Ward layer overlay (BBMP 198 wards + GBA wards)
- [ ] Click-to-inspect: PIN, post office, DIGIPIN, ward
- [ ] Search by PIN / locality
- [ ] One POI layer: ATMs + bank branches (Overture + OSM)

## Phase 2 — Location intelligence
- [ ] Population estimates per PIN
- [ ] Upload-your-own CSV (in-browser), coverage and gap view per PIN
- [ ] More layers: hospitals, pharmacies, schools, EV chargers
- [ ] Export results as CSV/GeoJSON

## Phase 3 — National + library
- [ ] All-India PIN coverage
- [ ] `pincode-atlas` npm and PyPI packages: point→PIN, PIN→polygon, DIGIPIN helpers (offline)
- [ ] Geocoded open datasets of government lists (RBI branches, Jan Aushadhi, HFR)

## Later
- Hosted API with SLAs for businesses
- Custom site-selection reports

# Reference lists

Small, hand-checked lists used only to validate the built data. They are not shipped as map layers.

| File | What it is | Source |
|---|---|---|
| `nhp_hospitals_bengaluru.csv` | The 1,082 Bengaluru Urban and Rural entries of the National Health Portal hospital directory: name, category, care type, system of medicine, address, PIN, coordinates, and `coords_ok` (false when coordinates are missing, outside Bengaluru, or the city-centre fallback). Contact persons, emails and phone numbers are left out | "National Hospital Directory with Geo Code and additional parameters", Ministry of Health and Family Welfare, data.gov.in, GODL-India. Listed on data.gov.in as updated on 11/08/2026 (11 August 2026). Full file downloaded 15 Dec 2026, SHA-256 `1ddcad9f9b922142a4374c7b89b70fb6cefd8a257448c70a61e1c07d98845134`. Regenerate with `python scripts/extract_nhp_hospitals.py hospital_directory.csv` |
| `bbmp_pin_overlay_pins.csv` | The PIN codes shown on the "PIN code boundaries overlayed on BBMP boundaries" map (BBMP 198 wards, scale 1:40,000, prepared by Dr. Sujatha) | Published by the Karnataka School Education Department for RTE admissions: `schooleducation.karnataka.gov.in/uploads/schooledu_pdfs/Prypdfs/rte/BBMPBoundaries.pdf` |

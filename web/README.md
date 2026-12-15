# Web map

A static page: no backend, no build step. It reads two files produced by the data pipeline:

- `data/bengaluru.pmtiles`: PIN and ward polygons as vector tiles, fetched by HTTP range requests
- `data/pins.json`: lookup by PIN (post office, area, wards, population estimate, place counts, label point)
- `data/poi_categories.json`: place categories, colours and counts (the places themselves are in the tiles)

## Run locally

```
make serve        # builds the data, copies it to web/data/, serves http://localhost:8000
```

`scripts/serve.py` is used instead of `python -m http.server` because PMTiles needs range requests.

## What it does

- PIN polygons shaded by rough population density, with PIN labels
- BBMP ward overlays (198 wards from 2009, 243 wards from 2022)
- Click anywhere: PIN, post office, DIGIPIN of that point, wards the PIN overlaps
- Places from OpenStreetMap from zoom 11: hospitals, pharmacies, schools, supermarkets, petrol pumps, EV charging, each with its own toggle; click a place for its PIN, DIGIPIN and an OpenStreetMap link; the PIN panel counts places per category
- Hospitals checked against the official National Health Portal directory: confirmed ones have a dark ring, the place panel says confirmed, possible match, or not in the registry, and a switch shows only confirmed hospitals
- Search by PIN (`560034`) or DIGIPIN (`4P3JM8KL7C`, hyphens optional)
- Shareable links: `?pin=560034` selects a PIN; `#map=zoom/lat/lon` keeps the view
- Works on phones (panel becomes a bottom sheet)

## Libraries and services

| What | Source | Licence |
|---|---|---|
| MapLibre GL JS 5.24.2 | jsDelivr, pinned with SRI hash | BSD-3-Clause |
| PMTiles 4.5.0 | jsDelivr, pinned with SRI hash | BSD-3-Clause |
| Basemap | [OpenFreeMap](https://openfreemap.org) Positron style, no API key (falls back to a plain background if unreachable) | OpenStreetMap data, ODbL |
| DIGIPIN (`src/digipin.js`) | Port of India Post's [reference implementation](https://github.com/INDIAPOST-gov/digipin) | Apache-2.0 |

## Tests

`node --test web/tests/*.test.mjs` checks the DIGIPIN port. The last test compares it with India Post's own code on 20,000 random points; clone `INDIAPOST-gov/digipin` next to this repo (or set `DIGIPIN_REF`) to run it.

## Deploy

`.github/workflows/pages.yml` rebuilds the data from the pinned sources on every push to `main` and publishes `web/` to GitHub Pages. One-time setup: **Settings → Pages → Source: GitHub Actions**.

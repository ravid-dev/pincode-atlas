# pincode-atlas

**An open PIN code map and location-intelligence playground for India.**

Click anywhere in India and see the PIN code, its delivery post office, the DIGIPIN, the municipal ward and the district — and how they overlap. Layer open data (ATMs, bank branches, hospitals, pharmacies, schools, EV chargers, population) on top, or upload your own CSV to find coverage gaps per PIN.

> Status: early stage. Bengaluru is the pilot city; national coverage follows.
>
> **Live map:** https://ravid-dev.github.io/pincode-atlas/ (Bengaluru)

## Why

India's 6-digit PIN codes don't line up with wards, taluks or districts. One PIN can span several wards, and one ward can fall under several PINs. Today this knowledge is locked in static PDFs, paid GIS tools or scattered government portals. pincode-atlas makes it open, searchable and usable from code.

## Features (planned)

- **Map**: PIN polygons rendered as vector tiles (MapLibre GL + PMTiles), colour-coded by postal circle/region
- **Click-to-inspect**: PIN, delivery post office, DIGIPIN, ward, district; warnings where a PIN crosses a boundary
- **Search**: by PIN, locality or post office; list neighbouring PINs
- **Layers**: bank branches, ATMs, hospitals, pharmacies, schools, EV chargers, population estimates
- **Bring your own data**: upload a CSV of your outlets — processed entirely in your browser — and see coverage and gaps per PIN
- **Library**: offline JS/Python package for lat/long ↔ PIN ↔ DIGIPIN conversion

## Run it yourself

```
pip install -r requirements.txt   # plus tippecanoe: brew install tippecanoe
make serve                        # fetch + build the data, then open http://localhost:8000
```

See [`scripts/README.md`](scripts/README.md) for the data pipeline and [`web/README.md`](web/README.md) for the map.

## Architecture

- Static site only — no backend, no database. Hosted on GitHub Pages.
- All analysis, including user CSV uploads, runs in the browser. Nothing is sent to a server.
- Data pipeline in `scripts/` downloads open sources, cleans them and builds PMTiles + lookup indexes.

```
data/sources/   documentation of every data source and its licence
scripts/        data pipeline (download, clean, geocode, build tiles)
web/            map front-end (MapLibre GL)
docs/           roadmap and design notes
```

## Data sources

See [`data/sources/README.md`](data/sources/README.md). We only use openly licensed data. **We do not use Google Maps data** — its terms forbid scraping, bulk storage and display on non-Google maps.

## Use cases

- Banks, NBFCs and cooperative banks: branch and ATM site selection
- School chains and RTE neighbourhood checks
- Retail, pharmacy and clinic expansion
- Logistics serviceability and last-mile planning
- Researchers, journalists and civic groups

## Contributing

Contributions are very welcome, especially data cleaning, geocoding of government lists, and city-by-city validation. See [CONTRIBUTING.md](CONTRIBUTING.md) and the [roadmap](docs/ROADMAP.md).

## Licence

Code: [MIT](LICENSE). Data layers keep the licence of their original source (see `data/sources/README.md`).

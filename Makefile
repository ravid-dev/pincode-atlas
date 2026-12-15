# Bengaluru pilot data pipeline. Run `make` for everything.
PY ?= python3

.PHONY: all fetch build validate test web serve clean

all: fetch build validate

# POIs come live from OpenStreetMap. Locally a failed download is a warning;
# set POI_REQUIRED=1 (as CI does) to make it an error.
fetch:
	$(PY) scripts/fetch.py
	$(PY) scripts/fetch_poi.py $(if $(POI_REQUIRED),,--optional)

build:
	$(PY) scripts/build.py

validate:
	$(PY) scripts/validate.py

test:
	$(PY) -m pytest -q tests/
	node --test web/tests/*.test.mjs

# Copy the built tiles and lookup next to the web page
web: build
	mkdir -p web/data
	cp data/build/bengaluru.pmtiles data/build/pins.json data/build/poi_categories.json web/data/

# Local preview at http://localhost:8000
serve: web
	$(PY) scripts/serve.py

clean:
	rm -rf data/build web/data

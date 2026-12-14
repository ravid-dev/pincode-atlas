# Bengaluru pilot data pipeline. Run `make` for everything.
PY ?= python3

.PHONY: all fetch build validate test clean

all: fetch build validate

fetch:
	$(PY) scripts/fetch.py

build:
	$(PY) scripts/build.py

validate:
	$(PY) scripts/validate.py

test:
	$(PY) -m pytest -q tests/

clean:
	rm -rf data/build

// Checks the port against India Post's reference implementation.
// Run: node --test web/tests/*.test.mjs
// The last test needs India Post's reference file; set DIGIPIN_REF to its path
// (default ../digipin/src/digipin.js, i.e. a clone of INDIAPOST-gov/digipin next to this repo).
import { test } from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { existsSync } from "node:fs";
import { resolve } from "node:path";
import { encode, decode, cellBounds, isValid, BOUNDS } from "../src/digipin.js";

// The example given in the reference implementation's own docstring.
test("encodes the reference example", () => {
  assert.equal(encode(13.11179621, 80.20264269), "4T396F42L7");
});

test("decoded centre lies inside its own cell and re-encodes to the same code", () => {
  for (const [lat, lon] of [[12.9352, 77.6245], [28.6139, 77.209], [8.0883, 77.5385], [34.0837, 74.7973]]) {
    const code = encode(lat, lon);
    const c = decode(code);
    const b = cellBounds(code);
    assert.ok(c.lat > b.minLat && c.lat < b.maxLat && c.lon > b.minLon && c.lon < b.maxLon);
    assert.equal(encode(c.lat, c.lon), code);
    assert.ok(lat >= b.minLat && lat <= b.maxLat && lon >= b.minLon && lon <= b.maxLon);
  }
});

test("cells are about 4 m across", () => {
  const b = cellBounds(encode(12.9716, 77.5946));
  const mPerDegLat = 111320;
  const h = (b.maxLat - b.minLat) * mPerDegLat;
  const w = (b.maxLon - b.minLon) * mPerDegLat * Math.cos((12.97 * Math.PI) / 180);
  assert.ok(h > 3 && h < 5, `height ${h}`);
  assert.ok(w > 3 && w < 5, `width ${w}`);
});

test("validation and normalisation", () => {
  assert.ok(isValid("4t396f42l7"));
  assert.ok(isValid("4T3-96F-42L7"));
  assert.ok(!isValid("4T396F42L"));
  assert.ok(!isValid("4T396F42L1"));
  assert.throws(() => decode("ABCDEFGHIJ"));
  assert.throws(() => encode(1, 77));
  assert.throws(() => encode(12, 100));
});

const refPath = resolve(process.env.DIGIPIN_REF || "../digipin/src/digipin.js");
test("matches the India Post reference on 20,000 random points", { skip: !existsSync(refPath) && `reference not found at ${refPath}` }, () => {
  const ref = createRequire(import.meta.url)(refPath);
  let seed = 42;
  const rand = () => ((seed = (seed * 1103515245 + 12345) % 2 ** 31) / 2 ** 31);
  for (let i = 0; i < 20000; i++) {
    const lat = BOUNDS.minLat + rand() * (BOUNDS.maxLat - BOUNDS.minLat);
    const lon = BOUNDS.minLon + rand() * (BOUNDS.maxLon - BOUNDS.minLon);
    const code = ref.getDigiPin(lat, lon);
    assert.equal(encode(lat, lon), code, `encode ${lat},${lon}`);
    const r = ref.getLatLngFromDigiPin(code);
    const d = decode(code);
    assert.equal(d.lat.toFixed(6), r.latitude);
    assert.equal(d.lon.toFixed(6), r.longitude);
  }
});

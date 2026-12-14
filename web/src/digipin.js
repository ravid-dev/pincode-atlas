/**
 * DIGIPIN encoder/decoder for the browser and Node (ES module, no dependencies).
 *
 * Ported from India Post's reference implementation
 * (https://github.com/INDIAPOST-gov/digipin, src/digipin.js, commit a15339e),
 * licensed under the Apache License 2.0. The grid, bounding box and
 * subdivision logic are unchanged; this port adds cellBounds() and returns
 * numbers instead of strings from decode().
 *
 * DIGIPIN splits India's bounding box into a 4x4 grid ten times over, giving
 * cells of roughly 4 m x 4 m. The code is the 10 grid symbols, written as one
 * continuous string (the official format since May 2026), e.g. "4T396F42L7".
 */

const GRID = [
  ["F", "C", "9", "8"],
  ["J", "3", "2", "7"],
  ["K", "4", "5", "6"],
  ["L", "M", "P", "T"],
];

export const BOUNDS = Object.freeze({ minLat: 2.5, maxLat: 38.5, minLon: 63.5, maxLon: 99.5 });

const POSITION = {};
GRID.forEach((row, r) => row.forEach((ch, c) => (POSITION[ch] = [r, c])));

const VALID = /^[23456789CJKLMPFT]{10}$/;

/** Encode a latitude/longitude into a 10-character DIGIPIN. */
export function encode(lat, lon) {
  if (!(lat >= BOUNDS.minLat && lat <= BOUNDS.maxLat)) throw new RangeError("Latitude out of DIGIPIN range");
  if (!(lon >= BOUNDS.minLon && lon <= BOUNDS.maxLon)) throw new RangeError("Longitude out of DIGIPIN range");

  let { minLat, maxLat, minLon, maxLon } = BOUNDS;
  let code = "";
  for (let level = 1; level <= 10; level++) {
    const latDiv = (maxLat - minLat) / 4;
    const lonDiv = (maxLon - minLon) / 4;
    // Rows count down from the north edge, as in the reference implementation
    const row = clamp(3 - Math.floor((lat - minLat) / latDiv));
    const col = clamp(Math.floor((lon - minLon) / lonDiv));
    code += GRID[row][col];
    maxLat = minLat + latDiv * (4 - row);
    minLat = minLat + latDiv * (3 - row);
    minLon = minLon + lonDiv * col;
    maxLon = minLon + lonDiv;
  }
  return code;
}

/** Bounding box of the cell a DIGIPIN names: {minLat, maxLat, minLon, maxLon}. */
export function cellBounds(digipin) {
  const code = normalise(digipin);
  let { minLat, maxLat, minLon, maxLon } = BOUNDS;
  for (const ch of code) {
    const [r, c] = POSITION[ch];
    const latDiv = (maxLat - minLat) / 4;
    const lonDiv = (maxLon - minLon) / 4;
    const lat1 = maxLat - latDiv * (r + 1);
    const lat2 = maxLat - latDiv * r;
    const lon1 = minLon + lonDiv * c;
    const lon2 = minLon + lonDiv * (c + 1);
    [minLat, maxLat, minLon, maxLon] = [lat1, lat2, lon1, lon2];
  }
  return { minLat, maxLat, minLon, maxLon };
}

/** Decode a DIGIPIN to the centre of its cell: {lat, lon}. */
export function decode(digipin) {
  const b = cellBounds(digipin);
  return { lat: (b.minLat + b.maxLat) / 2, lon: (b.minLon + b.maxLon) / 2 };
}

/** True if the string is a well-formed DIGIPIN (case-insensitive; hyphens and spaces ignored). */
export function isValid(digipin) {
  return typeof digipin === "string" && VALID.test(clean(digipin));
}

function normalise(digipin) {
  if (typeof digipin !== "string") throw new TypeError("DIGIPIN must be a string");
  const code = clean(digipin);
  if (!VALID.test(code)) throw new Error("Invalid DIGIPIN: expected 10 characters from 2-9, C, F, J, K, L, M, P, T");
  return code;
}

// Accept the older hyphenated display form (e.g. "4T3-96F-42L7") as input.
const clean = (s) => s.trim().toUpperCase().replace(/[\s-]/g, "");
const clamp = (i) => Math.max(0, Math.min(i, 3));

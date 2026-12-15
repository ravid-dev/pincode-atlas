// pincode-atlas web map: Bengaluru PIN codes, BBMP wards and DIGIPIN.
// Static page: reads data/bengaluru.pmtiles (vector tiles) and data/pins.json (lookup).
import { encode as digipinEncode, decode as digipinDecode, isValid as isDigipin } from "./digipin.js";

const BASE_STYLE = "https://tiles.openfreemap.org/styles/positron";
const DATA_URL = new URL("../data/", import.meta.url);
const START = { center: [77.594, 12.972], zoom: 10.4 };
const INDIA_NUMBER = new Intl.NumberFormat("en-IN");

const $ = (sel) => document.querySelector(sel);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

const protocol = new pmtiles.Protocol();
maplibregl.addProtocol("pmtiles", protocol.tile);

const [style, pins, poiCategories] = await Promise.all([
  loadBaseStyle(),
  fetchJSON(new URL("pins.json", DATA_URL)),
  fetchJSON(new URL("poi_categories.json", DATA_URL)).catch(() => []),
]);
// Only categories that actually have places get a toggle and a layer.
const POI = poiCategories.filter((c) => c.count > 0);
const POI_BY_ID = Object.fromEntries(POI.map((c) => [c.id, c]));
const POI_MINZOOM = 11;
// Hospitals checked against the official registry (present only if the build had the registry extract)
const HOSPITAL_REGISTRY = POI_BY_ID.hospital?.registry ?? null;
const REGISTRY_TEXT = {
  confirmed: ["Confirmed", "Listed in the official hospital directory"],
  possible: ["Possible match", "A similar name in the official directory; worth a look"],
  not_in_registry: ["Not in the registry", "No match in the official directory (it may be a clinic or nursing home the directory doesn't list, or be listed under another name)"],
  unnamed: ["Not checked", "No name in OpenStreetMap, so it can't be matched"],
};

const map = new maplibregl.Map({
  container: "map",
  style,
  ...START,
  hash: "map",
  maxBounds: [[76.6, 12.2], [78.6, 13.8]],
  attributionControl: { compact: true },
});
map.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");
map.addControl(new maplibregl.GeolocateControl({ positionOptions: { enableHighAccuracy: true } }), "top-right");
map.addControl(new maplibregl.ScaleControl(), "bottom-right");
// MapLibre opens the compact attribution once data loads; on phones it covers the map, so collapse it
// after the first full render. The (i) button still opens it.
map.once("idle", () => {
  if (window.matchMedia("(max-width: 720px)").matches) {
    document.querySelector(".maplibregl-ctrl-attrib")?.classList.remove("maplibregl-compact-show");
  }
});

const marker = new maplibregl.Marker({ color: "#c2410c" });
let hasGlyphs = Boolean(style.glyphs);

map.on("load", () => {
  addDataLayers();
  wireControls();
  const pin = new URLSearchParams(location.search).get("pin");
  if (pin) selectPin(pin, { fly: !location.hash.includes("map=") });
});

// ---------------------------------------------------------------- map layers

function addDataLayers() {
  map.addSource("atlas", {
    type: "vector",
    url: "pmtiles://" + new URL("bengaluru.pmtiles", DATA_URL).href,
    attribution: 'PIN & ward data: Dept. of Posts, BBMP, KSRSAC via <a href="https://datameet.org">Datameet</a> (CC BY-SA 2.5 IN)' +
      (POI.length ? ' · Places © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors (ODbL)' : ""),
  });
  map.addSource("pin-labels", { type: "geojson", data: labelPoints() });

  // Draw our polygons under the basemap's place labels, so road and area names stay readable.
  const beforeId = map.getStyle().layers.find((l) => l.type === "symbol")?.id;
  const density = ["/", ["coalesce", ["get", "population_est"], 0], ["max", ["get", "area_km2"], 0.01]];

  map.addLayer({
    id: "pins-fill", type: "fill", source: "atlas", "source-layer": "pins",
    paint: {
      "fill-color": ["case", ["==", ["coalesce", ["get", "population_est"], -1], -1], "#d9dde4",
        ["interpolate", ["linear"], density, 0, "#fff7d6", 8000, "#fdcf73", 16000, "#f58b3c", 26000, "#d9481a", 40000, "#8c1d0f"]],
      "fill-opacity": 0.5,
    },
  }, beforeId);
  map.addLayer({
    id: "w198-line", type: "line", source: "atlas", "source-layer": "wards_198",
    layout: { visibility: "none" },
    paint: { "line-color": "#1f5fa8", "line-width": ["interpolate", ["linear"], ["zoom"], 10, 0.4, 15, 1.4], "line-dasharray": [3, 2] },
  }, beforeId);
  map.addLayer({
    id: "w243-line", type: "line", source: "atlas", "source-layer": "wards_243",
    layout: { visibility: "none" },
    paint: { "line-color": "#0f766e", "line-width": ["interpolate", ["linear"], ["zoom"], 10, 0.4, 15, 1.4] },
  }, beforeId);
  map.addLayer({
    id: "pins-line", type: "line", source: "atlas", "source-layer": "pins",
    paint: { "line-color": "#3b3f4a", "line-width": ["interpolate", ["linear"], ["zoom"], 9, 0.5, 14, 1.6] },
  });
  map.addLayer({
    id: "pins-selected", type: "line", source: "atlas", "source-layer": "pins",
    filter: ["==", ["get", "pin"], ""],
    paint: { "line-color": "#c2410c", "line-width": ["interpolate", ["linear"], ["zoom"], 9, 2.5, 14, 4] },
  });
  if (POI.length) {
    map.addLayer({
      id: "poi", type: "circle", source: "atlas", "source-layer": "poi", minzoom: POI_MINZOOM,
      paint: {
        "circle-color": ["match", ["get", "category"], ...POI.flatMap((c) => [c.id, c.colour]), "#666"],
        "circle-radius": ["interpolate", ["linear"], ["zoom"], 11, 2.5, 14, 5, 17, 8],
        // Registry-confirmed hospitals get a dark ring
        "circle-stroke-color": ["case", ["==", ["get", "registry_status"], "confirmed"], "#450a0a", "#fff"],
        // Zoom must be the outermost expression in MapLibre, so the status check goes inside it.
        "circle-stroke-width": ["interpolate", ["linear"], ["zoom"],
          11, ["case", ["==", ["get", "registry_status"], "confirmed"], 1.2, 0.5],
          15, ["case", ["==", ["get", "registry_status"], "confirmed"], 2.5, 1.5]],
      },
    });
    if (hasGlyphs) {
      map.addLayer({
        id: "poi-label", type: "symbol", source: "atlas", "source-layer": "poi", minzoom: 16,
        layout: {
          "text-field": ["coalesce", ["get", "name"], ["get", "brand"], ""],
          "text-font": baseFont(false),
          "text-size": 11, "text-offset": [0, 1.1], "text-anchor": "top", "text-optional": true,
        },
        paint: { "text-color": "#374151", "text-halo-color": "#fff", "text-halo-width": 1.2 },
      });
    }
  }
  if (hasGlyphs) {
    map.addLayer({
      id: "pins-label", type: "symbol", source: "pin-labels", minzoom: 10,
      layout: {
        "text-field": ["get", "pin"],
        "text-font": baseFont(),
        "text-size": ["interpolate", ["linear"], ["zoom"], 10, 10, 14, 14],
        "text-allow-overlap": false,
      },
      paint: { "text-color": "#1d2433", "text-halo-color": "rgba(255,255,255,.9)", "text-halo-width": 1.5 },
    });
  }
}

// Reuse a font the basemap already serves, so label glyphs are guaranteed to exist.
function baseFont(bold = true) {
  const all = new Set();
  for (const l of style.layers) {
    const f = l.layout?.["text-font"];
    if (Array.isArray(f) && f.every((x) => typeof x === "string")) f.forEach((x) => all.add(x));
  }
  const fonts = [...all];
  const pick = fonts.find((x) => (bold ? /bold/i : /regular/i).test(x)) || fonts[0];
  return [pick || "Noto Sans Regular"];
}

function labelPoints() {
  return {
    type: "FeatureCollection",
    features: Object.entries(pins).map(([pin, r]) => ({
      type: "Feature",
      properties: { pin },
      geometry: { type: "Point", coordinates: r.centre },
    })),
  };
}

// ---------------------------------------------------------------- interaction

function wireControls() {
  map.on("click", (e) => {
    // A place (POI) under the cursor wins over the PIN polygon beneath it.
    if (map.getLayer("poi")) {
      const r = 6;
      const hit = map.queryRenderedFeatures([[e.point.x - r, e.point.y - r], [e.point.x + r, e.point.y + r]], { layers: ["poi"] })[0];
      if (hit) return renderPlace(hit);
    }
    showPoint(e.lngLat);
  });
  if (POI.length) setupPoiToggles();
  map.on("mousemove", "pins-fill", () => (map.getCanvas().style.cursor = "pointer"));
  map.on("mouseleave", "pins-fill", () => (map.getCanvas().style.cursor = ""));

  $("#t-pins").addEventListener("change", (e) => {
    // Hide by opacity, not visibility, so clicks can still find the PIN under the cursor.
    map.setPaintProperty("pins-fill", "fill-opacity", e.target.checked ? 0.5 : 0);
    map.setLayoutProperty("pins-line", "visibility", e.target.checked ? "visible" : "none");
    if (map.getLayer("pins-label")) map.setLayoutProperty("pins-label", "visibility", e.target.checked ? "visible" : "none");
  });
  $("#t-w198").addEventListener("change", (e) => map.setLayoutProperty("w198-line", "visibility", e.target.checked ? "visible" : "none"));
  $("#t-w243").addEventListener("change", (e) => map.setLayoutProperty("w243-line", "visibility", e.target.checked ? "visible" : "none"));

  $("#search").addEventListener("submit", (e) => {
    e.preventDefault();
    search($("#q").value);
  });
  $("#details").addEventListener("click", (e) => {
    const btn = e.target.closest(".copy");
    if (!btn) return;
    navigator.clipboard?.writeText(btn.dataset.copy).then(() => {
      btn.textContent = "Copied";
      setTimeout(() => (btn.textContent = "Copy"), 1500);
    });
  });
}

function search(raw) {
  const q = raw.trim();
  const msg = $("#search-msg");
  msg.textContent = "";
  if (/^\d{6}$/.test(q)) {
    if (pins[q]) return selectPin(q, { fly: true });
    msg.textContent = q.startsWith("56")
      ? `${q} isn't in our 2014 Bengaluru PIN boundaries. It may be newer or outside the city.`
      : `${q} is outside Bengaluru. Only Bengaluru is mapped so far.`;
    return;
  }
  if (isDigipin(q)) {
    const { lat, lon } = digipinDecode(q);
    const lngLat = new maplibregl.LngLat(lon, lat);
    if (!map.getMaxBounds().contains(lngLat)) {
      msg.textContent = "That DIGIPIN is outside the Bengaluru area covered so far.";
      return;
    }
    map.flyTo({ center: lngLat, zoom: 17 });
    map.once("moveend", () => showPoint(lngLat));
    return;
  }
  msg.textContent = "Enter a 6-digit PIN code or a 10-character DIGIPIN.";
}

function selectPin(pin, { fly }) {
  const rec = pins[pin];
  if (!rec) return;
  const lngLat = new maplibregl.LngLat(...rec.centre);
  if (fly) map.flyTo({ center: lngLat, zoom: Math.max(map.getZoom(), 12.5) });
  render(lngLat, pin);
}

function showPoint(lngLat) {
  const pt = map.project(lngLat);
  const hit = map.queryRenderedFeatures(pt, { layers: ["pins-fill"] })[0];
  render(lngLat, hit?.properties.pin ?? null);
}

// ---------------------------------------------------------------- side panel

function render(lngLat, pin) {
  marker.setLngLat(lngLat).addTo(map);
  map.setFilter("pins-selected", ["==", ["get", "pin"], pin ?? ""]);
  const url = new URL(location.href);
  pin ? url.searchParams.set("pin", pin) : url.searchParams.delete("pin");
  history.replaceState(null, "", url);

  let digipin = "";
  try { digipin = digipinEncode(lngLat.lat, lngLat.lng); } catch { /* outside India's DIGIPIN box */ }
  const coords = `${lngLat.lat.toFixed(5)}, ${lngLat.lng.toFixed(5)}`;
  const rec = pin ? pins[pin] : null;

  let html;
  if (rec) {
    const density = rec.population_est != null ? Math.round(rec.population_est / rec.area_km2) : null;
    html = `
      <p class="pin-title"><strong>${esc(pin)}</strong></p>
      <p class="office">${esc(rec.office)}</p>
      <dl>
        <dt>DIGIPIN</dt><dd>${digipinRow(digipin)}</dd>
        <dt>Location</dt><dd>${coords}</dd>
        <dt>PIN area</dt><dd>${rec.area_km2.toFixed(1)} km²</dd>
        ${rec.population_est != null ? `<dt>Population*</dt><dd>~${INDIA_NUMBER.format(rec.population_est)} (${INDIA_NUMBER.format(density)}/km²)</dd>` : ""}
      </dl>
      ${wardList("BBMP wards (243, 2022)", rec.wards_bbmp_243)}
      ${wardList("BBMP wards (198, 2009)", rec.wards_bbmp_198)}
      ${rec.bbmp_coverage != null && rec.bbmp_coverage < 0.95 ? `<p class="warn">Only ${Math.round(rec.bbmp_coverage * 100)}% of this PIN lies inside BBMP.</p>` : ""}
      ${!rec.wards_bbmp_198 && !rec.wards_bbmp_243 ? `<p class="warn">This PIN lies outside BBMP.</p>` : ""}
      ${poiCounts(rec)}
      ${rec.population_est != null ? `<p class="note">*Rough relative estimate from ward census counts, not a current headcount.</p>` : ""}`;
  } else {
    html = `
      <p class="pin-title"><strong>No PIN</strong></p>
      <p class="office">This point is outside the PIN boundaries we have (India Post, 2014).</p>
      <dl>
        <dt>DIGIPIN</dt><dd>${digipinRow(digipin)}</dd>
        <dt>Location</dt><dd>${coords}</dd>
      </dl>`;
  }
  $("#details").innerHTML = html;
}

function poiCounts(rec) {
  if (!POI.length) return "";
  const items = POI.map((c) => `<li><span class="dot" style="background:${c.colour}"></span>${esc(c.label)}<b>${rec.poi?.[c.id] ?? 0}</b></li>`).join("");
  const conf = HOSPITAL_REGISTRY && rec.poi?.hospital
    ? `<p class="note">${rec.poi.hospital_confirmed ?? 0} of ${rec.poi.hospital} hospitals here are confirmed in the official hospital directory.</p>` : "";
  return `<div class="wards"><h3>Places in this PIN <span class="note">(OpenStreetMap)</span></h3><ul class="poi-counts">${items}</ul>
    ${conf}<p class="note">Counts are what volunteers have mapped so far; coverage varies by area.</p></div>`;
}

function renderPlace(f) {
  const p = f.properties;
  const [lon, lat] = f.geometry.coordinates;
  const lngLat = new maplibregl.LngLat(lon, lat);
  marker.setLngLat(lngLat).addTo(map);
  map.setFilter("pins-selected", ["==", ["get", "pin"], p.pin ?? ""]);
  const cat = POI_BY_ID[p.category] ?? { label: p.category, colour: "#666" };
  let digipin = "";
  try { digipin = digipinEncode(lat, lon); } catch { /* outside DIGIPIN area */ }
  const title = p.name || p.brand || p.operator || "Unnamed";
  const pinRow = p.pin && pins[p.pin]
    ? `<a href="?pin=${p.pin}" data-pin="${p.pin}">${p.pin}</a> · ${esc(pins[p.pin].office)}`
    : "Outside our PIN boundaries";
  $("#details").innerHTML = `
    <p class="poi-kind"><span class="dot" style="background:${cat.colour}"></span>${esc(cat.label)}</p>
    <p class="pin-title"><strong style="font-size:20px">${esc(title)}</strong></p>
    ${p.name && (p.brand || p.operator) ? `<p class="office">${esc(p.brand || p.operator)}</p>` : ""}
    <dl>
      <dt>PIN</dt><dd>${pinRow}</dd>
      <dt>DIGIPIN</dt><dd>${digipinRow(digipin)}</dd>
      <dt>Location</dt><dd>${lat.toFixed(5)}, ${lon.toFixed(5)}</dd>
    </dl>
    ${p.category === "hospital" && p.registry_status ? registryBox(p) : ""}
    <p class="note"><a href="https://www.openstreetmap.org/${esc(p.osm_id)}" target="_blank" rel="noopener">View or fix on OpenStreetMap</a></p>`;
}

function registryBox(p) {
  const [label, text] = REGISTRY_TEXT[p.registry_status] ?? [p.registry_status, ""];
  const named = p.registry_name && p.registry_status !== "not_in_registry"
    ? `<br>Listed as <b>${esc(p.registry_name)}</b>` : "";
  return `<p class="registry registry-${esc(p.registry_status)}"><b>${esc(label)}</b>: ${esc(text)}${named}
    <span class="note">Source: National Health Portal hospital directory (MoHFW)</span></p>`;
}

function setupPoiToggles() {
  $("#poi-layers").hidden = false;
  $("#poi-toggles").innerHTML = POI.map((c) => `
    <label><input type="checkbox" data-cat="${c.id}" checked>
      <span class="dot" style="background:${c.colour}"></span>${esc(c.label)}<span class="count">${INDIA_NUMBER.format(c.count)}</span></label>
    ${c.id === "hospital" && HOSPITAL_REGISTRY ? `<label class="sub"><input type="checkbox" id="only-confirmed">
      Only hospitals in the official directory<span class="count">${INDIA_NUMBER.format(HOSPITAL_REGISTRY.confirmed ?? 0)}</span></label>` : ""}`).join("");
  const apply = () => {
    const on = [...document.querySelectorAll("#poi-toggles input[data-cat]:checked")].map((i) => i.dataset.cat);
    let filter = ["in", ["get", "category"], ["literal", on]];
    if ($("#only-confirmed")?.checked) {
      filter = ["all", filter, ["any", ["!=", ["get", "category"], "hospital"], ["==", ["get", "registry_status"], "confirmed"]]];
    }
    map.setFilter("poi", filter);
    if (map.getLayer("poi-label")) map.setFilter("poi-label", filter);
  };
  $("#poi-toggles").addEventListener("change", apply);
  const hint = () => ($("#poi-zoom-hint").hidden = map.getZoom() >= POI_MINZOOM);
  map.on("zoomend", hint);
  hint();
  // Clicking the PIN link inside a place's details selects that PIN.
  $("#details").addEventListener("click", (e) => {
    const a = e.target.closest("a[data-pin]");
    if (!a) return;
    e.preventDefault();
    selectPin(a.dataset.pin, { fly: false });
  });
}

function digipinRow(code) {
  if (!code) return "Outside DIGIPIN area";
  return `<span class="digipin">${code}</span><button type="button" class="copy" data-copy="${code}">Copy</button>`;
}

function wardList(title, wards) {
  if (!wards?.length) return "";
  const items = wards
    .map((w) => `<li><span>${w.no} · ${esc(w.name)}</span><span>${Math.round(w.share * 100)}%</span></li>`)
    .join("");
  return `<div class="wards"><h3>${title} <span class="note">(share of PIN area)</span></h3><ul>${items}</ul></div>`;
}

// ---------------------------------------------------------------- loading

async function fetchJSON(url, ms = 15000) {
  const r = await fetch(url, { signal: AbortSignal.timeout(ms) });
  if (!r.ok) throw new Error(`${url}: HTTP ${r.status}`);
  return r.json();
}

// The basemap is a free, keyless OpenFreeMap style. If it can't be reached, fall back to a
// plain background so the PIN data still works (PIN number labels need its fonts).
async function loadBaseStyle() {
  try {
    return await fetchJSON(BASE_STYLE, 8000);
  } catch (err) {
    console.warn("Basemap unavailable, using plain background:", err);
    return {
      version: 8,
      sources: {},
      layers: [{ id: "bg", type: "background", paint: { "background-color": "#f3f1ec" } }],
    };
  }
}

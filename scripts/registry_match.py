"""Match OpenStreetMap hospitals against an official hospital registry.

A registry entry is a *candidate* for an OSM hospital when it is close enough
(both have trustworthy coordinates) or shares a PIN code (the PIN polygon the OSM
hospital sits in, or its own addr:postcode tag). Among candidates, names are
compared after removing generic words ("hospital", "pvt ltd", ...). Pairs are
assigned one-to-one, best score first.

Status per OSM hospital:
  confirmed        strong name match, and within 500 m or same PIN
  possible         weaker name match, or strong match but only loosely located
  not_in_registry  no acceptable candidate (could be new, a clinic tagged as a
                   hospital, or named differently)
  unnamed          OSM place has no name, so it cannot be checked
"""
from __future__ import annotations

import math
import re

import pandas as pd
from rapidfuzz import fuzz

NEAR_M = 1500       # registry entry within this distance is a candidate
CLOSE_M = 500       # within this, location counts as agreeing
STRONG = 85         # name score for "confirmed"
WEAK = 70           # name score for "possible"
SUBSET_CAP = 80     # best score when one name is only part of the other

# Words that say what kind of place it is, not which one. Removed before comparing.
GENERIC = {
    "hospital", "hospitals", "nursing", "home", "clinic", "clinics", "centre", "center",
    "medical", "medicare", "health", "healthcare", "care", "multi", "multispeciality",
    "multispecialty", "speciality", "specialty", "super", "superspeciality", "pvt", "private",
    "ltd", "limited", "llp", "the", "and", "of", "a", "unit", "dr", "doctor", "doctors",
    "institute", "research", "trust", "charitable", "polyclinic", "poly", "maternity",
    "general", "memorial", "sri", "shri", "shree", "bangalore", "bengaluru", "blr",
}


def _text(v) -> str | None:
    """Treat None, NaN and blank strings alike."""
    return (v.strip() or None) if isinstance(v, str) else None


def normalise(name: str | None) -> str:
    """Lowercase, strip punctuation and generic words; keep distinctive tokens."""
    name = _text(name)
    if not name:
        return ""
    s = name.lower().replace("&", " and ")
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    toks = [t for t in s.split() if t not in GENERIC and len(t) > 1]
    return " ".join(toks)


def name_score(a: str | None, b: str | None) -> float:
    na, nb = normalise(a), normalise(b)
    if not na or not nb:
        # Nothing distinctive left on one side (e.g. "General Hospital"): compare in full, penalised.
        return 0.8 * fuzz.token_sort_ratio((_text(a) or "").lower(), (_text(b) or "").lower())
    if not set(na.split()) & set(nb.split()) and fuzz.ratio(na, nb) < 85:
        return 0.0  # no distinctive word in common, and not a near-identical spelling
    # token_set rewards one name containing the other ("Apollo" vs "Apollo Cradle"),
    # token_sort penalises the extra words, so average the two.
    score = 0.5 * fuzz.token_set_ratio(na, nb) + 0.5 * fuzz.token_sort_ratio(na, nb)
    ta, tb = set(na.split()), set(nb.split())
    if ta != tb and (ta < tb or tb < ta):
        # One name is just part of the other ("Vasan" vs "Vasan Eye Care", "Manipal" vs
        # "Manipal Old Airport Road"): often a different branch or facility of a brand.
        score = min(score, SUBSET_CAP)
    return score


def haversine_m(lat1, lon1, lat2, lon2) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def match(osm: pd.DataFrame, registry: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """osm: osm_id, name, lat, lon, pin, addr_postcode.
    registry: nhp_sr_no, name, pincode, lat, lon, coords_ok.
    Returns (osm with registry_* columns, registry rows with no OSM match)."""
    reg = registry.reset_index(drop=True)
    reg_by_pin: dict[str, list[int]] = {}
    for i, p in enumerate(reg["pincode"]):
        if isinstance(p, str):
            reg_by_pin.setdefault(p, []).append(i)
    good = reg.index[reg["coords_ok"].astype(bool)].tolist()

    pairs = []  # (score, -distance, osm_idx, reg_idx, distance, pin_match)
    for oi, o in osm.iterrows():
        if not _text(o.get("name")):
            continue
        pins = {p for p in (o.get("pin"), o.get("addr_postcode")) if isinstance(p, str)}
        cand = {ri for p in pins for ri in reg_by_pin.get(p, [])}
        near = {}
        for ri in good:
            r = reg.loc[ri]
            # cheap box test first (~0.014 deg is ~1.5 km)
            if abs(r.lat - o.lat) < 0.015 and abs(r.lon - o.lon) < 0.015:
                d = haversine_m(o.lat, o.lon, r.lat, r.lon)
                if d <= NEAR_M:
                    near[ri] = d
        cand |= set(near)
        for ri in cand:
            r = reg.loc[ri]
            s = name_score(o["name"], r["name"])
            if s < WEAK:
                continue
            pin_match = isinstance(r["pincode"], str) and r["pincode"] in pins
            d = near.get(ri)
            pairs.append((s, -(d if d is not None else 1e9), oi, ri, d, pin_match))

    # best name score first, then closest; ties go to the earlier OSM / registry row
    pairs.sort(key=lambda t: (-t[0], -t[1], t[2], t[3]))
    used_o, used_r, rows = set(), set(), {}
    for s, _, oi, ri, d, pin_match in pairs:
        if oi in used_o or ri in used_r:
            continue
        used_o.add(oi)
        used_r.add(ri)
        located = pin_match or (d is not None and d <= CLOSE_M)
        status = "confirmed" if s >= STRONG and located else "possible"
        basis = "+".join(b for b, ok in (("distance", d is not None and d <= NEAR_M), ("pin", pin_match)) if ok)
        r = reg.loc[ri]
        rows[oi] = {"registry_status": status, "registry_id": int(r["nhp_sr_no"]), "registry_name": r["name"],
                    "registry_score": round(s, 1), "registry_distance_m": None if d is None else round(d),
                    "registry_basis": basis}

    out = osm.copy()
    cols = ["registry_status", "registry_id", "registry_name", "registry_score", "registry_distance_m", "registry_basis"]
    for c in cols:
        out[c] = [rows.get(i, {}).get(c) for i in out.index]
    out["registry_status"] = [
        rows[i]["registry_status"] if i in rows else ("not_in_registry" if _text(o.get("name")) else "unnamed")
        for i, o in out.iterrows()
    ]
    out["registry_id"] = out["registry_id"].astype("Int64")
    unmatched = reg.loc[[i for i in reg.index if i not in used_r]].copy()
    return out, unmatched

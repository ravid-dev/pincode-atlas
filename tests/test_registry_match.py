"""Tests for matching OSM hospitals against the official registry."""
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import registry_match as m  # noqa: E402


@pytest.mark.parametrize("a,b,low,high", [
    ("Apollo Cradle", "Apollo Cradle Hospital", 99, 100),               # generic word ignored
    ("Bowring and Lady Curzon Hospital", "Bowring & Lady Curzon Hospitals", 99, 100),
    ("St. John's Medical College Hospital", "St Johns Medical College Hospital", 90, 100),
    ("Cloudnine", "Cloud Nine Hospital", 90, 100),                       # spacing variant
    ("Vasan Nursing Home", "Vasan Eye Care Hospital", 0, m.SUBSET_CAP),  # part of a name: capped
    ("Manipal Hospital Old Airport Road", "Manipal Hospitals", 0, m.SUBSET_CAP),
    ("Sakra World Hospital", "Sakra Premium Clinic", 0, m.WEAK - 1),     # different place
    ("Lotus Hospital", "Sunrise Hospital", 0, 0),                        # nothing distinctive shared
])
def test_name_score(a, b, low, high):
    assert low <= m.name_score(a, b) <= high


def test_missing_names_are_safe():
    assert m.normalise(None) == "" and m.normalise(float("nan")) == ""
    assert m.name_score(None, "Apollo") == 0


def registry():
    return pd.DataFrame({
        "nhp_sr_no": [1, 2, 3, 4],
        "name": ["Lotus Eye Hospital", "Sunrise Hospital", "Green Valley Hospital", "Lotus Eye Hospital"],
        "pincode": ["560034", "560001", "560095", "560070"],
        "lat": [12.9300, 12.9700, None, 12.9000],
        "lon": [77.6300, 77.5900, None, 77.5500],
        "coords_ok": [True, True, False, True],
    })


def test_match_statuses_and_one_to_one():
    osm = pd.DataFrame({
        "osm_id": ["n/1", "n/2", "n/3", "n/4", "n/5", "n/6"],
        "name": ["Lotus Eye Hospital", "Sunrise Hospital", "Green Valley Hospital", "Moonlight Clinic", None,
                 "Lotus Eye Hospital"],
        "lat": [12.9302, 12.9800, 12.95, 12.93, 12.93, 12.9302],
        "lon": [77.6301, 77.5900, 77.60, 77.63, 77.63, 77.6301],
        "pin": ["560034", "560002", "560095", "560034", "560034", "560034"],
        "addr_postcode": [None, None, None, None, None, None],
    })
    out, unmatched = m.match(osm, registry())
    out = out.set_index("osm_id")
    # close by and same name
    assert out.loc["n/1", "registry_status"] == "confirmed" and out.loc["n/1", "registry_id"] == 1
    # same name but ~1.1 km away and a different PIN: only "possible"
    assert out.loc["n/2", "registry_status"] == "possible" and out.loc["n/2", "registry_basis"] == "distance"
    # registry entry has no coordinates, matched on PIN alone
    assert out.loc["n/3", "registry_status"] == "confirmed" and out.loc["n/3", "registry_basis"] == "pin"
    assert out.loc["n/4", "registry_status"] == "not_in_registry"
    assert out.loc["n/5", "registry_status"] == "unnamed"
    # a duplicate OSM point cannot take the same registry entry twice; the far-away
    # registry twin (id 4, 560070) is not a candidate, so it stays unmatched
    assert out.loc["n/6", "registry_status"] == "not_in_registry"
    assert sorted(unmatched["nhp_sr_no"]) == [4]

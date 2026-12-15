"""Unit tests for the pipeline's spatial logic, using small synthetic squares.

Coordinates are near Bengaluru so the metric projection (UTM 43N) is realistic.
Run: python -m pytest tests/
"""
import sys
from pathlib import Path

import geopandas as gpd
import pandas as pd
import pytest
from shapely.geometry import box

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import build  # noqa: E402

# ~0.01 degrees is ~1.1 km at this latitude
X0, Y0, D = 77.50, 12.90, 0.01


def pins_gdf():
    # PIN A covers the left half, PIN B the right half of a 2x1 block
    g = gpd.GeoDataFrame(
        {"pin": ["560001", "560002"], "office_name": ["A", "B"], "source": "test"},
        geometry=[box(X0, Y0, X0 + D, Y0 + D), box(X0 + D, Y0, X0 + 2 * D, Y0 + D)],
        crs=build.WGS84,
    )
    return build._add_metrics(g)


def wards_gdf():
    # One ward spanning the whole block, one ward only over the right half
    g = gpd.GeoDataFrame(
        {"ward_no": [1, 2], "ward_name": ["Whole", "Right"], "population_delim": [1000, 300]},
        geometry=[box(X0, Y0, X0 + 2 * D, Y0 + D), box(X0 + D, Y0, X0 + 2 * D, Y0 + D)],
        crs=build.WGS84,
    )
    return build._add_metrics(g)


def test_area_is_in_square_km():
    p = pins_gdf()
    # 0.01 deg x 0.01 deg near 13N is roughly 1.08 x 1.11 km
    assert p["area_km2"].between(1.1, 1.3).all()


def test_label_point_is_inside_polygon():
    p = pins_gdf()
    for r in p.itertuples():
        from shapely.geometry import Point
        assert r.geometry.contains(Point(r.label_lon, r.label_lat))


def test_overlap_shares():
    ov = build.overlaps(pins_gdf(), wards_gdf(), "test").set_index(["pin", "ward_no"])
    # PIN A lies fully in ward 1 and is half of it
    assert ov.loc[("560001", 1), "share_of_pin"] == pytest.approx(1, abs=0.01)
    assert ov.loc[("560001", 1), "share_of_ward"] == pytest.approx(0.5, abs=0.01)
    # PIN A does not touch ward 2 (shared edge only, zero area)
    assert ("560001", 2) not in ov.index
    # PIN B is fully inside both wards
    assert ov.loc[("560002", 2), "share_of_pin"] == pytest.approx(1, abs=0.01)


def test_population_is_area_weighted():
    w = wards_gdf()
    ov = build.overlaps(pins_gdf(), w, "bbmp_198")
    est = build.population_estimate(ov, w).set_index("pin")["population_est"]
    # A gets half of ward 1 (500); B gets half of ward 1 plus all of ward 2 (500 + 300)
    assert est["560001"] == 500
    assert est["560002"] == 800


def test_slivers_are_dropped():
    p = pins_gdf()
    # A ward that clips PIN A by a sliver thinner than MIN_OVERLAP_KM2
    sliver = gpd.GeoDataFrame(
        {"ward_no": [9], "ward_name": ["Sliver"], "population_delim": [1]},
        geometry=[box(X0 - D, Y0, X0 + 0.00001, Y0 + D)],
        crs=build.WGS84,
    )
    assert build.overlaps(p, build._add_metrics(sliver), "test").empty


@pytest.mark.parametrize("raw,clean", [
    ("Koramangala po", "Koramangala"),
    ("Bangalore City MDG (Good)", "Bangalore City"),
    ("good koramangla VI Bk 560095", "Koramangala VI Bk"),
    ("NEW THIPPASANDRA", "New Thippasandra"),
    ("BSK II stage (good)", "BSK II Stage"),
    ("MUSEUM ROAD S.O.", "Museum Road"),
    ("Jay nagar 3rd block", "Jayanagar 3rd Block"),
    ("Bangalore GPO", "Bangalore GPO"),
])
def test_clean_office_name(raw, clean):
    assert build.clean_office_name(raw) == clean


# ---------------------------------------------------------------- points of interest

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "overpass_sample.json"


def test_categorise_first_match_wins():
    cats = build.load_categories()
    assert build.categorise({"amenity": "hospital"}, cats) == "hospital"
    assert build.categorise({"healthcare": "hospital"}, cats) == "hospital"
    assert build.categorise({"shop": "chemist", "amenity": "pharmacy"}, cats) == "pharmacy"
    assert build.categorise({"amenity": "charging_station"}, cats) == "ev_charging"
    assert build.categorise({"amenity": "cafe"}, cats) is None
    assert build.categorise({"amenity": "fuel_station"}, cats) is None  # regex is anchored


def test_parse_overpass_sample():
    import json
    poi = build.parse_overpass(json.loads(FIXTURE.read_text()), build.load_categories()).set_index("osm_id")
    # cafe and the way without a centre are dropped
    assert "node/8" not in poi.index and "way/10" not in poi.index
    assert len(poi) == 9
    assert poi.loc["way/4", "name"] == "Sample School"  # prefers name:en
    assert poi.loc["way/3", "addr_postcode"] == "560095"  # spaces removed
    assert poi.loc["relation/7", "category"] == "supermarket"
    assert poi.loc["node/6", "operator"] == "BESCOM"


def test_assign_pins_and_postcode_check():
    import json
    pins = gpd.GeoDataFrame(
        {"pin": ["560034", "560001"]},
        geometry=[box(77.61, 12.92, 77.64, 12.95), box(77.58, 12.96, 77.61, 12.99)],
        crs=build.WGS84,
    )
    poi = build.parse_overpass(json.loads(FIXTURE.read_text()), build.load_categories())
    a = build.assign_pins(poi, pins).set_index("osm_id")
    assert len(a) == len(poi)  # no duplicates from the join
    assert a.loc["node/1", "pin"] == "560034" and not a.loc["node/1", "postcode_mismatch"]
    assert a.loc["way/3", "pin"] == "560034" and a.loc["way/3", "postcode_mismatch"]  # tagged 560095
    assert a.loc["node/5", "pin"] == "560001"
    assert pd.isna(a.loc["node/9", "pin"])  # outside every PIN

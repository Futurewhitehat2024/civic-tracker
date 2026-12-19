"""Collier and Lee address matching against the Census geocoder."""

import json
import math
import shutil
import subprocess
from pathlib import Path

from platform.geo.census import census_url, parse_geographies
from platform.geo.index import StreetIndex, StreetRange, geocode, pack_index, unpack_index
from platform.geo.live_gate import REQUIRED_CLEAN_DAYS, record_run
from platform.geo.normalize import normalize_address

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "geo"
MAX_CENTERLINE_METERS = 250


def _load_twenty() -> list[dict]:
    return json.loads((FIXTURES / "collier_lee_20.json").read_text(encoding="utf-8"))


def _meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, l1, p2, l2 = map(math.radians, (lat1, lon1, lat2, lon2))
    dlat = p2 - p1
    dlon = l2 - l1
    h = math.sin(dlat / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlon / 2) ** 2
    return 2 * 6_371_000 * math.asin(min(1.0, math.sqrt(h)))


def test_census_parser_reads_collier_government_center() -> None:
    payload = json.loads((FIXTURES / "census_collier.json").read_text(encoding="utf-8"))
    parsed = parse_geographies(payload)
    assert parsed is not None
    assert parsed["countyFips"] == "12021"
    assert parsed["countyName"] == "Collier County"
    assert parsed["congressionalDistrict"] == "22"
    assert parsed["stateSenate"] == "28"
    assert parsed["stateHouse"] == "81"
    assert parsed["matchedAddress"].startswith("3299 TAMIAMI TRL E")
    assert parsed["latitude"] == payload["result"]["addressMatches"][0]["coordinates"]["y"]
    assert parsed["longitude"] == payload["result"]["addressMatches"][0]["coordinates"]["x"]


def test_census_parser_returns_none_when_nothing_matches() -> None:
    assert parse_geographies({"result": {"addressMatches": []}}) is None


def test_census_url_uses_the_public_geographies_service() -> None:
    url = census_url("3299 Tamiami Trail E, Naples, FL 34112")
    assert url.startswith("https://geocoding.geo.census.gov/geocoder/geographies/onelineaddress?")
    assert "benchmark=Public_AR_Current" in url
    assert "vintage=Current_Current" in url
    assert "3299" in url


def test_twenty_collier_and_lee_addresses_match_census_points() -> None:
    index = StreetIndex.load(ROOT / "docs" / "data" / "place" / "streets.bin")
    rows = _load_twenty()
    assert len(rows) == 20
    counties = {row["countyFips"] for row in rows}
    assert counties == {"12021", "12071"}
    for row in rows:
        hit = geocode(index, row["input"])
        assert hit is not None, row["matched"]
        assert hit.county_fips == row["countyFips"], row["matched"]
        distance = _meters(row["latitude"], row["longitude"], hit.latitude, hit.longitude)
        assert distance <= MAX_CENTERLINE_METERS, f"{row['matched']} off by {distance:.0f} m"


def test_shared_street_without_a_zip_does_not_guess_a_county() -> None:
    index = StreetIndex.load(ROOT / "docs" / "data" / "place" / "streets.bin")
    assert geocode(index, "101 1st Street") is None


def test_naples_address_is_not_placed_in_lee() -> None:
    index = StreetIndex.load(ROOT / "docs" / "data" / "place" / "streets.bin")
    hit = geocode(index, "101 1st Street, Naples")
    # Several Naples ZIP codes contain that house number, so the page asks for a ZIP.
    assert hit is None or hit.county_fips == "12021"
    coral = geocode(index, "500 Coral Dr, Naples, FL 34102")
    assert coral is not None
    assert coral.county_fips == "12021"


def test_a_different_street_suffix_does_not_match() -> None:
    index = StreetIndex.load(ROOT / "docs" / "data" / "place" / "streets.bin")
    assert geocode(index, "100 Estero Bay Ln") is None
    assert geocode(index, "50 Bald Eagle Ct, Marco Island, FL 34145") is None


def test_a_city_with_several_zips_is_not_guessed() -> None:
    index = StreetIndex.load(ROOT / "docs" / "data" / "place" / "streets.bin")
    assert geocode(index, "101 1st Street, Fort Myers") is None
    assert geocode(index, "101 1st St, Cape Coral") is None


def test_address_outside_the_pilot_counties_does_not_match() -> None:
    index = StreetIndex.load(ROOT / "docs" / "data" / "place" / "streets.bin")
    assert geocode(index, "1600 Pennsylvania Avenue NW, Washington, DC 20500") is None


def test_reversed_range_interpolates_toward_the_end_house_number() -> None:
    index = StreetIndex(
        ranges=[
            StreetRange(
                name="MAIN ST",
                county_fips="12021",
                zip_code="34102",
                start=200,
                end=100,
                parity="E",
                lon1=-81.0,
                lat1=26.0,
                lon2=-81.02,
                lat2=26.0,
            )
        ]
    )
    hit = geocode(index, "150 Main St, Naples, FL 34102")
    assert hit is not None
    assert math.isclose(hit.longitude, -81.01, abs_tol=1e-6)
    assert math.isclose(hit.latitude, 26.0, abs_tol=1e-6)
    odd = geocode(index, "151 Main St, Naples, FL 34102")
    assert odd is None


def test_ordinal_word_matches_a_numbered_street() -> None:
    index = StreetIndex(
        ranges=[
            StreetRange(
                name="2ND ST",
                county_fips="12071",
                zip_code="33901",
                start=100,
                end=198,
                parity="E",
                lon1=-81.87,
                lat1=26.64,
                lon2=-81.87,
                lat2=26.65,
            )
        ]
    )
    hit = geocode(index, "120 Second Street, Fort Myers, FL 33901")
    assert hit is not None
    assert hit.county_fips == "12071"
    assert hit.house_number == 120


def test_pack_roundtrip_preserves_a_range() -> None:
    index = StreetIndex(
        ranges=[
            StreetRange(
                name="BALD EAGLE DR",
                county_fips="12021",
                zip_code="34145",
                start=2,
                end=98,
                parity="E",
                lon1=-81.7,
                lat1=25.9,
                lon2=-81.71,
                lat2=25.91,
            )
        ]
    )
    restored = unpack_index(pack_index(index))
    hit = geocode(restored, "50 Bald Eagle Dr, Marco Island, FL 34145")
    assert hit is not None
    assert hit.county_fips == "12021"
    assert abs(hit.latitude - 25.905) < 1e-5
    assert abs(hit.longitude - (-81.705)) < 1e-5


def test_county_feed_stays_dark_until_seven_clean_days() -> None:
    state: dict = {}
    for day in range(1, REQUIRED_CLEAN_DAYS):
        state = record_run(state, day=f"2026-12-{day:02d}", ok=True)
        assert state["live"] is False
        assert state["cleanStreak"] == day
    state = record_run(state, day="2026-12-07", ok=True)
    assert state["cleanStreak"] == 7
    assert state["live"] is True
    state = record_run(state, day="2026-12-07", ok=True)
    assert state["cleanStreak"] == 7
    state = record_run(state, day="2026-12-08", ok=False)
    assert state["live"] is False
    assert state["cleanStreak"] == 0


def test_normalize_keeps_the_house_number_and_zip() -> None:
    parsed = normalize_address("3299 Tamiami Trail E, Naples, FL 34112-1234")
    assert parsed.house_number == 3299
    assert parsed.zip_code == "34112"
    assert "TAMIAMI" in parsed.street
    assert "NAPLES" in parsed.street


def test_browser_geocoder_matches_the_same_census_points() -> None:
    node = shutil.which("node")
    if node is None:
        raise AssertionError("node is required to check the browser geocoder")
    subprocess.run([node, str(ROOT / "tests" / "js" / "place-geo.test.js")], check=True)


def test_place_flags_hide_products_that_are_not_ready() -> None:
    flags_path = ROOT / "platform" / "flags" / "production.json"
    flags = json.loads(flags_path.read_text(encoding="utf-8"))
    assert flags["place.address"] is True
    assert flags["place.districts"] is True
    for name in (
        "place.flood",
        "place.disasters",
        "place.tax",
        "place.calendar",
        "place.cdd",
        "place.insurance",
        "place.licenses",
        "place.meetings",
        "place.maps",
        "place.permits",
    ):
        assert flags[name] is False
    page = (ROOT / "docs" / "place" / "index.html").read_text(encoding="utf-8").lower()
    for banned in ("coming soon", "planned", "beta soon", "launching", "sign up", "subscribe"):
        assert banned not in page
    assert "flood zone" not in page
    assert "millage" not in page
    assert "license" not in page

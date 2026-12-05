"""Parse responses from the public Census geocoder.

The geographies service needs no key. It does not send
``Access-Control-Allow-Origin``, so browser pages cannot call it. Scrapers
and tests call it from Python. The static site uses the TIGER address-range
index built from the same bureau's files.
"""

from __future__ import annotations

from urllib.parse import urlencode

CENSUS_GEOGRAPHIES_URL = (
    "https://geocoding.geo.census.gov/geocoder/geographies/onelineaddress"
)
BENCHMARK = "Public_AR_Current"
VINTAGE = "Current_Current"


def census_url(address: str) -> str:
    query = urlencode(
        {
            "address": address,
            "benchmark": BENCHMARK,
            "vintage": VINTAGE,
            "format": "json",
        }
    )
    return f"{CENSUS_GEOGRAPHIES_URL}?{query}"


def parse_geographies(payload: dict) -> dict | None:
    """Return the first matched address, or None when Census matched nothing."""
    matches = (payload.get("result") or {}).get("addressMatches") or []
    if not matches or not isinstance(matches[0], dict):
        return None
    match = matches[0]
    coordinates = match.get("coordinates") or {}
    longitude = coordinates.get("x")
    latitude = coordinates.get("y")
    if not isinstance(longitude, (int, float)) or not isinstance(latitude, (int, float)):
        return None
    layers = match.get("geographies") or {}
    county = _layer(layers, "Counties")
    congress = _layer(layers, "Congressional Districts")
    senate = _layer(layers, "Legislative Districts - Upper")
    house = _layer(layers, "Legislative Districts - Lower")
    tract = _layer(layers, "Census Tracts")
    return {
        "matchedAddress": match.get("matchedAddress") or "",
        "longitude": float(longitude),
        "latitude": float(latitude),
        "countyName": county.get("NAME") or "",
        "countyFips": county.get("GEOID") or "",
        "congressionalDistrict": congress.get("BASENAME") or "",
        "congressionalGeoid": congress.get("GEOID") or "",
        "stateSenate": senate.get("BASENAME") or "",
        "stateHouse": house.get("BASENAME") or "",
        "tractGeoid": tract.get("GEOID") or "",
    }


def _layer(layers: dict, needle: str) -> dict:
    for key, rows in layers.items():
        if needle in str(key) and isinstance(rows, list) and rows and isinstance(rows[0], dict):
            return rows[0]
    return {}

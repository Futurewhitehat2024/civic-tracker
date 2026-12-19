"""Jurisdiction fields for published civic records."""

from __future__ import annotations

FEDERAL_JURISDICTION = {
    "level": "federal",
    "state": None,
    "countyFips": None,
}


def federal_jurisdiction() -> dict:
    return dict(FEDERAL_JURISDICTION)


def jurisdiction_for(item: dict) -> dict:
    existing = item.get("jurisdiction")
    if isinstance(existing, dict) and existing.get("level") in {"federal", "state", "county"}:
        return normalize_jurisdiction(existing)
    return federal_jurisdiction()


def normalize_jurisdiction(value: dict) -> dict:
    level = value.get("level")
    if level not in {"federal", "state", "county"}:
        raise ValueError(f"jurisdiction.level {level!r} is not federal, state, or county")
    state = _optional_state(value.get("state"))
    fips = _optional_fips(value.get("countyFips"))
    if level == "state" and not state:
        raise ValueError("state jurisdiction requires a state code")
    if level == "county" and (not state or not fips):
        raise ValueError("county jurisdiction requires a state code and county FIPS")
    if level == "federal":
        return {"level": "federal", "state": None, "countyFips": None}
    return {"level": level, "state": state, "countyFips": fips}


def county_jurisdiction(state: str, county_fips: str) -> dict:
    return normalize_jurisdiction(
        {"level": "county", "state": state, "countyFips": county_fips}
    )


def _optional_state(value: object) -> str | None:
    if value is None or value == "":
        return None
    if not isinstance(value, str):
        raise ValueError("jurisdiction.state must be a string or null")
    code = value.strip().upper()
    if len(code) != 2 or not code.isalpha():
        raise ValueError("jurisdiction.state must be a two-letter code")
    return code


def _optional_fips(value: object) -> str | None:
    if value is None or value == "":
        return None
    if isinstance(value, int) and not isinstance(value, bool):
        value = f"{value:05d}"
    if not isinstance(value, str):
        raise ValueError("jurisdiction.countyFips must be a string or null")
    digits = value.strip()
    if len(digits) != 5 or not digits.isdigit():
        raise ValueError("jurisdiction.countyFips must be a 5-digit FIPS code")
    return digits

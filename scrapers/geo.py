"""Jurisdiction fields and the Florida county coverage registry."""

from __future__ import annotations

import json
from pathlib import Path

DATA_PATH = Path(__file__).resolve().parent / "data" / "fl_counties.json"

FEDERAL_JURISDICTION = {
    "level": "federal",
    "state": None,
    "countyFips": None,
}


def load_florida_counties() -> dict:
    payload = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or not isinstance(payload.get("counties"), list):
        raise ValueError("fl_counties.json must include a counties array")
    return payload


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


def coverage_payload(updated: str, live_fips: set[str] | None = None) -> dict:
    registry = load_florida_counties()
    counties = []
    for raw in registry["counties"]:
        status = raw["status"]
        if live_fips is not None:
            status = "live" if raw["fips"] in live_fips else "listed"
        counties.append(
            {
                "name": raw["name"],
                "fullName": raw["fullName"],
                "fips": raw["fips"],
                "status": status,
                "borders": list(raw["borders"]),
                "pack": list(raw["pack"]),
                "sources": list(raw.get("sources") or []),
            }
        )
    live = [row["fips"] for row in counties if row["status"] == "live"]
    listed = [row["fips"] for row in counties if row["status"] == "listed"]
    return {
        "updated": updated,
        "schemaVersion": "1.1.0",
        "states": [
            {
                "code": "FL",
                "name": "Florida",
                "status": "live" if live else "listed",
                "counties": counties,
            }
        ],
        "summary": {
            "live": live,
            "listed": listed,
            "liveCount": len(live),
            "listedCount": len(listed),
        },
    }


def county_pack(fips: str) -> list[str]:
    registry = load_florida_counties()
    for row in registry["counties"]:
        if row["fips"] == fips:
            return list(row["pack"])
    raise KeyError(f"unknown Florida county FIPS {fips}")


def coverage_rows(payload: dict) -> list[dict]:
    rows: list[dict] = []
    for state in payload.get("states") or []:
        code = state.get("code")
        for county in state.get("counties") or []:
            row = dict(county)
            row["state"] = code
            rows.append(row)
    return rows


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

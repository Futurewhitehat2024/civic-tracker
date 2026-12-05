"""Load the verbatim Intel and feed excerpts used by the alert tests."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from platform.alerts.changes import diff_records
from platform.alerts.records import GovernmentRecord, records_from_feed
from platform.alerts.staleness import SourceStatus, statuses_from_feed

FIXTURES = Path(__file__).parent / "fixtures" / "alerts"


def load_json(name: str) -> dict[str, Any]:
    payload = json.loads((FIXTURES / name).read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(f"{name} must be an object")
    return payload


def feed(name: str, side: str) -> list[GovernmentRecord]:
    payload = load_json(name)
    body = {
        "updated": payload["source"].get(f"{side}_updated"),
        "items": payload[side],
    }
    return records_from_feed(body)


def afternoon_changes() -> list:
    before = feed("federal_afternoon.json", "before")
    after = feed("federal_afternoon.json", "after")
    return diff_records(before, after)


def morning_changes() -> list:
    before = feed("federal_morning.json", "before")
    after = feed("federal_morning.json", "after")
    return diff_records(before, after)


def status_pair() -> tuple[list[SourceStatus], list[SourceStatus]]:
    payload = load_json("status_afternoon.json")
    before = statuses_from_feed(payload["before"])
    after = statuses_from_feed(payload["after"])
    return before, after


def afternoon_as_of() -> datetime:
    payload = load_json("status_afternoon.json")
    return datetime.fromisoformat(payload["after"]["updated"])

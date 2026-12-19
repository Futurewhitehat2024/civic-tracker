"""Shared feed envelope.

JSON feeds, monthly shards, and deadline files use this object. A rates
series from another pipeline can use the same fields. This module does not
call FRED, Treasury, or the Federal Reserve.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

FEED_SCHEMA = "govwatcher.feed.v1"


def official_day(value: object) -> str | None:
    """Return YYYY-MM-DD when the value is that calendar day, else None.

    Partial strings, empty values, and impossible dates are not coerced.
    """
    if not isinstance(value, str):
        return None
    day = value.strip()[:10]
    if len(day) != 10 or day[4] != "-" or day[7] != "-":
        return None
    year, month, day_text = day.split("-")
    if not (year.isdigit() and month.isdigit() and day_text.isdigit()):
        return None
    try:
        datetime(int(year), int(month), int(day_text))
    except ValueError:
        return None
    return day


def build_envelope(
    *,
    kind: str,
    updated: str,
    source: dict[str, Any],
    items: list[dict[str, Any]],
) -> dict[str, Any]:
    return {
        "schema": FEED_SCHEMA,
        "kind": kind,
        "updated": updated,
        "source": {
            "id": source["id"],
            "name": source["name"],
            "attribution": source["attribution"],
            "termsUrl": source["termsUrl"],
            "asOf": source.get("asOf") or updated,
        },
        "items": items,
    }

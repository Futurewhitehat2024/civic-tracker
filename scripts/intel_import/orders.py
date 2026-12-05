"""Executive orders and later official documents that cite them.

A gap means no later item in this feed cites the order. It is not a finding
about compliance.
"""

from __future__ import annotations

import re

from intel_import import SCHEMA_VERSION

SILENCE = "no_later_official_item_found"


def eo_tracker(federal: dict) -> dict:
    items = list(federal.get("items") or [])
    orders = [item for item in items if item.get("kind") == "executive_order"]
    orders.sort(key=lambda item: str(item.get("date") or ""))
    rows = []
    for order in orders:
        later = _later_items(order, items)
        rows.append(
            {
                "identifier": order.get("identifier"),
                "title": order.get("title"),
                "date": order.get("date"),
                "url": order.get("url"),
                "source": order.get("source"),
                "status": "later_official_items" if later else SILENCE,
                "later_items": later,
                "label": "fact",
            }
        )
    return {
        "schema_version": SCHEMA_VERSION,
        "as_of": federal.get("updated"),
        "gap_rule": (
            "No later official item found in this feed. "
            "That gap is not evidence about whether anyone complied."
        ),
        "orders": rows,
    }


def _later_items(order: dict, items: list[dict]) -> list[dict]:
    number = _eo_number(str(order.get("identifier") or ""))
    if number is None:
        return []
    needle = re.compile(rf"\b{number}\b")
    found = []
    for item in items:
        if item.get("id") == order.get("id"):
            continue
        if str(item.get("date") or "") < str(order.get("date") or ""):
            continue
        blob = " ".join(
            str(item.get(key) or "") for key in ("title", "summary", "identifier")
        )
        if needle.search(blob) is None:
            continue
        found.append(
            {
                "date": item.get("date"),
                "kind": item.get("kind"),
                "identifier": item.get("identifier"),
                "title": item.get("title"),
                "url": item.get("url"),
                "source": item.get("source"),
            }
        )
    found.sort(key=lambda row: str(row.get("date") or ""))
    return found


def _eo_number(identifier: str) -> str | None:
    match = re.search(r"(\d{4,})", identifier)
    if match is None:
        return None
    return match.group(1)

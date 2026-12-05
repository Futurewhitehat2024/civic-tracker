"""Named-bill odds joined to official records and floor-vote flags.

A vote is close when the absolute margin is 15 or fewer. That cut sits between
the tight House margins in this feed (3 to 7) and the next cluster (44).
Cloture is taken from the official question text, not inferred.
"""

from __future__ import annotations

import re

from intel_import import SCHEMA_VERSION
from intel_import.identifiers import bill_numbers

CLOSE_MARGIN = 15
_YEAS = re.compile(r"yeas\s+(\d+),\s*nays\s+(\d+)", re.IGNORECASE)
_PAIR = re.compile(r"\((\d+)\s*-\s*(\d+)")


def bill_watch(ledger: dict, federal: dict) -> dict:
    bills = _bills_by_number(federal)
    votes = [_vote_flag(item) for item in federal.get("items") or []]
    votes = [vote for vote in votes if vote is not None]
    grouped: dict[str, dict] = {}
    for item in ledger.get("items") or []:
        for number in item.get("bill_numbers") or []:
            row = grouped.setdefault(number, _empty_bill(number, bills.get(number)))
            row["forecasts"].append(_forecast(item))
    for vote in votes:
        for number in vote["bills"]:
            if number not in grouped:
                continue
            grouped[number]["votes"].append(vote)
    for row in grouped.values():
        row["cloture"] = any(vote["cloture"] for vote in row["votes"])
        row["close_vote"] = any(vote["close"] for vote in row["votes"])
    return {
        "schema_version": SCHEMA_VERSION,
        "as_of": federal.get("updated"),
        "close_vote_rule": f"absolute margin of {CLOSE_MARGIN} votes or fewer",
        "bills": [grouped[key] for key in sorted(grouped)],
        "close_votes": [vote for vote in votes if vote["close"]],
        "cloture_votes": [vote for vote in votes if vote["cloture"]],
    }


def _empty_bill(number: str, official: dict | None) -> dict:
    return {
        "bill": number,
        "title": None if official is None else official.get("title"),
        "official_url": None if official is None else official.get("url"),
        "official_status": None if official is None else official.get("summary"),
        "official_date": None if official is None else official.get("date"),
        "forecasts": [],
        "votes": [],
        "cloture": False,
        "close_vote": False,
    }


def _forecast(item: dict) -> dict:
    return {
        "audit_id": item["audit_id"],
        "claim": item["claim"],
        "probability": item["probability"],
        "verdict": item["verdict"],
        "resolve_by": item["resolve_by"],
        "brier": item.get("brier"),
        "label": "forecast",
    }


def _bills_by_number(federal: dict) -> dict[str, dict]:
    found: dict[str, dict] = {}
    for item in federal.get("items") or []:
        if item.get("kind") != "bill":
            continue
        numbers = bill_numbers(str(item.get("identifier") or ""))
        if len(numbers) != 1:
            continue
        current = found.get(numbers[0])
        if current is None or str(item.get("date") or "") >= str(current.get("date") or ""):
            found[numbers[0]] = item
    return found


def _vote_flag(item: dict) -> dict | None:
    if item.get("kind") != "vote":
        return None
    title = str(item.get("title") or "")
    summary = str(item.get("summary") or "")
    margin = _margin(f"{title} {summary}")
    cloture = "cloture" in title.lower() or "cloture" in summary.lower()
    close = margin is not None and margin <= CLOSE_MARGIN
    if margin is None and not cloture:
        return None
    return {
        "id": item.get("id"),
        "date": item.get("date"),
        "chamber": item.get("chamber"),
        "title": title,
        "url": item.get("url"),
        "margin": margin,
        "close": close,
        "cloture": cloture,
        "bills": bill_numbers(f"{title} {summary}"),
    }


def _margin(text: str) -> int | None:
    match = _YEAS.search(text) or _PAIR.search(text)
    if match is None:
        return None
    return abs(int(match.group(1)) - int(match.group(2)))

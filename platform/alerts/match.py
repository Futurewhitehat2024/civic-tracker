"""Match a saved follow to one official change."""

from __future__ import annotations

import math
import re
from typing import assert_never

from platform.alerts.changes import RecordChange
from platform.alerts.events import ClassifiedEvent
from platform.alerts.follows import Follow, FollowKind, bill_key
from platform.alerts.records import GovernmentRecord

_CITE = re.compile(
    r"(?i)\b((?:h|s)\.?\s*(?:j\.?\s*res|con\.?\s*res|res|r)?\.?)\s*(\d+)\b"
)


def phrase_in(phrase: str, text: str) -> bool:
    needle = phrase.casefold().strip()
    if len(needle) < 3:
        return False
    pattern = r"(?<![a-z0-9])" + re.escape(needle) + r"(?![a-z0-9])"
    return re.search(pattern, text.casefold()) is not None


def _miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius = 3958.7613
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(a))


def _citations(title: str, *, special_rule: bool) -> list[str]:
    source = title
    if special_rule:
        source = re.split(r"\s+[—–-]\s+", title, maxsplit=1)[0]
    return [f"{prefix}{number}" for prefix, number in _CITE.findall(source)]


def _bill_matches(target: str, record: GovernmentRecord) -> bool:
    key = bill_key(target)
    if not key or not re.search(r"\d", key):
        return False
    ident = bill_key(record.identifier or "")
    if key == ident or key == bill_key(record.id):
        return True
    if "providing for consideration" in record.title.casefold():
        if not re.search(r"\s+[—–-]\s+", record.title):
            return False
        return any(
            bill_key(cite) == key
            for cite in _citations(record.title, special_rule=True)
        )
    return any(bill_key(cite) == key for cite in _citations(record.title, special_rule=False))


def follow_matches(
    follow: Follow,
    record: GovernmentRecord,
    event: ClassifiedEvent,
) -> bool:
    text = record.searchable_text()
    kind = follow.kind
    if kind is FollowKind.BILL:
        return _bill_matches(follow.target_id, record)
    if kind is FollowKind.DEADLINE:
        target = follow.target_id.strip()
        if record.id == target or (record.identifier or "") == target:
            return True
        if _bill_matches(target, record):
            return True
        if record.date == target:
            return True
        return phrase_in(target, f"{record.title} {record.summary or ''}")
    if kind is FollowKind.TOPIC or kind is FollowKind.OFFICIAL or kind is FollowKind.COUNTY:
        return phrase_in(follow.target_id, text)
    if kind is FollowKind.AGENCY:
        if event.routine:
            return False
        return phrase_in(follow.target_id, text)
    if kind is FollowKind.COMPANY:
        return phrase_in(follow.target_id, text)
    if kind is FollowKind.ADDRESS_RADIUS:
        if (
            record.latitude is None
            or record.longitude is None
            or follow.latitude is None
            or follow.longitude is None
            or follow.radius_miles is None
        ):
            return False
        return (
            _miles(follow.latitude, follow.longitude, record.latitude, record.longitude)
            <= follow.radius_miles
        )
    if kind is FollowKind.FORECAST or kind is FollowKind.SOURCE:
        return False
    assert_never(kind)


def change_matches(follow: Follow, change: RecordChange, event: ClassifiedEvent) -> bool:
    return follow_matches(follow, change.current, event)

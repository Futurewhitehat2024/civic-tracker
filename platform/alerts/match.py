"""Match a saved follow to one official change."""

from __future__ import annotations

import math
import re
from typing import assert_never

from platform.alerts.changes import RecordChange
from platform.alerts.events import ClassifiedEvent
from platform.alerts.follows import Follow, FollowKind, bill_key
from platform.alerts.records import GovernmentRecord

_WORD = re.compile(r"(?<![a-z0-9]){phrase}(?![a-z0-9])")


def phrase_in(phrase: str, text: str) -> bool:
    needle = phrase.casefold().strip()
    if len(needle) < 3:
        return False
    hay = text.casefold()
    if " " not in needle and len(needle) <= 5:
        pattern = _WORD.pattern.format(phrase=re.escape(needle))
        return re.search(pattern, hay) is not None
    return needle in hay


def _miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius = 3958.7613
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(a))


def _bill_matches(target: str, record: GovernmentRecord) -> bool:
    key = bill_key(target)
    if not key or not re.search(r"\d", key):
        return False
    ident = bill_key(record.identifier or "")
    return key == ident or key == bill_key(record.id)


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
        if record.id == follow.target_id or (record.identifier or "") == follow.target_id:
            return True
        return False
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

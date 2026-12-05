"""Saved follows.

Address follows store a point and a radius. They do not store a street address.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum
from typing import assert_never


class FollowKind(StrEnum):
    OFFICIAL = "official"
    BILL = "bill"
    TOPIC = "topic"
    AGENCY = "agency"
    COMPANY = "company"
    COUNTY = "county"
    ADDRESS_RADIUS = "address_radius"
    DEADLINE = "deadline"
    FORECAST = "forecast"
    SOURCE = "source"


_PROHIBITED = {
    "donor": "Individual donor follows are not allowed.",
    "donors": "Individual donor follows are not allowed.",
    "contributor": "Individual donor follows are not allowed.",
    "fec": "Individual donor follows are not allowed.",
    "fec_donor": "Individual donor follows are not allowed.",
    "individual_donor": "Individual donor follows are not allowed.",
    "person": "Follows are limited to officials, candidates, and organizations.",
    "people": "Follows are limited to officials, candidates, and organizations.",
    "private_individual": "Follows are limited to officials, candidates, and organizations.",
    "trade": "Congressional stock-trade follows are not allowed.",
    "trades": "Congressional stock-trade follows are not allowed.",
    "ticker": "Congressional stock-trade follows are not allowed.",
}


_KIND_ALIASES = {
    "keyword": FollowKind.TOPIC,
    "keywords": FollowKind.TOPIC,
    "bill": FollowKind.BILL,
    "agency": FollowKind.AGENCY,
    "official": FollowKind.OFFICIAL,
    "topic": FollowKind.TOPIC,
    "company": FollowKind.COMPANY,
    "county": FollowKind.COUNTY,
    "address_radius": FollowKind.ADDRESS_RADIUS,
    "address": FollowKind.ADDRESS_RADIUS,
    "radius": FollowKind.ADDRESS_RADIUS,
    "deadline": FollowKind.DEADLINE,
    "forecast": FollowKind.FORECAST,
    "source": FollowKind.SOURCE,
}


def parse_follow_kind(value: str) -> FollowKind:
    key = value.strip().casefold().replace("-", "_").replace(" ", "_")
    if key in _PROHIBITED:
        raise ValueError(_PROHIBITED[key])
    if key not in _KIND_ALIASES:
        raise ValueError(f"unknown follow kind {value!r}")
    kind = _KIND_ALIASES[key]
    match kind:
        case (
            FollowKind.OFFICIAL
            | FollowKind.BILL
            | FollowKind.TOPIC
            | FollowKind.AGENCY
            | FollowKind.COMPANY
            | FollowKind.COUNTY
            | FollowKind.ADDRESS_RADIUS
            | FollowKind.DEADLINE
            | FollowKind.FORECAST
            | FollowKind.SOURCE
        ):
            return kind
        case _ as unreachable:
            assert_never(unreachable)


@dataclass(frozen=True, slots=True)
class Follow:
    follow_id: str
    subscriber_id: str
    kind: FollowKind
    target_id: str
    label: str
    created_at: str
    latitude: float | None = None
    longitude: float | None = None
    radius_miles: float | None = None


def make_follow(
    *,
    follow_id: str,
    subscriber_id: str,
    kind: FollowKind | str,
    target_id: str,
    label: str,
    created_at: str,
    latitude: float | None = None,
    longitude: float | None = None,
    radius_miles: float | None = None,
) -> Follow:
    parsed = kind if isinstance(kind, FollowKind) else parse_follow_kind(kind)
    target = target_id.strip()
    if not follow_id.strip() or not subscriber_id.strip():
        raise ValueError("follow id and subscriber id are required")
    if parsed is FollowKind.ADDRESS_RADIUS:
        _validate_radius(latitude, longitude, radius_miles)
        return Follow(
            follow_id=follow_id.strip(),
            subscriber_id=subscriber_id.strip(),
            kind=parsed,
            target_id=target or "saved-location",
            label="Saved location",
            created_at=created_at,
            latitude=float(latitude) if latitude is not None else None,
            longitude=float(longitude) if longitude is not None else None,
            radius_miles=float(radius_miles) if radius_miles is not None else None,
        )
    if parsed is FollowKind.SOURCE and target in {"house-ptr", "senate-efd"}:
        raise ValueError("Congressional stock-trade sources are not followed.")
    if len(target) < 2:
        raise ValueError("follow target is too short")
    if parsed in {FollowKind.TOPIC, FollowKind.AGENCY, FollowKind.COMPANY, FollowKind.COUNTY}:
        if len(target.strip()) < 3:
            raise ValueError("keyword follows need at least 3 characters")
    display = label.strip() or target
    return Follow(
        follow_id=follow_id.strip(),
        subscriber_id=subscriber_id.strip(),
        kind=parsed,
        target_id=target,
        label=display,
        created_at=created_at,
    )


def _validate_radius(
    latitude: float | None,
    longitude: float | None,
    radius_miles: float | None,
) -> None:
    if latitude is None or longitude is None or radius_miles is None:
        raise ValueError("an address follow needs a latitude, longitude, and radius")
    if isinstance(latitude, bool) or isinstance(longitude, bool) or isinstance(radius_miles, bool):
        raise ValueError("coordinates must be numbers")
    if not -90 <= float(latitude) <= 90 or not -180 <= float(longitude) <= 180:
        raise ValueError("coordinates are out of range")
    if not 0 < float(radius_miles) <= 100:
        raise ValueError("radius must be greater than 0 and at most 100 miles")


_BILL_KEY = re.compile(r"[^a-z0-9]")


def bill_key(value: str) -> str:
    return _BILL_KEY.sub("", value.casefold())

"""Subscribers confirm they are 18 or older before an alert account exists."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo


class AgeNotConfirmed(ValueError):
    """Signup did not include an 18+ confirmation."""


@dataclass(frozen=True, slots=True)
class Subscriber:
    subscriber_id: str
    age_18_confirmed: bool
    age_confirmed_at: datetime
    timezone: str


def create_subscriber(
    *,
    subscriber_id: str,
    age_18_confirmed: bool,
    age_confirmed_at: datetime,
    timezone: str,
) -> Subscriber:
    if age_18_confirmed is not True:
        raise AgeNotConfirmed("Signup requires confirmation that the person is 18 or older.")
    if not subscriber_id.strip():
        raise ValueError("subscriber id is required")
    if age_confirmed_at.tzinfo is None:
        raise ValueError("confirmation time must include a timezone")
    ZoneInfo(timezone)
    return Subscriber(
        subscriber_id=subscriber_id.strip(),
        age_18_confirmed=True,
        age_confirmed_at=age_confirmed_at,
        timezone=timezone,
    )

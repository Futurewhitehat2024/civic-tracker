"""Account creation requires age 18, counted in completed years."""

from __future__ import annotations

from datetime import date
from typing import Literal

from platform.errors import AgeGateError

AgeBand = Literal["adult"]
MIN_ACCOUNT_AGE = 18
MAX_AGE = 120


def completed_years(born: date, today: date) -> int:
    years = today.year - born.year
    if (today.month, today.day) < (born.month, born.day):
        years -= 1
    return years


def age_band(born: date, today: date) -> AgeBand:
    years = completed_years(born, today)
    if years < MIN_ACCOUNT_AGE:
        raise AgeGateError("accounts are available from age 18")
    if years > MAX_AGE:
        raise AgeGateError("birth date is not valid")
    return "adult"

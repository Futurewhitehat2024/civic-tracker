"""Florida 501.171 notice plan. This module does not contact anyone."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta


@dataclass(frozen=True)
class BreachIntake:
    determined_on: date
    florida_residents: int
    individuals: int
    fields: frozenset[str]
    encryption_key_exposed: bool
    extension_requested: bool
    harm_unlikely_documented: bool
    third_party_agent: bool
    encrypted: bool = False


@dataclass(frozen=True)
class NoticeStep:
    kind: str
    due_on: date
    conditional: bool


@dataclass(frozen=True)
class BreachPlan:
    personal_information: bool | None
    steps: tuple[NoticeStep, ...]
    determination_retain_until: date | None
    sends_notices: bool


def plan_breach(intake: BreachIntake) -> BreachPlan:
    """Build the notice checklist. ``sends_notices`` is always false."""
    kind = _classify(intake)
    steps: list[NoticeStep] = []
    retain_until = None
    due = intake.determined_on
    if intake.third_party_agent:
        steps.append(NoticeStep("third_party_to_covered_entity", due + timedelta(days=10), False))
    if kind is False:
        return BreachPlan(False, tuple(steps), None, False)
    conditional = kind is None
    if intake.harm_unlikely_documented:
        steps.append(NoticeStep("department_determination", due + timedelta(days=30), conditional))
        retain_until = _plus_years(due, 5)
    else:
        extra = 45 if intake.extension_requested else 30
        steps.append(NoticeStep("individuals", due + timedelta(days=extra), conditional))
        if intake.individuals > 1000:
            steps.append(
                NoticeStep("consumer_reporting_agencies", due + timedelta(days=30), conditional)
            )
    if intake.florida_residents >= 500:
        steps.append(NoticeStep("department", due + timedelta(days=30), conditional))
    return BreachPlan(kind, tuple(steps), retain_until, False)


_NAME_ELEMENTS = frozenset(
    {
        "ssn",
        "driver_license",
        "passport",
        "military_id",
        "financial_account",
        "medical",
        "health_insurance",
        "biometric",
        "geolocation",
    }
)


def _classify(intake: BreachIntake) -> bool | None:
    fields = intake.fields
    key_exposed = intake.encryption_key_exposed or "encryption_key" in fields
    if intake.encrypted and not key_exposed and "password" not in fields:
        return False
    if "name" in fields and fields & _NAME_ELEMENTS:
        return True
    login = "email" in fields or "username" in fields
    if login and "password" in fields:
        return True
    if login and ("password_hash" in fields or "security_question" in fields):
        return None
    return False


def _plus_years(day: date, years: int) -> date:
    try:
        return day.replace(year=day.year + years)
    except ValueError:
        return day.replace(year=day.year + years, day=28)

"""Billing stub. It records consent and never charges. Prices are not stored."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Literal

from platform.errors import BillingNotConfigured, TermsError, ValidationError, assert_never

Channel = Literal["online", "phone", "mail"]


@dataclass(frozen=True)
class Consent:
    terms_shown: bool
    affirmative: bool
    prechecked: bool
    accepted_online: bool
    accepted_at: datetime


@dataclass(frozen=True)
class Subscription:
    id: str
    account_id: str
    status: str
    accepted_online: bool
    cancel_by: date
    initial_months: int
    renewal_months: int


@dataclass(frozen=True)
class Reminder:
    due: bool
    window_start: date
    window_end: date


class StubBilling:
    """Meets the renewal checklist and leaves the subscription unactivated."""

    def __init__(self) -> None:
        self._items: dict[str, Subscription] = {}
        self._counter = 0

    def disclosure(
        self,
        *,
        initial_months: int,
        renewal_months: int,
        cancel_by: date | None = None,
    ) -> str:
        deadline = "" if cancel_by is None else f" Cancel by {cancel_by.isoformat()}."
        return (
            f"The initial term is {initial_months} months. "
            f"The plan renews for {renewal_months} months unless you cancel."
            f"{deadline} "
            "You can cancel online in the same way you accepted it. "
            "Disputes are heard in court."
        )

    def accept(
        self,
        account_id: str,
        *,
        initial_months: int,
        renewal_months: int,
        cancel_by: date,
        consent: Consent,
        price_cents: int | None = None,
    ) -> Subscription:
        if price_cents is not None:
            raise BillingNotConfigured("pricing is not configured")
        text = self.disclosure(
            initial_months=initial_months,
            renewal_months=renewal_months,
            cancel_by=cancel_by,
        )
        if "arbitration" in text.casefold():
            raise TermsError("dispute terms must use the courts")
        if not consent.terms_shown or not consent.affirmative or consent.prechecked:
            raise ValidationError("renewal terms need a separate yes")
        if consent.accepted_at.tzinfo is None:
            raise ValidationError("timestamp must include a timezone")
        self._counter += 1
        item = Subscription(
            id=f"sub-{self._counter}",
            account_id=account_id,
            status="not_activated",
            accepted_online=consent.accepted_online,
            cancel_by=cancel_by,
            initial_months=initial_months,
            renewal_months=renewal_months,
        )
        self._items[item.id] = item
        return item

    def cancel(self, subscription_id: str, *, channel: Channel, now: datetime) -> Subscription:
        if now.tzinfo is None:
            raise ValidationError("timestamp must include a timezone")
        item = self._items[subscription_id]
        match channel:
            case "online":
                updated = _canceled(item)
            case "phone" | "mail":
                if item.accepted_online:
                    raise ValidationError("online acceptance cancels online")
                updated = _canceled(item)
            case _ as other:
                assert_never(other)
        self._items[subscription_id] = updated
        return updated

    def reminder(self, subscription_id: str, today: date) -> Reminder | None:
        item = self._items[subscription_id]
        if item.initial_months < 12 or item.renewal_months <= 1:
            return None
        if not _is_automatic(item.initial_months, item.renewal_months):
            return None
        start = item.cancel_by - timedelta(days=60)
        end = item.cancel_by - timedelta(days=30)
        return Reminder(start <= today <= end, start, end)


def _canceled(item: Subscription) -> Subscription:
    return Subscription(
        id=item.id,
        account_id=item.account_id,
        status="canceled",
        accepted_online=item.accepted_online,
        cancel_by=item.cancel_by,
        initial_months=item.initial_months,
        renewal_months=item.renewal_months,
    )


def _is_automatic(initial_months: int, renewal_months: int) -> bool:
    return renewal_months > 1 and initial_months + renewal_months > 6

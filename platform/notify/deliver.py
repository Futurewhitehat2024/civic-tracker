"""Decide whether a console provider may record a message.

Production flags are off, so these functions hold the message and do not call
the provider.
"""

from __future__ import annotations

from datetime import datetime

from platform.alerts.flags import Flags, production_flags
from platform.notify.providers import (
    EmailMessage,
    EmailProvider,
    PushMessage,
    PushProvider,
    SendResult,
    SmsMessage,
    SmsProvider,
)
from platform.notify.sms import SmsConsent, under_daily_cap, within_sms_hours


def deliver_email(
    message: EmailMessage,
    provider: EmailProvider,
    *,
    flags: Flags | None = None,
    unsubscribed: bool = False,
) -> SendResult:
    active = production_flags() if flags is None else flags
    if not active.email_send:
        return SendResult("email", "held", "email sends are off")
    if unsubscribed:
        return SendResult("email", "suppressed", "unsubscribed")
    return provider.send(message)


def deliver_sms(
    message: SmsMessage,
    provider: SmsProvider,
    *,
    consent: SmsConsent | None,
    purpose: str,
    sent_at: list[datetime],
    at: datetime,
    recipient_zone: str,
    flags: Flags | None = None,
) -> SendResult:
    active = production_flags() if flags is None else flags
    if not active.sms_send:
        return SendResult("sms", "held", "sms sends are off")
    if consent is None or consent.status == "stopped" or consent.checked is not True:
        return SendResult("sms", "suppressed", "opted out")
    if message.to != consent.phone_e164:
        return SendResult("sms", "suppressed", "phone does not match consent")
    if purpose == "alert" and consent.status != "confirmed":
        return SendResult("sms", "suppressed", "not confirmed")
    if purpose == "confirmation" and consent.status != "pending":
        return SendResult("sms", "suppressed", "not awaiting confirmation")
    if purpose not in {"alert", "confirmation"}:
        return SendResult("sms", "suppressed", "unsupported purpose")
    if not within_sms_hours(at, recipient_zone):
        return SendResult("sms", "deferred", "outside 8am-8pm")
    if not under_daily_cap(sent_at, at):
        return SendResult("sms", "suppressed", "daily cap")
    return provider.send(message)


def deliver_push(
    message: PushMessage,
    provider: PushProvider,
    *,
    flags: Flags | None = None,
) -> SendResult:
    active = production_flags() if flags is None else flags
    if not active.push_send:
        return SendResult("push", "held", "push sends are off")
    return provider.send(message)


def preference_center(flags: Flags | None = None) -> None:
    active = production_flags() if flags is None else flags
    if not active.preference_center_ui:
        return None
    return None

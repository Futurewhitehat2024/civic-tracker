"""SMS consent and the Florida send window.

Texts stay inside 8:00 a.m. to 8:00 p.m. in America/New_York and in the
recipient's zone, and at most three alert or confirmation texts go out in
any rolling 24 hours. The consent box starts unchecked.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from platform.brand import site_name

_PHONE = re.compile(r"^\+[1-9]\d{7,14}$")
_STOP = frozenset({"STOP", "STOPALL", "UNSUBSCRIBE", "CANCEL", "END", "QUIT"})
_HELP = frozenset({"HELP", "INFO"})
_OPEN = 8 * 60
_CLOSE = 20 * 60


class ConsentNotChecked(ValueError):
    """The consent box was not checked."""


@dataclass(frozen=True, slots=True)
class SmsConsent:
    phone_e164: str
    wording: str
    checked: bool
    consented_at: datetime
    ip: str
    status: str
    confirmed_at: datetime | None = None
    stopped_at: datetime | None = None
    help_requested_at: tuple[datetime, ...] = ()


def record_consent(
    *,
    checked: bool,
    wording: str,
    phone: str,
    ip: str,
    at: datetime,
) -> SmsConsent:
    if checked is not True:
        raise ConsentNotChecked("The consent box was not checked.")
    shown = wording.strip()
    if not shown:
        raise ConsentNotChecked("The consent wording was empty.")
    if _PHONE.fullmatch(phone) is None:
        raise ValueError("phone must be E.164")
    if not ip.strip():
        raise ValueError("an IP address is required")
    if at.tzinfo is None:
        raise ValueError("consent time must include a timezone")
    return SmsConsent(
        phone_e164=phone,
        wording=shown,
        checked=True,
        consented_at=at,
        ip=ip.strip(),
        status="pending",
    )


def within_sms_hours(at: datetime, recipient_zone: str) -> bool:
    if at.tzinfo is None:
        raise ValueError("send time must include a timezone")
    ZoneInfo(recipient_zone)
    for zone in ("America/New_York", recipient_zone):
        local = at.astimezone(ZoneInfo(zone))
        minutes = local.hour * 60 + local.minute
        if minutes < _OPEN or minutes >= _CLOSE:
            return False
    return True


def under_daily_cap(sent_at: list[datetime], now: datetime, *, limit: int = 3) -> bool:
    if now.tzinfo is None:
        raise ValueError("send time must include a timezone")
    cutoff = now - timedelta(hours=24)
    recent = [item for item in sent_at if cutoff < item <= now]
    return len(recent) < limit


def confirmation_body() -> str:
    name = site_name()
    return f"Reply YES to confirm {name} texts. Reply STOP to opt out. Reply HELP for help."


def help_body() -> str:
    name = site_name()
    return (
        f"{name} texts. Reply STOP to opt out. Reply HELP for help. "
        "Message frequency varies. Not legal or financial advice."
    )


def stop_body() -> str:
    return f"You will no longer receive {site_name()} texts."


def handle_inbound(consent: SmsConsent, body: str, *, at: datetime) -> tuple[SmsConsent, str]:
    word = " ".join(body.strip().upper().split())
    if word in _STOP:
        return replace(consent, status="stopped", stopped_at=at), stop_body()
    if word in _HELP:
        return replace(consent, help_requested_at=(*consent.help_requested_at, at)), help_body()
    if word == "YES" and consent.status == "pending":
        confirmed = replace(consent, status="confirmed", confirmed_at=at)
        return confirmed, f"You are confirmed for {site_name()} texts."
    return consent, ""


def export_consent(consent: SmsConsent) -> dict[str, object]:
    return {
        "phone_e164": consent.phone_e164,
        "wording": consent.wording,
        "checked": consent.checked,
        "consented_at": consent.consented_at.isoformat(),
        "ip": consent.ip,
        "status": consent.status,
        "confirmed_at": None if consent.confirmed_at is None else consent.confirmed_at.isoformat(),
        "stopped_at": None if consent.stopped_at is None else consent.stopped_at.isoformat(),
    }

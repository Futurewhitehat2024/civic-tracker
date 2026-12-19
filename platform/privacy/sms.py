"""SMS quiet hours and the daily cap. Nothing in this module sends a message."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from platform.errors import ValidationError

_NEW_YORK = ZoneInfo("America/New_York")
_OPEN = 8 * 60
_CLOSE = 20 * 60


@dataclass(frozen=True)
class SmsDecision:
    allowed: bool
    reason: str


def evaluate_sms(
    *,
    now: datetime,
    recipient_zone: str,
    sent_at: list[datetime],
    consent_active: bool,
) -> SmsDecision:
    if now.tzinfo is None or now.tzinfo.utcoffset(now) is None:
        raise ValidationError("timestamp must include a timezone")
    if not consent_active:
        return SmsDecision(False, "no_consent")
    try:
        local_zone = ZoneInfo(recipient_zone)
    except ZoneInfoNotFoundError as exc:
        raise ValidationError("recipient timezone is not valid") from exc
    if not (_open(now, _NEW_YORK) and _open(now, local_zone)):
        return SmsDecision(False, "quiet_hours")
    recent = []
    for item in sent_at:
        if item.tzinfo is None or item.tzinfo.utcoffset(item) is None:
            raise ValidationError("timestamp must include a timezone")
        if timedelta(0) <= now - item < timedelta(hours=24):
            recent.append(item)
    if len(recent) >= 3:
        return SmsDecision(False, "daily_cap")
    return SmsDecision(True, "within_cap")


def record_sms_consent(
    *,
    affirmative: bool,
    prechecked: bool,
    bundled_with_account: bool,
) -> str:
    """Accept a separate, unchecked opt-in. Returns the status, which starts pending."""
    if prechecked or not affirmative or bundled_with_account:
        raise ValidationError("text consent must be a separate unchecked choice")
    return "pending"


def _open(now: datetime, zone: ZoneInfo) -> bool:
    local = now.astimezone(zone)
    minutes = local.hour * 60 + local.minute
    return _OPEN <= minutes < _CLOSE

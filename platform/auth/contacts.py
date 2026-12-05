"""Normalize email and phone before they are encrypted."""

from __future__ import annotations

import re
from datetime import datetime

from platform.errors import ValidationError

_EMAIL = re.compile(r"^[a-z0-9._%+\-]+@[a-z0-9][a-z0-9.\-]*\.[a-z]{2,}$")
_PHONE = re.compile(r"\+[1-9]\d{9,14}")


def normalize_email(email: str) -> str:
    if not isinstance(email, str):
        raise ValidationError("email address is not valid")
    cleaned = email.strip().casefold()
    if len(cleaned) > 254 or _EMAIL.fullmatch(cleaned) is None:
        raise ValidationError("email address is not valid")
    return cleaned


def normalize_phone(phone: str | None) -> str | None:
    if phone is None:
        return None
    if not isinstance(phone, str):
        raise ValidationError("phone number must be in international format")
    compact = re.sub(r"[\s().-]", "", phone.strip())
    if compact == "":
        return None
    if _PHONE.fullmatch(compact) is None:
        raise ValidationError("phone number must be in international format")
    return compact


def require_aware(now: datetime) -> None:
    if now.tzinfo is None or now.tzinfo.utcoffset(now) is None:
        raise ValidationError("timestamp must include a timezone")

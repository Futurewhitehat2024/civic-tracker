"""Read the hosted project settings from the environment. Secrets are not stored here."""

from __future__ import annotations

import base64
import json
import os

from platform.errors import ValidationError


def supabase_settings() -> tuple[str, str]:
    """Return SUPABASE_URL and SUPABASE_ANON_KEY. A service-role key is refused."""
    url = os.environ.get("SUPABASE_URL", "").strip()
    key = os.environ.get("SUPABASE_ANON_KEY", "").strip()
    if not url or not key:
        raise ValidationError("SUPABASE_URL and SUPABASE_ANON_KEY are required")
    reject_service_role(key)
    return url.rstrip("/"), key


def reject_service_role(key: str) -> None:
    """Refuse a service-role or secret key. Publishable keys are allowed."""
    if key.startswith("sb_secret_") or "service_role" in key:
        raise ValidationError("a service-role key cannot be used here")
    parts = key.split(".")
    if len(parts) != 3:
        return
    padded = parts[1] + "=" * (-len(parts[1]) % 4)
    try:
        payload = json.loads(base64.urlsafe_b64decode(padded))
    except (ValueError, json.JSONDecodeError):
        return
    if isinstance(payload, dict) and payload.get("role") == "service_role":
        raise ValidationError("a service-role key cannot be used here")

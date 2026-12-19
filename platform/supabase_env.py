"""Read the hosted project settings from the environment. Secrets are not stored here."""

from __future__ import annotations

import os

from platform.errors import ValidationError


def supabase_settings() -> tuple[str, str]:
    """Return SUPABASE_URL and SUPABASE_ANON_KEY. A service-role key is refused."""
    url = os.environ.get("SUPABASE_URL", "").strip()
    key = os.environ.get("SUPABASE_ANON_KEY", "").strip()
    if not url or not key:
        raise ValidationError("SUPABASE_URL and SUPABASE_ANON_KEY are required")
    if "service_role" in key:
        raise ValidationError("a service-role key cannot be used here")
    return url.rstrip("/"), key

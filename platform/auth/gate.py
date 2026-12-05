"""The production entry for accounts. It is closed unless the caller names the test surface."""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

from platform.auth.local import LocalAuthProvider
from platform.auth.provider import Registration
from platform.flags import Flag, require


def register_account(
    *,
    root: Path,
    master_key: bytes,
    email: str,
    password: str,
    phone: str | None,
    birth_date: date,
    now: datetime,
    surface: str = "production",
) -> Registration:
    require(Flag.ACCOUNTS, surface=surface)
    provider = LocalAuthProvider(root, master_key=master_key)
    return provider.register(
        email=email,
        password=password,
        phone=phone,
        birth_date=birth_date,
        now=now,
    )

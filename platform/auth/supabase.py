"""Supabase Auth adapter. It uses the publishable key and never a service-role key."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

import httpx

from platform.auth.age import age_band
from platform.auth.contacts import normalize_email, normalize_phone, require_aware
from platform.auth.passwords import validate_password
from platform.auth.provider import Account, Registration, Session
from platform.crypto import FieldCipher
from platform.errors import AuthenticationError, ValidationError
from platform.flags import Flag, require

_SIGNUP_FAILED = "account could not be created"


class SupabaseAuthProvider:
    def __init__(
        self,
        *,
        url: str,
        anon_key: str,
        master_key: bytes,
        client: httpx.Client,
    ) -> None:
        if not url or not anon_key:
            raise ValidationError("SUPABASE_URL and SUPABASE_ANON_KEY are required")
        if "service_role" in anon_key:
            raise ValidationError("a service-role key cannot be used here")
        self._url = url.rstrip("/")
        self._anon_key = anon_key
        self._cipher = FieldCipher(master_key)
        self._client = client

    def register(
        self,
        *,
        email: str,
        password: str,
        phone: str | None,
        birth_date: date,
        now: datetime,
    ) -> Registration:
        require_aware(now)
        normalized = normalize_email(email)
        validate_password(password, normalized)
        normalized_phone = normalize_phone(phone)
        band = age_band(birth_date, now.date())
        created = self._signup(normalized, password)
        user_id = str(created["user"]["id"])
        token = str(created.get("access_token") or "")
        if not token:
            raise AuthenticationError(_SIGNUP_FAILED)
        self._insert_profile(
            token,
            {
                "id": user_id,
                "email_ciphertext": self._cipher.encrypt(normalized),
                "email_blind_index": self._cipher.blind_index(normalized),
                "phone_ciphertext": None
                if normalized_phone is None
                else self._cipher.encrypt(normalized_phone),
                "birth_ciphertext": self._cipher.encrypt(birth_date.isoformat()),
                "age_years": _years(birth_date, now.date()),
                "age_band": band,
            },
        )
        return Registration(
            account=Account(id=user_id, age_band=band, created_at=now.isoformat()),
            session=Session(token=token, account_id=user_id, age_band=band, expires_at=""),
        )

    def _signup(self, email: str, password: str) -> dict[str, Any]:
        response = self._client.post(
            f"{self._url}/auth/v1/signup",
            headers=self._anon_headers(),
            json={"email": email, "password": password},
        )
        if response.status_code >= 400:
            raise AuthenticationError(_SIGNUP_FAILED)
        payload = response.json()
        if not isinstance(payload, dict) or "user" not in payload:
            raise AuthenticationError(_SIGNUP_FAILED)
        return payload

    def _insert_profile(self, access_token: str, row: dict[str, Any]) -> None:
        response = self._client.post(
            f"{self._url}/rest/v1/profiles",
            headers={
                **self._anon_headers(),
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json",
                "Prefer": "return=minimal",
            },
            json=row,
        )
        if response.status_code >= 400:
            raise AuthenticationError(_SIGNUP_FAILED)

    def _anon_headers(self) -> dict[str, str]:
        return {"apikey": self._anon_key, "Authorization": f"Bearer {self._anon_key}"}


def register_with_supabase(
    *,
    url: str,
    anon_key: str,
    master_key: bytes,
    client: httpx.Client,
    email: str,
    password: str,
    phone: str | None,
    birth_date: date,
    now: datetime,
    surface: str = "production",
) -> Registration:
    require(Flag.ACCOUNTS, surface=surface)
    provider = SupabaseAuthProvider(
        url=url,
        anon_key=anon_key,
        master_key=master_key,
        client=client,
    )
    return provider.register(
        email=email,
        password=password,
        phone=phone,
        birth_date=birth_date,
        now=now,
    )


def _years(born: date, today: date) -> int:
    years = today.year - born.year
    if (today.month, today.day) < (born.month, born.day):
        years -= 1
    return years

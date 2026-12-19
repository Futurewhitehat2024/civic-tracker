"""Supabase Auth adapter. It uses the publishable key and never a service-role key."""

from __future__ import annotations

import hashlib
from datetime import date, datetime
from typing import Any

import httpx

from platform.auth.age import age_band
from platform.auth.contacts import normalize_email, normalize_phone, require_aware
from platform.auth.passwords import validate_password
from platform.auth.provider import Account, Principal, Registration, Session
from platform.crypto import FieldCipher
from platform.errors import AuthenticationError, ValidationError
from platform.flags import Flag, require
from platform.supabase_env import reject_service_role, supabase_settings

_SIGNUP_FAILED = "account could not be created"
_AUTH_FAILURE = "email or password is wrong"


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
        reject_service_role(anon_key)
        self._url = url.rstrip("/")
        self._anon_key = anon_key
        self._cipher = FieldCipher(master_key)
        self._client = client

    @classmethod
    def from_env(cls, *, master_key: bytes, client: httpx.Client) -> SupabaseAuthProvider:
        url, anon_key = supabase_settings()
        return cls(url=url, anon_key=anon_key, master_key=master_key, client=client)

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
                "age_band": band,
            },
        )
        return Registration(
            account=Account(id=user_id, age_band=band, created_at=now.isoformat()),
            session=Session(
                token=token,
                account_id=user_id,
                age_band=band,
                expires_at=str(created.get("expires_at") or ""),
            ),
        )

    def authenticate(self, *, email: str, password: str, now: datetime) -> Session:
        require_aware(now)
        normalized = normalize_email(email)
        response = self._client.post(
            f"{self._url}/auth/v1/token?grant_type=password",
            headers=self._anon_headers(),
            json={"email": normalized, "password": password},
        )
        if response.status_code >= 400:
            raise AuthenticationError(_AUTH_FAILURE)
        payload = response.json()
        token = str(payload.get("access_token") or "")
        user = payload.get("user") or {}
        user_id = str(user.get("id") or "")
        if not token or not user_id:
            raise AuthenticationError(_AUTH_FAILURE)
        return Session(
            token=token,
            account_id=user_id,
            age_band=self._age_band(token, user_id),
            expires_at="",
        )

    def resume(self, token: str, *, now: datetime) -> Principal:
        require_aware(now)
        response = self._client.get(
            f"{self._url}/auth/v1/user",
            headers={**self._anon_headers(), "Authorization": f"Bearer {token}"},
        )
        if response.status_code >= 400:
            raise AuthenticationError("session is not valid")
        payload = response.json()
        user_id = str(payload.get("id") or "")
        if not user_id:
            raise AuthenticationError("session is not valid")
        return Principal(
            account_id=user_id,
            age_band=self._age_band(token, user_id),
            expires_at="",
        )

    def revoke(self, token: str) -> None:
        self._client.post(
            f"{self._url}/auth/v1/logout",
            headers={**self._anon_headers(), "Authorization": f"Bearer {token}"},
        )

    def change_password(
        self,
        account_id: str,
        *,
        current_password: str,
        new_password: str,
        now: datetime,
    ) -> None:
        require_aware(now)
        del account_id, current_password, new_password
        raise ValidationError("password changes use the signed-in session")

    def export_personal_data(self, account_id: str) -> dict[str, Any] | None:
        del account_id
        raise ValidationError("export uses the signed-in session")

    def delete_personal_data(self, account_id: str) -> None:
        del account_id
        raise ValidationError("deletion uses the signed-in session")

    def record_acceptance(
        self,
        *,
        access_token: str,
        account_id: str,
        document_id: str,
        version: str,
        body: str,
    ) -> None:
        body_sha256 = hashlib.sha256(body.encode("utf-8")).hexdigest()
        published = self._client.get(
            f"{self._url}/rest/v1/terms_documents",
            headers={**self._anon_headers(), "Authorization": f"Bearer {access_token}"},
            params={
                "document_id": f"eq.{document_id}",
                "version": f"eq.{version}",
                "select": "body_sha256",
            },
        )
        rows = published.json() if published.status_code < 400 else []
        if not rows or rows[0].get("body_sha256") != body_sha256:
            raise ValidationError("that document version is not current")
        response = self._client.post(
            f"{self._url}/rest/v1/terms_acceptances",
            headers={
                **self._anon_headers(),
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json",
                "Prefer": "return=minimal",
            },
            json={
                "account_id": account_id,
                "document_id": document_id,
                "version": version,
                "body_sha256": body_sha256,
            },
        )
        if response.status_code >= 400:
            raise ValidationError("the terms acceptance could not be saved")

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
            f"{self._url}/rest/v1/account_profiles",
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

    def _age_band(self, token: str, user_id: str) -> str:
        response = self._client.get(
            f"{self._url}/rest/v1/account_profiles",
            headers={**self._anon_headers(), "Authorization": f"Bearer {token}"},
            params={"id": f"eq.{user_id}", "select": "age_band"},
        )
        rows = response.json() if response.status_code < 400 else []
        if not rows or rows[0].get("age_band") != "adult":
            raise AuthenticationError("session is not valid")
        return "adult"

    def _anon_headers(self) -> dict[str, str]:
        return {"apikey": self._anon_key, "Authorization": f"Bearer {self._anon_key}"}


def register_with_supabase(
    *,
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
    provider = SupabaseAuthProvider.from_env(master_key=master_key, client=client)
    return provider.register(
        email=email,
        password=password,
        phone=phone,
        birth_date=birth_date,
        now=now,
    )

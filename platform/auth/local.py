"""File-backed AuthProvider. Contact fields are ciphertext. The master key is not written."""

from __future__ import annotations

import hashlib
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

from platform.auth.age import AgeBand, age_band
from platform.auth.contacts import normalize_email, normalize_phone, require_aware
from platform.auth.passwords import hash_password, validate_password, verify_password
from platform.auth.provider import Account, Principal, Registration, Session
from platform.crypto import FieldCipher
from platform.errors import AccountExistsError, AuthenticationError, ValidationError
from platform.jsonstore import load_json, save_json
from platform.paths import assert_outside_repo, resolved_store

_SESSION_HOURS = 12
_AUTH_FAILURE = "email or password is wrong"


class LocalAuthProvider:
    def __init__(self, root: Path, *, master_key: bytes) -> None:
        self._root = resolved_store(root)
        self._path = self._root / "store.json"
        self._cipher = FieldCipher(master_key)
        self._dummy_hash = hash_password(uuid4().hex)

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
        index = self._cipher.blind_index(normalized)
        store = self._load()
        if index in store["accounts_by_index"]:
            raise AccountExistsError("an account already exists")
        account_id = str(uuid4())
        created = now.isoformat()
        store["accounts"][account_id] = {
            "id": account_id,
            "email_ciphertext": self._cipher.encrypt(normalized),
            "phone_ciphertext": _encrypt_optional(self._cipher, normalized_phone),
            "birth_ciphertext": self._cipher.encrypt(birth_date.isoformat()),
            "password_hash": hash_password(password),
            "age_band": band,
            "created_at": created,
            "password_changed_at": created,
        }
        store["accounts_by_index"][index] = account_id
        session = self._issue_session(store, account_id, band, now)
        self._save(store)
        return Registration(
            account=Account(id=account_id, age_band=band, created_at=created),
            session=session,
        )

    def authenticate(self, *, email: str, password: str, now: datetime) -> Session:
        require_aware(now)
        normalized = normalize_email(email)
        store = self._load()
        account_id = store["accounts_by_index"].get(self._cipher.blind_index(normalized))
        record = store["accounts"].get(account_id) if account_id else None
        stored_hash = record["password_hash"] if record else self._dummy_hash
        password_ok = verify_password(password, stored_hash)
        if record is None or not password_ok:
            raise AuthenticationError(_AUTH_FAILURE)
        session = self._issue_session(store, record["id"], _band(record["age_band"]), now)
        self._save(store)
        return session

    def resume(self, token: str, *, now: datetime) -> Principal:
        require_aware(now)
        store = self._load()
        row = store["sessions"].get(_token_hash(token))
        if row is None or _expired(row["expires_at"], now):
            raise AuthenticationError("session is not valid")
        account = store["accounts"].get(row["account_id"])
        if account is None:
            raise AuthenticationError("session is not valid")
        return Principal(
            account_id=row["account_id"],
            age_band=_band(account["age_band"]),
            expires_at=row["expires_at"],
        )

    def revoke(self, token: str) -> None:
        store = self._load()
        if store["sessions"].pop(_token_hash(token), None) is not None:
            self._save(store)

    def change_password(
        self,
        account_id: str,
        *,
        current_password: str,
        new_password: str,
        now: datetime,
    ) -> None:
        require_aware(now)
        store = self._load()
        record = store["accounts"].get(account_id)
        stored_hash = record["password_hash"] if record else self._dummy_hash
        password_ok = verify_password(current_password, stored_hash)
        if record is None or not password_ok:
            raise AuthenticationError(_AUTH_FAILURE)
        email = self._cipher.decrypt(record["email_ciphertext"])
        validate_password(new_password, email)
        record["password_hash"] = hash_password(new_password)
        record["password_changed_at"] = now.isoformat()
        store["sessions"] = {
            key: row for key, row in store["sessions"].items() if row["account_id"] != account_id
        }
        self._save(store)

    def export_personal_data(self, account_id: str) -> dict[str, Any] | None:
        store = self._load()
        record = store["accounts"].get(account_id)
        if record is None:
            return None
        phone_token = record["phone_ciphertext"]
        sessions = [
            {"created_at": row["created_at"], "expires_at": row["expires_at"]}
            for row in store["sessions"].values()
            if row["account_id"] == account_id
        ]
        sessions.sort(key=lambda item: item["created_at"])
        return {
            "account_id": account_id,
            "email": self._cipher.decrypt(record["email_ciphertext"]),
            "phone": None if phone_token is None else self._cipher.decrypt(phone_token),
            "birth_date": self._cipher.decrypt(record["birth_ciphertext"]),
            "age_band": record["age_band"],
            "created_at": record["created_at"],
            "sessions": sessions,
        }

    def delete_personal_data(self, account_id: str) -> None:
        store = self._load()
        record = store["accounts"].pop(account_id, None)
        if record is None:
            return
        email = self._cipher.decrypt(record["email_ciphertext"])
        store["accounts_by_index"].pop(self._cipher.blind_index(email), None)
        store["sessions"] = {
            key: row for key, row in store["sessions"].items() if row["account_id"] != account_id
        }
        self._save(store)

    def _issue_session(
        self,
        store: dict[str, Any],
        account_id: str,
        band: AgeBand,
        now: datetime,
    ) -> Session:
        token = uuid4().hex + uuid4().hex
        expires = (now + timedelta(hours=_SESSION_HOURS)).isoformat()
        store["sessions"][_token_hash(token)] = {
            "account_id": account_id,
            "created_at": now.isoformat(),
            "expires_at": expires,
        }
        return Session(token=token, account_id=account_id, age_band=band, expires_at=expires)

    def _load(self) -> dict[str, Any]:
        assert_outside_repo(self._path)
        loaded = load_json(
            self._path,
            {"version": 1, "accounts_by_index": {}, "accounts": {}, "sessions": {}},
        )
        loaded.setdefault("accounts_by_index", {})
        loaded.setdefault("accounts", {})
        loaded.setdefault("sessions", {})
        return loaded

    def _save(self, store: dict[str, Any]) -> None:
        assert_outside_repo(self._path)
        save_json(self._path, store)


def _encrypt_optional(cipher: FieldCipher, value: str | None) -> str | None:
    if value is None:
        return None
    return cipher.encrypt(value)


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _expired(expires_at: str, now: datetime) -> bool:
    expires = datetime.fromisoformat(expires_at)
    if expires.tzinfo is None:
        raise ValidationError("stored session expiry is not valid")
    return now >= expires


def _band(value: object) -> AgeBand:
    if value == "adult":
        return "adult"
    raise ValidationError("stored age band is not valid")

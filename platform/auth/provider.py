"""AuthProvider is the account contract. The local mock and the Supabase adapter both use it."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Protocol, runtime_checkable

from platform.auth.age import AgeBand


@dataclass(frozen=True)
class Account:
    id: str
    age_band: AgeBand
    created_at: str


@dataclass(frozen=True)
class Session:
    token: str
    account_id: str
    age_band: AgeBand
    expires_at: str


@dataclass(frozen=True)
class Principal:
    account_id: str
    age_band: AgeBand
    expires_at: str


@dataclass(frozen=True)
class Registration:
    account: Account
    session: Session


@runtime_checkable
class AuthProvider(Protocol):
    def register(
        self,
        *,
        email: str,
        password: str,
        phone: str | None,
        birth_date: date,
        now: datetime,
    ) -> Registration: ...

    def authenticate(self, *, email: str, password: str, now: datetime) -> Session: ...

    def resume(self, token: str, *, now: datetime) -> Principal: ...

    def revoke(self, token: str) -> None: ...

    def change_password(
        self,
        account_id: str,
        *,
        current_password: str,
        new_password: str,
        now: datetime,
    ) -> None: ...

    def export_personal_data(self, account_id: str) -> dict[str, Any] | None: ...

    def delete_personal_data(self, account_id: str) -> None: ...

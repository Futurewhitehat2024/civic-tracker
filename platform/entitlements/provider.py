"""Entitlements: datasets, counties, history, and limits."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any, Protocol

from platform.entitlements.catalog import Grant, Limits


@dataclass(frozen=True)
class ResolvedAccess:
    tiers: frozenset[str]
    datasets: frozenset[str]
    counties: frozenset[str]
    all_counties: bool
    history_days: int | None
    limits: Limits


class Entitlements(Protocol):
    def grant(self, account_id: str, tier: str) -> Grant: ...

    def resolve(self, account_id: str) -> ResolvedAccess: ...

    def allows(
        self,
        account_id: str,
        *,
        dataset: str,
        county: str | None,
        record_date: date,
        today: date,
    ) -> bool: ...

    def export_rows(self, account_id: str, dataset: str) -> int: ...

    def export_personal_data(self, account_id: str) -> dict[str, Any] | None: ...

    def delete_personal_data(self, account_id: str) -> None: ...

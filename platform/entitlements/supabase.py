"""Supabase entitlements. Tier rows are read with the publishable key and a user session."""

from __future__ import annotations

from datetime import date
from typing import Any

import httpx

from platform.entitlements.catalog import BLOCKED_DATASETS, Grant, tier_template
from platform.entitlements.provider import ResolvedAccess
from platform.errors import EntitlementError, ExportForbidden, ValidationError
from platform.supabase_env import reject_service_role, supabase_settings


class SupabaseEntitlements:
    def __init__(self, *, url: str, anon_key: str, access_token: str, client: httpx.Client) -> None:
        if not url or not anon_key or not access_token:
            raise EntitlementError("SUPABASE_URL, SUPABASE_ANON_KEY, and a session are required")
        try:
            reject_service_role(anon_key)
        except ValidationError as exc:
            raise EntitlementError("a service-role key cannot be used here") from exc
        self._url = url.rstrip("/")
        self._anon_key = anon_key
        self._token = access_token
        self._client = client

    @classmethod
    def from_env(cls, *, access_token: str, client: httpx.Client) -> SupabaseEntitlements:
        url, anon_key = supabase_settings()
        return cls(url=url, anon_key=anon_key, access_token=access_token, client=client)

    def grant(self, account_id: str, tier: str) -> Grant:
        if tier != "public":
            raise EntitlementError("a signed-in account cannot grant itself a paid tier")
        template = tier_template(tier)
        response = self._client.post(
            f"{self._url}/rest/v1/account_entitlements",
            headers=self._headers(),
            json={"account_id": account_id, "tier": tier},
        )
        if response.status_code >= 400:
            raise EntitlementError("the tier could not be saved")
        return template

    def resolve(self, account_id: str) -> ResolvedAccess:
        tiers = self._tiers(account_id)
        grants = [tier_template(tier) for tier in tiers]
        datasets: set[str] = set()
        counties: set[str] = set()
        all_counties = False
        history: int | None = 0
        limits = grants[0].limits
        for grant in grants:
            datasets.update(grant.datasets)
            counties.update(grant.counties)
            all_counties = all_counties or grant.all_counties
            history = _wider(history, grant.history_days)
            limits = grant.limits
        return ResolvedAccess(
            tiers=frozenset(tiers),
            datasets=frozenset(datasets),
            counties=frozenset(counties),
            all_counties=all_counties,
            history_days=history,
            limits=limits,
        )

    def allows(
        self,
        account_id: str,
        *,
        dataset: str,
        county: str | None,
        record_date: date,
        today: date,
    ) -> bool:
        if dataset in BLOCKED_DATASETS:
            return False
        access = self.resolve(account_id)
        if dataset not in access.datasets:
            return False
        if county and not access.all_counties and county not in access.counties:
            return False
        if access.history_days is None:
            return record_date <= today
        earliest = today.toordinal() - access.history_days
        return earliest <= record_date.toordinal() <= today.toordinal()

    def export_rows(self, account_id: str, dataset: str) -> int:
        if dataset in BLOCKED_DATASETS:
            raise ExportForbidden("that dataset is not available")
        return self.resolve(account_id).limits.export_rows

    def export_personal_data(self, account_id: str) -> dict[str, Any] | None:
        tiers = self._tiers(account_id)
        if not tiers:
            return None
        return {"account_id": account_id, "tiers": tiers}

    def delete_personal_data(self, account_id: str) -> None:
        self._client.delete(
            f"{self._url}/rest/v1/account_entitlements?account_id=eq.{account_id}",
            headers=self._headers(),
        )

    def _tiers(self, account_id: str) -> list[str]:
        response = self._client.get(
            f"{self._url}/rest/v1/account_entitlements",
            headers=self._headers(),
            params={"account_id": f"eq.{account_id}", "select": "tier"},
        )
        if response.status_code >= 400:
            raise EntitlementError("tiers could not be read")
        rows = response.json()
        if not rows:
            return ["public"]
        return [str(row["tier"]) for row in rows]

    def _headers(self) -> dict[str, str]:
        return {
            "apikey": self._anon_key,
            "Authorization": f"Bearer {self._token}",
            "Content-Type": "application/json",
        }


def _wider(current: int | None, extra: int | None) -> int | None:
    if current is None or extra is None:
        return None
    return max(current, extra)

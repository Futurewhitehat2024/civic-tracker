"""Local entitlement grants. The public checkout never holds them."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from typing import Any

from platform.entitlements.catalog import BLOCKED_DATASETS, Grant, Limits, tier_template
from platform.entitlements.provider import ResolvedAccess
from platform.errors import EntitlementError, ValidationError
from platform.jsonstore import load_json, save_json
from platform.paths import assert_outside_repo, resolved_store


class LocalEntitlements:
    def __init__(self, root: Path) -> None:
        self._path = resolved_store(root) / "entitlements.json"

    def grant(self, account_id: str, tier: str) -> Grant:
        try:
            template = tier_template(tier)
        except AssertionError as exc:
            raise ValidationError("unknown tier") from exc
        store = self._load()
        held = store["grants"].setdefault(account_id, [])
        if tier not in held:
            held.append(tier)
            self._save(store)
        return template

    def resolve(self, account_id: str) -> ResolvedAccess:
        grants = self._for(account_id)
        if not grants:
            empty = Limits(0, 0, 0, 0, 0, 0)
            return ResolvedAccess(frozenset(), frozenset(), frozenset(), False, 0, empty)
        datasets: set[str] = set()
        counties: set[str] = set()
        all_counties = False
        history: int | None = 0
        limits = [item.limits for item in grants]
        for grant in grants:
            datasets.update(grant.datasets)
            counties.update(grant.counties)
            all_counties = all_counties or grant.all_counties
            history = _wider_history(history, grant.history_days)
        return ResolvedAccess(
            tiers=frozenset(grant.tier for grant in grants),
            datasets=frozenset(datasets),
            counties=frozenset(counties),
            all_counties=all_counties,
            history_days=history,
            limits=_max_limits(limits),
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
        for grant in self._for(account_id):
            if dataset not in grant.datasets or grant.min_age > 18:
                continue
            if not _history_ok(grant.history_days, record_date, today):
                continue
            if county is not None and not grant.all_counties and county not in grant.counties:
                continue
            return True
        return False

    def export_rows(self, account_id: str, dataset: str) -> int:
        if dataset in {"fec_donors", "fec_individuals"}:
            raise EntitlementError("individual donor records are not available")
        if dataset == "pacer":
            raise EntitlementError("that dataset is not available")
        allowed = 0
        for grant in self._for(account_id):
            if dataset in grant.datasets:
                allowed = max(allowed, grant.limits.export_rows)
        return allowed

    def export_personal_data(self, account_id: str) -> dict[str, Any] | None:
        store = self._load()
        tiers = store["grants"].get(account_id)
        if not tiers:
            return None
        resolved = self.resolve(account_id)
        return {
            "tiers": sorted(resolved.tiers),
            "datasets": sorted(resolved.datasets),
            "history_days": resolved.history_days,
        }

    def delete_personal_data(self, account_id: str) -> None:
        store = self._load()
        if store["grants"].pop(account_id, None) is not None:
            self._save(store)

    def _for(self, account_id: str) -> list[Grant]:
        store = self._load()
        return [tier_template(tier) for tier in store["grants"].get(account_id, [])]

    def _load(self) -> dict[str, Any]:
        assert_outside_repo(self._path)
        loaded = load_json(self._path, {"version": 1, "grants": {}})
        loaded.setdefault("grants", {})
        return loaded

    def _save(self, store: dict[str, Any]) -> None:
        assert_outside_repo(self._path)
        save_json(self._path, store)


def _history_ok(history_days: int | None, record_date: date, today: date) -> bool:
    if history_days is None:
        return True
    return today - timedelta(days=history_days) <= record_date <= today


def _wider_history(current: int | None, extra: int | None) -> int | None:
    if current is None or extra is None:
        return None
    return max(current, extra)


def _max_limits(items: list[Limits]) -> Limits:
    return Limits(
        requests_per_day=max(item.requests_per_day for item in items),
        burst_per_minute=max(item.burst_per_minute for item in items),
        export_rows=max(item.export_rows for item in items),
        saved_searches=max(item.saved_searches for item in items),
        watchlists=max(item.watchlists for item in items),
        api_keys=max(item.api_keys for item in items),
    )

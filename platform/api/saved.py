"""Saved searches and watchlists. Storing one does not send an alert."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import uuid4

from platform.entitlements.local import LocalEntitlements
from platform.errors import EntitlementError
from platform.jsonstore import load_json, save_json
from platform.paths import assert_outside_repo, resolved_store


@dataclass(frozen=True)
class SavedQuery:
    id: str
    account_id: str
    name: str
    query: str
    dataset: str | None
    county: str | None


class LocalSaved:
    def __init__(self, root: Path, entitlements: LocalEntitlements) -> None:
        self._path = resolved_store(root) / "saved.json"
        self._entitlements = entitlements

    def save_search(
        self,
        account_id: str,
        *,
        name: str,
        query: str,
        dataset: str | None = None,
        county: str | None = None,
    ) -> SavedQuery:
        return self._add("searches", "saved_searches", account_id, name, query, dataset, county)

    def add_watch(
        self,
        account_id: str,
        *,
        name: str,
        query: str,
        dataset: str | None = None,
        county: str | None = None,
    ) -> SavedQuery:
        return self._add("watches", "watchlists", account_id, name, query, dataset, county)

    def list_searches(self, account_id: str) -> list[SavedQuery]:
        return self._list("searches", account_id)

    def list_watches(self, account_id: str) -> list[SavedQuery]:
        return self._list("watches", account_id)

    def delete_search(self, account_id: str, item_id: str) -> None:
        self._drop("searches", account_id, item_id)

    def delete_watch(self, account_id: str, item_id: str) -> None:
        self._drop("watches", account_id, item_id)

    def export_personal_data(self, account_id: str) -> dict[str, Any] | None:
        searches = [item.__dict__ for item in self.list_searches(account_id)]
        watches = [item.__dict__ for item in self.list_watches(account_id)]
        if not searches and not watches:
            return None
        return {"searches": searches, "watches": watches}

    def delete_personal_data(self, account_id: str) -> None:
        store = self._load()
        for bucket in ("searches", "watches"):
            store[bucket] = [row for row in store[bucket] if row["account_id"] != account_id]
        self._save(store)

    def _add(
        self,
        bucket: str,
        limit_name: str,
        account_id: str,
        name: str,
        query: str,
        dataset: str | None,
        county: str | None,
    ) -> SavedQuery:
        if dataset in {"fec_donors", "fec_individuals", "pacer"}:
            raise EntitlementError("that dataset is not available")
        access = self._entitlements.resolve(account_id)
        limit = getattr(access.limits, limit_name)
        store = self._load()
        owned = [row for row in store[bucket] if row["account_id"] == account_id]
        if len(owned) >= limit:
            raise EntitlementError("saved item limit reached")
        row = {
            "id": str(uuid4()),
            "account_id": account_id,
            "name": name,
            "query": query,
            "dataset": dataset,
            "county": county,
        }
        store[bucket].append(row)
        self._save(store)
        return _row(row)

    def _list(self, bucket: str, account_id: str) -> list[SavedQuery]:
        return [_row(row) for row in self._load()[bucket] if row["account_id"] == account_id]

    def _drop(self, bucket: str, account_id: str, item_id: str) -> None:
        store = self._load()
        store[bucket] = [
            row
            for row in store[bucket]
            if row["id"] != item_id or row["account_id"] != account_id
        ]
        self._save(store)

    def _load(self) -> dict[str, Any]:
        assert_outside_repo(self._path)
        loaded = load_json(self._path, {"version": 1, "searches": [], "watches": []})
        loaded.setdefault("searches", [])
        loaded.setdefault("watches", [])
        return loaded

    def _save(self, store: dict[str, Any]) -> None:
        assert_outside_repo(self._path)
        save_json(self._path, store)


def _row(raw: dict[str, Any]) -> SavedQuery:
    return SavedQuery(
        id=raw["id"],
        account_id=raw["account_id"],
        name=raw["name"],
        query=raw["query"],
        dataset=raw["dataset"],
        county=raw["county"],
    )

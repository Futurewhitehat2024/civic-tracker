"""API keys and fixed-window limits. The secret is returned once and only its hash is stored."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from platform.entitlements.local import LocalEntitlements
from platform.errors import EntitlementError
from platform.jsonstore import load_json, save_json
from platform.paths import assert_outside_repo, resolved_store


@dataclass(frozen=True)
class IssuedKey:
    id: str
    prefix: str
    secret: str
    tier: str


@dataclass(frozen=True)
class RateDecision:
    allowed: bool
    remaining_today: int
    retry_at: str | None


class LocalApiKeys:
    def __init__(self, root: Path, entitlements: LocalEntitlements) -> None:
        self._path = resolved_store(root) / "api-keys.json"
        self._entitlements = entitlements

    def issue(self, account_id: str, *, label: str, tier: str, now: datetime) -> IssuedKey:
        self._aware(now)
        access = self._entitlements.resolve(account_id)
        if tier not in access.tiers:
            raise EntitlementError("tier is not granted")
        if access.limits.api_keys < 1:
            raise EntitlementError("api key limit reached")
        store = self._load()
        active = [
            row
            for row in store["keys"]
            if row["account_id"] == account_id and row["revoked_at"] is None
        ]
        if len(active) >= access.limits.api_keys:
            raise EntitlementError("api key limit reached")
        secret = "gw_" + secrets.token_urlsafe(32)
        row = {
            "id": secrets.token_hex(8),
            "account_id": account_id,
            "label": label,
            "tier": tier,
            "prefix": secret[:11],
            "secret_hash": _hash(secret),
            "created_at": now.isoformat(),
            "revoked_at": None,
        }
        store["keys"].append(row)
        self._save(store)
        return IssuedKey(id=row["id"], prefix=row["prefix"], secret=secret, tier=tier)

    def revoke(self, account_id: str, key_id: str, *, now: datetime) -> None:
        self._aware(now)
        store = self._load()
        for row in store["keys"]:
            matches = row["id"] == key_id and row["account_id"] == account_id
            if matches and row["revoked_at"] is None:
                row["revoked_at"] = now.isoformat()
        self._save(store)

    def consume(self, secret: str, *, now: datetime) -> RateDecision:
        self._aware(now)
        store = self._load()
        digest = _hash(secret)
        row = next(
            (item for item in store["keys"] if hmac.compare_digest(item["secret_hash"], digest)),
            None,
        )
        if row is None or row["revoked_at"] is not None:
            raise EntitlementError("api key is not valid")
        access = self._entitlements.resolve(row["account_id"])
        day = now.date().isoformat()
        minute = now.strftime("%Y-%m-%dT%H:%M")
        day_hits = _hits(store, row["id"], "day", day)
        minute_hits = _hits(store, row["id"], "minute", minute)
        if day_hits >= access.limits.requests_per_day:
            return RateDecision(False, 0, _next_day(now))
        if minute_hits >= access.limits.burst_per_minute:
            return RateDecision(False, access.limits.requests_per_day - day_hits, _next_minute(now))
        _add_hit(store, row["id"], "day", day)
        _add_hit(store, row["id"], "minute", minute)
        self._save(store)
        remaining = access.limits.requests_per_day - (day_hits + 1)
        return RateDecision(True, remaining, None)

    def export_personal_data(self, account_id: str) -> dict[str, Any] | None:
        rows = [
            {"id": row["id"], "label": row["label"], "prefix": row["prefix"], "tier": row["tier"]}
            for row in self._load()["keys"]
            if row["account_id"] == account_id
        ]
        if not rows:
            return None
        return {"keys": rows}

    def delete_personal_data(self, account_id: str) -> None:
        store = self._load()
        store["keys"] = [row for row in store["keys"] if row["account_id"] != account_id]
        self._save(store)

    def _load(self) -> dict[str, Any]:
        assert_outside_repo(self._path)
        loaded = load_json(self._path, {"version": 1, "keys": [], "windows": {}})
        loaded.setdefault("keys", [])
        loaded.setdefault("windows", {})
        return loaded

    def _save(self, store: dict[str, Any]) -> None:
        assert_outside_repo(self._path)
        save_json(self._path, store)

    def _aware(self, now: datetime) -> None:
        if now.tzinfo is None or now.tzinfo.utcoffset(now) is None:
            raise EntitlementError("timestamp must include a timezone")


def _hash(secret: str) -> str:
    return hashlib.sha256(secret.encode("utf-8")).hexdigest()


def _hits(store: dict[str, Any], key_id: str, kind: str, bucket: str) -> int:
    return int(store["windows"].get(f"{key_id}|{kind}|{bucket}", 0))


def _add_hit(store: dict[str, Any], key_id: str, kind: str, bucket: str) -> None:
    name = f"{key_id}|{kind}|{bucket}"
    store["windows"][name] = int(store["windows"].get(name, 0)) + 1


def _next_day(now: datetime) -> str:
    tomorrow = (now + timedelta(days=1)).date()
    return datetime(tomorrow.year, tomorrow.month, tomorrow.day, tzinfo=now.tzinfo).isoformat()


def _next_minute(now: datetime) -> str:
    return (now.replace(second=0, microsecond=0) + timedelta(minutes=1)).isoformat()

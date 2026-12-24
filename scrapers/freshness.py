"""Staleness alarms and the public coverage map.

A source is stale when it is enabled and its last completed run is older
than the registry threshold. Missing record dates stay null. They are not
estimated. Trade-only sources stay out of the public map.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from scrapers.registry import load_registry, owning_source
from scrapers.store import load_feed, save_json

COVERAGE_NAME = "coverage.json"


def apply_freshness(ctx, registry: dict[str, Any] | None = None) -> dict[str, Any]:
    current = registry if registry is not None else load_registry()
    owned = _records_by_source(ctx, current)
    if ctx.status_path.exists():
        status_feed = load_feed(ctx.status_path)
    else:
        status_feed = {"updated": None, "items": []}
    status_rows = {
        str(item["id"]): item
        for item in status_feed["items"]
        if isinstance(item, dict) and item.get("id")
    }
    public: list[dict[str, Any]] = []
    for source in current["sources"]:
        records = owned.get(source["id"], [])
        row = status_rows.get(source["id"])
        snapshot = _snapshot(source, row, records, ctx.now)
        if row is not None:
            row["stale"] = snapshot["stale"]
            row["staleAfterHours"] = snapshot["staleAfterHours"]
            row["alarm"] = snapshot["alarm"]
            row["latestRecordDate"] = snapshot["latestRecordDate"]
            row["recordCount"] = snapshot["recordCount"]
        if _public_source(source):
            public.append(snapshot)
    if status_rows:
        items = [status_rows[key] for key in sorted(status_rows)]
        save_json(ctx.status_path, {"updated": ctx.now, "items": items})
    coverage = {"updated": ctx.now, "sources": public}
    save_json(ctx.federal_path.parent / COVERAGE_NAME, coverage)
    return coverage


def _snapshot(
    source: dict[str, Any],
    row: dict[str, Any] | None,
    records: list[dict],
    now: str,
) -> dict[str, Any]:
    last_run = row.get("lastRun") if row else None
    if not isinstance(last_run, str) or not last_run.strip():
        last_run = None
    enabled = source["enabled"] is True
    stale, alarm = _alarm(enabled, last_run, int(source["staleAfterHours"]), now)
    days = [day for day in (_record_day(item) for item in records) if day]
    return {
        "id": source["id"],
        "name": source["name"],
        "license": source["license"],
        "attribution": source["attribution"],
        "termsUrl": source["termsUrl"],
        "sourceUrl": source["sourceUrl"],
        "enabled": enabled,
        "lastRun": last_run,
        "lastUpdated": source.get("lastUpdated") or last_run,
        "latestRecordDate": max(days) if days else None,
        "recordCount": len(records),
        "stale": stale,
        "staleAfterHours": source["staleAfterHours"],
        "alarm": alarm,
        "kinds": list(source["kinds"]),
    }


def _alarm(enabled: bool, last_run: str | None, hours: int, now: str) -> tuple[bool, str | None]:
    if not enabled:
        return False, None
    if last_run is None:
        return True, "This source has not completed a run."
    elapsed = _hours_between(now, last_run)
    if elapsed is None:
        return True, "Last run time could not be read."
    if elapsed >= hours:
        return True, f"No completed run in the last {hours} hours."
    return False, None


def _hours_between(now: str, then: str) -> float | None:
    try:
        end = datetime.fromisoformat(now)
        start = datetime.fromisoformat(then)
    except ValueError:
        return None
    return (end - start).total_seconds() / 3600


def _records_by_source(ctx, registry: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    grouped: dict[str, list[dict[str, Any]]] = {source["id"]: [] for source in registry["sources"]}
    seen: set[str] = set()
    federal = ctx.federal_path
    paths = (
        federal,
        federal.with_name("federal-notices.json"),
        federal.with_name("counties.json"),
        ctx.trades_path,
    )
    for path in paths:
        if not path.exists():
            continue
        for item in load_feed(path)["items"]:
            if not isinstance(item, dict) or not item.get("id"):
                continue
            record_id = str(item["id"])
            if record_id in seen:
                continue
            owner = owning_source(record_id, registry)
            if owner is None:
                continue
            seen.add(record_id)
            grouped[owner["id"]].append(item)
    return grouped


def _public_source(source: dict[str, Any]) -> bool:
    feeds = source.get("feeds") or []
    return any(feed != "trades" for feed in feeds)


def _record_day(item: dict[str, Any]) -> str | None:
    for key in ("date", "filingDate"):
        value = item.get(key)
        if isinstance(value, str) and _iso_day(value[:10]):
            return value[:10]
    return None


def _iso_day(value: str) -> bool:
    if len(value) != 10 or value[4] != "-" or value[7] != "-":
        return False
    year, month, day = value.split("-")
    if not (year.isdigit() and month.isdigit() and day.isdigit()):
        return False
    try:
        datetime(int(year), int(month), int(day))
    except ValueError:
        return False
    return True

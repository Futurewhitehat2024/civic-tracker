"""Source registry: license, attribution, terms, and the enabled kill switch.

Disabling a source skips its fetch and drops records it owns from the
published feeds. Ownership is the longest matching id prefix.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from scrapers.revisions import note_removals
from scrapers.store import load_feed, save_json, sort_items

REGISTRY_PATH = Path(__file__).with_name("registry.json")

_REQUIRED = (
    "id",
    "name",
    "license",
    "attribution",
    "termsUrl",
    "sourceUrl",
    "enabled",
    "lastUpdated",
    "staleAfterHours",
    "kinds",
    "idPrefixes",
    "feeds",
)


def load_registry(path: Path | None = None) -> dict[str, Any]:
    registry_path = path or REGISTRY_PATH
    payload = json.loads(registry_path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or not isinstance(payload.get("sources"), list):
        raise ValueError("registry must be an object with a sources array")
    seen: set[str] = set()
    for source in payload["sources"]:
        _validate_source(source)
        source_id = source["id"]
        if source_id in seen:
            raise ValueError(f"duplicate source id {source_id}")
        seen.add(source_id)
    return payload


def owning_source(record_id: str, registry: dict[str, Any]) -> dict[str, Any] | None:
    best: dict[str, Any] | None = None
    best_len = -1
    for source in registry["sources"]:
        for prefix in source["idPrefixes"]:
            if record_id.startswith(prefix) and len(prefix) > best_len:
                best = source
                best_len = len(prefix)
    return best


def disabled_ids(registry: dict[str, Any]) -> set[str]:
    return {source["id"] for source in registry["sources"] if source["enabled"] is False}


def purge_disabled(ctx, registry: dict[str, Any] | None = None) -> list[str]:
    """Drop records owned by a disabled source. Other records stay put."""
    current = registry if registry is not None else load_registry()
    removed: list[str] = []
    for path, date_key in _feed_paths(ctx):
        if not path.exists():
            continue
        feed = load_feed(path)
        kept: list[dict[str, Any]] = []
        dropped: list[dict[str, Any]] = []
        for item in feed["items"]:
            if not isinstance(item, dict) or not item.get("id"):
                kept.append(item)
                continue
            record_id = str(item["id"])
            owner = owning_source(record_id, current)
            if owner is not None and owner["enabled"] is False:
                removed.append(record_id)
                dropped.append(item)
                continue
            kept.append(item)
        if dropped:
            save_json(path, {"updated": ctx.now, "items": sort_items(kept, date_key)})
            if path.name != "trades.json":
                note_removals(ctx, dropped, reason="source-disabled")
    return removed


def stamp_last_updated(path: Path, source_ids: list[str], when: str) -> None:
    """Record when an enabled source finished. A disabled source is left alone."""
    registry = load_registry(path)
    finished = set(source_ids)
    for source in registry["sources"]:
        if source["id"] in finished and source["enabled"] is True:
            source["lastUpdated"] = when
    path.write_text(json.dumps(registry, indent=2) + "\n", encoding="utf-8")


def _feed_paths(ctx) -> list[tuple[Path, str]]:
    federal = ctx.federal_path
    return [
        (federal, "date"),
        (federal.with_name("federal-notices.json"), "date"),
        (federal.with_name("counties.json"), "date"),
        (ctx.trades_path, "filingDate"),
    ]


def _validate_source(source: object) -> None:
    if not isinstance(source, dict):
        raise ValueError("registry source must be an object")
    missing = [field for field in _REQUIRED if field not in source]
    if missing:
        raise ValueError(f"registry source is missing {', '.join(missing)}")
    for field in ("id", "name", "license", "attribution"):
        _text(source[field], field)
    _https(source["termsUrl"], "termsUrl")
    _https(source["sourceUrl"], "sourceUrl")
    if not isinstance(source["enabled"], bool):
        raise ValueError("enabled must be a boolean")
    last_updated = source["lastUpdated"]
    if last_updated is not None and not isinstance(last_updated, str):
        raise ValueError("lastUpdated must be a string or null")
    hours = source["staleAfterHours"]
    if isinstance(hours, bool) or not isinstance(hours, int) or hours <= 0:
        raise ValueError("staleAfterHours must be a positive integer")
    _string_list(source["kinds"], "kinds", allow_empty=True)
    _string_list(source["idPrefixes"], "idPrefixes", allow_empty=False)
    _string_list(source["feeds"], "feeds", allow_empty=False)


def _text(value: object, field: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} is required")


def _https(value: object, field: str) -> None:
    _text(value, field)
    parts = urlsplit(str(value).strip())
    if parts.scheme != "https" or not parts.netloc:
        raise ValueError(f"{field} must be an https URL")


def _string_list(value: object, field: str, *, allow_empty: bool) -> None:
    bad_type = not isinstance(value, list)
    bad_entry = isinstance(value, list) and any(
        not isinstance(entry, str) or not entry for entry in value
    )
    if bad_type or bad_entry:
        raise ValueError(f"{field} must be an array of strings")
    if not allow_empty and not value:
        raise ValueError(f"{field} must not be empty")

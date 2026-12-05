"""Revision history for each published record.

A revision is written only when the record's content hash changes, or when a
kill switch removes it. Identical republishes do not add a row. The history
stores the official field values that changed. It does not invent dates.
"""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from scrapers.store import load_json, save_json

INDEX_NAME = "index.json"


def content_hash(item: dict[str, Any]) -> str:
    raw = json.dumps(item, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def load_history(ctx, record_id: str) -> dict[str, Any] | None:
    path = _record_path(ctx, record_id)
    if not path.exists():
        return None
    payload = load_json(path, None)
    if not isinstance(payload, dict):
        return None
    return payload


def note_changes(ctx, before_items: list[dict], new_items: list[dict]) -> list[dict[str, Any]]:
    previous = {
        str(item["id"]): item
        for item in before_items
        if isinstance(item, dict) and item.get("id")
    }
    written: list[dict[str, Any]] = []
    for item in new_items:
        if not isinstance(item, dict) or not item.get("id"):
            continue
        record_id = str(item["id"])
        prior = previous.get(record_id)
        if prior is not None and content_hash(prior) == content_hash(item):
            continue
        action = "added" if prior is None else "changed"
        written.append(_append(ctx, record_id, action, prior, item, reason=None))
    if written:
        _write_index(ctx)
    return written


def note_removals(ctx, items: list[dict], *, reason: str) -> list[dict[str, Any]]:
    written: list[dict[str, Any]] = []
    for item in items:
        if not isinstance(item, dict) or not item.get("id"):
            continue
        written.append(_append(ctx, str(item["id"]), "removed", item, None, reason=reason))
    if written:
        _write_index(ctx)
    return written


def _append(
    ctx,
    record_id: str,
    action: str,
    prior: dict[str, Any] | None,
    current: dict[str, Any] | None,
    *,
    reason: str | None,
) -> dict[str, Any]:
    path = _record_path(ctx, record_id)
    payload = load_json(path, {"id": record_id, "revisions": []}) if path.exists() else {
        "id": record_id,
        "revisions": [],
    }
    revisions = payload.get("revisions")
    if not isinstance(revisions, list):
        revisions = []
    fields = _fields(prior, current)
    entry: dict[str, Any] = {
        "revision": len(revisions) + 1,
        "at": ctx.now,
        "action": action,
        "hash": None if current is None else content_hash(current),
        "previousHash": None if prior is None else content_hash(prior),
        "changed": sorted(fields),
        "fields": fields,
    }
    if reason:
        entry["reason"] = reason
    revisions.append(entry)
    payload["id"] = record_id
    payload["revisions"] = revisions
    save_json(path, payload)
    return entry


def _fields(
    prior: dict[str, Any] | None,
    current: dict[str, Any] | None,
) -> dict[str, dict[str, Any]]:
    before = prior or {}
    after = current or {}
    fields: dict[str, dict[str, Any]] = {}
    for key in sorted(set(before) | set(after)):
        if before.get(key) != after.get(key):
            fields[key] = {"from": before.get(key), "to": after.get(key)}
    return fields


def _write_index(ctx) -> None:
    records = _records_dir(ctx)
    items: list[dict[str, Any]] = []
    if records.exists():
        for path in sorted(records.glob("*.json")):
            payload = load_json(path, {})
            revisions = payload.get("revisions") if isinstance(payload, dict) else None
            if not isinstance(revisions, list) or not revisions:
                continue
            last = revisions[-1]
            items.append(
                {
                    "id": payload.get("id"),
                    "revision": last.get("revision"),
                    "revisedAt": last.get("at"),
                    "action": last.get("action"),
                    "hash": last.get("hash"),
                    "path": f"revisions/records/{path.name}",
                }
            )
    items.sort(key=lambda row: str(row.get("id") or ""))
    items.sort(key=lambda row: str(row.get("revisedAt") or ""), reverse=True)
    save_json(records.parent / INDEX_NAME, {"updated": ctx.now, "items": items})


def _records_dir(ctx):
    return ctx.federal_path.parent / "revisions" / "records"


def _record_path(ctx, record_id: str):
    return _records_dir(ctx) / f"{_safe(record_id)}.json"


def _safe(record_id: str) -> str:
    safe = re.sub(r"[^A-Za-z0-9._-]+", "_", record_id).strip("._")[:120]
    return safe or "record"

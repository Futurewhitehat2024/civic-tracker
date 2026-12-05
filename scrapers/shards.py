"""Write federal records into month files by kind.

The month is the official record date. A record with no valid date is left
out of the shards rather than assigned a guessed month. Trade feeds are not
read. Directories for kinds this pipeline does not own are left in place.
"""

from __future__ import annotations

from typing import Any

from scrapers.feeds import build_envelope, official_day
from scrapers.registry import load_registry, owning_source
from scrapers.store import load_feed, save_json, sort_items

OWNED_KINDS = ("bill", "vote", "executive_order", "federal_register")
KIND_LABELS = {
    "bill": "Bills",
    "vote": "Votes",
    "executive_order": "Executive orders",
    "federal_register": "Federal Register",
}


def write_shards(ctx, registry: dict[str, Any] | None = None) -> dict[str, int]:
    current = registry if registry is not None else load_registry()
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = {}
    skipped = 0
    for item in _federal_items(ctx):
        kind = item.get("kind")
        if kind not in OWNED_KINDS:
            skipped += 1
            continue
        day = official_day(item.get("date"))
        if day is None:
            skipped += 1
            continue
        grouped.setdefault((str(kind), day[:7]), []).append(item)
    root = ctx.federal_path.parent / "shards"
    written = []
    for (kind, month), items in sorted(grouped.items()):
        ordered = sort_items(items, "date")
        payload = build_envelope(
            kind=kind,
            updated=ctx.now,
            source=_source_block(kind, ordered, current, ctx.now),
            items=ordered,
        )
        path = root / kind / f"{month}.json"
        save_json(path, payload)
        written.append(path)
    _delete_stale(root, written)
    return {"shards": len(written), "skipped": skipped}


def _federal_items(ctx) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    paths = (ctx.federal_path, ctx.federal_path.with_name("federal-notices.json"))
    for path in paths:
        if not path.exists():
            continue
        for item in load_feed(path)["items"]:
            if isinstance(item, dict) and item.get("id"):
                items.append(item)
    return items


def _source_block(
    kind: str,
    items: list[dict[str, Any]],
    registry: dict[str, Any],
    now: str,
) -> dict[str, str]:
    owners: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in items:
        owner = owning_source(str(item["id"]), registry)
        if owner is None or owner["id"] in seen:
            continue
        seen.add(owner["id"])
        owners.append(owner)
    if len(owners) == 1:
        owner = owners[0]
        return {
            "id": owner["id"],
            "name": owner["name"],
            "attribution": owner["attribution"],
            "termsUrl": owner["termsUrl"],
            "asOf": now,
        }
    return {
        "id": kind,
        "name": KIND_LABELS.get(kind, kind),
        "attribution": "Each record names the official source it came from.",
        "termsUrl": "https://futurewhitehat2024.github.io/civic-tracker/coverage.html",
        "asOf": now,
    }


def _delete_stale(root, written: list) -> None:
    keep = {path.resolve() for path in written}
    for kind in OWNED_KINDS:
        folder = root / kind
        if not folder.exists():
            continue
        for path in folder.glob("*.json"):
            if path.resolve() not in keep:
                path.unlink()

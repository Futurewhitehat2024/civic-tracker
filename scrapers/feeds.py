"""Shared feed envelope.

JSON feeds, monthly shards, and deadline files use this object. A rates
series from another pipeline can use the same fields. This module does not
call FRED, Treasury, or the Federal Reserve.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from xml.sax.saxutils import escape

from scrapers.registry import load_registry, owning_source
from scrapers.store import load_feed, save_json, sort_items

FEED_SCHEMA = "govwatcher.feed.v1"
SITE = "https://futurewhitehat2024.github.io/civic-tracker/"
KIND_LABELS = {
    "bill": "Bills",
    "vote": "Votes",
    "executive_order": "Executive orders",
    "federal_register": "Federal Register",
}


def official_day(value: object) -> str | None:
    """Return YYYY-MM-DD when the value is that calendar day, else None.

    Partial strings, empty values, and impossible dates are not coerced.
    """
    if not isinstance(value, str):
        return None
    day = value.strip()[:10]
    if len(day) != 10 or day[4] != "-" or day[7] != "-":
        return None
    year, month, day_text = day.split("-")
    if not (year.isdigit() and month.isdigit() and day_text.isdigit()):
        return None
    try:
        datetime(int(year), int(month), int(day_text))
    except ValueError:
        return None
    return day


def build_envelope(
    *,
    kind: str,
    updated: str,
    source: dict[str, Any],
    items: list[dict[str, Any]],
) -> dict[str, Any]:
    return {
        "schema": FEED_SCHEMA,
        "kind": kind,
        "updated": updated,
        "source": {
            "id": source["id"],
            "name": source["name"],
            "attribution": source["attribution"],
            "termsUrl": source["termsUrl"],
            "asOf": source.get("asOf") or updated,
        },
        "items": items,
    }


def envelope_source(
    kind: str,
    items: list[dict[str, Any]],
    registry: dict[str, Any],
    now: str,
) -> dict[str, str]:
    owners: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in items:
        owner = owning_source(str(item.get("id") or ""), registry)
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
        "termsUrl": f"{SITE}coverage.html",
        "asOf": now,
    }


def federal_items(ctx) -> list[dict[str, Any]]:
    """Federal and notice records. Trade files are not read."""
    items: list[dict[str, Any]] = []
    paths = (ctx.federal_path, ctx.federal_path.with_name("federal-notices.json"))
    for path in paths:
        if not path.exists():
            continue
        for item in load_feed(path)["items"]:
            if isinstance(item, dict) and item.get("id"):
                items.append(item)
    return items


def write_kind_feeds(ctx, registry: dict[str, Any] | None = None) -> None:
    """RSS and JSON for each federal kind. Invalid dates are left out."""
    current = registry if registry is not None else load_registry()
    grouped: dict[str, list[dict[str, Any]]] = {kind: [] for kind in KIND_LABELS}
    for item in federal_items(ctx):
        kind = item.get("kind")
        if kind not in grouped or official_day(item.get("date")) is None:
            continue
        grouped[str(kind)].append(item)
    root = ctx.federal_path.parent / "feeds"
    for kind, items in grouped.items():
        ordered = sort_items(items, "date")
        payload = build_envelope(
            kind=kind,
            updated=ctx.now,
            source=envelope_source(kind, ordered, current, ctx.now),
            items=ordered,
        )
        save_json(root / f"{kind}.json", payload)
        rss_path = root / f"{kind}.rss"
        rss_path.parent.mkdir(parents=True, exist_ok=True)
        rss = render_rss(KIND_LABELS[kind], f"{SITE}federal.html", ordered)
        rss_path.write_text(rss, encoding="utf-8")


def render_rss(title: str, link: str, items: list[dict[str, Any]]) -> str:
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<rss version="2.0">',
        "<channel>",
        f"<title>{escape(title)}</title>",
        f"<link>{escape(link)}</link>",
        "<description>Official records. Each item date is the date on the record.</description>",
    ]
    for item in items:
        day = official_day(item.get("date"))
        if day is None or not item.get("url") or not item.get("title"):
            continue
        lines.extend(
            [
                "<item>",
                f"<title>{escape(str(item['title']))}</title>",
                f"<link>{escape(str(item['url']))}</link>",
                f'<guid isPermaLink="false">{escape(str(item["id"]))}</guid>',
                f"<pubDate>{_rfc822(day)}</pubDate>",
                f"<category>{escape(str(item.get('kind') or ''))}</category>",
                "</item>",
            ]
        )
    lines.extend(["</channel>", "</rss>"])
    return "\n".join(lines) + "\n"


def _rfc822(day: str) -> str:
    """RSS requires a clock time. Midnight UTC means the official date only."""
    return datetime.strptime(day, "%Y-%m-%d").strftime("%d %b %Y 00:00:00 GMT")

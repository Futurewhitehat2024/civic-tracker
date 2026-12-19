"""Comment deadlines and effective dates from official Federal Register fields.

The publication date, the summary text, and any phrase such as "30 days"
are not dates. A deadline exists only when commentsCloseOn or effectiveOn
is a real calendar day the source published.
"""

from __future__ import annotations

from typing import Any

from platform.brand import site_name
from scrapers.feeds import build_envelope, federal_items, official_day
from scrapers.register_fields import regulations_gov_link
from scrapers.registry import load_registry
from scrapers.store import save_json, sort_items

_SOURCES = (
    ("commentsCloseOn", "comment_due", "comments_close_on", "Comment due"),
    ("effectiveOn", "effective", "effective_on", "Effective date"),
)
_OFFICIAL = frozenset({"comments_close_on", "effective_on"})


def deadline_items(records: list[dict]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for record in records:
        if not isinstance(record, dict):
            continue
        record_id = str(record.get("id") or "")
        if not record_id.startswith("fr-") or not isinstance(record.get("url"), str):
            continue
        for field, kind, source_name, label in _SOURCES:
            if field not in record:
                continue
            day = official_day(record.get(field))
            if day is None:
                continue
            items.append(_item(record, record_id, kind, day, source_name, label))
    return sort_items(items, "date")


def write_deadlines(ctx) -> dict[str, Any]:
    items = deadline_items(federal_items(ctx))
    payload = build_envelope(
        kind="deadlines",
        updated=ctx.now,
        source=_register_source(ctx.now),
        items=items,
    )
    root = ctx.federal_path.parent
    save_json(root / "deadlines.json", payload)
    write_calendar(root / "deadlines.ics", items)
    save_json(root / "hooks" / "deadlines.json", deadline_hook(items, updated=ctx.now))
    return payload


def deadline_hook(items: list[dict[str, Any]], *, updated: str) -> dict[str, Any]:
    """Stable contract for the alerts engine. Every item is an official date."""
    hook_items = []
    for item in items:
        if item.get("official") is not True or item.get("dateSource") not in _OFFICIAL:
            continue
        hook_items.append(
            {
                "id": item["id"],
                "recordId": item["recordId"],
                "kind": item["kind"],
                "date": item["date"],
                "dateSource": item["dateSource"],
                "official": True,
                "title": item["title"],
                "url": item["url"],
                "source": item["source"],
                "regulationsGovUrl": item.get("regulationsGovUrl"),
                "agencies": list(item.get("agencies") or []),
                "agencyTags": list(item.get("agencyTags") or []),
            }
        )
    return {"hook": "official.deadlines", "version": 1, "updated": updated, "items": hook_items}


def write_calendar(path, items: list[dict[str, Any]]) -> str:
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        f"PRODID:-//{_ics_text(site_name())}//Official Deadlines//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        f"X-WR-CALNAME:{_ics_text(site_name())} deadlines",
    ]
    for item in items:
        lines.extend(_event(item))
    lines.append("END:VCALENDAR")
    folded: list[str] = []
    for line in lines:
        folded.extend(_fold(line))
    text = "\r\n".join(folded) + "\r\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return text


def _item(record: dict, record_id: str, kind: str, day: str, source_name: str, label: str) -> dict:
    title = str(record.get("title") or "Federal Register document")
    suffix = "comment-due" if kind == "comment_due" else "effective"
    item = {
        "id": f"{record_id}-{suffix}",
        "recordId": record_id,
        "kind": kind,
        "date": day,
        "dateSource": source_name,
        "official": True,
        "title": f"{label}: {title}",
        "url": record["url"],
        "source": record.get("source") or "Federal Register",
        "documentType": record.get("documentType"),
        "agencies": list(record.get("agencies") or []),
        "agencyTags": list(record.get("agencyTags") or []),
    }
    link = regulations_gov_link(record.get("regulationsGovUrl"))
    if link:
        item["regulationsGovUrl"] = link
    return item


def _register_source(now: str) -> dict[str, str]:
    for source in load_registry()["sources"]:
        if source["id"] == "federal-register":
            return {
                "id": source["id"],
                "name": source["name"],
                "attribution": source["attribution"],
                "termsUrl": source["termsUrl"],
                "asOf": now,
            }
    raise ValueError("federal-register is missing from the registry")


def _event(item: dict[str, Any]) -> list[str]:
    day = str(item["date"]).replace("-", "")
    note = f"Official {item['dateSource']} date from the Federal Register."
    lines = [
        "BEGIN:VEVENT",
        f"UID:{item['id']}@futurewhitehat2024.github.io",
        f"DTSTAMP:{day}T000000Z",
        f"DTSTART;VALUE=DATE:{day}",
        f"SUMMARY:{_escape(str(item['title']))}",
        f"URL:{item['url']}",
        f"CATEGORIES:{item['kind']}",
        f"DESCRIPTION:{_escape(note)}",
        "END:VEVENT",
    ]
    return lines


def _ics_text(value: str) -> str:
    return _escape(value).replace(":", "\\:")


def _escape(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
    )


def _fold(line: str) -> list[str]:
    raw = line.encode("utf-8")
    if len(raw) <= 75:
        return [line]
    parts: list[str] = []
    buf: list[str] = []
    size = 0
    limit = 75
    for char in line:
        encoded = char.encode("utf-8")
        if size + len(encoded) > limit:
            parts.append("".join(buf))
            buf = [" ", char]
            size = 1 + len(encoded)
            limit = 75
        else:
            buf.append(char)
            size += len(encoded)
    if buf:
        parts.append("".join(buf))
    return parts

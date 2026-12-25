"""RSS, JSON Feed, and calendar files for the public federal records."""

import csv
import json
import xml.etree.ElementTree as ET
from datetime import datetime
from email.utils import format_datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from scripts.site_build.deadlines import parse_comment_deadline
from scripts.site_build.policy import absolute_url, brand_name_from_config, load_policy
from scripts.site_build.records import Record, collect_records

_POLICY_PATH = Path(__file__).with_name("source_policy.json")
_LIMIT = 40
_UTC = ZoneInfo("UTC")
_EASTERN = ZoneInfo("America/New_York")


def build_feeds(records: list[Record], policy: dict) -> dict[str, str]:
    newest = _newest_mix(records)
    name = str(policy.get("site_name") or "Site")
    return {
        "actions.xml": _rss(newest, policy, name),
        "actions.json": _json_feed(newest, policy, name),
        "deadlines.ics": _ics(records, policy, name),
    }


def build_feeds_from_repo(root: Path) -> int:
    policy = load_policy(_POLICY_PATH)
    config = (root / "docs" / "js" / "config.js").read_text(encoding="utf-8")
    policy["site_name"] = brand_name_from_config(config)
    federal = json.loads((root / "docs" / "data" / "federal.json").read_text(encoding="utf-8"))
    notices = json.loads(
        (root / "docs" / "data" / "federal-notices.json").read_text(encoding="utf-8")
    )
    records = collect_records(federal, notices, policy)
    name = str(policy.get("site_name") or "Site")
    out_dir = root / "docs" / "widgets" / "feeds"
    out_dir.mkdir(parents=True, exist_ok=True)
    for filename, body in build_feeds(records, policy).items():
        (out_dir / filename).write_text(body, encoding="utf-8")
    (out_dir / "meetings.ics").write_text(_meetings_ics(root, name), encoding="utf-8")
    _write_awards_csv(root)
    briefs = root / "docs" / "briefs" / "feed.xml"
    briefs.parent.mkdir(parents=True, exist_ok=True)
    briefing_rss = build_feeds(records, policy)["actions.xml"].replace(
        f"{name} federal actions",
        f"{name} briefings",
        1,
    )
    briefs.write_text(briefing_rss, encoding="utf-8")
    return len(records)


def _meetings_ics(root: Path, name: str) -> str:
    path = root / "docs" / "data" / "counties.json"
    payload = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"items": []}
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        f"PRODID:-//{_ics_text(name)}//county-meetings//EN",
        "CALSCALE:GREGORIAN",
    ]
    for item in payload.get("items") or []:
        if not isinstance(item, dict):
            continue
        day = str(item.get("date") or "")
        try:
            parsed = datetime.strptime(day, "%Y-%m-%d")
        except ValueError:
            continue
        title = str(item.get("title") or "County meeting")
        url = str(item.get("url") or "")
        source = str(item.get("source") or "County portal")
        lines.extend(
            [
                "BEGIN:VEVENT",
                f"UID:{_ics_text(str(item.get('id') or title))}@counties",
                f"DTSTAMP:{parsed.strftime('%Y%m%dT000000Z')}",
                f"DTSTART;VALUE=DATE:{parsed.strftime('%Y%m%d')}",
                f"SUMMARY:{_ics_text(title)}",
                f"URL:{_ics_text(url)}" if url else "URL:",
                f"DESCRIPTION:{_ics_text(source)}",
                "END:VEVENT",
            ]
        )
    lines.append("END:VCALENDAR")
    return "\r\n".join(_fold(line) for line in lines) + "\r\n"


def _write_awards_csv(root: Path) -> None:
    src = root / "docs" / "data" / "awards.json"
    dest = root / "docs" / "data" / "v1" / "awards.csv"
    dest.parent.mkdir(parents=True, exist_ok=True)
    payload = json.loads(src.read_text(encoding="utf-8")) if src.exists() else {"items": []}
    fields = ["id", "kind", "title", "agency", "place", "amount", "date", "url", "samUrl"]
    with dest.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for item in payload.get("items") or []:
            if isinstance(item, dict):
                writer.writerow({field: item.get(field) or "" for field in fields})


def _rss(records: list[Record], policy: dict, name: str) -> str:
    rss = ET.Element("rss", version="2.0")
    channel = ET.SubElement(rss, "channel")
    ET.SubElement(channel, "title").text = f"{name} federal actions"
    ET.SubElement(channel, "link").text = absolute_url(policy, "index.html")
    ET.SubElement(channel, "description").text = (
        "Newest bills, votes, executive orders, and Federal Register documents."
    )
    for record in records:
        item = ET.SubElement(channel, "item")
        ET.SubElement(item, "title").text = record.title
        ET.SubElement(item, "link").text = _record_url(policy, record)
        ET.SubElement(item, "guid", isPermaLink="true").text = _record_url(policy, record)
        ET.SubElement(item, "pubDate").text = _rfc822(record.date)
        ET.SubElement(item, "description").text = _blurb(record)
    body = ET.tostring(rss, encoding="unicode")
    return f'<?xml version="1.0" encoding="utf-8"?>\n{body}\n'


def _json_feed(records: list[Record], policy: dict, name: str) -> str:
    payload = {
        "version": "https://jsonfeed.org/version/1.1",
        "title": f"{name} federal actions",
        "home_page_url": absolute_url(policy, "index.html"),
        "feed_url": absolute_url(policy, "widgets", "feeds", "actions.json"),
        "items": [
            {
                "id": _record_url(policy, record),
                "url": _record_url(policy, record),
                "title": record.title,
                "content_text": _blurb(record),
                "date_published": f"{record.date}T00:00:00Z",
            }
            for record in records
        ],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


def _ics(records: list[Record], policy: dict, name: str) -> str:
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        f"PRODID:-//{_ics_text(name)}//comment-deadlines//EN",
        "CALSCALE:GREGORIAN",
    ]
    for record in records:
        due = parse_comment_deadline(record.summary)
        if due is None or record.kind != "federal_register":
            continue
        if due < datetime.now(_EASTERN).date():
            continue
        stamp = _ics_stamp(record.date)
        description = _blurb(record)
        lines.extend(
            [
                "BEGIN:VEVENT",
                f"UID:{_ics_text(record.id)}@records",
                f"DTSTAMP:{stamp}",
                f"DTSTART;VALUE=DATE:{due.strftime('%Y%m%d')}",
                f"SUMMARY:{_ics_text('Comments due: ' + record.title)}",
                f"URL:{_record_url(policy, record)}",
                f"DESCRIPTION:{_ics_text(description)}",
                "END:VEVENT",
            ]
        )
    lines.append("END:VCALENDAR")
    return "\r\n".join(_fold(line) for line in lines) + "\r\n"


def _newest_mix(records: list[Record]) -> list[Record]:
    """Keep each record kind in the feed, then sort the chosen rows newest first."""
    chosen: list[Record] = []
    for kind in ("bill", "vote", "executive_order", "federal_register"):
        rows = [record for record in records if record.kind == kind]
        rows.sort(key=lambda record: (record.date, record.id), reverse=True)
        chosen.extend(rows[:10])
    chosen.sort(key=lambda record: (record.date, record.id), reverse=True)
    return chosen[:_LIMIT]


def _record_url(policy: dict, record: Record) -> str:
    return absolute_url(policy, "r", record.kind, f"{record.id}.html")


def _blurb(record: Record) -> str:
    parts = [record.source, record.date]
    if record.identifier:
        parts.insert(0, record.identifier)
    text = " · ".join(parts)
    if record.url:
        text = f"{text} Official document: {record.url}"
    if record.summary:
        text = f"{text} {record.summary}"
    return text


def _ics_stamp(day: str) -> str:
    try:
        parsed = datetime.strptime(day, "%Y-%m-%d")
    except ValueError:
        return "19700101T000000Z"
    return parsed.strftime("%Y%m%dT000000Z")


def _rfc822(day: str) -> str:
    try:
        parsed = datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=_UTC)
    except ValueError:
        return day
    return format_datetime(parsed)


def _ics_text(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace("\n", "\\n")
        .replace(",", "\\,")
        .replace(";", "\\;")
    )


def _fold(line: str) -> str:
    raw = line.encode("utf-8")
    if len(raw) <= 75:
        return line
    parts: list[str] = []
    buf: list[str] = []
    size = 0
    for char in line:
        encoded = char.encode("utf-8")
        if size + len(encoded) > 75:
            parts.append("".join(buf))
            buf = [" ", char]
            size = 1 + len(encoded)
        else:
            buf.append(char)
            size += len(encoded)
    if buf:
        parts.append("".join(buf))
    return "\r\n".join(parts)

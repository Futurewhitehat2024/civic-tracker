"""Slim JSON for the embeddable votes, rules, and deadline widgets."""

import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from scripts.site_build.deadlines import parse_comment_deadline
from scripts.site_build.policy import load_policy
from scripts.site_build.records import Record, collect_records

_POLICY_PATH = Path(__file__).with_name("source_policy.json")
_LIMIT = 8
_EASTERN = ZoneInfo("America/New_York")


def build_widget_data(
    records: list[Record], close_dates: dict[str, str] | None = None
) -> dict[str, dict]:
    as_of = max((record.as_of for record in records), default=None)
    votes = [_item(record) for record in _latest_votes(records)]
    rules = [
        _item(record)
        for record in _newest(records)
        if record.document_type == "Rule"
    ][:_LIMIT]
    deadlines = _deadlines(records, close_dates or {})
    return {
        "votes": {"asOf": as_of, "items": votes},
        "rules": {"asOf": as_of, "items": rules},
        "deadlines": {"asOf": as_of, "items": deadlines},
    }


def build_widgets_from_repo(root: Path) -> dict[str, int]:
    policy = load_policy(_POLICY_PATH)
    federal = json.loads((root / "docs" / "data" / "federal.json").read_text(encoding="utf-8"))
    notices_path = root / "docs" / "data" / "federal-notices.json"
    notices = json.loads(notices_path.read_text(encoding="utf-8"))
    records = collect_records(federal, notices, policy)
    payloads = build_widget_data(records, _close_dates(federal, notices))
    out_dir = root / "docs" / "widgets" / "data"
    out_dir.mkdir(parents=True, exist_ok=True)
    counts = {}
    for name, payload in payloads.items():
        path = out_dir / f"{name}.json"
        path.write_text(
            json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )
        counts[name] = len(payload["items"])
    return counts


def _close_dates(*feeds: dict) -> dict[str, str]:
    found: dict[str, str] = {}
    for feed in feeds:
        items = feed.get("items") if isinstance(feed.get("items"), list) else []
        for item in items:
            if not isinstance(item, dict):
                continue
            record_id = item.get("id")
            close = item.get("commentsCloseOn")
            if isinstance(record_id, str) and isinstance(close, str) and close:
                found[record_id] = close
    return found


def _latest_votes(records: list[Record]) -> list[Record]:
    """Keep both chambers when the newest day has votes from each."""
    chosen: list[Record] = []
    for chamber in ("house", "senate"):
        rows = [
            record
            for record in records
            if record.kind == "vote" and _vote_chamber(record) == chamber
        ]
        rows.sort(key=lambda record: (record.date, record.id), reverse=True)
        chosen.extend(rows[: _LIMIT // 2])
    chosen.sort(key=lambda record: (record.date, record.id), reverse=True)
    return chosen


def _vote_chamber(record: Record) -> str:
    if record.chamber in {"house", "senate"}:
        return record.chamber
    if record.id.startswith("house-"):
        return "house"
    if record.id.startswith("senate-"):
        return "senate"
    return ""


def _newest(records: list[Record], kind: str | None = None) -> list[Record]:
    chosen = [record for record in records if kind is None or record.kind == kind]
    return sorted(chosen, key=lambda record: (record.date, record.id), reverse=True)


def _item(record: Record) -> dict:
    return {
        "title": record.title,
        "date": record.date,
        "identifier": record.identifier,
        "source": record.source,
        "href": f"../r/{record.kind}/{record.id}.html",
        "url": record.url,
    }


def _deadlines(records: list[Record], close_dates: dict[str, str]) -> list[dict]:
    found = []
    today = datetime.now(_EASTERN).date()
    for record in records:
        if record.kind != "federal_register":
            continue
        due = _official_close(close_dates.get(record.id))
        if due is None:
            due = parse_comment_deadline(record.summary)
        if due is None or due < today:
            continue
        item = _item(record)
        item["due"] = due.isoformat()
        found.append(item)
    found.sort(key=lambda item: (item["due"], item["date"]))
    return found[:20]


def _official_close(value: str | None):
    if not value:
        return None
    try:
        return datetime.strptime(value[:10], "%Y-%m-%d").date()
    except ValueError:
        return None

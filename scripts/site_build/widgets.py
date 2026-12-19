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


def build_widget_data(records: list[Record]) -> dict[str, dict]:
    as_of = max((record.as_of for record in records), default=None)
    votes = [_item(record) for record in _newest(records, kind="vote")[:_LIMIT]]
    rules = [
        _item(record)
        for record in _newest(records)
        if record.document_type == "Rule"
    ][:_LIMIT]
    deadlines = _deadlines(records)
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
    payloads = build_widget_data(records)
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


def _deadlines(records: list[Record]) -> list[dict]:
    found = []
    for record in records:
        if record.kind != "federal_register":
            continue
        due = parse_comment_deadline(record.summary)
        if due is None or due < datetime.now(_EASTERN).date():
            continue
        item = _item(record)
        item["due"] = due.isoformat()
        found.append(item)
    found.sort(key=lambda item: (item["due"], item["date"]))
    return found[:20]

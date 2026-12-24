"""Fixed-template story pages from the public federal feeds."""

import html
import json
from collections import Counter
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from scripts.site_build.policy import absolute_url, brand_name_from_config, load_policy
from scripts.site_build.records import Record, _document, _og_tags, collect_records

_POLICY_PATH = Path(__file__).with_name("source_policy.json")
_CHAMBERS = {"house": "House", "senate": "Senate"}
_EASTERN = ZoneInfo("America/New_York")


def build_story_pages(
    records: list[Record], policy: dict, close_dates: dict[str, str] | None = None
) -> dict[str, str]:
    as_of = max((record.as_of for record in records), default="")
    pages = {
        "floor-votes.html": _votes(records, policy, as_of),
        "bills.html": _bills(records, policy, as_of),
        "deadlines.html": _deadlines(records, policy, as_of, close_dates or {}),
    }
    pages["index.html"] = _index(policy, as_of)
    return pages


def build_stories_from_repo(root: Path) -> int:
    policy = load_policy(_POLICY_PATH)
    config = (root / "docs" / "js" / "config.js").read_text(encoding="utf-8")
    policy["site_name"] = brand_name_from_config(config)
    federal = json.loads((root / "docs" / "data" / "federal.json").read_text(encoding="utf-8"))
    notices = json.loads(
        (root / "docs" / "data" / "federal-notices.json").read_text(encoding="utf-8")
    )
    records = collect_records(federal, notices, policy)
    out_dir = root / "docs" / "r" / "stories"
    out_dir.mkdir(parents=True, exist_ok=True)
    close_dates = _close_dates(root)
    for name, page in build_story_pages(records, policy, close_dates).items():
        (out_dir / name).write_text(page, encoding="utf-8")
    return len(records)


def _index(policy: dict, as_of: str) -> str:
    body = "\n".join(
        (
            "<p class=\"lead\">These pages count records in the public federal feed. "
            "They do not rate members, parties, or bills.</p>",
            f"<p class=\"note\">As of <time datetime=\"{html.escape(as_of)}\">"
            f"{html.escape(as_of)}</time>.</p>",
            "<ul class=\"link-list\">",
            "<li><a href=\"floor-votes.html\">Floor votes</a> — how many roll calls "
            "are in this snapshot, by chamber.</li>",
            "<li><a href=\"bills.html\">Bills</a> — how many bills are in this snapshot, "
            "by chamber.</li>",
            "<li><a href=\"deadlines.html\">Comment deadlines</a> — official close "
            "dates for public comments.</li>",
            "</ul>",
            _template_note(),
        )
    )
    return _page(policy, "Record stories", "Record stories", body, "index.html")


def _votes(records: list[Record], policy: dict, as_of: str) -> str:
    votes = [record for record in records if record.kind == "vote"]
    counts = Counter(_CHAMBERS.get(record.chamber or "", "Other") for record in votes)
    newest = sorted(votes, key=lambda record: (record.date, record.id), reverse=True)[:10]
    sources = sorted({record.source for record in votes})
    body = "\n".join(
        (
            _as_of(as_of),
            (
                '<section class="card"><p>'
                f"{_count_sentence(counts, 'roll-call vote')} in this snapshot."
                "</p></section>"
            ),
            f"<p>Sources: {html.escape(', '.join(sources) or 'none')}.</p>",
            "<h2>Newest roll calls</h2>",
            _record_list(newest),
            _template_note(),
        )
    )
    return _page(policy, "Floor votes", "Floor votes in this snapshot", body, "floor-votes.html")


def _bills(records: list[Record], policy: dict, as_of: str) -> str:
    bills = [record for record in records if record.kind == "bill"]
    counts = Counter(_CHAMBERS.get(record.chamber or "", "Other") for record in bills)
    newest = sorted(bills, key=lambda record: (record.date, record.id), reverse=True)[:10]
    body = "\n".join(
        (
            _as_of(as_of),
            (
                '<section class="card"><p>'
                f"{_count_sentence(counts, 'bill')} in this snapshot."
                "</p></section>"
            ),
            "<p>Source: Congress.gov.</p>",
            "<h2>Newest bills</h2>",
            _record_list(newest),
            _template_note(),
        )
    )
    return _page(policy, "Bills", "Bills in this snapshot", body, "bills.html")


def _deadlines(
    records: list[Record], policy: dict, as_of: str, close_dates: dict[str, str]
) -> str:
    rows = []
    today = datetime.now(_EASTERN).date().isoformat()
    for record in records:
        due = close_dates.get(record.id) if record.kind == "federal_register" else None
        if due and due >= today:
            rows.append((due, record))
    rows.sort(key=lambda pair: (pair[0], pair[1].id))
    items = []
    for due, record in rows:
        items.append(
            "<li>"
            f"<time datetime=\"{html.escape(due)}\">{html.escape(due)}</time> — "
            f"<a href=\"../{html.escape(record.kind)}/{html.escape(record.id)}.html\">"
            f"{html.escape(record.title)}</a> — {html.escape(record.source)}"
            "</li>"
        )
    listed = "\n".join(items) or "<li>No stated comment deadline is in this snapshot.</li>"
    body = "\n".join(
        (
            _as_of(as_of),
            "<p>A date is listed only when the feed has an official comment close date. "
            "Effective dates are not treated as comment deadlines.</p>",
            "<ul class=\"link-list\">",
            listed,
            "</ul>",
            "<p>Source: Federal Register.</p>",
            _template_note(),
        )
    )
    filename = "deadlines.html"
    return _page(policy, "Comment deadlines", "Comment deadlines in this snapshot", body, filename)


def _record_list(records: list[Record]) -> str:
    if not records:
        return "<p>No records in this snapshot.</p>"
    rows = []
    for record in records:
        rows.append(
            "<li>"
            f"<a href=\"../{html.escape(record.kind)}/{html.escape(record.id)}.html\">"
            f"{html.escape(record.title)}</a> — {html.escape(record.date)} — "
            f"{html.escape(record.source)}"
            "</li>"
        )
    return "<ul class=\"link-list\">\n" + "\n".join(rows) + "\n</ul>"


def _count_sentence(counts: Counter, noun: str) -> str:
    parts = []
    for label in ("House", "Senate", "Other"):
        count = counts.get(label, 0)
        if not count:
            continue
        word = noun if count == 1 else f"{noun}s"
        parts.append(f"{count:,} {label} {word}")
    if not parts:
        return f"No {noun}s are"
    return ", ".join(parts) + (" are" if sum(counts.values()) != 1 else " is")


def _as_of(as_of: str) -> str:
    safe = html.escape(as_of)
    return f"<p class=\"note\">As of <time datetime=\"{safe}\">{safe}</time>.</p>"


def _template_note() -> str:
    return (
        "<p class=\"note\">This page is assembled from official record fields by a "
        "fixed template. It is not a prediction, and it is not legal or financial advice. "
        "The linked official document is the record.</p>"
    )


def _page(policy: dict, title: str, heading: str, body: str, filename: str) -> str:
    return _document(
        policy,
        depth=2,
        rel=f"r/stories/{filename}",
        page_title=title,
        heading=html.escape(heading),
        description=title,
        canonical=absolute_url(policy, "r", "stories", filename),
        extra_head=_og_tags(
            title,
            title,
            absolute_url(policy, "r", "stories", filename),
            absolute_url(policy, "r", "og-card.png"),
        ),
        body=body,
    )


def _close_dates(root: Path) -> dict[str, str]:
    path = root / "docs" / "data" / "deadlines.json"
    if not path.is_file():
        return {}
    payload = json.loads(path.read_text(encoding="utf-8"))
    items = payload.get("items") if isinstance(payload, dict) else []
    found: dict[str, str] = {}
    if not isinstance(items, list):
        return found
    for item in items:
        if not isinstance(item, dict) or item.get("kind") != "comment_due":
            continue
        record_id = item.get("recordId")
        day = item.get("date")
        if isinstance(record_id, str) and isinstance(day, str):
            found[record_id] = day[:10]
    return found

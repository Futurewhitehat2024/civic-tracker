"""Topic pages, world-context cards, and the monthly report archive.

Topic pages are general information. They are not a determination that a
rule applies to any reader. The monthly archive stays empty until Intel
writes a report. Reports cannot carry a buy or sell call.
"""

from __future__ import annotations

import re

from intel_import import SCHEMA_VERSION

FRAMING = (
    "General information from official records and labeled analysis. "
    "This is not a determination that a rule applies to you, and it is not "
    "legal or financial advice."
)
_ADVICE = re.compile(r"\b(buy|sell|short this|price target)\b", re.IGNORECASE)

_TOPICS = (
    (
        "tariffs-sanctions",
        "Tariffs, sanctions, and trade orders",
        re.compile(r"tariff|sanction|entity list|section 301|export control", re.IGNORECASE),
    ),
    (
        "permitting",
        "Permitting",
        re.compile(r"H\.R\. 2347|permitting", re.IGNORECASE),
    ),
    (
        "appropriations",
        "Appropriations and funding",
        re.compile(
            r"appropriat|continuing resolution|\bCR\b|shutdown|funding deadline",
            re.IGNORECASE,
        ),
    ),
)


def topic_pages(briefs: list[dict], digests: list[dict], trade: dict, bills: dict) -> dict:
    topics = []
    for topic_id, title, pattern in _TOPICS:
        entries = _entries(pattern, briefs, digests, trade, bills, topic_id)
        topics.append(
            {
                "id": topic_id,
                "title": title,
                "framing": FRAMING,
                "entries": entries,
            }
        )
    return {"schema_version": SCHEMA_VERSION, "topics": topics}


def world_context(briefs: list[dict]) -> dict:
    cards = []
    for brief in briefs:
        for section in brief.get("sections") or []:
            if section.get("label") != "context":
                continue
            blocks = re.split(r"(?m)(?=\*\*T\d+)", section["body"])
            blocks = [block.strip() for block in blocks if block.strip()]
            if not blocks:
                blocks = [section["body"]]
            for index, block in enumerate(blocks, start=1):
                title = _card_title(block)
                cards.append(
                    {
                        "id": f"{brief['id']}-t{index}",
                        "brief_id": brief["id"],
                        "as_of": brief.get("as_of") or "",
                        "title": title,
                        "label": "context",
                        "body": block,
                        "disclaimer": "Context, not an official U.S. government record.",
                    }
                )
    return {"schema_version": SCHEMA_VERSION, "cards": cards}


def monthly_reports(reports: list[dict] | None = None) -> dict:
    cleaned = []
    for report in reports or []:
        blob = f"{report.get('title', '')}\n{report.get('body', '')}"
        if _ADVICE.search(blob):
            raise ValueError("a monthly report cannot make a buy or sell call")
        cleaned.append(report)
    return {"schema_version": SCHEMA_VERSION, "reports": cleaned}


def _entries(
    pattern: re.Pattern[str],
    briefs: list[dict],
    digests: list[dict],
    trade: dict,
    bills: dict,
    topic_id: str,
) -> list[dict]:
    entries: list[dict] = []
    if topic_id == "tariffs-sanctions":
        for item in (trade.get("items") or [])[:12]:
            entries.append(
                {
                    "label": "fact",
                    "text": item.get("title") or "",
                    "date": item.get("date"),
                    "url": item.get("url"),
                }
            )
    if topic_id == "permitting":
        for bill in bills.get("bills") or []:
            if bill.get("bill") != "H.R. 2347":
                continue
            if bill.get("title"):
                entries.append(
                    {
                        "label": "fact",
                        "text": bill["title"],
                        "date": bill.get("official_date"),
                        "url": bill.get("official_url"),
                    }
                )
            for forecast in bill.get("forecasts") or []:
                entries.append(
                    {
                        "label": "forecast",
                        "text": forecast["claim"],
                        "date": forecast.get("resolve_by"),
                        "url": None,
                    }
                )
    for digest in digests:
        for change in digest.get("changes") or []:
            if pattern.search(change["text"]):
                entries.append(
                    {"label": "fact", "text": change["text"], "date": digest.get("id"), "url": None}
                )
    for brief in briefs:
        for section in brief.get("sections") or []:
            if section.get("label") not in {"fact", "forecast"}:
                continue
            for line in section["body"].splitlines():
                prose = line.lstrip("- ").strip()
                if prose and pattern.search(prose):
                    entries.append(
                        {
                            "label": section["label"],
                            "text": prose,
                            "date": brief.get("id"),
                            "url": None,
                        }
                    )
    return _unique(entries)


def _unique(entries: list[dict]) -> list[dict]:
    seen: set[str] = set()
    kept = []
    for entry in entries:
        key = entry["text"]
        if not key or key in seen:
            continue
        seen.add(key)
        kept.append(entry)
    return kept


def _card_title(block: str) -> str:
    match = re.match(r"\*\*T\d+:\s*(.+?)\*\*", block)
    if match:
        return match.group(1).strip()
    line = block.splitlines()[0].strip("* ").strip()
    return line[:140] or "Context"

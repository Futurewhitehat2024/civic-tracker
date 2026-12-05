"""Auditor lessons and the daily accuracy notes."""

from __future__ import annotations

import re
from pathlib import Path

from intel_import import SCHEMA_VERSION
from intel_import.redact import redact_text


def parse_lessons(text: str) -> dict:
    as_of = ""
    for line in text.splitlines():
        if "As of" in line:
            as_of = line.strip("# ").strip()
            break
    chunks = re.split(r"(?m)(?=^\d+\. \*\*)", text)
    items = []
    for chunk in chunks:
        match = re.match(r"^(\d+)\. \*\*(.+?)\*\*(.*)\Z", chunk.strip(), re.DOTALL)
        if match is None:
            continue
        body = redact_text(match.group(3).strip())
        title = redact_text(match.group(2).strip())
        if not title:
            continue
        items.append(
            {
                "number": int(match.group(1)),
                "title": title,
                "body": body,
                "label": "inference",
            }
        )
    if not items:
        raise ValueError("lessons file produced no items")
    return {
        "schema_version": SCHEMA_VERSION,
        "as_of": as_of,
        "label": "inference",
        "items": items,
    }


def parse_daily_note(text: str, note_id: str) -> dict:
    body = redact_text(text)
    # Drop the internal script path line if redaction left a stub.
    lines = [line for line in body.splitlines() if not line.startswith("Run about")]
    return {
        "id": note_id,
        "label": "auditor",
        "body": "\n".join(lines).strip(),
    }


def parse_daily_file(path: Path) -> dict:
    match = re.search(r"(\d{4}-\d{2}-\d{2})", path.name)
    if match is None:
        raise ValueError(f"daily note has no date: {path.name}")
    return parse_daily_note(path.read_text(encoding="utf-8"), match.group(1))


def accuracy_document(lessons: dict, daily: list[dict]) -> dict:
    return {
        "schema_version": SCHEMA_VERSION,
        "as_of": lessons["as_of"],
        "lesson_count": len(lessons["items"]),
        "daily": daily,
    }

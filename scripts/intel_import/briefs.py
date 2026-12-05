"""Turn an Intel morning brief into the public brief document.

Section 7 ("moves and ideas") is investment direction and is never imported.
"""

from __future__ import annotations

import re
from pathlib import Path

from intel_import import SCHEMA_VERSION
from intel_import.redact import redact_text

_ACCURACY_CLAIM = re.compile(
    r"mean brier|official brier|hit rate|track record|how we did|"
    r"\bscorecard\b|self-grade",
    re.IGNORECASE,
)

AI_LABEL = (
    "Imported Intel writing. Automated drafting may be part of that pipeline. "
    "This is not an official government record, and it is not legal or financial advice."
)

_ID = re.compile(r"\b(?:F|CTD)-\d{2,4}(?:-\d{2}-\d{2}-\d+)?\b")


def parse_brief(text: str, brief_id: str) -> dict:
    title = ""
    as_of = ""
    for line in text.splitlines():
        if line.startswith("# ") and not title:
            title = line[2:].strip()
        if line.startswith("**As of") and not as_of:
            match = re.search(r"As of [^*]+", line)
            as_of = match.group(0).strip(" .") + "." if match else "As of unknown."
    sections = []
    for heading, body in _sections(text):
        label = _label(heading)
        if label is None:
            continue
        cleaned = _without_accuracy_claims(redact_text(body))
        if label == "forecast":
            cleaned = _without_accuracy_claims(redact_text(_drop_market_column(cleaned)))
        if not cleaned:
            continue
        section = {"heading": _public_heading(label), "label": label, "body": cleaned}
        related = _ids(cleaned)
        if related:
            section["related_ids"] = related
        sections.append(section)
    if not sections:
        raise ValueError(f"{brief_id} produced no public sections")
    edition = "weekly" if re.search(r"\bweekly\b", title, re.IGNORECASE) else "daily"
    return {
        "schema_version": SCHEMA_VERSION,
        "id": brief_id,
        "edition": edition,
        "title": title,
        "as_of": as_of,
        "ai_label": AI_LABEL,
        "sections": sections,
    }


def parse_brief_file(path: Path) -> dict:
    match = re.search(r"(\d{4}-\d{2}-\d{2})", path.name)
    if match is None:
        raise ValueError(f"brief file name has no date: {path.name}")
    return parse_brief(path.read_text(encoding="utf-8"), match.group(1))


def brief_index(briefs: list[dict]) -> dict:
    items = [
        {
            "id": brief["id"],
            "edition": brief["edition"],
            "title": brief["title"],
            "as_of": brief["as_of"],
        }
        for brief in sorted(briefs, key=lambda item: item["id"], reverse=True)
    ]
    return {"schema_version": SCHEMA_VERSION, "items": items}


def _without_accuracy_claims(text: str) -> str:
    kept: list[str] = []
    for line in text.splitlines():
        if not _ACCURACY_CLAIM.search(line):
            kept.append(line)
            continue
        sentences = re.split(r"(?<=[.!?])\s+", line.strip())
        safe = [part for part in sentences if part and not _ACCURACY_CLAIM.search(part)]
        if safe:
            kept.append(" ".join(safe))
    return "\n".join(kept).strip()


def _sections(text: str) -> list[tuple[str, str]]:
    parts = re.split(r"(?m)^## ", text)
    found = []
    for part in parts[1:]:
        heading, _, body = part.partition("\n")
        found.append((heading.strip(), body.strip()))
    return found


def _label(heading: str) -> str | None:
    name = heading.lower()
    if "move" in name or "ideas to consider" in name:
        return None
    if "summary" in name:
        return "summary"
    if "inference" in name:
        return "inference"
    if re.search(r"\bfacts?\b", name):
        return "fact"
    if "connect" in name:
        return "context"
    if "prediction" in name:
        return "forecast"
    if "auditor" in name:
        return "auditor"
    if "feed status" in name:
        return "source_status"
    raise ValueError(f"unrecognized brief heading: {heading}")


def _public_heading(label: str) -> str:
    headings = {
        "summary": "Summary",
        "fact": "Facts",
        "inference": "Inferences",
        "context": "Context",
        "forecast": "Forecasts",
        "auditor": "Auditor",
        "source_status": "Feed status",
    }
    try:
        return headings[label]
    except KeyError as exc:
        raise ValueError(f"no public heading for {label}") from exc


def _ids(text: str) -> list[str]:
    found: list[str] = []
    for match in _ID.finditer(text):
        token = match.group(0)
        if token not in found:
            found.append(token)
    return found


def _drop_market_column(text: str) -> str:
    lines = text.splitlines()
    output: list[str] = []
    drop_at: int | None = None
    for line in lines:
        stripped = line.strip()
        if not stripped.startswith("|"):
            drop_at = None
            output.append(line)
            continue
        cells = [cell.strip() for cell in stripped.strip("|").split("|")]
        if drop_at is None and any("market" in cell.lower() for cell in cells):
            drop_at = next(index for index, cell in enumerate(cells) if "market" in cell.lower())
        if drop_at is not None and drop_at < len(cells):
            cells = [cell for index, cell in enumerate(cells) if index != drop_at]
        output.append("| " + " | ".join(cells) + " |")
    return "\n".join(output)

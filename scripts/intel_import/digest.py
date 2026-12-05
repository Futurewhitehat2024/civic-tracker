"""Overnight federal "what changed" notes.

Stock-trade filings and rate tables are omitted. Rate charts belong to another
stream. A quiet or failed feed is reported as that, not as "nothing happened."
"""

from __future__ import annotations

import re
from pathlib import Path

from intel_import import SCHEMA_VERSION
from intel_import.redact import redact_text

_RATES = re.compile(
    r"\b(DGS\d*|PMMS|SOFR|BBB OAS|MORTGAGE|FEDFUNDS|DPRIME|FRED|10-yr|Treasury)\b",
    re.IGNORECASE,
)


def parse_digest(text: str, digest_id: str) -> dict:
    as_of = ""
    for line in text.splitlines():
        if line.startswith("# "):
            match = re.search(r"\(([^)]+)\)", line)
            if match:
                as_of = match.group(1).strip()
            break
    blocks = {heading: body for heading, body in _sections(text)}
    status = _block(blocks, "feed status")
    federal = _block(blocks, "federal.json")
    connections = _block(blocks, "connection")
    changes = _bullets(federal, label="fact")
    inferences = [
        item
        for item in _bullets(connections, label="inference")
        if not _RATES.search(item["text"])
    ]
    return {
        "schema_version": SCHEMA_VERSION,
        "id": digest_id,
        "as_of": as_of,
        "feed_ok": _feed_ok(status),
        "feed_status": status,
        "changes": changes,
        "inferences": inferences,
    }


def parse_digest_file(path: Path) -> dict:
    match = re.search(r"(\d{4}-\d{2}-\d{2})", path.name)
    if match is None:
        raise ValueError(f"data note has no date: {path.name}")
    return parse_digest(path.read_text(encoding="utf-8"), match.group(1))


def _sections(text: str) -> list[tuple[str, str]]:
    parts = re.split(r"(?m)^## ", text)
    found = []
    for part in parts[1:]:
        heading, _, body = part.partition("\n")
        name = heading.strip().lower()
        if name.startswith("trades") or name.startswith("rates"):
            continue
        found.append((heading.strip(), body.strip()))
    return found


def _block(blocks: dict[str, str], needle: str) -> str:
    for heading, body in blocks.items():
        if needle in heading.lower():
            return redact_text(body)
    return ""


def _bullets(text: str, *, label: str) -> list[dict]:
    items = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped.startswith("- "):
            continue
        prose = redact_text(stripped[2:].strip())
        if not prose:
            continue
        items.append({"text": prose, "label": label})
    return items


def _feed_ok(status: str) -> bool:
    lowered = status.lower()
    if "real error" in lowered:
        return False
    if "no feed errors" in lowered or "none errored" in lowered:
        return True
    return "error" not in lowered

"""Strip text that must not appear on a public Intel page."""

from __future__ import annotations

import re

# Prediction-market comparisons stay out (held for legal). So do stock-trade
# filings, investment instructions, private notes, and other businesses.
_DROP = re.compile(
    r"polymarket|kalshi|/workspace/|trades\.json|congressional trade|"
    r"investing chief|preston|rasheed|wellesley|london foster|south cap|"
    r"estmere|stock act|house-ptr|house ptr|senate-efd|efdsearch|"
    r"dip-buying|buy on hold",
    re.IGNORECASE,
)

_PUBLIC_SOURCE = re.compile(r"^(?:F|CTD)-\d{4}-\d{2}-\d{2}-\d+$")
_PAREN = re.compile(r"\s*\([^)]*(?:polymarket|kalshi)[^)]*\)", re.IGNORECASE)


def redact_text(text: str) -> str:
    if not text:
        return ""
    kept: list[str] = []
    for line in text.splitlines():
        cleaned = _clean_line(line)
        if cleaned:
            kept.append(cleaned)
    return "\n".join(kept).strip()


def _clean_line(line: str) -> str:
    without_parens = _PAREN.sub("", line).strip()
    if not _DROP.search(without_parens):
        return without_parens
    sentences = re.split(r"(?<=[.!?])\s+", without_parens)
    safe_sentences = []
    for sentence in sentences:
        parts = [part.strip() for part in sentence.split(";")]
        safe_parts = [part for part in parts if part and not _DROP.search(part)]
        if safe_parts and len(safe_parts) == len([part for part in parts if part]):
            safe_sentences.append(sentence.strip())
        elif safe_parts:
            safe_sentences.append("; ".join(safe_parts))
    return " ".join(safe_sentences).strip()


def contains_blocked(text: str) -> bool:
    return _DROP.search(text or "") is not None


def public_source_id(value: str) -> str | None:
    if _PUBLIC_SOURCE.match(value):
        return value
    if value.startswith("brief:") and contains_blocked(value) is False and "/" not in value:
        return value
    return None

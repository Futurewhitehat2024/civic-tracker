"""Strip text that must not appear on a public Intel page."""

from __future__ import annotations

import re

# Prediction-market comparisons stay out (held for legal). So do stock-trade
# filings, investment instructions, private notes, and other businesses.
_DROP = re.compile(
    r"polymarket|kalshi|prediction market|market check|"
    r"shaded (?:above|below)|no direct market|"
    r"/workspace/|trades\.json|congressional trade|"
    r"investing chief|preston|rasheed|wellesley|london foster|south cap|"
    r"estmere|stock act|house-ptr|house ptr|senate-efd|efdsearch|"
    r"dip-buying|buy on hold",
    re.IGNORECASE,
)

_PUBLIC_SOURCE = re.compile(r"^(?:F|CTD)-\d{4}-\d{2}-\d{2}-\d+$")
_PAREN = re.compile(
    r"\s*\([^)]*(?:polymarket|kalshi|prediction market)[^)]*\)",
    re.IGNORECASE,
)
# Keep these dots inside the sentence so a market aside is not split off
# and published without the venue name.
_ABBREV = ("i.e.", "e.g.", "a.m.", "p.m.", "U.S.", "U.K.")
_DOT = "\u2024"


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
    sentences = _sentences(without_parens)
    safe = [sentence for sentence in sentences if sentence and not _DROP.search(sentence)]
    return " ".join(safe).strip()


def _sentences(text: str) -> list[str]:
    protected = text
    for abbr in _ABBREV:
        protected = protected.replace(abbr, abbr.replace(".", _DOT))
        protected = protected.replace(abbr.upper(), abbr.upper().replace(".", _DOT))
    parts = re.split(r"(?<=[.!?])\s+", protected)
    return [part.replace(_DOT, ".").strip() for part in parts if part.strip()]


def contains_blocked(text: str) -> bool:
    return _DROP.search(text or "") is not None


def public_source_id(value: str) -> str | None:
    if _PUBLIC_SOURCE.match(value):
        return value
    if value.startswith("brief:") and contains_blocked(value) is False and "/" not in value:
        return value
    return None


def public_evidence_url(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    if not value.startswith(("https://", "http://")):
        return None
    if contains_blocked(value):
        return None
    return value

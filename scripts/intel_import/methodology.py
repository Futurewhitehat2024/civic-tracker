"""Forecast-resolution methodology, taken from the Auditor's own rules."""

from __future__ import annotations

from intel_import import SCHEMA_VERSION
from intel_import.redact import redact_text


def methodology_document(*, probability_rule: str, calibration_preamble: str) -> dict:
    paragraphs = []
    rule = redact_text(probability_rule)
    if rule:
        paragraphs.append({"label": "fact", "text": rule})
    for line in calibration_preamble.splitlines():
        cleaned = redact_text(line.strip(" *-"))
        if not cleaned or cleaned.startswith("#"):
            continue
        if "Grading rules" in cleaned or "first saved" in cleaned or "Brier" in cleaned:
            paragraphs.append({"label": "fact", "text": cleaned})
    paragraphs.append(
        {
            "label": "fact",
            "text": (
                "Misses stay in the ledger. A void or open item is not given a Brier score. "
                "The displayed category mean uses half-up rounding to four decimal places."
            ),
        }
    )
    return {
        "schema_version": SCHEMA_VERSION,
        "title": "How a forecast is scored",
        "paragraphs": paragraphs,
    }

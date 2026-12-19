"""Build the public forecast ledger from the Auditor's ledger.json."""

from __future__ import annotations

import re

from intel_import import SCHEMA_VERSION
from intel_import.identifiers import bill_numbers
from intel_import.redact import public_evidence_url, public_source_id, redact_text


def public_ledger(raw: dict) -> dict:
    items = [_public_item(item) for item in raw["items"]]
    rule = redact_text(str(raw.get("probability_rule") or ""))
    return {
        "schema_version": SCHEMA_VERSION,
        "published": True,
        "as_of": _as_of(raw),
        "auditor": raw.get("auditor") or "Forecast Auditor",
        "probability_rule": rule,
        "timezone": "America/New_York",
        "official_probability": "first_saved",
        "official_grade": "auditor",
        "items": items,
    }


def _as_of(raw: dict) -> str:
    built = str(raw.get("built") or "")
    dates = re.findall(r"\d{4}-\d{2}-\d{2}", built)
    if not dates:
        raise ValueError("ledger built field has no date")
    return dates[-1]


def _public_item(item: dict) -> dict:
    claim = redact_text(str(item["claim"]))
    flags = []
    for flag in item.get("flags") or []:
        cleaned = redact_text(str(flag))
        if cleaned:
            flags.append(cleaned)
    public = {
        "audit_id": item["audit_id"],
        "source_ids": _source_ids(item.get("source_ids") or []),
        "claim": claim,
        "category": item["category"],
        "probability": item["probability"],
        "revisions": _revisions(item.get("probability_revisions") or []),
        "made_on": item["made_on"],
        "resolve_by": item["resolve_by"],
        "verdict": item["my_verdict"],
        "resolved_on": item.get("resolved_on"),
        "brier": item.get("brier"),
        "evidence_url": public_evidence_url(item.get("evidence_url")),
        "forecaster_self_grade": item.get("forecaster_self_grade"),
        "disagreement": any(flag.startswith("disagree_with_self_grade") for flag in flags),
        "flags": flags,
        "bill_numbers": bill_numbers(claim),
        "label": "forecast",
    }
    criteria = redact_text(str(item.get("resolution_criteria") or ""))
    if criteria:
        public["resolution_criteria"] = criteria
    direction = item.get("expected_direction")
    if direction in {"YES", "NO"}:
        public["expected_direction"] = direction
    notes = redact_text(str(item.get("notes") or ""))
    if notes:
        public["notes"] = notes
    return public


def _source_ids(values: list) -> list[str]:
    kept: list[str] = []
    for value in values:
        public = public_source_id(str(value))
        if public and public not in kept:
            kept.append(public)
    return kept


def _revisions(values: list) -> list[dict]:
    revisions = []
    for value in values:
        revisions.append({"probability": value["value"], "at": str(value["date"])[:10]})
    return revisions


import json
from pathlib import Path

import pytest
from intel_import.ledger import public_ledger
from intel_import.redact import contains_blocked
from intel_import.validate import SchemaError, validate_named

ROOT = Path(__file__).resolve().parents[1]
STORE = Path("/cursor/stores/bot/govwatcher-intel/audit/ledger.json")
FIXTURE = ROOT / "tests" / "fixtures" / "intel" / "ledger_scores.jsonl"

RAW_ITEM = {
    "audit_id": "A-024",
    "source_ids": [
        "F-2026-11-17-04",
        "/workspace/forecaster/scorecard.json",
    ],
    "claim": (
        "At the December 8-9, 2026 FOMC meeting, the Committee will maintain the target range."
    ),
    "category": "markets/rates",
    "probability": 0.63,
    "probability_revisions": [
        {"value": 0.05, "date": "2026-11-17T11:10-05:00", "source": "reports/2026-11-17.md"}
    ],
    "made_on": "2026-11-17",
    "resolve_by": "2026-12-09",
    "resolution_criteria": "YES if the target range is unchanged at the December meeting.",
    "forecaster_self_grade": "open",
    "my_verdict": "open",
    "resolved_on": None,
    "evidence_url": None,
    "brier": None,
    "flags": ["as_made_first_saved"],
    "notes": "First saved value is 63. A later view the same morning was 5.",
    "expected_direction": "YES",
}


def test_public_ledger_validates_and_keeps_first_saved_probability() -> None:
    document = public_ledger(
        {
            "built": "incremental update 2026-12-04",
            "auditor": "Forecast Auditor",
            "probability_rule": "The first value saved is official.",
            "items": [RAW_ITEM],
        }
    )
    validate_named(document, "ledger")
    item = document["items"][0]
    assert item["probability"] == 0.63
    assert item["revisions"] == [{"probability": 0.05, "at": "2026-11-17"}]
    assert item["source_ids"] == ["F-2026-11-17-04"]
    assert item["label"] == "forecast"
    assert "/workspace/" not in json.dumps(document)


def test_ledger_as_of_uses_the_latest_built_date() -> None:
    document = public_ledger(
        {
            "built": "2026-11-24 (incremental update 2026-12-05 via scripts/update.py)",
            "auditor": "Forecast Auditor",
            "probability_rule": "The first value saved is official.",
            "items": [RAW_ITEM],
        }
    )
    assert document["as_of"] == "2026-12-05"


def test_ledger_as_of_rejects_a_built_field_with_no_date() -> None:
    with pytest.raises(ValueError):
        public_ledger(
            {
                "built": "incremental update",
                "auditor": "Forecast Auditor",
                "probability_rule": "first saved",
                "items": [RAW_ITEM],
            }
        )


def test_market_aside_is_dropped_even_when_the_venue_name_is_split_off() -> None:
    item = dict(RAW_ITEM)
    item["audit_id"] = "A-101"
    item["resolution_criteria"] = (
        "YES if the price is below $50,000. Market check: Polymarket "
        "'BTC above $50,000' 64.45% (i.e. ~35.5% below on that one day); "
        "shaded above it."
    )
    item["evidence_url"] = "https://polymarket.com/event/example"
    item["flags"] = ["as_made_first_saved", "Market check: Kalshi 40%"]
    document = public_ledger(
        {
            "built": "2026-12-04",
            "auditor": "Forecast Auditor",
            "probability_rule": "first saved",
            "items": [item],
        }
    )
    public = document["items"][0]
    assert public["resolution_criteria"] == "YES if the price is below $50,000."
    assert public["evidence_url"] is None
    assert public["flags"] == ["as_made_first_saved"]
    blob = json.dumps(document).lower()
    assert "polymarket" not in blob
    assert "35.5" not in blob
    assert "shaded" not in blob


def test_prediction_market_parenthetical_is_removed_from_the_claim() -> None:
    item = dict(RAW_ITEM)
    item["audit_id"] = "A-047"
    item["claim"] = (
        "The Israel-Iran ceasefire breaks before the end of 2026 "
        '(Polymarket "ceasefire" resolves NO).'
    )
    item["resolution_criteria"] = (
        "Resolves per that Polymarket market; YES if either government announces a strike."
    )
    document = public_ledger(
        {
            "built": "2026-12-04",
            "auditor": "Forecast Auditor",
            "probability_rule": "first saved",
            "items": [item],
        }
    )
    claim = document["items"][0]["claim"]
    assert "Polymarket" not in claim
    assert "ceasefire breaks" in claim
    assert contains_blocked(json.dumps(document)) is False


def test_schema_rejects_a_filesystem_source_id() -> None:
    document = public_ledger(
        {
            "built": "2026-12-04",
            "auditor": "Forecast Auditor",
            "probability_rule": "first saved",
            "items": [RAW_ITEM],
        }
    )
    document["items"][0]["source_ids"] = ["/workspace/forecaster/scorecard.json"]
    with pytest.raises(SchemaError):
        validate_named(document, "ledger")


def test_schema_rejects_a_revision_written_into_the_scored_slot() -> None:
    document = public_ledger(
        {
            "built": "2026-12-04",
            "auditor": "Forecast Auditor",
            "probability_rule": "first saved",
            "items": [RAW_ITEM],
        }
    )
    document["items"][0]["label"] = "advice"
    with pytest.raises(SchemaError):
        validate_named(document, "ledger")


def test_real_ledger_validates_when_the_sample_is_mounted() -> None:
    if not STORE.is_file():
        pytest.skip("intel sample store is not mounted")
    raw = json.loads(STORE.read_text(encoding="utf-8"))
    document = public_ledger(raw)
    validate_named(document, "ledger")
    assert len(document["items"]) == 112
    blob = json.dumps(document)
    assert contains_blocked(blob) is False
    lowered = blob.lower()
    assert "prediction market" not in lowered
    assert "market check" not in lowered
    assert "shaded above" not in lowered
    assert "shaded below" not in lowered
    assert "A-072" in {item["audit_id"] for item in document["items"]}
    assert document["as_of"] == "2026-12-04"
    disagreed = next(item for item in document["items"] if item["audit_id"] == "A-072")
    assert disagreed["disagreement"] is True
    assert disagreed["verdict"] == "open"


def test_score_fixture_rows_are_real_ledger_fields() -> None:
    rows = [json.loads(line) for line in FIXTURE.read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 112
    if not STORE.is_file():
        pytest.skip("intel sample store is not mounted")
    raw = json.loads(STORE.read_text(encoding="utf-8"))
    by_id = {item["audit_id"]: item for item in raw["items"]}
    for row in rows:
        source = by_id[row["audit_id"]]
        assert row["probability"] == source["probability"]
        assert row["verdict"] == source["my_verdict"]
        assert row["brier"] == source["brier"]
        assert row["claim"] == source["claim"]

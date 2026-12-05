import json
from pathlib import Path

from intel_import.calibrate import brier_score, calibrate, scored_probability
from intel_import.validate import validate_named

FIXTURE = Path(__file__).parent / "fixtures" / "intel" / "ledger_scores.jsonl"
AS_OF = "2026-12-04"


def _rows() -> list[dict]:
    return [json.loads(line) for line in FIXTURE.read_text(encoding="utf-8").splitlines()]


def test_dec4_mean_brier_matches_auditor() -> None:
    report = calibrate(_rows(), as_of=AS_OF)
    validate_named(report, "calibration")
    assert report["tracked"] == 112
    assert report["resolved"] == 33
    assert report["yes"] == 26
    assert report["no"] == 7
    assert report["open"] == 79
    assert report["overdue"] == 0
    assert report["void"] == 0
    assert report["brier_mean"] == 0.2846


def test_category_means_match_auditor_table() -> None:
    report = calibrate(_rows(), as_of=AS_OF)
    by_name = {row["category"]: row for row in report["categories"]}
    assert by_name["policy"] == {
        "category": "policy",
        "resolved": 6,
        "open": 24,
        "brier_mean": 0.1385,
    }
    assert by_name["markets/rates"]["brier_mean"] == 0.3369
    assert by_name["markets/rates"]["resolved"] == 17
    assert by_name["geopolitics"]["brier_mean"] == 0.0625
    assert by_name["tech/AI"]["brier_mean"] == 0.3059
    assert by_name["tech/AI"]["resolved"] == 4
    assert by_name["legal/enforcement"]["brier_mean"] == 0.3714
    assert by_name["other"]["brier_mean"] is None
    assert by_name["other"]["open"] == 3


def test_buckets_match_auditor_table() -> None:
    report = calibrate(_rows(), as_of=AS_OF)
    buckets = {row["bucket"]: row for row in report["buckets"]}
    assert buckets["0-20"]["count"] == 4
    assert buckets["0-20"]["mean_predicted_percent"] == 14.2
    assert buckets["0-20"]["hit_rate"] == 0.75
    assert buckets["20-40"]["count"] == 12
    assert buckets["20-40"]["mean_predicted_percent"] == 30.2
    assert buckets["20-40"]["hit_rate"] == 0.75
    assert buckets["40-60"]["count"] == 5
    assert buckets["40-60"]["mean_predicted_percent"] == 44.0
    assert buckets["40-60"]["hit_rate"] == 0.8
    assert buckets["60-80"]["count"] == 8
    assert buckets["60-80"]["mean_predicted_percent"] == 66.5
    assert buckets["60-80"]["hit_rate"] == 0.75
    assert buckets["80-100"]["count"] == 4
    assert buckets["80-100"]["mean_predicted_percent"] == 86.2
    assert buckets["80-100"]["hit_rate"] == 1.0


def test_revisions_are_not_scored() -> None:
    item = {
        "probability": 0.25,
        "verdict": "NO",
        "revisions": [{"probability": 0.30, "at": "2026-11-22"}],
        "brier": 0.0625,
    }
    score = brier_score(scored_probability(item), "NO")
    assert score is not None
    assert float(score) == 0.0625
    assert item["revisions"][0]["probability"] != item["probability"]

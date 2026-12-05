import json
from pathlib import Path

import pytest
from intel_import.briefs import parse_brief, parse_brief_file
from intel_import.digest import parse_digest_file
from intel_import.lessons import accuracy_document, parse_daily_file, parse_lessons
from intel_import.methodology import methodology_document
from intel_import.redact import contains_blocked
from intel_import.validate import validate_named

STORE = Path("/cursor/stores/bot/govwatcher-intel")

SAMPLE_BRIEF = """# Intel Chief brief: Saturday, December 5, 2026

**As of about 8:00 a.m. ET.** Nothing for Rasheed. Trade ideas are marked route to Investing Chief.

## 1. Summary
- H.R. 2347 is now public law.

## 2. FACTS (sourced)
- A cloture motion was filed on H.R. 2913.
- trades.json is unchanged at 249.
- Polymarket shutdown odds are 21.5%. Text is due this weekend.

## 3. INFERENCES (my reading, not facts)
- A clean continuing resolution is still the safety valve.

## 4. Connect the dots
- F-94: Nvidia files its 10-Q by Dec 9, 70%. Polymarket has 91.5%.

## 5. Predictions (new today; as-made odds)
| ID | Claim | Prob | Deadline | Market check |
|---|---|---|---|---|
| F-94 | Nvidia files its 10-Q by Dec 9 | 70% | Dec 9 | PM 91.5% |

## 6. Auditor (official)
- Official mean Brier: 0.2846 (n=33).

## 7. Moves and ideas to consider (strong verdicts only)
1. Keep any buy on hold. Route to Investing Chief.

## 8. Feed status (plain)
- No feed errored today. house-ptr returned 0.
"""


def test_sample_brief_drops_advice_markets_and_trade_filings() -> None:
    document = parse_brief(SAMPLE_BRIEF, "2026-12-05")
    validate_named(document, "brief")
    blob = json.dumps(document)
    assert contains_blocked(blob) is False
    assert "Moves" not in blob
    assert "Market check" not in blob
    labels = [section["label"] for section in document["sections"]]
    assert labels == [
        "summary",
        "fact",
        "inference",
        "context",
        "forecast",
        "source_status",
    ]
    assert "0.2846" not in blob
    assert "mean brier" not in blob.lower()
    facts = next(section for section in document["sections"] if section["label"] == "fact")
    assert "cloture" in facts["body"]
    assert "trades.json" not in facts["body"]
    assert "Text is due this weekend." in facts["body"]
    forecast = next(section for section in document["sections"] if section["label"] == "forecast")
    assert "70%" in forecast["body"]
    assert "91.5" not in forecast["body"]


def test_real_briefs_digest_and_lessons_when_mounted() -> None:
    if not STORE.is_dir():
        pytest.skip("intel sample store is not mounted")
    briefs = [parse_brief_file(path) for path in sorted((STORE / "briefs").glob("*-brief.md"))]
    assert [brief["id"] for brief in briefs] == ["2026-12-03", "2026-12-04", "2026-12-05"]
    for brief in briefs:
        validate_named(brief, "brief")
        blob = json.dumps(brief)
        assert contains_blocked(blob) is False
        assert "Investing Chief" not in blob
        assert "scorecard" not in blob.lower()
        assert "mean brier" not in blob.lower()
        labels = {section["label"] for section in brief["sections"]}
        assert {"summary", "fact", "forecast", "auditor", "source_status"} <= labels
    index = {
        "schema_version": "1.0.0",
        "items": [
            {
                "id": brief["id"],
                "edition": brief["edition"],
                "title": brief["title"],
                "as_of": brief["as_of"],
            }
            for brief in briefs
        ],
    }
    validate_named(index, "brief_index")
    dec5 = parse_digest_file(STORE / "data" / "data-2026-12-05.md")
    dec4 = parse_digest_file(STORE / "data" / "data-2026-12-04.md")
    validate_named(dec5, "digest")
    validate_named(dec4, "digest")
    assert dec5["feed_ok"] is True
    assert dec4["feed_ok"] is False
    joined = " ".join(item["text"] for item in dec5["changes"])
    assert "H.R. 2347" in joined
    assert "trades.json" not in json.dumps(dec5)
    lessons = parse_lessons((STORE / "audit" / "lessons.md").read_text(encoding="utf-8"))
    validate_named(lessons, "lessons")
    assert len(lessons["items"]) == 8
    assert contains_blocked(json.dumps(lessons)) is False
    daily = [
        parse_daily_file(path)
        for path in sorted((STORE / "audit" / "daily").glob("*.md"))
    ]
    accuracy = accuracy_document(lessons, daily)
    validate_named(accuracy, "accuracy")
    assert contains_blocked(json.dumps(accuracy)) is False
    ledger = json.loads((STORE / "audit" / "ledger.json").read_text(encoding="utf-8"))
    preamble = "\n".join(
        (STORE / "audit" / "calibration.md").read_text(encoding="utf-8").splitlines()[:6]
    )
    method = methodology_document(
        probability_rule=ledger["probability_rule"],
        calibration_preamble=preamble,
    )
    validate_named(method, "methodology")
    assert contains_blocked(json.dumps(method)) is False
    assert "first" in method["paragraphs"][0]["text"].lower()

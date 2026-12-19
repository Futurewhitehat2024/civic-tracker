"""Schema checks for sourced bill records."""

import json
from pathlib import Path

import pytest

from content.civic.publish import build_bill_feed
from content.civic.validate import CivicRecordError, validate_bill

ROOT = Path(__file__).resolve().parents[1]
BILLS = ROOT / "content" / "civic" / "bills"


def _bill(**overrides) -> dict:
    record = {
        "id": "us-119-hr1",
        "title": {
            "text": "Example Act",
            "source_url": "https://www.congress.gov/bill/119th-congress/house-bill/1",
        },
        "plain_summary": {
            "text": "Congress.gov shows this title.",
            "source_url": "https://www.congress.gov/bill/119th-congress/house-bill/1",
        },
        "who_affected": [
            {
                "text": "The official title does not name a person.",
                "source_url": "https://www.congress.gov/bill/119th-congress/house-bill/1",
            }
        ],
        "what_changes": [
            {
                "text": "Latest action is introduction.",
                "source_url": "https://www.congress.gov/bill/119th-congress/house-bill/1",
            }
        ],
        "fiscal": None,
        "impact_tags": [],
        "status_timeline": [
            {
                "date": "2026-01-03",
                "event": "Introduced.",
                "source_url": "https://www.congress.gov/bill/119th-congress/house-bill/1",
            }
        ],
        "votes": [],
        "sponsors": [
            {
                "name": "Example Sponsor",
                "source_url": "https://www.congress.gov/bill/119th-congress/house-bill/1",
            }
        ],
        "sources": [
            {
                "label": "Congress.gov",
                "url": "https://www.congress.gov/bill/119th-congress/house-bill/1",
                "retrieved": "2026-12-05",
            }
        ],
    }
    record.update(overrides)
    return record


def test_rejects_bill_without_a_source_url():
    record = _bill()
    record["sources"] = []
    with pytest.raises(CivicRecordError, match="source"):
        validate_bill(record)


def test_rejects_unknown_impact_tag():
    with pytest.raises(CivicRecordError, match="impact_tags"):
        validate_bill(_bill(impact_tags=["endorsed"]))
    for tag in ("taxes", "insurance", "real_estate", "lending", "small_business", "rights"):
        assert validate_bill(_bill(impact_tags=[tag]))["impact_tags"] == [tag]


def test_rejects_unsourced_claim_and_bad_url():
    record = _bill()
    record["what_changes"] = [{"text": "Raises a rate.", "source_url": "javascript:alert(1)"}]
    with pytest.raises(CivicRecordError, match="source_url"):
        validate_bill(record)
    record = _bill()
    record["what_changes"] = [{"text": "Raises a rate."}]
    with pytest.raises(CivicRecordError, match="source_url"):
        validate_bill(record)
    record = _bill()
    record["status_timeline"] = [{"date": "2026-01-03", "event": "Introduced."}]
    with pytest.raises(CivicRecordError, match="source_url"):
        validate_bill(record)
    record = _bill()
    record["title"] = "Example Act"
    with pytest.raises(CivicRecordError, match="title"):
        validate_bill(record)
    record = _bill()
    record["plain_summary"] = {
        "text": "We endorse this bill.",
        "source_url": "https://www.congress.gov/bill/119th-congress/house-bill/1",
    }
    with pytest.raises(CivicRecordError, match="endorse"):
        validate_bill(record)


def test_id_must_match_jurisdiction_session_and_number():
    validated = validate_bill(_bill())
    assert validated["jurisdiction"] == "us"
    assert validated["session"] == "119"
    assert validated["number"] == "hr1"
    with pytest.raises(CivicRecordError, match="id"):
        validate_bill(_bill(id="not-a-bill-id"))


def test_committed_bills_match_the_published_feed():
    paths = sorted(BILLS.glob("*.json"))
    feed = build_bill_feed(BILLS)
    assert [item["id"] for item in feed["items"]] == [path.stem for path in paths]
    raw = {path.stem: json.loads(path.read_text(encoding="utf-8")) for path in paths}
    for item in feed["items"]:
        source = raw[item["id"]]
        assert item["title"]["text"] == source["title"]["text"]
        assert item["title"]["source_url"].startswith("https://")
        assert item["plain_summary"]["text"] == source["plain_summary"]["text"]
        assert item["plain_summary"]["source_url"].startswith("https://")
        assert item["sources"]
        assert item["status_timeline"]
        sourced = (
            [item["title"], item["plain_summary"]]
            + item["who_affected"]
            + item["what_changes"]
            + item["status_timeline"]
            + item["votes"]
            + item["sponsors"]
        )
        for row in sourced:
            assert row["source_url"].startswith("https://")
        for source in item["sources"]:
            assert source["url"].startswith("https://")
    by_id = {item["id"]: item for item in feed["items"]}
    assert "fl-2026-sb52" in by_id
    assert by_id["us-119-hr997"]["impact_tags"] == ["taxes"]
    assert by_id["us-119-hr997"]["sponsors"][0]["name"] == "Rep. Randy Feenstra (R-IA-4)"
    assert by_id["us-119-hr997"]["votes"][0]["result"] == "Passed, as amended, 385-0. Roll no. 85."
    assert by_id["us-119-hr8552"]["fiscal"] is None
    assert [vote["result"] for vote in by_id["us-119-hr8552"]["votes"]] == [
        "Passed House by voice vote.",
        "Passed Senate by voice vote.",
    ]
    assert by_id["us-119-hr8552"]["sponsors"][0]["name"] == "Rep. Morgan Luttrell (R-TX-8)"

import json
from pathlib import Path

import pytest
from intel_import.bills import bill_watch
from intel_import.ledger import public_ledger
from intel_import.orders import eo_tracker
from intel_import.topics import monthly_reports, topic_pages, world_context
from intel_import.trade_watch import is_trade_policy, trade_watch
from intel_import.validate import validate_named

ROOT = Path(__file__).resolve().parents[1]
FEDERAL_PATH = ROOT / "docs" / "data" / "federal.json"
STORE = Path("/cursor/stores/bot/govwatcher-intel/audit/ledger.json")

FEDERAL = {
    "updated": "2026-12-04T16:36:24-05:00",
    "items": [
        {
            "id": "bill-2347",
            "kind": "bill",
            "identifier": "H.R. 2347",
            "title": "Bipartisan American Affordability and Jobs Act of 2026",
            "date": "2026-12-03",
            "url": "https://www.congress.gov/bill/119th-congress/house-bill/2347",
            "source": "Congress.gov",
            "summary": "Became Public Law No: 119-155.",
        },
        {
            "id": "vote-close",
            "kind": "vote",
            "identifier": "Roll 1",
            "chamber": "house",
            "title": "On Passage: H R 2347",
            "date": "2026-12-01",
            "url": "https://clerk.house.gov/evs/2026/roll001.xml",
            "source": "House Clerk",
            "summary": "Passed. yeas 210, nays 207, present 0, not voting 1.",
        },
        {
            "id": "vote-cloture",
            "kind": "vote",
            "identifier": "Vote 268",
            "chamber": "senate",
            "title": "Motion to Invoke Cloture Re. H.R. 2347",
            "date": "2026-12-02",
            "url": "https://www.senate.gov/legislative/LIS/roll_call_votes/vote1192/vote_119_2_00268.xml",
            "source": "Senate",
            "summary": "Cloture Motion Agreed to (65-31).",
        },
        {
            "id": "eo-14436",
            "kind": "executive_order",
            "identifier": "EO 14436",
            "title": "Implementing the Lindsey O. Graham Sanctioning Russia and Iran Act of 2026",
            "date": "2026-10-21",
            "url": "https://www.federalregister.gov/documents/2026/10/21/2026-21599/example",
            "source": "Federal Register",
            "summary": None,
        },
        {
            "id": "fr-entity",
            "kind": "federal_register",
            "identifier": "2026-23999",
            "title": "Additions to the Entity List",
            "date": "2026-11-25",
            "url": "https://www.federalregister.gov/documents/2026/11/25/2026-23999/additions-to-the-entity-list",
            "source": "Federal Register",
            "summary": None,
        },
        {
            "id": "fr-onion",
            "kind": "federal_register",
            "identifier": "2026-24606",
            "title": "Onions Grown in South Texas; Temporary Suspension of Continuance Referendum",
            "date": "2026-12-04",
            "url": "https://www.federalregister.gov/documents/2026/12/04/2026-24606/onions",
            "source": "Federal Register",
            "summary": None,
        },
    ],
}

LEDGER = {
    "items": [
        {
            "audit_id": "A-022",
            "claim": "H.R. 2347 will become public law on or before January 3, 2027.",
            "probability": 0.58,
            "verdict": "open",
            "resolve_by": "2027-01-03",
            "brier": None,
            "bill_numbers": ["H.R. 2347"],
            "label": "forecast",
        },
        {
            "audit_id": "A-030",
            "claim": "Megaspeed is added to the BIS Entity List on or before December 31, 2026.",
            "probability": 0.38,
            "verdict": "YES",
            "resolve_by": "2026-12-31",
            "brier": 0.3844,
            "bill_numbers": [],
            "label": "forecast",
        },
    ]
}


def test_named_bill_joins_odds_cloture_and_a_close_vote() -> None:
    document = bill_watch(LEDGER, FEDERAL)
    validate_named(document, "bill_watch")
    bill = document["bills"][0]
    assert bill["bill"] == "H.R. 2347"
    assert bill["official_status"] == "Became Public Law No: 119-155."
    assert bill["forecasts"][0]["probability"] == 0.58
    assert bill["forecasts"][0]["label"] == "forecast"
    assert bill["cloture"] is True
    assert bill["close_vote"] is True
    assert document["close_votes"][0]["margin"] == 3
    assert "noncompliance" not in json.dumps(document)


def test_trade_watch_keeps_sanctions_and_drops_unrelated_rows() -> None:
    document = trade_watch(LEDGER, FEDERAL)
    validate_named(document, "trade_watch")
    titles = [item["title"] for item in document["items"]]
    assert "Additions to the Entity List" in titles
    assert all("Onion" not in title for title in titles)
    assert document["forecasts"][0]["audit_id"] == "A-030"
    assert is_trade_policy("World Trade Center Health Program") is False
    assert is_trade_policy("congressional stock trades") is False


def test_eo_gap_is_not_a_compliance_finding() -> None:
    document = eo_tracker(FEDERAL)
    validate_named(document, "eo_tracker")
    order = document["orders"][0]
    assert order["identifier"] == "EO 14436"
    assert order["status"] == "no_later_official_item_found"
    assert order["later_items"] == []
    blob = json.dumps(document)
    assert "noncompliance" not in blob
    assert "not evidence" in document["gap_rule"]


def test_topics_context_and_monthly_archive() -> None:
    briefs = [
        {
            "id": "2026-12-05",
            "as_of": "As of about 8:00 a.m. ET.",
            "sections": [
                {
                    "label": "context",
                    "body": "**T1: A sourced context note**\n- An official record and a forecast.",
                },
                {"label": "fact", "body": "- A cloture motion was filed on the funding bill."},
            ],
        }
    ]
    topics = topic_pages(briefs, [], trade_watch(LEDGER, FEDERAL), bill_watch(LEDGER, FEDERAL))
    validate_named(topics, "topics")
    permitting = next(topic for topic in topics["topics"] if topic["id"] == "permitting")
    assert any(entry["label"] == "forecast" for entry in permitting["entries"])
    assert "applies to you" in permitting["framing"]
    cards = world_context(briefs)
    validate_named(cards, "world_context")
    assert cards["cards"][0]["label"] == "context"
    assert "not an official" in cards["cards"][0]["disclaimer"]
    monthly = monthly_reports()
    validate_named(monthly, "monthly_reports")
    assert monthly["reports"] == []
    with pytest.raises(ValueError):
        monthly_reports(
            [
                {
                    "id": "2026-12",
                    "title": "December",
                    "as_of": "2026-12-05",
                    "body": "Readers should buy the dip.",
                    "label": "summary",
                }
            ]
        )


def test_live_federal_feed_and_ledger_when_present() -> None:
    if not FEDERAL_PATH.is_file():
        pytest.skip("federal feed is missing")
    federal = json.loads(FEDERAL_PATH.read_text(encoding="utf-8"))
    watched = trade_watch({"items": []}, federal)
    titles = " ".join(item["title"] or "" for item in watched["items"])
    assert "Entity List" in titles
    assert "Onion" not in titles
    assert "World Trade Center" not in titles
    assert "Aircraft" not in titles
    orders = eo_tracker(federal)
    validate_named(orders, "eo_tracker")
    assert orders["orders"]
    assert all(order["status"] == "no_later_official_item_found" for order in orders["orders"])
    flags = bill_watch({"items": []}, federal)
    assert flags["close_votes"]
    assert flags["cloture_votes"]
    assert all(vote["margin"] is not None and vote["margin"] <= 15 for vote in flags["close_votes"])
    assert all("cloture" in vote["title"].lower() for vote in flags["cloture_votes"])
    if not STORE.is_file():
        pytest.skip("intel sample store is not mounted")
    ledger = public_ledger(json.loads(STORE.read_text(encoding="utf-8")))
    joined = bill_watch(ledger, federal)
    hr = next(bill for bill in joined["bills"] if bill["bill"] == "H.R. 2347")
    assert "119-155" in (hr["official_status"] or "")
    assert any(item["audit_id"] == "A-022" for item in hr["forecasts"])
    assert hr["cloture"] is True

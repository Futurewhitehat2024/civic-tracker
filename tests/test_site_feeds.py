"""RSS, JSON Feed, and calendar discovery for public federal records."""

import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from scripts.site_build.feeds import build_feeds
from scripts.site_build.policy import load_policy
from scripts.site_build.records import collect_records

ROOT = Path(__file__).resolve().parents[1]
POLICY = load_policy(ROOT / "scripts" / "site_build" / "source_policy.json")
AS_OF = "2026-12-04T16:36:24-05:00"
BANNED = ("coming soon", "beta soon", "launching", "sign up", "subscribe")


def _item(**overrides) -> dict:
    base = {
        "id": "hr-1-119",
        "kind": "bill",
        "title": "Example <Act>",
        "date": "2026-01-15",
        "url": "https://www.congress.gov/bill/119th-congress/house-bill/1",
        "source": "Congress.gov",
        "summary": "A summary.",
        "identifier": "H.R. 1",
        "chamber": "house",
        "documentType": None,
    }
    base.update(overrides)
    return base


def _feed(*items: dict) -> dict:
    return {"updated": AS_OF, "items": list(items)}


def _policy() -> dict:
    policy = json.loads(json.dumps(POLICY))
    policy["site_name"] = "Example Site"
    return policy


def test_feeds_escape_titles_and_skip_trade_rows() -> None:
    records = collect_records(
        _feed(
            _item(),
            _item(
                id="fr-due",
                kind="federal_register",
                title="Proposal",
                date="2026-12-01",
                source="Federal Register",
                documentType="Proposed Rule",
                summary="Submit comments on or before March 2, 2027.",
                url="https://www.federalregister.gov/documents/2026/12/01/fr-due/example",
            ),
            _item(id="trade-1", kind="trade", title="Not a feed", source="House Clerk"),
        ),
        _feed(),
        _policy(),
    )
    feeds = build_feeds(records, _policy())
    root = ET.fromstring(feeds["actions.xml"])
    titles = [item.findtext("title") for item in root.iter("item")]
    assert "Example <Act>" in titles
    assert "Not a feed" not in titles
    assert "Example Site federal actions" in feeds["actions.xml"]
    payload = json.loads(feeds["actions.json"])
    assert payload["version"] == "https://jsonfeed.org/version/1.1"
    assert payload["items"][0]["date_published"].endswith("T00:00:00Z")
    assert payload["title"] == "Example Site federal actions"
    urls = [item["url"] for item in payload["items"]]
    assert "https://govwatcher.pages.dev/r/federal_register/fr-due.html" in urls
    assert any("/r/bill/" in url for url in urls)
    assert "/civic-tracker/" not in payload["items"][0]["url"]
    assert "BEGIN:VEVENT" in feeds["deadlines.ics"]
    for line in feeds["deadlines.ics"].split("\r\n"):
        assert len(line.encode("utf-8")) <= 75
    assert "DTSTART;VALUE=DATE:20270302" in feeds["deadlines.ics"]
    past = collect_records(
        _feed(
            _item(
                id="fr-past",
                kind="federal_register",
                title="Closed proposal",
                date="2026-01-01",
                source="Federal Register",
                documentType="Proposed Rule",
                summary="Comments must be received on or before January 2, 2026.",
                url="https://www.federalregister.gov/documents/2026/01/01/fr-past/example",
            )
        ),
        _feed(),
        _policy(),
    )
    assert "fr-past" not in build_feeds(past, _policy())["deadlines.ics"]
    assert "trade-1" not in feeds["deadlines.ics"]


def test_extended_comment_period_uses_the_later_date() -> None:
    from scripts.site_build.deadlines import parse_comment_deadline

    assert parse_comment_deadline(
        "comments due on or before December 1, 2026. "
        "CBP is extending the comment period to January 15, 2027."
    ).isoformat() == "2027-01-15"
    assert parse_comment_deadline(
        "The extended comment period will now close on February 16, 2027."
    ).isoformat() == "2027-02-16"
    assert parse_comment_deadline(
        "The extended comment period will now end on March 3, 2027."
    ).isoformat() == "2027-03-03"
    assert parse_comment_deadline("The stay will now end on March 3, 2027.") is None
    assert (
        parse_comment_deadline(
            "The comment period has closed. The stay will now end on March 3, 2027."
        )
        is None
    )
    assert parse_comment_deadline(
        "extending the comment period an additional 15 days, "
        "from January 4, 2027 to January 19, 2027."
    ).isoformat() == "2027-01-19"


def test_discovery_page_links_the_three_feeds() -> None:
    page = (ROOT / "docs" / "widgets" / "feeds" / "index.html").read_text(encoding="utf-8")
    page = re.sub(r"<!-- seo:start -->.*?<!-- seo:end -->", "", page, flags=re.DOTALL)
    page = re.sub(r"<title>.*?</title>", "", page, flags=re.DOTALL)
    lowered = page.lower()
    for phrase in BANNED:
        assert phrase not in lowered
    assert 'href="actions.xml"' in page
    assert 'href="actions.json"' in page
    assert 'href="deadlines.ics"' in page
    assert "trades" not in lowered
    assert "GovWatcher" not in page
    assert "Civic Tracker" not in page

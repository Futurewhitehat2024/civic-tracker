"""Embeddable widgets for votes, rules, and comment deadlines."""

import json
import re
from pathlib import Path

from scripts.site_build.deadlines import parse_comment_deadline
from scripts.site_build.policy import load_policy
from scripts.site_build.records import collect_records
from scripts.site_build.widgets import build_widget_data

ROOT = Path(__file__).resolve().parents[1]
POLICY = load_policy(ROOT / "scripts" / "site_build" / "source_policy.json")
AS_OF = "2026-12-04T16:36:24-05:00"
BANNED = ("coming soon", "beta soon", "launching", "sign up", "subscribe", "price")


def _item(**overrides) -> dict:
    base = {
        "id": "fr-1",
        "kind": "federal_register",
        "title": "A proposed rule",
        "date": "2026-12-01",
        "url": "https://www.federalregister.gov/documents/2026/12/01/fr-1/example",
        "source": "Federal Register",
        "summary": None,
        "identifier": "2026-1",
        "chamber": None,
        "documentType": "Proposed Rule",
    }
    base.update(overrides)
    return base


def _feed(*items: dict) -> dict:
    return {"updated": AS_OF, "items": list(items)}


def test_comment_deadline_uses_only_an_explicit_date() -> None:
    extended = (
        "The FDIC is extending the public comment period from January 4, 2027, "
        "to February 3, 2027, to provide more time."
    )
    assert parse_comment_deadline(extended).isoformat() == "2027-02-03"
    due = "The ANPRM was published with comments due on or before December 1, 2026."
    assert parse_comment_deadline(due).isoformat() == "2026-12-01"
    assert parse_comment_deadline("The rule is effective January 1, 2027.") is None
    assert parse_comment_deadline("The order stays in place until modified.") is None
    assert parse_comment_deadline("The agency received a significant adverse comment.") is None
    assert parse_comment_deadline(None) is None


def test_widget_data_skips_trades_and_keeps_sources() -> None:
    records = collect_records(
        _feed(
            _item(
                id="house-vote-2",
                kind="vote",
                title="On Passage",
                date="2026-12-03",
                source="House Clerk",
                identifier="Roll 2",
                url="https://clerk.house.gov/evs/2026/roll2.xml",
                documentType=None,
            ),
            _item(
                id="house-vote-1",
                kind="vote",
                title="Older vote",
                date="2026-11-01",
                source="House Clerk",
                identifier="Roll 1",
                url="https://clerk.house.gov/evs/2026/roll1.xml",
                documentType=None,
            ),
            _item(
                id="fr-rule",
                title="A final rule",
                documentType="Rule",
                date="2026-12-02",
                summary="This rule is effective January 1, 2027.",
            ),
            _item(
                id="fr-due",
                title="A proposal with a deadline",
                summary="Submit comments on or before March 2, 2027.",
            ),
            _item(id="trade-1", kind="trade", title="Not a widget", source="House Clerk"),
        ),
        _feed(),
        POLICY,
    )
    data = build_widget_data(records, {"fr-due": "2027-04-01"})
    assert data["deadlines"]["items"][0]["due"] == "2027-04-01"
    assert build_widget_data(records)["deadlines"]["items"] == []
    assert [item["identifier"] for item in data["votes"]["items"]] == ["Roll 2", "Roll 1"]
    mixed = build_widget_data(
        collect_records(
            _feed(
                _item(
                    id="senate-vote-1",
                    kind="vote",
                    title="Senate vote",
                    date="2026-12-18",
                    source="Senate.gov",
                    identifier="Vote 1",
                    chamber="senate",
                    url="https://www.senate.gov/legislative/LIS/roll_call_votes/vote1192/vote_119_2_00001.xml",
                    documentType=None,
                ),
                _item(
                    id="house-vote-9",
                    kind="vote",
                    title="House vote",
                    date="2026-12-18",
                    source="House Clerk",
                    identifier="Roll 9",
                    chamber="house",
                    url="https://clerk.house.gov/evs/2026/roll9.xml",
                    documentType=None,
                ),
            ),
            _feed(),
            POLICY,
        )
    )
    chambers = {item["href"].rsplit("/", 1)[-1].split("-")[0] for item in mixed["votes"]["items"]}
    assert chambers == {"senate", "house"}
    assert data["rules"]["items"][0]["title"] == "A final rule"
    assert data["rules"]["items"][0]["href"] == "../r/federal_register/fr-rule.html"
    assert data["deadlines"]["items"][0]["due"] == "2027-04-01"
    assert data["deadlines"]["asOf"] == AS_OF
    blob = json.dumps(data)
    assert "trade-1" not in blob
    assert "ticker" not in blob


def test_widget_pages_credit_the_site_and_embed() -> None:
    pages = [
        ROOT / "docs" / "widgets" / name
        for name in ("votes.html", "rules.html", "deadlines.html", "embed.html")
    ]
    for path in pages:
        text = path.read_text(encoding="utf-8")
        text = re.sub(r"<!-- seo:start -->.*?<!-- seo:end -->", "", text, flags=re.DOTALL)
        text = text.lower()
        for phrase in BANNED:
            assert phrase not in text
        assert "trades" not in text
        assert "chrome web store" not in text
    embed = (ROOT / "docs" / "widgets" / "embed.html").read_text(encoding="utf-8")
    assert "style=" not in embed
    assert 'class="embed-frame"' in embed
    assert 'src="votes.html"' in embed
    assert "https://govwatcher.pages.dev/widgets/votes.html" in embed
    assert "/civic-tracker/" not in embed
    assert 'src="rules.html"' in embed
    assert 'src="deadlines.html"' in embed
    votes = (ROOT / "docs" / "widgets" / "votes.html").read_text(encoding="utf-8")
    assert 'href="../index.html"' in votes
    assert "data-credit" in votes
    assert 'target="_top"' in votes
    headers = (ROOT / "docs" / "_headers").read_text(encoding="utf-8")
    assert "/widgets/votes.html" in headers
    assert "/widgets/votes\n" in headers
    assert "this site" in votes
    assert "frame-ancestors *" in headers

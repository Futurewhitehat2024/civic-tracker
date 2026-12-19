"""Record cards, icons, and graphics that are allowed on the public site."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PARTIALS = ROOT / "docs" / "partials"
ICONS = ROOT / "docs" / "assets" / "brand" / "icons"

ICON_TITLES = {
    "vote.svg": "Vote",
    "bill.svg": "Bill",
    "executive-order.svg": "Executive order",
    "rule.svg": "Rule",
    "notice.svg": "Notice",
    "meeting.svg": "Meeting",
    "deadline.svg": "Deadline",
    "map-pin.svg": "Map pin",
}

BANNED = (
    "coming soon",
    "beta soon",
    "launching",
    "sign up",
    "arbitration",
    "accuracy",
    "delayed",
    "byParty",
    "party-split",
)


def _site_name() -> str:
    text = (ROOT / "docs" / "js" / "config.js").read_text(encoding="utf-8")
    found = re.findall(r'name:\s*"([^"]+)"', text)
    assert len(found) == 1 and found[0].strip()
    return found[0]


def _pages() -> list[Path]:
    return sorted(PARTIALS.glob("*.html"))


def test_icon_set_names_each_record_type() -> None:
    for filename, title in ICON_TITLES.items():
        text = (ICONS / filename).read_text(encoding="utf-8")
        assert text.startswith("<svg")
        assert f"<title>{title}</title>" in text
        assert 'stroke="#1c1b19"' in text


def test_record_pages_cite_official_sources() -> None:
    vote = (PARTIALS / "house-vote-2026-339.html").read_text(encoding="utf-8")
    bill = (PARTIALS / "hjres-210-119.html").read_text(encoding="utf-8")
    assert "https://clerk.house.gov/evs/2026/roll339.xml" in vote
    assert "Yea 237" in vote and "Nay 180" in vote and "Not voting 15" in vote
    assert "https://www.congress.gov/bill/119th-congress/house-joint-resolution/210" in bill
    assert "Message on Senate action sent to the House." in bill
    assert "https://clerk.house.gov/evs/2026/roll306.xml" in bill
    assert "216–211" in bill
    senate_vote = (
        "https://www.senate.gov/legislative/LIS/roll_call_votes/"
        "vote1192/vote_119_2_00288.xml"
    )
    assert senate_vote in bill
    assert "51–46" in bill
    assert "Dec 8 2026" in bill
    assert 'data-theme="dark"' in vote
    assert "Not legal, financial, or voting advice." in vote
    assert "Not legal, financial, or voting advice." in bill


def test_unready_graphics_are_not_rendered() -> None:
    explainers = (ROOT / "docs" / "css" / "explainers.css").read_text(encoding="utf-8")
    assert ".deadline" in explainers
    for page in _pages():
        text = page.read_text(encoding="utf-8")
        assert 'class="deadline"' not in text
        assert "data-delayed" not in text
        assert "class=\"delayed\"" not in text
        lowered = text.lower()
        for phrase in BANNED:
            assert phrase not in lowered
        assert _site_name() not in text


def test_header_partial_does_not_hardcode_the_site_name() -> None:
    header = (PARTIALS / "header.html").read_text(encoding="utf-8")
    assert "data-site-name" in header
    assert _site_name() not in header
    assert "trades.html" not in header

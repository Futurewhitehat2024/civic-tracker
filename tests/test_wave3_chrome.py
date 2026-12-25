"""Wave 3 navigation, footer, breadcrumbs, and copy guards."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
NAV = (
    "Briefing",
    "Contracts & Awards",
    "Rulemaking",
    "Legislation",
    "Florida Counties",
    "Coverage",
    "Search",
)
PAGES = (
    "index.html",
    "federal.html",
    "money/awards.html",
    "coverage.html",
    "search.html",
    "account.html",
    "plans.html",
    "widgets/feeds/index.html",
    "widgets/votes.html",
    "place/index.html",
    "place/collier.html",
    "bills/index.html",
    "legal/disclaimer.html",
)


def test_primary_nav_and_footer_are_on_core_pages() -> None:
    for rel in PAGES:
        html = (DOCS / rel).read_text(encoding="utf-8")
        for label in NAV:
            assert label in html, f"{rel} missing {label}"
        assert 'aria-label="Primary"' in html
        assert "Start monitoring" in html
        assert 'id="theme-toggle"' in html
        assert "Disclaimer" in html
        assert "Privacy" in html
        assert "Terms" in html
        assert "Freshness Status" in html
        assert "Export / RSS / ICS feeds" in html
        assert "Contact" in html
        if rel != "index.html":
            assert 'aria-label="Breadcrumb"' in html, rel


def test_ticker_does_not_duplicate_rows() -> None:
    chrome = (DOCS / "js" / "chrome.js").read_text(encoding="utf-8")
    assert "html + html" not in chrome
    assert "CivicDedupe.unique" in chrome


def test_county_pages_exist_for_live_and_listed_counties() -> None:
    live = DOCS / "place" / "collier.html"
    listed = DOCS / "place" / "alachua.html"
    assert live.is_file()
    assert listed.is_file()
    live_html = live.read_text(encoding="utf-8")
    listed_html = listed.read_text(encoding="utf-8")
    assert "Live meeting" in live_html or "LIVE MEETING FEED" in live_html
    assert "statewide Florida Legislature and federal coverage" in listed_html
    assert "Official county portal" in live_html or "official county portal" in live_html


def test_awards_table_lists_the_published_rows() -> None:
    html = (DOCS / "money" / "awards.html").read_text(encoding="utf-8")
    assert html.count("<tr>") >= 79
    assert "SAM.gov" in html
    assert 'href="../data/v1/awards.csv"' in html


def test_feeds_include_county_calendar_and_exports() -> None:
    page = (DOCS / "widgets" / "feeds" / "index.html").read_text(encoding="utf-8")
    assert 'href="meetings.ics"' in page
    assert (DOCS / "widgets" / "feeds" / "meetings.ics").is_file()
    assert (DOCS / "data" / "v1" / "awards.csv").is_file()
    ics = (DOCS / "widgets" / "feeds" / "meetings.ics").read_text(encoding="utf-8")
    assert "BEGIN:VEVENT" in ics


def test_authored_copy_avoids_placeholder_strings() -> None:
    banned = re.compile(
        r"JavaScript is required|enable JavaScript|scripts enabled|"
        r"Loading…|Loading\.\.\.|coming soon|\bin test\b",
        re.IGNORECASE,
    )
    hits = []
    for path in [
        DOCS / "index.html",
        DOCS / "federal.html",
        DOCS / "coverage.html",
        DOCS / "search.html",
        DOCS / "account.html",
        DOCS / "plans.html",
        DOCS / "js" / "chrome.js",
        DOCS / "data" / "SCHEMA.md",
    ]:
        text = path.read_text(encoding="utf-8")
        for match in banned.finditer(text):
            hits.append(f"{path.relative_to(DOCS)}: {match.group(0)}")
    assert hits == []

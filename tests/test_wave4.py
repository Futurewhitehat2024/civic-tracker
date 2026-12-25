"""Wave 4 production audit: chrome, search, feeds, health, and copy guards."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
HEALTH = ROOT / "functions" / "api" / "health.js"
BANNED = re.compile(
    r"scripts enabled|JavaScript is required|coming soon|\bindustr(?:y|ies)\b",
    re.IGNORECASE,
)
PUBLIC_PAGES = (
    "index.html",
    "search.html",
    "account.html",
    "place/index.html",
    "money/awards.html",
    "coverage.html",
    "plans.html",
    "federal.html",
    "bills/index.html",
)


def test_health_reports_wave_four() -> None:
    text = HEALTH.read_text(encoding="utf-8")
    assert re.search(r"wave:\s*(?:[4-9]|1[0-2])\b", text)
    assert "wave: 2" not in text


def test_briefs_feed_is_valid_nonempty_rss() -> None:
    path = DOCS / "briefs" / "feed.xml"
    tree = ET.parse(path)
    root = tree.getroot()
    assert root.tag == "rss"
    assert root.attrib.get("version") == "2.0"
    items = list(root.iter("item"))
    assert items, "briefs/feed.xml has no item entries"
    for item in items[:5]:
        assert (item.findtext("title") or "").strip()
        assert (item.findtext("link") or "").strip()


def test_award_and_county_exports_are_present() -> None:
    files = (
        DOCS / "data" / "v1" / "awards.csv",
        DOCS / "data" / "awards.json",
        DOCS / "data" / "counties.json",
        DOCS / "data" / "v1" / "counties.csv",
        DOCS / "data" / "v1" / "counties.json",
        DOCS / "widgets" / "feeds" / "meetings.ics",
    )
    for path in files:
        assert path.is_file(), path
        assert path.stat().st_size > 32, path
    awards = json.loads((DOCS / "data" / "awards.json").read_text(encoding="utf-8"))
    counties = json.loads((DOCS / "data" / "counties.json").read_text(encoding="utf-8"))
    assert awards.get("items")
    assert counties.get("items")
    ics = (DOCS / "widgets" / "feeds" / "meetings.ics").read_text(encoding="utf-8")
    assert "BEGIN:VEVENT" in ics
    csv_text = (DOCS / "data" / "v1" / "awards.csv").read_text(encoding="utf-8")
    assert csv_text.splitlines()[0].startswith("id,")
    assert len(csv_text.splitlines()) > 2


def test_search_page_uses_executive_toolbar_markup() -> None:
    html = (DOCS / "search.html").read_text(encoding="utf-8")
    assert 'class="search-toolbar"' in html or "search-toolbar" in html
    assert "Save this search" in html
    assert 'id="save-search"' in html
    script = (DOCS / "search" / "search.js").read_text(encoding="utf-8")
    assert "result-card" in script or "search-card" in script
    assert "Official source" in script
    assert "Updated" in script


def test_place_lookup_is_an_inline_action_row() -> None:
    html = (DOCS / "place" / "index.html").read_text(encoding="utf-8")
    assert "lookup-row" in html
    assert "Open county" in html
    assert 'href="../data/counties.json"' in html
    assert 'href="../data/v1/counties.csv"' in html
    assert 'href="../widgets/feeds/meetings.ics"' in html
    coverage = json.loads((DOCS / "data" / "county-coverage.json").read_text(encoding="utf-8"))
    live = coverage["summary"]["liveCount"]
    listed = coverage["summary"]["listedCount"]
    assert html.count("badge-live") >= live
    assert html.count("badge-listed") >= listed


def test_account_checkbox_markup_stays_inline() -> None:
    html = (DOCS / "account.html").read_text(encoding="utf-8")
    assert 'class="check"' in html
    assert "I confirm that I am 18 or older" in html
    css = (DOCS / "css" / "components.css").read_text(encoding="utf-8")
    pages = (DOCS / "css" / "pages.css").read_text(encoding="utf-8")
    blob = css + pages
    assert "18px" in blob
    assert "gap: 10px" in blob or "gap:10px" in blob


def test_public_pages_avoid_banned_placeholder_copy() -> None:
    hits = []
    for rel in PUBLIC_PAGES:
        text = (DOCS / rel).read_text(encoding="utf-8")
        for match in BANNED.finditer(text):
            hits.append(f"{rel}: {match.group(0)}")
    extra = [
        DOCS / "js" / "chrome.js",
        DOCS / "search" / "search.js",
        DOCS / "css" / "chrome.css",
    ]
    for path in extra:
        text = path.read_text(encoding="utf-8")
        for match in BANNED.finditer(text):
            hits.append(f"{path.relative_to(DOCS)}: {match.group(0)}")
    assert hits == []


def test_chrome_nav_matching_does_not_treat_nested_index_as_home() -> None:
    chrome = (DOCS / "js" / "chrome.js").read_text(encoding="utf-8")
    nested = 'path.endsWith("/index.html")' in chrome
    assert (not nested) or "isBriefing" in chrome


def test_wave4_browser_layout_and_search() -> None:
    chrome = (
        shutil.which("google-chrome")
        or shutil.which("google-chrome-stable")
        or shutil.which("chromium")
        or shutil.which("chromium-browser")
    )
    if not chrome:
        raise AssertionError("Chrome is required for Wave 4 layout verification")
    env = os.environ.copy()
    env["CHROME_BIN"] = chrome
    completed = subprocess.run(
        ["node", str(ROOT / "tests" / "wave4_browser.mjs")],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
        env=env,
        timeout=180,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr

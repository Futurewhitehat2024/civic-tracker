"""Wave 5 awards table, Florida county map, ticker, chrome, and health."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
HEALTH = ROOT / "functions" / "api" / "health.js"
BANNED = re.compile(
    r"scripts enabled|JavaScript is required|coming soon|\bindustr(?:y|ies)\b|\bin test\b",
    re.IGNORECASE,
)


def test_health_reports_wave_five() -> None:
    text = HEALTH.read_text(encoding="utf-8")
    assert re.search(r"wave:\s*(?:[5-9]|1[0-2])\b", text)
    assert "wave: 4" not in text


def test_awards_table_has_sort_headers_and_sam_pills() -> None:
    html = (DOCS / "money" / "awards.html").read_text(encoding="utf-8")
    script = (DOCS / "money" / "awards.js").read_text(encoding="utf-8")
    assert 'class="filters cols-3 award-filters"' in html
    assert "Recipient" in html
    assert "Amount/Obligation" in html
    assert "State/Jurisdiction" in html
    assert "As-of Date" in html
    assert "aria-sort" in html
    assert "sam-pill sam-entity" in html
    assert "sam-pill sam-exclusions" in html
    assert "sam-pill sam-opportunities" in html
    assert "Collector run" in html and "USAspending snapshot" in html
    assert "Export CSV" in html and "Export JSON" in html
    assert "aria-sort" in script
    assert "tabular-nums" in (DOCS / "money" / "money.css").read_text(encoding="utf-8")


def test_place_covers_sixty_seven_counties_and_svg_map() -> None:
    html = (DOCS / "place" / "index.html").read_text(encoding="utf-8")
    lookup = json.loads((DOCS / "data" / "county-lookup.json").read_text(encoding="utf-8"))
    coverage = json.loads((DOCS / "data" / "county-coverage.json").read_text(encoding="utf-8"))
    counties = [row["name"] for row in coverage["states"][0]["counties"]]
    assert len(counties) == 67
    assert html.count('data-c="') == 67
    live = coverage["summary"]["liveCount"]
    listed = coverage["summary"]["listedCount"]
    assert live + listed == 67
    assert html.count('class="live"') == live
    assert "Florida county coverage map" in html
    assert html.count("badge-live") >= live
    assert html.count("badge-listed") >= listed
    assert f"{live} live-meeting counties" in html
    assert f"{listed} statewide-only counties" in html
    assert "LIVE MEETING FEED" in html
    for query in (
        "collier",
        "naples",
        "miami",
        "tampa",
        "orlando",
        "jacksonville",
        "tallahassee",
        "fort lauderdale",
        "sarasota",
        "fort myers",
    ):
        assert query in lookup["cities"]
    assert lookup["zips"]["341"] == "Collier"
    pages = list((DOCS / "place").glob("*.html"))
    assert len([path for path in pages if path.name != "index.html"]) == 67


def test_theme_toggle_is_a_single_icon() -> None:
    html = (DOCS / "index.html").read_text(encoding="utf-8")
    chrome = (DOCS / "js" / "chrome.js").read_text(encoding="utf-8")
    assert html.count('id="theme-toggle"') == 1
    assert html.count("theme-icon") == 1
    assert 'class="sun"' not in html
    assert "Switch to dark theme" in html
    assert "Switch to light theme" in chrome
    assert chrome.count("theme-icon") >= 1


def test_freshness_and_ticker_copy_include_eastern_time() -> None:
    chrome = (DOCS / "js" / "chrome.js").read_text(encoding="utf-8")
    common = (DOCS / "js" / "common.js").read_text(encoding="utf-8")
    assert 'timeZone: "America/New_York"' in chrome
    assert '" ET"' in chrome or "+ \" ET\"" in chrome or '+ " ET"' in chrome
    assert "America/New_York" in common
    assert "ET" in common
    assert "seenTitle" in chrome
    assert "seenHref" in chrome


def test_account_page_uses_two_column_unlocks_layout() -> None:
    html = (DOCS / "account.html").read_text(encoding="utf-8")
    main = html.split("<main", 1)[1].split("</main>", 1)[0]
    assert "account-layout" in html
    assert "What a free account unlocks" in html
    assert "Create free account" in html
    assert "Start monitoring" not in main


def test_public_copy_avoids_banned_placeholders() -> None:
    hits = []
    for rel in (
        "index.html",
        "money/awards.html",
        "place/index.html",
        "account.html",
        "search.html",
        "federal.html",
        "bills/index.html",
        "coverage.html",
    ):
        text = (DOCS / rel).read_text(encoding="utf-8")
        for match in BANNED.finditer(text):
            hits.append(f"{rel}: {match.group(0)}")
    assert hits == []


def test_wave5_browser_layout() -> None:
    chrome = (
        shutil.which("google-chrome")
        or shutil.which("google-chrome-stable")
        or shutil.which("chromium")
        or shutil.which("chromium-browser")
    )
    if not chrome:
        raise AssertionError("Chrome is required for Wave 5 layout verification")
    env = os.environ.copy()
    env["CHROME_BIN"] = chrome
    completed = subprocess.run(
        ["node", str(ROOT / "tests" / "wave5_browser.mjs")],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
        env=env,
        timeout=180,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr

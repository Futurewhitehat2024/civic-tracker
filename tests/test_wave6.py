"""Wave 6 map framing, awards polish, ticker, chart ticks, copy, and health."""

from __future__ import annotations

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


def test_health_reports_wave_six() -> None:
    text = HEALTH.read_text(encoding="utf-8")
    assert re.search(r"wave:\s*(?:[6-9]|1[0-2])\b", text)
    assert "wave: 5" not in text


def test_place_map_is_framed_with_county_summary() -> None:
    html = (DOCS / "place" / "index.html").read_text(encoding="utf-8")
    css = (DOCS / "css" / "pages.css").read_text(encoding="utf-8")
    assert "page-place" in html
    assert 'id="county-summary"' in html
    assert "Open county briefing" in html
    assert "max-height: 360px" in css or "max-height: 420px" in css or "max-height: 440px" in css
    assert "width: auto" in css
    assert html.count('data-c="') == 67


def test_awards_nowrap_quick_filters_and_uei_dash() -> None:
    html = (DOCS / "money" / "awards.html").read_text(encoding="utf-8")
    script = (DOCS / "money" / "awards.js").read_text(encoding="utf-8")
    css = (DOCS / "money" / "money.css").read_text(encoding="utf-8")
    prerender = (ROOT / "scripts" / "site_build" / "prerender.py").read_text(encoding="utf-8")
    assert "white-space: nowrap" in css
    assert 'class="num as-of"' in html
    assert "All rows" in html
    assert "Organizations (SAM.gov)" in html
    assert "Agency totals" in html
    assert ">Florida</button>" in html
    assert "No UEI on this USAspending row" not in html
    assert "No UEI on this USAspending row" not in script
    assert "No UEI on this USAspending row" not in prerender
    assert "Agency aggregate total — no single recipient UEI" in html
    assert "—" in html


def test_mobile_ticker_uses_compact_source_labels() -> None:
    chrome = (DOCS / "js" / "chrome.js").read_text(encoding="utf-8")
    css = (DOCS / "css" / "chrome.css").read_text(encoding="utf-8")
    assert "LIVE ACTIONS" in chrome
    assert "label-short" in chrome
    assert "FED REG" in chrome
    assert "CONGRESS" in chrome
    assert "USASPEND" in chrome
    assert "FL LEG" in chrome
    assert "FL COUNTY" in chrome
    assert "max-width: 639px" in css


def test_home_chart_draws_date_ticks() -> None:
    script = (DOCS / "js" / "home.js").read_text(encoding="utf-8")
    assert "chart-tick" in script
    assert "tickLabel" in script
    assert 'month: "short"' in script


def test_account_copy_is_user_facing() -> None:
    html = (DOCS / "account.html").read_text(encoding="utf-8")
    monitor = (DOCS / "js" / "monitor.js").read_text(encoding="utf-8")
    assert "account store is configured" not in html
    assert "hosted sign-in is not configured" not in html
    assert "hosted sign-in is not configured" not in monitor.lower()
    assert "account store is configured" not in monitor
    assert "Your free account syncs watchlists, saved searches, and alert preferences" in html
    assert "This site does not collect payment. Every new account starts on Free." in html


def test_search_page_has_result_summary_markup() -> None:
    html = (DOCS / "search.html").read_text(encoding="utf-8")
    script = (DOCS / "search" / "search.js").read_text(encoding="utf-8")
    assert 'id="search-summary"' in html
    assert "Showing " in script
    assert "Clear filters" in script
    assert "matching records for" in script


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
    extra = [
        DOCS / "js" / "chrome.js",
        DOCS / "js" / "home.js",
        DOCS / "js" / "counties.js",
        DOCS / "js" / "monitor.js",
        DOCS / "money" / "awards.js",
        DOCS / "search" / "search.js",
        DOCS / "account.html",
    ]
    for path in extra:
        text = path.read_text(encoding="utf-8")
        for match in BANNED.finditer(text):
            hits.append(f"{path.relative_to(DOCS)}: {match.group(0)}")
    assert hits == []


def test_wave6_browser_layout() -> None:
    chrome = (
        shutil.which("google-chrome")
        or shutil.which("google-chrome-stable")
        or shutil.which("chromium")
        or shutil.which("chromium-browser")
    )
    if not chrome:
        raise AssertionError("Chrome is required for Wave 6 layout verification")
    env = os.environ.copy()
    env["CHROME_BIN"] = chrome
    completed = subprocess.run(
        ["node", str(ROOT / "tests" / "wave6_browser.mjs")],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
        env=env,
        timeout=180,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr

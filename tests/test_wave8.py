"""Wave 8 mobile KPI grids, county briefings, pill cross-links, and health."""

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


def test_health_reports_wave_eight() -> None:
    text = HEALTH.read_text(encoding="utf-8")
    assert re.search(r"wave:\s*(?:[89]|1[0-2])\b", text)
    assert "wave: 7" not in text


def test_mobile_kpi_strip_stays_two_by_two() -> None:
    css = (DOCS / "css" / "pages.css").read_text(encoding="utf-8")
    compact = css.split("@media (max-width: 640px)", 1)[1]
    block = compact.split("@media", 1)[0]
    assert ".kpi-strip" in block
    assert "grid-template-columns: 1fr 1fr" in block


def test_county_pages_compact_badge_actions_and_side_panel() -> None:
    html = (DOCS / "place" / "collier.html").read_text(encoding="utf-8")
    listed = (DOCS / "place" / "alachua.html").read_text(encoding="utf-8")
    generator = (ROOT / "scripts" / "site_build" / "counties.py").read_text(encoding="utf-8")
    css = (DOCS / "css" / "pages.css").read_text(encoding="utf-8")
    assert "county-actions" in html
    assert "county-layout" in html
    assert "Statewide Florida &amp; Federal" in html
    assert "Nearby Florida counties" in html
    assert "LIVE MEETING FEED" in html
    assert "STATEWIDE COVERAGE" in listed
    assert "width: fit-content" in css
    assert "county-layout" in generator
    pages = [path for path in (DOCS / "place").glob("*.html") if path.name != "index.html"]
    assert len(pages) == 67
    for path in pages:
        text = path.read_text(encoding="utf-8")
        assert "county-actions" in text, path.name
        assert "county-layout" in text, path.name
        assert "Statewide Florida &amp; Federal" in text, path.name
        assert 'href="index.html">Florida Counties</a>' in text, path.name


def test_category_cross_links_are_pills() -> None:
    css = (DOCS / "css" / "pages.css").read_text(encoding="utf-8")
    assert "border-radius: 999px" in css
    for rel in (
        "money/awards.html",
        "federal.html",
        "bills/index.html",
        "place/index.html",
    ):
        html = (DOCS / rel).read_text(encoding="utf-8")
        assert 'class="cross-links"' not in html, rel
        assert "Florida Counties" in html or "Rulemaking" in html, rel


def test_homepage_lead_signals_cover_four_briefings() -> None:
    home = (DOCS / "index.html").read_text(encoding="utf-8")
    assert "Lead signals" in home
    assert 'href="federal.html">Federal Register actions</a>' in home
    assert 'href="money/awards.html">Awards and agency totals</a>' in home
    assert 'href="bills/index.html">Federal and Florida bills</a>' in home
    assert 'href="place/index.html">County coverage</a>' in home


def test_guardrails_and_public_copy() -> None:
    redirects = (DOCS / "_redirects").read_text(encoding="utf-8")
    flags = (ROOT / "functions" / "_lib" / "flags.js").read_text(encoding="utf-8")
    wrangler = (ROOT / "wrangler.toml").read_text(encoding="utf-8")
    assert "/trades / 301" in redirects
    assert "/place/fl/:county /place/:county 301" in redirects
    assert '"alerts.sms": false' in flags
    assert 'pages_build_output_dir = "docs"' in wrangler
    hits = []
    for rel in (
        "index.html",
        "money/awards.html",
        "place/index.html",
        "place/collier.html",
        "federal.html",
        "bills/index.html",
        "search.html",
        "account.html",
    ):
        text = (DOCS / rel).read_text(encoding="utf-8")
        for match in BANNED.finditer(text):
            hits.append(f"{rel}: {match.group(0)}")
    assert hits == []


def test_wave8_browser_layout() -> None:
    chrome = (
        shutil.which("google-chrome")
        or shutil.which("google-chrome-stable")
        or shutil.which("chromium")
        or shutil.which("chromium-browser")
    )
    if not chrome:
        raise AssertionError("Chrome is required for Wave 8 layout verification")
    env = os.environ.copy()
    env["CHROME_BIN"] = chrome
    completed = subprocess.run(
        ["node", str(ROOT / "tests" / "wave8_browser.mjs")],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
        env=env,
        timeout=240,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr

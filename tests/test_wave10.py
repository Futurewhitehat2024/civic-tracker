"""Wave 10 account, place, coverage, spending polish, and health."""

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


def test_health_reports_wave_ten() -> None:
    text = HEALTH.read_text(encoding="utf-8")
    assert re.search(r"wave:\s*(?:10|11)\b", text)
    assert "wave: 9" not in text


def test_account_form_and_balanced_unlocks() -> None:
    html = (DOCS / "account.html").read_text(encoding="utf-8")
    css = (DOCS / "css" / "pages.css").read_text(encoding="utf-8")
    components = (DOCS / "css" / "components.css").read_text(encoding="utf-8")
    assert "account-actions" in html
    assert "Have an account? Sign in" in html
    assert "Plans at a glance" in html
    assert "Compare plans" in html
    assert 'href="alerts.html">Get alerts' in html
    assert "This site does not collect payment. Every new account starts on Free." in html
    assert "unlock-list" in html
    assert "max-width: 28rem" not in css.split(".account-form {", 1)[1].split("}", 1)[0]
    form_block = css.split(".account-form {", 1)[1].split("}", 1)[0]
    assert "width: 100%" in form_block
    assert "box-sizing: border-box" in components
    assert "align-items: stretch" in css
    unlocks = html.split('class="account-unlocks"', 1)[1].split("</aside>", 1)[0]
    assert "Get alerts" in unlocks
    assert "Compare plans" in unlocks
    card = html.split('<section class="account-card">', 1)[1]
    card = card.split('<aside class="account-unlocks">', 1)[0]
    assert "Get alerts" not in card


def test_place_export_toolbar_and_selected_county_cta() -> None:
    html = (DOCS / "place" / "index.html").read_text(encoding="utf-8")
    script = (DOCS / "js" / "counties.js").read_text(encoding="utf-8")
    css = (DOCS / "css" / "pages.css").read_text(encoding="utf-8")
    assert 'class="place-export county-actions"' in html
    assert 'href="../data/counties.json">JSON</a>' in html
    assert 'href="../data/v1/counties.csv">CSV</a>' in html
    assert "ICS calendar" in html
    assert "Each meeting links to the official county portal." in html
    assert "Meeting records:" not in html
    assert "STATEWIDE COVERAGE" in script
    assert 'Open " + name + " briefing"' in script
    assert "LIVE MEETING FEED" in script
    assert ".place-export" in css
    assert "border-radius: 16px" in css.split(".place-export {", 1)[1].split("}", 1)[0]


def test_coverage_and_spending_match_executive_briefing() -> None:
    coverage = (DOCS / "coverage.html").read_text(encoding="utf-8")
    spending = (DOCS / "money" / "spending.html").read_text(encoding="utf-8")
    css = (DOCS / "css" / "pages.css").read_text(encoding="utf-8")
    money = (DOCS / "money" / "money.css").read_text(encoding="utf-8")
    for html in (coverage, spending):
        assert 'class="page-hero exec-header"' in html
        assert 'class="kpi-strip"' in html
        assert 'class="cross-links"' in html
        assert "border-left" not in html
    assert "page-coverage" in coverage
    assert "page-spending" in spending
    assert "Official sources" in coverage
    assert "Compare plans" in coverage
    assert "Statement months" in spending
    assert "Treasury checks" in spending
    compact = css.split("@media (max-width: 640px)", 1)[1]
    block = compact.split("@media", 1)[0]
    assert ".kpi-strip" in block
    assert "grid-template-columns: 1fr 1fr" in block
    checks = money.split(".checks li {", 1)[1].split("}", 1)[0]
    assert "border-radius: 16px" in checks
    assert "border-left" not in checks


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
        "account.html",
        "coverage.html",
        "place/index.html",
        "place/collier.html",
        "money/spending.html",
        "money/awards.html",
        "css/components.css",
        "css/pages.css",
        "js/counties.js",
        "js/coverage.js",
        "money/feed.js",
    ):
        text = (DOCS / rel).read_text(encoding="utf-8")
        for match in BANNED.finditer(text):
            hits.append(f"{rel}: {match.group(0)}")
    assert hits == []


def test_wave10_browser_layout() -> None:
    chrome = (
        shutil.which("google-chrome")
        or shutil.which("google-chrome-stable")
        or shutil.which("chromium")
        or shutil.which("chromium-browser")
    )
    if not chrome:
        raise AssertionError("Chrome is required for Wave 10 layout verification")
    env = os.environ.copy()
    env["CHROME_BIN"] = chrome
    completed = subprocess.run(
        ["node", str(ROOT / "tests" / "wave10_browser.mjs")],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
        env=env,
        timeout=240,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr

"""Wave 9 briefing cards, filter panels, legislation copy, and health."""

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


def test_health_reports_wave_nine() -> None:
    text = HEALTH.read_text(encoding="utf-8")
    assert re.search(r"wave:\s*(?:9|10)\b", text)
    assert "wave: 8" not in text


def test_rules_and_legislation_use_briefing_cards() -> None:
    federal = (DOCS / "federal.html").read_text(encoding="utf-8")
    bills = (DOCS / "bills" / "index.html").read_text(encoding="utf-8")
    federal_js = (DOCS / "js" / "federal.js").read_text(encoding="utf-8")
    bills_js = (DOCS / "bills" / "bills.js").read_text(encoding="utf-8")
    prerender = (ROOT / "scripts" / "site_build" / "prerender.py").read_text(encoding="utf-8")
    css = (DOCS / "css" / "components.css").read_text(encoding="utf-8")
    assert "briefing-card" in federal
    assert "briefing-badge" in federal
    assert "briefing-card" in bills
    assert "FL SENATE" in bills or "CONGRESS" in bills
    assert "briefing-card" in federal_js
    assert "briefing-card" in bills_js
    assert "briefing-card" in prerender
    assert "border-left: 3px solid var(--navy)" not in css
    assert "text-decoration: none" in css
    feed = federal.split('id="prerender-feed"', 1)[1].split('id="feed"', 1)[0]
    assert feed.count("Federal Register") <= feed.count("briefing-card")
    assert "federal_register ·" not in feed


def test_filter_panels_drop_the_heavy_left_rail() -> None:
    css = (DOCS / "css" / "components.css").read_text(encoding="utf-8")
    block = css.split(".filters {", 1)[1].split("}", 1)[0]
    assert "border-left" not in block
    assert "border-radius: 16px" in block
    assert "box-shadow: var(--shadow-sm)" in block
    assert "1px solid var(--border)" in block
    for rel in ("money/awards.html", "federal.html", "bills/index.html"):
        html = (DOCS / rel).read_text(encoding="utf-8")
        assert 'class="filters' in html, rel


def test_legislation_copy_and_single_live_count() -> None:
    html = (DOCS / "bills" / "index.html").read_text(encoding="utf-8")
    script = (DOCS / "bills" / "bills.js").read_text(encoding="utf-8")
    assert "stored in this file" not in html
    assert "in this file" not in html
    assert "in this file" not in script
    assert "Featured federal and Florida bill dossiers" in html
    assert "8,013 bills tracked in the Congress.gov collector index" in html
    assert "Showing 4 featured bills" in html
    assert html.count("Showing 4 featured bills") == 1
    assert "4 bills in this file." not in html
    assert "Showing " in script
    assert "featured bill" in script


def test_rules_header_leads_with_feed_subtitle() -> None:
    html = (DOCS / "federal.html").read_text(encoding="utf-8")
    hero = html.split('class="page-hero exec-header"', 1)[1].split("</header>", 1)[0]
    assert "Final rules, proposed rules, and agency notices" in hero
    assert "published in the Federal Register" in hero
    assert "May be delayed or inaccurate" not in hero
    assert "Bills, votes, executive orders, and Federal Register items" not in html
    note = html.split('id="feed"', 1)[1]
    assert "May be delayed or inaccurate. Verify at the source. Not advice." in note
    assert 'class="source-note"' in html


def test_guardrails_and_public_copy() -> None:
    redirects = (DOCS / "_redirects").read_text(encoding="utf-8")
    flags = (ROOT / "functions" / "_lib" / "flags.js").read_text(encoding="utf-8")
    wrangler = (ROOT / "wrangler.toml").read_text(encoding="utf-8")
    assert "/trades / 301" in redirects
    assert "/place/fl/:county /place/:county 301" in redirects
    assert "/legislation /bills/index.html 200" in redirects
    assert "/bills.js /bills/bills.js 200" in redirects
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
        "css/components.css",
        "css/pages.css",
        "js/federal.js",
        "bills/bills.js",
    ):
        text = (DOCS / rel).read_text(encoding="utf-8")
        for match in BANNED.finditer(text):
            hits.append(f"{rel}: {match.group(0)}")
    assert hits == []


def test_wave9_browser_layout() -> None:
    chrome = (
        shutil.which("google-chrome")
        or shutil.which("google-chrome-stable")
        or shutil.which("chromium")
        or shutil.which("chromium-browser")
    )
    if not chrome:
        raise AssertionError("Chrome is required for Wave 9 layout verification")
    env = os.environ.copy()
    env["CHROME_BIN"] = chrome
    completed = subprocess.run(
        ["node", str(ROOT / "tests" / "wave9_browser.mjs")],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
        env=env,
        timeout=240,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr

"""Wave 12 homepage polish, legislation order, consistency, and health."""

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


def test_health_reports_wave_twelve() -> None:
    text = HEALTH.read_text(encoding="utf-8")
    assert re.search(r"wave:\s*12\b", text)
    assert "wave: 11" not in text


def test_dropdown_nav_and_declutter() -> None:
    chrome = (ROOT / "scripts" / "site_build" / "chrome.py").read_text(encoding="utf-8")
    script = (DOCS / "js" / "chrome.js").read_text(encoding="utf-8")
    home = (DOCS / "index.html").read_text(encoding="utf-8")
    awards = (DOCS / "money" / "awards.html").read_text(encoding="utf-8")
    search = (DOCS / "search.html").read_text(encoding="utf-8")
    assert "NAV_GROUPS" in chrome
    assert "nav-drop-btn" in chrome
    assert "Coverage & Data" in chrome
    assert "unifyNav" in script
    assert 'class="chips"' not in home
    assert 'id="home-source"' in home
    assert "cross-links" not in awards
    assert "export-menu" in awards
    assert 'id="search-source"' in search
    assert "search-chip" not in search


def test_homepage_drops_duplicate_trust_strip() -> None:
    html = (DOCS / "index.html").read_text(encoding="utf-8")
    script = (DOCS / "js" / "home.js").read_text(encoding="utf-8")
    css = (DOCS / "css" / "home.css").read_text(encoding="utf-8")
    assert 'class="trust"' not in html
    assert "trust-bills" not in html
    assert "trust-bills" not in script
    assert 'id="kpi-bills"' in html
    assert "brief-chart" in html
    assert "chart-tooltip" in html
    assert "chart-legend" in html
    assert ".brief-chart" in css
    assert ".chart-tooltip" in css
    assert "bindChartTips" in script


def test_legislation_index_precedes_curated_dossiers() -> None:
    html = (DOCS / "bills" / "index.html").read_text(encoding="utf-8")
    index_at = html.index('class="bill-index"')
    featured_at = html.index('class="bill-featured"')
    assert index_at < featured_at
    assert "Curated bill dossiers" in html
    assert "Congressional and Florida bill index" in html
    assert "data-freshness" in html
    assert "Showing 1–25 of" in html


def test_cross_page_headers_and_freshness() -> None:
    pages = {
        "search.html": ("exec-header", "kpi-strip", "data-freshness"),
        "account.html": ("exec-header", "kpi-strip", "data-freshness"),
        "place/index.html": ("exec-header", "kpi-strip", "data-freshness"),
        "place/collier.html": ("exec-header", "kpi-strip", "data-freshness"),
        "bills/index.html": ("exec-header", "kpi-strip", "data-freshness"),
        "coverage.html": ("exec-header", "kpi-strip"),
        "federal.html": ("exec-header", "kpi-strip", "Load full archive"),
        "money/awards.html": ("exec-header", "kpi-strip"),
        "money/spending.html": ("exec-header", "kpi-strip"),
    }
    for rel, needles in pages.items():
        html = (DOCS / rel).read_text(encoding="utf-8")
        for needle in needles:
            assert needle in html, f"{rel} missing {needle}"
        assert 'aria-label="Breadcrumb"' in html, rel
        assert " | GovWatcher</title>" in html or rel == "index.html"


def test_guardrails_and_public_copy() -> None:
    redirects = (DOCS / "_redirects").read_text(encoding="utf-8")
    flags = (ROOT / "functions" / "_lib" / "flags.js").read_text(encoding="utf-8")
    federal = (DOCS / "js" / "federal.js").read_text(encoding="utf-8")
    html = (DOCS / "federal.html").read_text(encoding="utf-8")
    assert "/trades / 301" in redirects
    assert '"alerts.sms": false' in flags
    assert "Load full archive" in html
    boot = federal.split('Civic.loadFeed("data/federal-recent.json")', 1)[1]
    assert "data/federal.json" not in boot.split("loadArchive", 1)[0]
    hits = []
    for rel in (
        "index.html",
        "account.html",
        "coverage.html",
        "federal.html",
        "bills/index.html",
        "place/index.html",
        "place/collier.html",
        "search.html",
        "money/awards.html",
        "money/spending.html",
        "css/home.css",
        "css/pages.css",
        "css/components.css",
        "js/home.js",
        "js/common.js",
        "js/federal.js",
        "bills/bills.js",
        "money/awards.js",
        "search/search.js",
    ):
        text = (DOCS / rel).read_text(encoding="utf-8")
        for match in BANNED.finditer(text):
            hits.append(f"{rel}: {match.group(0)}")
    assert hits == []


def test_wave12_browser_layout() -> None:
    chrome = (
        shutil.which("google-chrome")
        or shutil.which("google-chrome-stable")
        or shutil.which("chromium")
        or shutil.which("chromium-browser")
    )
    if not chrome:
        raise AssertionError("Chrome is required for Wave 12 layout verification")
    env = os.environ.copy()
    env["CHROME_BIN"] = chrome
    completed = subprocess.run(
        ["node", str(ROOT / "tests" / "wave12_browser.mjs")],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
        env=env,
        timeout=240,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr

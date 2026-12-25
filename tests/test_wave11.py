"""Wave 11 titles, bill index, freshness, rules fast-load, and health."""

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
TITLES = {
    "index.html": "GovWatcher — Federal & Florida Civic Intelligence",
    "money/awards.html": "Contracts & Awards | GovWatcher",
    "federal.html": "Federal Rulemaking | GovWatcher",
    "bills/index.html": "Legislation | GovWatcher",
    "place/index.html": "Florida Counties | GovWatcher",
    "place/collier.html": "Collier County | GovWatcher",
    "money/spending.html": "Federal Spending | GovWatcher",
    "search.html": "Search | GovWatcher",
    "account.html": "Account & Alerts | GovWatcher",
    "coverage.html": "Coverage & Freshness | GovWatcher",
    "status.html": "System Status | GovWatcher",
}


def test_health_reports_wave_eleven() -> None:
    text = HEALTH.read_text(encoding="utf-8")
    assert re.search(r"wave:\s*1[12]\b", text)
    assert "wave: 10" not in text


def test_standardized_titles_and_generators() -> None:
    chrome = (ROOT / "scripts" / "site_build" / "chrome.py").read_text(encoding="utf-8")
    counties = (ROOT / "scripts" / "site_build" / "counties.py").read_text(encoding="utf-8")
    titles = (ROOT / "scripts" / "site_build" / "titles.py").read_text(encoding="utf-8")
    common = (DOCS / "js" / "common.js").read_text(encoding="utf-8")
    assert "title_for" in chrome
    assert "County | GovWatcher" in counties
    assert "Contracts & Awards | GovWatcher" in titles
    assert 'page + " | " + name' in common
    for rel, title in TITLES.items():
        html = (DOCS / rel).read_text(encoding="utf-8")
        assert f"<title>{title}</title>" in html, rel


def test_homepage_hero_and_activity_chart() -> None:
    html = (DOCS / "index.html").read_text(encoding="utf-8")
    script = (DOCS / "js" / "home.js").read_text(encoding="utf-8")
    hero = html.split('id="briefing"', 1)[1].split("</section>", 1)[0]
    assert "Start monitoring" not in hero
    assert "Get alerts" not in hero
    assert "Create free account" not in hero
    assert 'id="home-search"' in hero
    assert "Latest Federal &amp; Florida Actions" in html
    caption = "Daily published federal rules, bills, and county agendas by official record date"
    assert caption in html
    assert "activity-velocity.json" in script
    assert "chart-bar" in script
    activity = json.loads((DOCS / "data" / "activity-velocity.json").read_text(encoding="utf-8"))
    assert activity["caption"].startswith("Daily published federal rules")
    assert len(activity["days"]) >= 30
    recent_rules = sum(day["rules"] for day in activity["days"][-30:])
    assert recent_rules > 50


def test_legislation_index_covers_congress_volume() -> None:
    html = (DOCS / "bills" / "index.html").read_text(encoding="utf-8")
    script = (DOCS / "bills" / "bills.js").read_text(encoding="utf-8")
    index = json.loads((DOCS / "data" / "bills-index.json").read_text(encoding="utf-8"))
    status = json.loads((DOCS / "data" / "status.json").read_text(encoding="utf-8"))
    congress = next(
        item["recordCount"] for item in status["items"] if item["id"] == "congress-bills"
    )
    assert "Curated bill dossiers" in html
    assert "Congressional and Florida bill index" in html
    assert "Showing 4 featured bills" in html
    assert "bill-index-card" in html
    assert html.count("bill-index-card") >= 25
    assert "Showing 1–25 of" in html
    assert "bills-index.json" in script
    assert "index-chamber" in html
    assert index["congressCount"] == congress
    assert index["count"] >= congress
    assert len(index["items"]) == index["count"]


def test_unified_freshness_and_rules_fast_load() -> None:
    awards = (DOCS / "money" / "awards.js").read_text(encoding="utf-8")
    federal = (DOCS / "js" / "federal.js").read_text(encoding="utf-8")
    html = (DOCS / "federal.html").read_text(encoding="utf-8")
    common = (DOCS / "js" / "common.js").read_text(encoding="utf-8")
    assert "loadStatus" in common
    assert "Collector run" in common
    assert "USAspending snapshot" in awards
    assert "loadStatus" in awards
    assert "data/federal-recent.json" in federal
    assert "Load full archive" in html
    assert 'Civic.loadFeed("data/federal.json")' in federal
    boot = federal.split('Civic.loadFeed("data/federal-recent.json")', 1)[1]
    assert "data/federal.json" not in boot.split("loadArchive", 1)[0]


def test_guardrails_and_public_copy() -> None:
    redirects = (DOCS / "_redirects").read_text(encoding="utf-8")
    flags = (ROOT / "functions" / "_lib" / "flags.js").read_text(encoding="utf-8")
    assert "/trades / 301" in redirects
    assert "/place/fl/:county /place/:county 301" in redirects
    assert '"alerts.sms": false' in flags
    hits = []
    for rel in (
        "index.html",
        "account.html",
        "coverage.html",
        "federal.html",
        "bills/index.html",
        "place/index.html",
        "money/awards.html",
        "css/home.css",
        "css/pages.css",
        "js/home.js",
        "js/federal.js",
        "bills/bills.js",
        "money/awards.js",
    ):
        text = (DOCS / rel).read_text(encoding="utf-8")
        for match in BANNED.finditer(text):
            hits.append(f"{rel}: {match.group(0)}")
    assert hits == []


def test_wave11_browser_layout() -> None:
    chrome = (
        shutil.which("google-chrome")
        or shutil.which("google-chrome-stable")
        or shutil.which("chromium")
        or shutil.which("chromium-browser")
    )
    if not chrome:
        raise AssertionError("Chrome is required for Wave 11 layout verification")
    env = os.environ.copy()
    env["CHROME_BIN"] = chrome
    completed = subprocess.run(
        ["node", str(ROOT / "tests" / "wave11_browser.mjs")],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
        env=env,
        timeout=240,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr

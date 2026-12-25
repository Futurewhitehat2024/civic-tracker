"""Wave 7 visual polish, county briefings, awards mobile layout, and health."""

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
ISO = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}")


def test_health_reports_wave_seven() -> None:
    text = HEALTH.read_text(encoding="utf-8")
    assert re.search(r"wave:\s*(?:[789]|1[0-2])\b", text)
    assert "wave: 6" not in text


def test_county_pages_use_briefing_layout_and_eastern_time() -> None:
    html = (DOCS / "place" / "collier.html").read_text(encoding="utf-8")
    listed = (DOCS / "place" / "alachua.html").read_text(encoding="utf-8")
    chrome = (ROOT / "scripts" / "site_build" / "chrome.py").read_text(encoding="utf-8")
    generator = (ROOT / "scripts" / "site_build" / "counties.py").read_text(encoding="utf-8")
    assert "Florida Counties" in html
    assert "Briefing" in html
    assert "Collier County" in html
    assert 'href="index.html">Florida Counties</a>' in html
    assert "Updated" in html
    assert " ET" in html
    assert "FIPS" in html
    assert "Official county portal" in html
    assert ">JSON</a>" in html
    assert ">CSV</a>" in html
    assert ">ICS</a>" in html
    assert "Nearby Florida counties" in html
    assert "meeting-card" in html
    assert not ISO.search(html)
    assert "Florida Counties" in listed
    assert "Florida Counties" in chrome
    assert "format_et" in generator
    pages = list((DOCS / "place").glob("*.html"))
    county_pages = [path for path in pages if path.name != "index.html"]
    assert len(county_pages) == 67
    for path in county_pages:
        text = path.read_text(encoding="utf-8")
        assert 'href="index.html">Florida Counties</a>' in text, path.name
        assert not ISO.search(text), path.name


def test_place_map_preview_and_redirects() -> None:
    html = (DOCS / "place" / "index.html").read_text(encoding="utf-8")
    script = (DOCS / "js" / "counties.js").read_text(encoding="utf-8")
    redirects = (DOCS / "_redirects").read_text(encoding="utf-8")
    assert "Open county briefing" in html
    assert 'Open " + name + " briefing"' in script or "Open county briefing" in script
    assert "is-hover" in script
    assert "/place/fl/:county /place/:county 301" in redirects
    assert "/contracts /money/awards.html 200" in redirects
    assert "/rules /federal.html 200" in redirects
    assert "/legislation /bills/index.html 200" in redirects
    assert "/trades / 301" in redirects


def test_awards_mobile_sam_and_summary_strip() -> None:
    html = (DOCS / "money" / "awards.html").read_text(encoding="utf-8")
    script = (DOCS / "money" / "awards.js").read_text(encoding="utf-8")
    css = (DOCS / "money" / "money.css").read_text(encoding="utf-8")
    assert "Verified SAM.gov" in html or "Verified SAM.gov" in script
    assert "award-summary" in html
    assert "NAICS sectors" in html
    assert "data-label" in html or "data-label" in script
    assert "max-width: 640px" in css
    assert "sam-verified" in css
    assert "kpi-strip" in html


def test_category_pages_have_headers_kpis_and_cross_links() -> None:
    for rel in (
        "money/awards.html",
        "federal.html",
        "bills/index.html",
        "place/index.html",
    ):
        html = (DOCS / rel).read_text(encoding="utf-8")
        assert "kpi-strip" in html, rel
        assert "cross-links" not in html, rel
        assert "exec-header" in html, rel
        assert 'aria-current="page"' in html, rel


def test_homepage_lead_signals_and_empty_resets() -> None:
    home = (DOCS / "index.html").read_text(encoding="utf-8")
    common = (DOCS / "js" / "common.js").read_text(encoding="utf-8")
    search = (DOCS / "search" / "search.js").read_text(encoding="utf-8")
    assert "Lead signals" in home
    assert "lead-signals" in home
    assert "Reset filters" in common
    assert "Reset filters" in search
    assert "formatVisibleIso" in common


def test_public_copy_avoids_banned_placeholders() -> None:
    hits = []
    for rel in (
        "index.html",
        "money/awards.html",
        "place/index.html",
        "place/collier.html",
        "federal.html",
        "bills/index.html",
        "search.html",
    ):
        text = (DOCS / rel).read_text(encoding="utf-8")
        for match in BANNED.finditer(text):
            hits.append(f"{rel}: {match.group(0)}")
    extra = [
        DOCS / "js" / "common.js",
        DOCS / "js" / "counties.js",
        DOCS / "js" / "home.js",
        DOCS / "money" / "awards.js",
        DOCS / "search" / "search.js",
    ]
    for path in extra:
        text = path.read_text(encoding="utf-8")
        for match in BANNED.finditer(text):
            hits.append(f"{path.relative_to(DOCS)}: {match.group(0)}")
    assert hits == []


def test_wave7_browser_layout() -> None:
    chrome = (
        shutil.which("google-chrome")
        or shutil.which("google-chrome-stable")
        or shutil.which("chromium")
        or shutil.which("chromium-browser")
    )
    if not chrome:
        raise AssertionError("Chrome is required for Wave 7 layout verification")
    env = os.environ.copy()
    env["CHROME_BIN"] = chrome
    completed = subprocess.run(
        ["node", str(ROOT / "tests" / "wave7_browser.mjs")],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
        env=env,
        timeout=180,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr

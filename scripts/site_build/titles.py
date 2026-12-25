"""Canonical public-page titles for GovWatcher."""

from __future__ import annotations

import re
from pathlib import Path

BRAND = "GovWatcher"
HOME_TITLE = "GovWatcher — Federal & Florida Civic Intelligence"

PAGE_TITLES = {
    "index.html": HOME_TITLE,
    "money/awards.html": "Contracts & Awards | GovWatcher",
    "federal.html": "Federal Rulemaking | GovWatcher",
    "bills/index.html": "Legislation | GovWatcher",
    "place/index.html": "Florida Counties | GovWatcher",
    "money/spending.html": "Federal Spending | GovWatcher",
    "money/index.html": "Federal Spending | GovWatcher",
    "search.html": "Search | GovWatcher",
    "search/index.html": "Search | GovWatcher",
    "account.html": "Account & Alerts | GovWatcher",
    "watch.html": "Account & Alerts | GovWatcher",
    "alerts.html": "Account & Alerts | GovWatcher",
    "coverage.html": "Coverage & Freshness | GovWatcher",
    "status.html": "System Status | GovWatcher",
}

TITLE_RE = re.compile(r"<title>.*?</title>", re.DOTALL | re.IGNORECASE)
PAGE_TITLE_RE = re.compile(r'data-page-title="[^"]*"')
OG_TITLE_RE = re.compile(r'(<meta property="og:title" content=")[^"]*(">)')
TWITTER_TITLE_RE = re.compile(r'(<meta name="twitter:title" content=")[^"]*(">)')


def county_title(name: str) -> str:
    label = str(name or "").strip()
    if not label.lower().endswith(" county"):
        label = f"{label} County"
    return f"{label} | {BRAND}"


def title_for(rel: str, html: str = "") -> str | None:
    if rel in PAGE_TITLES:
        return PAGE_TITLES[rel]
    if rel.startswith("place/") and rel.endswith(".html") and rel != "place/index.html":
        heading = re.search(r"<h1>([^<]+)</h1>", html)
        if heading:
            return county_title(heading.group(1).replace(" County", ""))
        slug = Path(rel).stem.replace("-", " ").title()
        return county_title(slug)
    return None


def apply_title(html: str, title: str) -> str:
    html = TITLE_RE.sub(f"<title>{title}</title>", html, count=1)
    html = OG_TITLE_RE.sub(rf"\1{title}\2", html, count=1)
    html = TWITTER_TITLE_RE.sub(rf"\1{title}\2", html, count=1)
    return html


def stamp_titles(docs: Path) -> int:
    count = 0
    for path in sorted(docs.rglob("*.html")):
        rel = path.relative_to(docs).as_posix()
        if rel.startswith(("r/", "partials/")):
            continue
        original = path.read_text(encoding="utf-8")
        title = title_for(rel, original)
        if not title:
            current = re.search(r"<title>(.*?)</title>", original, re.DOTALL)
            if not current:
                continue
            raw = current.group(1).strip()
            if raw.endswith(f"| {BRAND}") or raw == HOME_TITLE:
                continue
            title = f"{raw} | {BRAND}" if BRAND not in raw else raw
        updated = apply_title(original, title)
        if updated != original:
            path.write_text(updated, encoding="utf-8")
            count += 1
    return count

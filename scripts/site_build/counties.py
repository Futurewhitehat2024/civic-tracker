"""Write Florida county pages from the published coverage and meeting feeds."""

from __future__ import annotations

import html
import json
import re
from pathlib import Path

from scripts.site_build.chrome import stamp_html


def _load(path: Path) -> dict:
    if not path.exists():
        return {}
    payload = json.loads(path.read_text(encoding="utf-8"))
    return payload if isinstance(payload, dict) else {}


def _esc(value: object) -> str:
    return html.escape(str(value or ""), quote=True)


def _slug(name: str) -> str:
    return (
        name.lower()
        .replace(".", "")
        .replace("'", "")
        .replace(" ", "-")
    )


def _county_rows(coverage: dict) -> list[dict]:
    rows: list[dict] = []
    for state in coverage.get("states") or []:
        for county in state.get("counties") or []:
            if isinstance(county, dict):
                rows.append(county)
    return rows


def _meetings_for(items: list[dict], fips: str) -> list[dict]:
    matched = []
    for item in items:
        jurisdiction = item.get("jurisdiction") if isinstance(item, dict) else None
        if isinstance(jurisdiction, dict) and jurisdiction.get("countyFips") == fips:
            matched.append(item)
    matched.sort(key=lambda item: str(item.get("date") or ""), reverse=True)
    return matched


def _portal(county: dict) -> str:
    sources = county.get("sources") if isinstance(county.get("sources"), list) else []
    for source in sources:
        if isinstance(source, dict) and source.get("portal"):
            return str(source["portal"])
    return ""


def _bills_html(root: Path) -> str:
    payload = _load(root / "docs" / "bills" / "bills.json")
    parts = ['<ul class="link-list">']
    for item in payload.get("items") or []:
        if not isinstance(item, dict) or item.get("jurisdiction") != "fl":
            continue
        title = item.get("title") if isinstance(item.get("title"), dict) else {}
        href = "../bills/bill.html?id=" + str(item.get("id") or "")
        source = title.get("source_url") or "https://www.flsenate.gov/"
        parts.append(
            "<li>"
            f'<a href="{_esc(href)}">{_esc(item.get("citation"))}: {_esc(title.get("text"))}</a>'
            f' · <a data-official="1" href="{_esc(source)}">Official Florida Senate record</a>'
            "</li>"
        )
    parts.append("</ul>")
    return "".join(parts)


def _meeting_list(meetings: list[dict]) -> str:
    if not meetings:
        return (
            '<p class="empty">This county currently has statewide Florida Legislature '
            "and federal coverage. A live county meeting feed is not published for this county.</p>"
        )
    parts = ['<ol class="meeting-list">']
    for item in meetings:
        href = item.get("url") or "#"
        parts.append(
            "<li>"
            f'<a data-official="1" href="{_esc(href)}">{_esc(item.get("title"))}</a>'
            f'<p class="meta">{_esc(item.get("date"))} · {_esc(item.get("source"))} · '
            f'<a href="{_esc(href)}">Official county portal</a></p>'
            "</li>"
        )
    parts.append("</ol>")
    return "".join(parts)


def county_page(
    county: dict, meetings: list[dict], updated: str, bills_html: str
) -> str:
    name = str(county.get("name") or "County")
    live = county.get("status") == "live"
    status = (
        "Live meeting and agenda records from the county portal."
        if live
        else "Statewide Florida Legislature and federal coverage. No live county meeting feed."
    )
    badge = (
        '<span class="badge-live">LIVE MEETING FEED</span>'
        if live
        else '<span class="badge-listed">Statewide only</span>'
    )
    portal = _portal(county)
    portal_html = (
        f'<p><a data-official="1" href="{_esc(portal)}">Official county portal</a></p>'
        if portal
        else "<p>No live county meeting portal is published for this county.</p>"
    )
    body = f"""<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{_esc(name)} County</title>
  <meta name="description" content="Florida county coverage for {_esc(name)} County.">
  <link rel="canonical" href="https://govwatcher.pages.dev/place/{_slug(name)}.html">
  <link rel="stylesheet" href="../css/site.css">
  <link rel="icon" href="../favicon.svg" type="image/svg+xml">
  <link rel="icon" href="../favicon.ico" sizes="32x32">
  <script src="../js/theme.js"></script>
</head>
<body data-page-title="{_esc(name)} County">
  <a class="skip-link" href="#content">Skip to main content</a>
  <header class="site-header wrap"></header>
  <main id="content" class="wrap">
    <p class="page-kicker">Florida Counties</p>
    <h1>{_esc(name)} County</h1>
    <p>{badge}</p>
    <p class="lead">{_esc(status)}</p>
    <p class="note">As of {_esc(updated)}. FIPS {_esc(county.get("fips"))}.
    Each meeting links to the official county portal.</p>
    {portal_html}
    <h2>Meetings and agendas</h2>
    {_meeting_list(meetings if live else [])}
    <h2>Florida Legislature bills</h2>
    <p class="lead">Statewide Florida bills apply in every county.
    Each item links to the bill page and the official Senate record.</p>
    {bills_html}
    <p><a href="../federal.html">Federal rulemaking</a> ·
    <a href="../bills/index.html?jurisdiction=fl">All Florida bills</a></p>
    <p><a href="index.html">All Florida counties</a> ·
    <a href="../coverage.html">Coverage and freshness</a> ·
    <a href="../widgets/feeds/meetings.ics">County meetings calendar</a></p>
  </main>
  <footer class="site-footer wrap"></footer>
  <script src="../js/config.js"></script>
  <script src="../js/common.js"></script>
  <script src="../js/chrome.js"></script>
</body>
</html>
"""
    rel = f"place/{_slug(name)}.html"
    return stamp_html(body, rel)


def index_lists(coverage: dict, meetings: list[dict]) -> tuple[str, str]:
    live_html = []
    listed_html = []
    counts: dict[str, int] = {}
    for item in meetings:
        jurisdiction = item.get("jurisdiction") if isinstance(item, dict) else None
        if isinstance(jurisdiction, dict) and jurisdiction.get("countyFips"):
            fips = str(jurisdiction["countyFips"])
            counts[fips] = counts.get(fips, 0) + 1
    rows = _county_rows(coverage)
    live = [row for row in rows if row.get("status") == "live"]
    listed = [row for row in rows if row.get("status") != "live"]
    live.sort(key=lambda row: str(row.get("name") or ""))
    listed.sort(key=lambda row: str(row.get("name") or ""))
    for row in live:
        name = str(row.get("name") or "")
        fips = str(row.get("fips") or "")
        live_html.append(
            '<article class="card county-card">'
            f'<h2><a href="{_slug(name)}.html">{_esc(name)} County</a></h2>'
            '<p><span class="badge-live">LIVE MEETING FEED</span></p>'
            f'<p class="meta">{counts.get(fips, 0)} published meeting records</p>'
            f'<p><a class="btn btn-ghost" href="{_slug(name)}.html">Open county page</a></p>'
            "</article>"
        )
    for row in listed:
        name = str(row.get("name") or "")
        listed_html.append(
            '<article class="county-card county-dir-item">'
            f'<h2><a href="{_slug(name)}.html">{_esc(name)} County</a></h2>'
            '<p><span class="badge-listed">Statewide only</span></p>'
            "<p class=\"meta\">Statewide Florida Legislature and federal coverage</p>"
            "</article>"
        )
    return "".join(live_html), "".join(listed_html)


def build_counties_from_repo(root: Path) -> int:
    docs = root / "docs"
    coverage = _load(docs / "data" / "county-coverage.json")
    feed = _load(docs / "data" / "counties.json")
    meetings = [item for item in (feed.get("items") or []) if isinstance(item, dict)]
    updated = str(feed.get("updated") or coverage.get("updated") or "")
    bills_html = _bills_html(root)
    out = docs / "place"
    out.mkdir(parents=True, exist_ok=True)
    written = 0
    for county in _county_rows(coverage):
        name = str(county.get("name") or "")
        if not name:
            continue
        path = out / f"{_slug(name)}.html"
        path.write_text(
            county_page(
                county,
                _meetings_for(meetings, str(county.get("fips") or "")),
                updated,
                bills_html,
            ),
            encoding="utf-8",
        )
        written += 1
    live_html, listed_html = index_lists(coverage, meetings)
    index = out / "index.html"
    if index.exists():
        text = index.read_text(encoding="utf-8")
        text = _fill(text, "live-counties", live_html)
        text = _fill(text, "listed-counties", listed_html)
        live_names = {
            str(row.get("name") or "")
            for row in _county_rows(coverage)
            if row.get("status") == "live"
        }
        text = _paint_place_map(text, live_names)
        index.write_text(text, encoding="utf-8")
    return written


def _paint_place_map(text: str, live_names: set[str]) -> str:
    def replace(match: re.Match[str]) -> str:
        tag = match.group(0)
        name_match = re.search(r'data-c="([^"]+)"', tag)
        if not name_match:
            return tag
        name = name_match.group(1)
        tag = re.sub(r'\sclass="[^"]*"', "", tag)
        if name in live_names:
            return tag.replace("<path ", '<path class="live" ', 1)
        return tag

    return re.sub(r"<path\b[^>]*data-c=\"[^\"]+\"[^>]*>", replace, text)


def _fill(text: str, name: str, body: str) -> str:
    start = f"<!-- prerender:{name}:start -->"
    end = f"<!-- prerender:{name}:end -->"
    if start not in text or end not in text:
        return text
    before, rest = text.split(start, 1)
    _, after = rest.split(end, 1)
    return before + start + body + end + after

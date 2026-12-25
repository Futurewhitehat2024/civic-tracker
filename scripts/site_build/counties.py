"""Write Florida county pages from the published coverage and meeting feeds."""

from __future__ import annotations

import html
import json
import re
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from scripts.site_build.chrome import stamp_html

EASTERN = ZoneInfo("America/New_York")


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


def format_et(value: str) -> str:
    raw = str(value or "").strip()
    if not raw:
        return "Update time not listed"
    try:
        stamp = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return raw
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=EASTERN)
    local = stamp.astimezone(EASTERN)
    hour = local.strftime("%I").lstrip("0") or "12"
    return f"{local.strftime('%b')} {local.day}, {local.year}, {hour}:{local.strftime('%M %p')} ET"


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
        date = str(item.get("date") or "")
        parts.append(
            '<li class="meeting-card">'
            f'<p class="meeting-date"><time datetime="{_esc(date)}">{_esc(date)}</time></p>'
            f'<h3><a data-official="1" href="{_esc(href)}">{_esc(item.get("title"))}</a></h3>'
            f'<p class="meta">{_esc(item.get("source"))} · '
            f'<a href="{_esc(href)}">Official county portal</a></p>'
            "</li>"
        )
    parts.append("</ol>")
    return "".join(parts)


def _nearby_html(county: dict, by_fips: dict[str, dict]) -> str:
    borders = county.get("borders") if isinstance(county.get("borders"), list) else []
    links = []
    for fips in borders:
        neighbor = by_fips.get(str(fips))
        if not neighbor:
            continue
        name = str(neighbor.get("name") or "")
        if not name:
            continue
        links.append(f'<a href="{_slug(name)}.html">{_esc(name)} County</a>')
    if not links:
        return "<p class=\"note\">Nearby county links are listed on the Florida Counties map.</p>"
    return '<div class="nearby-counties">' + "".join(links) + "</div>"


def county_page(
    county: dict,
    meetings: list[dict],
    updated: str,
    bills_html: str,
    by_fips: dict[str, dict],
) -> str:
    name = str(county.get("name") or "County")
    live = county.get("status") == "live"
    shown = meetings if live else []
    status = (
        "Live meeting and agenda records from the county portal."
        if live
        else "Statewide Florida Legislature and federal coverage. No live county meeting feed."
    )
    badge = (
        '<span class="badge-live">LIVE MEETING FEED</span>'
        if live
        else '<span class="badge-listed">STATEWIDE COVERAGE</span>'
    )
    portal = _portal(county)
    portal_html = (
        f'<a class="btn btn-primary" data-official="1" href="{_esc(portal)}">'
        "Official county portal</a>"
        if portal
        else "<p>No live county meeting portal is published for this county.</p>"
    )
    stamp = format_et(updated)
    body = f"""<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{_esc(name)} County | GovWatcher</title>
  <meta name="description" content="Florida county coverage for {_esc(name)} County.">
  <link rel="canonical" href="https://govwatcher.pages.dev/place/{_slug(name)}.html">
  <link rel="stylesheet" href="../css/site.css">
  <link rel="icon" href="../favicon.svg" type="image/svg+xml">
  <link rel="icon" href="../favicon.ico" sizes="32x32">
  <script src="../js/theme.js"></script>
</head>
<body class="page-shell page-county" data-page-title="{_esc(name)} County">
  <a class="skip-link" href="#content">Skip to main content</a>
  <header class="site-header wrap"></header>
  <main id="content" class="wrap">
    <header class="page-hero exec-header">
      <p class="page-kicker">Florida Counties</p>
      <h1>{_esc(name)} County</h1>
      <p class="lead">{_esc(status)}</p>
    </header>
    <p id="freshness" class="note" data-freshness>Collector run from the latest completed pass.</p>
    <section class="county-brief card" aria-label="County summary">
      <div class="kpi-strip">
        <div><span>Coverage</span><strong>{badge}</strong></div>
        <div><span>FIPS</span><strong>{_esc(county.get("fips"))}</strong></div>
        <div><span>Meetings</span><strong>{len(shown)}</strong></div>
        <div><span>Updated</span><strong>{_esc(stamp)}</strong></div>
      </div>
      <div class="county-actions">
        {portal_html}
        <details class="export-menu">
          <summary>Export</summary>
          <p class="export-strip">
            <a class="btn btn-ghost" href="../data/counties.json">JSON</a>
            <a class="btn btn-ghost" href="../data/v1/counties.csv">CSV</a>
            <a class="btn btn-ghost" href="../widgets/feeds/meetings.ics">ICS</a>
          </p>
        </details>
      </div>
    </section>
    <div class="county-layout">
      <section class="county-meetings">
        <h2>Meetings and agendas</h2>
        {_meeting_list(shown)}
      </section>
      <aside class="county-side" aria-label="County navigation">
        <section class="county-side-card">
          <h2>Nearby Florida counties</h2>
          {_nearby_html(county, by_fips)}
        </section>
        <section class="county-side-card">
          <h2>Statewide Florida &amp; Federal</h2>
          <nav class="county-side-links" aria-label="Statewide Florida and Federal">
            <a href="../bills/index.html?jurisdiction=fl">Florida legislation</a>
            <a href="../federal.html">Federal rulemaking</a>
            <a href="../money/awards.html">Contracts &amp; Awards</a>
            <a href="../money/spending.html">Federal spending</a>
            <a href="index.html">All Florida counties</a>
            <a href="../coverage.html">Coverage and freshness</a>
          </nav>
        </section>
      </aside>
    </div>
    <section>
      <h2>Florida Legislature bills</h2>
      <p class="lead">Statewide Florida bills apply in every county.
      Each item links to the bill page and the official Senate record.</p>
      {bills_html}
    </section>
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
            f'<p><a class="btn btn-ghost" href="{_slug(name)}.html">Open county briefing</a></p>'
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
    rows = _county_rows(coverage)
    by_fips = {str(row.get("fips") or ""): row for row in rows if row.get("fips")}
    out = docs / "place"
    out.mkdir(parents=True, exist_ok=True)
    written = 0
    for county in rows:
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
                by_fips,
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
            for row in rows
            if row.get("status") == "live"
        }
        text = _paint_place_map(text, live_names)
        live_count = len(live_names)
        listed_count = max(len(rows) - live_count, 0)
        meeting_count = len(meetings)
        text = _stamp_place_counts(text, live_count, listed_count, meeting_count)
        index.write_text(text, encoding="utf-8")
    _stamp_site_counts(root, coverage, meetings)
    return written


def _stamp_place_counts(
    text: str, live_count: int, listed_count: int, meeting_count: int
) -> str:
    text = re.sub(
        r'(<p class="lead">)(?:\d+|Nine) counties publish live meeting and agenda records\. '
        r"The other (?:\d+|58) Florida counties are listed with statewide Florida Legislature "
        r"and federal coverage\. Empty county meeting feeds are not shown as live\.(</p>)",
        (
            rf"\g<1>{live_count} counties publish live meeting and agenda records. "
            rf"The other {listed_count} Florida counties are listed with statewide "
            rf"Florida Legislature and federal coverage. Empty county meeting feeds "
            rf"are not shown as live.\g<2>"
        ),
        text,
        count=1,
    )
    text = re.sub(
        r'(<div><span>Live meeting feeds</span><strong>)\d+(</strong></div>)',
        rf"\g<1>{live_count}\g<2>",
        text,
        count=1,
    )
    text = re.sub(
        r'(<div><span>Statewide only</span><strong>)\d+(</strong></div>)',
        rf"\g<1>{listed_count}\g<2>",
        text,
        count=1,
    )
    text = re.sub(
        r'(<div><span>Meeting records</span><strong>)\d+(</strong></div>)',
        rf"\g<1>{meeting_count}\g<2>",
        text,
        count=1,
    )
    text = re.sub(
        r'(<i class="live-swatch" aria-hidden="true"></i> )\d+( live-meeting counties)',
        rf"\g<1>{live_count}\g<2>",
        text,
        count=1,
    )
    text = re.sub(
        r'(<i class="listed-swatch" aria-hidden="true"></i> )\d+( statewide-only counties)',
        rf"\g<1>{listed_count}\g<2>",
        text,
        count=1,
    )
    return text


def _stamp_site_counts(root: Path, coverage: dict, meetings: list[dict]) -> None:
    summary = coverage.get("summary") if isinstance(coverage.get("summary"), dict) else {}
    live_count = int(summary.get("liveCount") or 0)
    listed_count = int(summary.get("listedCount") or 0)
    meeting_count = len(meetings)
    home = root / "docs" / "index.html"
    if home.exists():
        text = home.read_text(encoding="utf-8")
        text = re.sub(
            r'(<b id="trust-counties">)\d+(</b>)',
            rf"\g<1>{live_count}\g<2>",
            text,
            count=1,
        )
        text = re.sub(
            r'(<div class="v" id="kpi-geo">)\d+',
            rf"\g<1>{live_count}",
            text,
            count=1,
        )
        text = re.sub(
            r'(<p class="fallback-note" id="county-fallback">).*?(</p>)',
            (
                rf"\g<1>{meeting_count} county meeting records from {live_count} live "
                rf"county feeds. The other {listed_count} Florida counties are listed "
                rf"with statewide and federal coverage.\g<2>"
            ),
            text,
            count=1,
        )
        text = re.sub(
            r'(<p class="meta">)(?:\d+|Nine|nine)'
            r"( live meeting counties and statewide coverage for all 67 Florida counties\.</p>)",
            rf"\g<1>{live_count}\g<2>",
            text,
            count=1,
        )
        text = re.sub(
            r'(<b id="cov-packs">)\d+(</b>)',
            rf"\g<1>{live_count}\g<2>",
            text,
            count=1,
        )
        home.write_text(text, encoding="utf-8")
    coverage_page = root / "docs" / "coverage.html"
    if coverage_page.exists():
        text = coverage_page.read_text(encoding="utf-8")
        source_count = 0
        coverage_feed = _load(root / "docs" / "data" / "coverage.json")
        hidden = {"house-ptr", "senate-efd"}
        for source in coverage_feed.get("sources") or []:
            if isinstance(source, dict) and source.get("id") not in hidden:
                source_count += 1
        if source_count:
            text = re.sub(
                r'(<strong id="kpi-coverage-sources">)\d+(</strong>)',
                rf"\g<1>{source_count}\g<2>",
                text,
                count=1,
            )
            text = re.sub(
                r'(<strong id="kpi-coverage-current">)\d+(</strong>)',
                rf"\g<1>{source_count}\g<2>",
                text,
                count=1,
            )
        text = re.sub(
            r'(<strong id="kpi-coverage-live">)\d+(</strong>)',
            rf"\g<1>{live_count}\g<2>",
            text,
            count=1,
        )
        text = re.sub(
            r'(<strong id="kpi-coverage-listed">)\d+(</strong>)',
            rf"\g<1>{listed_count}\g<2>",
            text,
            count=1,
        )
        coverage_page.write_text(text, encoding="utf-8")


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

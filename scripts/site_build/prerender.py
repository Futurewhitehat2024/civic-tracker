"""Pre-render public briefing lists so core pages stay readable without scripts."""

from __future__ import annotations

import html
import json
import re
from pathlib import Path

from scripts.site_build.counties import format_et
from scripts.site_build.wave11 import collect_bills

PRIORITY = re.compile(
    r"<!-- prerender:priority:start -->.*?<!-- prerender:priority:end -->",
    re.DOTALL,
)
AWARDS = re.compile(
    r"<!-- prerender:awards:start -->.*?<!-- prerender:awards:end -->",
    re.DOTALL,
)
FEDERAL = re.compile(
    r"<!-- prerender:federal:start -->.*?<!-- prerender:federal:end -->",
    re.DOTALL,
)
AWARD_FEED = re.compile(
    r"<!-- prerender:awardfeed:start -->.*?<!-- prerender:awardfeed:end -->",
    re.DOTALL,
)
ALERTS = re.compile(
    r"<!-- prerender:alerts:start -->.*?<!-- prerender:alerts:end -->",
    re.DOTALL,
)
RANKS = re.compile(
    r"<!-- prerender:countyranks:start -->.*?<!-- prerender:countyranks:end -->",
    re.DOTALL,
)
DEADLINES = re.compile(
    r"<!-- prerender:deadlines:start -->.*?<!-- prerender:deadlines:end -->",
    re.DOTALL,
)
COVERAGE = re.compile(
    r"<!-- prerender:coverage:start -->.*?<!-- prerender:coverage:end -->",
    re.DOTALL,
)
STATUS = re.compile(
    r"<!-- prerender:status:start -->.*?<!-- prerender:status:end -->",
    re.DOTALL,
)
BILLS = re.compile(
    r"<!-- prerender:bills:start -->.*?<!-- prerender:bills:end -->",
    re.DOTALL,
)
BILL_INDEX = re.compile(
    r"<!-- prerender:billindex:start -->.*?<!-- prerender:billindex:end -->",
    re.DOTALL,
)


def _load(path: Path) -> dict:
    if not path.exists():
        return {"items": []}
    payload = json.loads(path.read_text(encoding="utf-8"))
    return payload if isinstance(payload, dict) else {"items": []}


def _esc(value: object) -> str:
    return html.escape(str(value or ""), quote=True)


def _money(amount: object) -> str:
    try:
        number = float(str(amount))
    except (TypeError, ValueError):
        return "Amount not published"
    if number >= 1_000_000_000:
        return f"{number / 1_000_000_000:.1f} billion USD"
    if number >= 1_000_000:
        return f"{number / 1_000_000:.1f} million USD"
    return f"{number:,.0f} USD"


def _priority_html(root: Path) -> str:
    federal = _load(root / "docs" / "data" / "federal-recent.json").get("items") or []
    bills = _load(root / "docs" / "bills" / "bills.json").get("items") or []
    rows = []
    for item in bills:
        if not isinstance(item, dict) or item.get("jurisdiction") != "fl":
            continue
        title = item.get("title") if isinstance(item.get("title"), dict) else {}
        summary = ""
        if isinstance(item.get("plain_summary"), dict):
            summary = item["plain_summary"].get("text") or ""
        date = ""
        timeline = item.get("status_timeline") or []
        if timeline and isinstance(timeline[0], dict):
            date = timeline[0].get("date") or ""
        rows.append(
            {
                "title": title.get("text") or item.get("citation"),
                "href": "bills/bill.html?id=" + str(item.get("id") or ""),
                "source": "Florida Legislature",
                "date": date,
                "identifier": item.get("citation"),
                "summary": summary,
            }
        )
        if len(rows) >= 2:
            break
    for item in federal:
        if not isinstance(item, dict):
            continue
        rows.append(
            {
                "title": item.get("title"),
                "href": f"r/{item.get('kind')}/{item.get('id')}.html",
                "source": item.get("source"),
                "date": item.get("date"),
                "identifier": item.get("identifier"),
                "summary": item.get("summary"),
            }
        )
        if len(rows) >= 6:
            break
    parts = []
    for item in rows[:6]:
        summary = (item.get("summary") or "Official record. Verify at the source.")[:220]
        ident = item["identifier"] or item["date"]
        parts.append(
            '<article class="pcard"><div><div class="eye">'
            '<span class="cat">Record</span>'
            f'<span class="src">{_esc(item["source"])}</span></div>'
            f'<h4><a data-official="1" href="{_esc(item["href"])}">'
            f'{_esc(item["title"])}</a></h4>'
            f'<p data-official="1">{_esc(summary)}</p>'
            f'<div class="meta">{_esc(item["source"])} · {_esc(item["date"])} · '
            f'{_esc(item["identifier"])}</div></div>'
            f'<div class="side"><div class="val">{_esc(ident)}</div>'
            f'<a class="pill solid" href="{_esc(item["href"])}">Open record</a>'
            "</div></article>"
        )
    return "".join(parts) or '<p class="fallback-note">No records in this feed.</p>'


def _award_rows(root: Path) -> str:
    awards = [
        item
        for item in (_load(root / "docs" / "data" / "awards.json").get("items") or [])
        if isinstance(item, dict) and item.get("kind") in {"award", "grant"}
    ][:5]
    notices = [
        item
        for item in (_load(root / "docs" / "data" / "federal-recent.json").get("items") or [])
        if isinstance(item, dict) and item.get("kind") == "federal_register"
    ][:3]
    rows = []
    for item in awards + notices:
        href = item.get("url") or (
            f"r/federal_register/{item.get('id')}.html"
            if item.get("kind") == "federal_register"
            else "money/awards.html"
        )
        if item.get("amount"):
            value = _money(item.get("amount"))
        else:
            value = item.get("documentType") or "Notice"
        status = "Published" if item.get("kind") == "federal_register" else "Awarded"
        agency = item.get("agency") or "Agency listed on the official record"
        rows.append(
            "<tr>"
            '<td><div class="tt">'
            f'<a data-official="1" href="{_esc(href)}">{_esc(item.get("title"))}</a>'
            "</div>"
            f'<div class="id">{_esc(item.get("date"))}</div></td>'
            f'<td><span class="src">{_esc(item.get("source"))}</span></td>'
            f"<td>{_esc(agency)}</td>"
            f'<td>{_esc(item.get("place") or "United States")}</td>'
            f'<td class="r val">{_esc(value)}</td>'
            f'<td><span class="badge awarded">{status}</span></td>'
            f'<td class="r"><a class="pill" href="{_esc(href)}">Open</a></td>'
            "</tr>"
        )
    return "".join(rows)


def _retrieved_label(value: object) -> str:
    raw = str(value or "").strip()
    if not raw:
        return "the latest collector run"
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw):
        return format_et(raw + "T12:00:00-05:00").rsplit(",", 1)[0]
    return format_et(raw)


def _rule_badge(item: dict) -> str:
    doc = str(item.get("documentType") or "").strip()
    if doc:
        return doc.upper()
    kind = str(item.get("kind") or "")
    labels = {
        "federal_register": "RULE",
        "bill": "BILL",
        "vote": "VOTE",
        "executive_order": "EXECUTIVE ORDER",
    }
    return labels.get(kind, kind.replace("_", " ").upper() or "RECORD")


def _federal_html(root: Path) -> str:
    feed = _load(root / "docs" / "data" / "federal-recent.json")
    items = (feed.get("items") or [])[:8]
    retrieved = _retrieved_label(feed.get("updated"))
    parts = []
    for item in items:
        if not isinstance(item, dict):
            continue
        href = item.get("url") or f"r/{item.get('kind')}/{item.get('id')}.html"
        pills = [f'<span class="briefing-badge">{_esc(_rule_badge(item))}</span>']
        identifier = str(item.get("identifier") or "").strip()
        if identifier:
            pills.append(f'<span class="briefing-id">{_esc(identifier)}</span>')
        date = str(item.get("date") or "").strip()
        if date:
            pills.append(
                f'<time class="briefing-date" datetime="{_esc(date)}">{_esc(date)}</time>'
            )
        source = item.get("source") or "Official source"
        parts.append(
            '<article class="card briefing-card">'
            f'<div class="briefing-pills">{"".join(pills)}</div>'
            f'<h2><a data-official="1" href="{_esc(href)}">{_esc(item.get("title"))}</a></h2>'
            '<div class="briefing-foot">'
            f'<p class="briefing-source">{_esc(source)} · Retrieved {_esc(retrieved)}</p>'
            '<a class="briefing-report" href="corrections.html">Report an error</a>'
            "</div></article>"
        )
    return "".join(parts)


def _awards_table(root: Path) -> str:
    items = [
        item
        for item in (_load(root / "docs" / "data" / "awards.json").get("items") or [])
        if isinstance(item, dict)
    ]
    rows = []
    for item in items:
        href = item.get("url") or "awards.html"
        agency = item.get("agency") or item.get("naics") or "Listed on the official record"
        sam_url = item.get("samUrl")
        if sam_url:
            sam = (
                '<span class="sam-pills">'
                f'<a class="sam-verified" data-official="1" href="{_esc(sam_url)}">'
                "Verified SAM.gov</a>"
                f'<a class="sam-pill sam-entity" data-official="1" href="{_esc(sam_url)}">'
                "SAM.gov Entity</a>"
                '<a class="sam-pill sam-exclusions" href="https://sam.gov/search/?index=ex">Exclusions</a>'
                '<a class="sam-pill sam-opportunities" href="https://sam.gov/search/?index=opp">Opportunities</a>'
                "</span>"
            )
        else:
            tip = (
                "Agency aggregate total — no single recipient UEI"
                if item.get("kind") == "agency"
                else "NAICS sector total — no single recipient UEI"
                if item.get("kind") == "naics"
                else "No single recipient UEI on this row"
            )
            sam = f'<span class="sam-missing" title="{_esc(tip)}">—</span>'
        kind_label = {
            "award": "Contract",
            "grant": "Grant",
            "agency": "Agency",
            "naics": "NAICS sector",
        }.get(str(item.get("kind") or ""), str(item.get("kind") or ""))
        rows.append(
            "<tr>"
            '<th scope="row" data-label="Recipient">'
            f'<a data-official="1" href="{_esc(href)}">{_esc(item.get("title"))}</a>'
            "</th>"
            f'<td data-label="Type">{_esc(kind_label)}</td>'
            f'<td data-label="Agency">{_esc(agency)}</td>'
            f'<td data-label="State/Jurisdiction">{_esc(item.get("place") or "United States")}</td>'
            f'<td class="num" data-label="Amount/Obligation">'
            f'{_esc(_money(item.get("amount")))}</td>'
            f'<td class="num as-of" data-label="As-of Date">'
            f'{_esc(item.get("date") or item.get("asOf"))}</td>'
            f'<td class="sam-cell" data-label="SAM.gov">{sam}</td>'
            "</tr>"
        )
    caption = "USAspending obligations. Each name links to the official record."
    headers = (
        '<th scope="col" aria-sort="none"><button type="button" class="sort" data-sort="title">'
        '<span>Recipient</span><span class="sort-arrow" aria-hidden="true">↕</span></button></th>'
        '<th scope="col" aria-sort="none"><button type="button" class="sort" data-sort="kind">'
        '<span>Type</span><span class="sort-arrow" aria-hidden="true">↕</span></button></th>'
        '<th scope="col" aria-sort="none"><button type="button" class="sort" data-sort="agency">'
        '<span>Agency</span><span class="sort-arrow" aria-hidden="true">↕</span></button></th>'
        '<th scope="col" aria-sort="none"><button type="button" class="sort" data-sort="place">'
        '<span>State/Jurisdiction</span><span class="sort-arrow" aria-hidden="true">↕</span></button></th>'
        '<th scope="col" class="num" aria-sort="descending"><button type="button" class="sort is-active" data-sort="amount">'
        '<span>Amount/Obligation</span><span class="sort-arrow" aria-hidden="true">▼</span></button></th>'
        '<th scope="col" aria-sort="none"><button type="button" class="sort" data-sort="date">'
        '<span>As-of Date</span><span class="sort-arrow" aria-hidden="true">↕</span></button></th>'
        '<th scope="col">SAM.gov</th>'
    )
    return (
        f'<table class="money-table awards-table"><caption>{caption}</caption>'
        f"<thead><tr>{headers}</tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table>"
    )


def _fill(pattern: re.Pattern[str], start: str, body: str, end: str, text: str) -> str:
    return pattern.sub(start + body + end, text, count=1)


def _alerts_html(root: Path) -> str:
    items = (_load(root / "docs" / "data" / "federal-recent.json").get("items") or [])[:4]
    parts = []
    for item in items:
        if not isinstance(item, dict):
            continue
        href = f"r/{item.get('kind')}/{item.get('id')}.html"
        parts.append(
            f'<a class="alert-row" href="{_esc(href)}">'
            f'<span>{_esc(item.get("title"))}</span>'
            f'<time>{_esc(item.get("date"))}</time></a>'
        )
    return "".join(parts) or '<p class="fallback-note">No records in this feed.</p>'


def _ranks_html(root: Path) -> str:
    coverage = _load(root / "docs" / "data" / "county-coverage.json")
    rows = []
    for state in coverage.get("states") or []:
        rows.extend(state.get("counties") or [])
    live = [row for row in rows if isinstance(row, dict) and row.get("status") == "live"]
    live.sort(key=lambda row: str(row.get("name") or ""))
    parts = []
    for index, county in enumerate(live, start=1):
        name = county.get("name") or ""
        slug = str(name).lower().replace(".", "").replace(" ", "-")
        parts.append(
            '<div class="rank">'
            f'<div class="n"><i>{index}</i><span>'
            f'<a href="place/{_esc(slug)}.html">{_esc(name)}</a></span></div>'
            '<div class="bar"><b class="live"></b></div>'
            '<div class="c">Live</div></div>'
        )
    return "".join(parts)


def _deadlines_html(root: Path) -> str:
    items = (_load(root / "docs" / "data" / "deadlines-recent.json").get("items") or [])[:5]
    parts = []
    for item in items:
        if not isinstance(item, dict):
            continue
        record_id = item.get("recordId") or item.get("id")
        href = f"r/federal_register/{record_id}.html"
        due = item.get("commentsCloseOn") or item.get("date") or ""
        parts.append(
            f'<p class="meta"><a href="{_esc(href)}">{_esc(item.get("title"))}</a>'
            f" · {_esc(due)}</p>"
        )
    return "".join(parts) or '<p class="fallback-note">No records in this feed.</p>'


def _coverage_html(root: Path) -> str:
    payload = _load(root / "docs" / "data" / "coverage.json")
    hidden = {"house-ptr", "senate-efd"}
    sources = [
        source
        for source in (payload.get("sources") or [])
        if isinstance(source, dict) and source.get("id") not in hidden
    ]
    rows = []
    for source in sources:
        status = "Turned off." if source.get("enabled") is False else (
            source.get("alarm") or "Stale." if source.get("stale") else "Current."
        )
        terms = source.get("termsUrl") or ""
        terms_html = (
            f'<a href="{_esc(terms)}">Terms for {_esc(source.get("name"))}</a>'
            if terms
            else "Terms not published"
        )
        source_url = source.get("sourceUrl") or ""
        name = _esc(source.get("name") or source.get("id"))
        name_html = f'<a href="{_esc(source_url)}">{name}</a>' if source_url else name
        rows.append(
            "<tr>"
            f"<td>{name_html}<div class=\"note\">{_esc(source.get('attribution'))}</div></td>"
            "<td>"
            + _esc(
                format_et(str(source.get("lastRun")))
                if source.get("lastRun")
                else "Never"
            )
            + "</td>"
            f"<td>{_esc(source.get('latestRecordDate') or 'No dated record')}</td>"
            "<td>"
            + _esc(
                source.get("recordCount")
                if source.get("recordCount") is not None
                else "Not counted"
            )
            + "</td>"
            f"<td>{_esc(status)}</td>"
            f"<td>{terms_html}</td>"
            "</tr>"
        )
    return (
        '<div class="table-scroll" role="region" aria-label="Official sources and freshness">'
        "<table class=\"coverage-table\"><caption class=\"note\">Official sources and freshness</caption>"
        "<thead><tr><th>Source</th><th>Last run</th><th>Latest record</th>"
        "<th>Published records</th><th>Status</th><th>Terms</th></tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table></div>"
    )


def _status_html(root: Path) -> str:
    payload = _load(root / "docs" / "data" / "status.json")
    hidden = {"house-ptr", "senate-efd"}
    rows = []
    for item in payload.get("items") or []:
        if not isinstance(item, dict) or item.get("id") in hidden:
            continue
        records = item.get("records")
        record_text = str(records) if isinstance(records, int) else "Not published"
        if item.get("enabled") is False:
            freshness = "Turned off."
        elif item.get("stale") and item.get("alarm"):
            freshness = str(item.get("alarm"))
        elif item.get("stale"):
            freshness = "Stale."
        elif item.get("stale") is False:
            freshness = "Current."
        else:
            freshness = "Not checked."
        errors = item.get("errors") if isinstance(item.get("errors"), list) else []
        rows.append(
            "<tr>"
            f"<td>{_esc(item.get('name') or item.get('id'))}</td>"
            "<td>"
            + _esc(
                format_et(str(item.get("lastRun"))) if item.get("lastRun") else "Never"
            )
            + "</td>"
            f"<td>{_esc(record_text)}</td>"
            f"<td>{_esc(freshness)}</td>"
            f"<td>{_esc('; '.join(str(err) for err in errors if err) or 'None')}</td>"
            "</tr>"
        )
    return (
        '<div class="table-scroll" role="region" aria-label="Scraper status">'
        "<table><thead><tr><th>Scraper</th><th>Last run</th><th>Records</th>"
        "<th>Freshness</th><th>Errors</th></tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table></div>"
    )


def _bill_latest(item: dict) -> tuple[str, str]:
    timeline = item.get("status_timeline") or []
    best_date = ""
    best_event = ""
    for row in timeline:
        if not isinstance(row, dict):
            continue
        date = str(row.get("date") or "")
        if date >= best_date:
            best_date = date
            best_event = str(row.get("event") or "")
    return best_date, best_event


def _bill_index_html(root: Path) -> str:
    payload = _load(root / "docs" / "data" / "bills-recent.json")
    items = payload.get("items") or []
    if not items:
        items = collect_bills(root)[:25]
    parts = []
    for item in items:
        if not isinstance(item, dict):
            continue
        href = str(item.get("u") or "")
        title = str(item.get("t") or item.get("n") or "Bill")
        ident = str(item.get("n") or "")
        day = str(item.get("d") or "")
        chamber = str(item.get("c") or "")
        jurisdiction = "Florida" if item.get("j") == "fl" else "Congress.gov"
        badge = "FL SENATE" if item.get("j") == "fl" else "CONGRESS"
        link = (
            f'<a data-official="1" href="{_esc(href)}">{_esc(title)}</a>'
            if href
            else _esc(title)
        )
        pills = [f'<span class="briefing-badge">{badge}</span>']
        if ident:
            pills.append(f'<span class="briefing-id">{_esc(ident)}</span>')
        if chamber:
            pills.append(f'<span class="briefing-id">{_esc(chamber.title())}</span>')
        if day:
            pills.append(f'<time class="briefing-date" datetime="{_esc(day)}">{_esc(day)}</time>')
        parts.append(
            '<article class="card briefing-card bill-index-card">'
            f'<div class="briefing-pills">{"".join(pills)}</div>'
            f"<h2>{link}</h2>"
            "<p class=\"meta\">"
            f"{_esc(jurisdiction)} · Latest action {_esc(day) or 'date not listed'}"
            "</p>"
            "</article>"
        )
    return "".join(parts) or '<p class="empty">No records in this feed.</p>'


def _bills_html(root: Path) -> str:
    feed = _load(root / "docs" / "bills" / "bills.json")
    items = (feed.get("items") or [])[:24]
    retrieved = _retrieved_label(feed.get("updated"))
    parts = []
    for item in items:
        if not isinstance(item, dict):
            continue
        title = item.get("title") if isinstance(item.get("title"), dict) else {}
        href = "bill.html?id=" + str(item.get("id") or "")
        source = title.get("source_url") or ""
        badge = "FL SENATE" if item.get("jurisdiction") == "fl" else "CONGRESS"
        latest_date, latest_event = _bill_latest(item)
        pills = [f'<span class="briefing-badge">{badge}</span>']
        citation = str(item.get("citation") or "").strip()
        if citation:
            pills.append(f'<span class="briefing-id">{_esc(citation)}</span>')
        if latest_date:
            pills.append(
                f'<time class="briefing-date" datetime="{_esc(latest_date)}">'
                f"{_esc(latest_date)}</time>"
            )
        source_html = (
            f'<a data-official="1" href="{_esc(source)}">Official record</a>'
            if source
            else "Official record"
        )
        status_html = f'<p class="meta">{_esc(latest_event)}</p>' if latest_event else ""
        parts.append(
            '<article class="card briefing-card">'
            f'<div class="briefing-pills">{"".join(pills)}</div>'
            f'<h2><a href="{_esc(href)}">{_esc(title.get("text") or item.get("citation"))}</a></h2>'
            f"{status_html}"
            '<div class="briefing-foot">'
            f'<p class="briefing-source">{source_html} · Retrieved {_esc(retrieved)}</p>'
            '<a class="briefing-report" href="../corrections.html">Report an error</a>'
            "</div></article>"
        )
    return "".join(parts) or '<p class="empty">No records in this feed.</p>'


def prerender_from_repo(root: Path) -> None:
    index = root / "docs" / "index.html"
    html_text = index.read_text(encoding="utf-8")
    html_text = _fill(
        PRIORITY,
        "<!-- prerender:priority:start -->",
        _priority_html(root),
        "<!-- prerender:priority:end -->",
        html_text,
    )
    html_text = _fill(
        AWARDS,
        "<!-- prerender:awards:start -->",
        _award_rows(root),
        "<!-- prerender:awards:end -->",
        html_text,
    )
    html_text = _fill(
        ALERTS,
        "<!-- prerender:alerts:start -->",
        _alerts_html(root),
        "<!-- prerender:alerts:end -->",
        html_text,
    )
    html_text = _fill(
        RANKS,
        "<!-- prerender:countyranks:start -->",
        _ranks_html(root),
        "<!-- prerender:countyranks:end -->",
        html_text,
    )
    html_text = _fill(
        DEADLINES,
        "<!-- prerender:deadlines:start -->",
        _deadlines_html(root),
        "<!-- prerender:deadlines:end -->",
        html_text,
    )
    index.write_text(html_text, encoding="utf-8")

    federal = root / "docs" / "federal.html"
    federal_html = federal.read_text(encoding="utf-8")
    if 'id="prerender-feed"' in federal_html:
        federal_html = _fill(
            FEDERAL,
            "<!-- prerender:federal:start -->",
            _federal_html(root),
            "<!-- prerender:federal:end -->",
            federal_html,
        )
        federal.write_text(federal_html, encoding="utf-8")

    awards = root / "docs" / "money" / "awards.html"
    awards_html = awards.read_text(encoding="utf-8")
    awards_html = _fill(
        AWARD_FEED,
        "<!-- prerender:awardfeed:start -->",
        _awards_table(root),
        "<!-- prerender:awardfeed:end -->",
        awards_html,
    )
    awards.write_text(awards_html, encoding="utf-8")

    coverage = root / "docs" / "coverage.html"
    coverage_html = coverage.read_text(encoding="utf-8")
    if "<!-- prerender:coverage:start -->" in coverage_html:
        coverage_html = _fill(
            COVERAGE,
            "<!-- prerender:coverage:start -->",
            _coverage_html(root),
            "<!-- prerender:coverage:end -->",
            coverage_html,
        )
        coverage.write_text(coverage_html, encoding="utf-8")

    status = root / "docs" / "status.html"
    status_html = status.read_text(encoding="utf-8")
    if "<!-- prerender:status:start -->" in status_html:
        status_html = _fill(
            STATUS,
            "<!-- prerender:status:start -->",
            _status_html(root),
            "<!-- prerender:status:end -->",
            status_html,
        )
        status.write_text(status_html, encoding="utf-8")

    bills = root / "docs" / "bills" / "index.html"
    bills_html = bills.read_text(encoding="utf-8")
    if "<!-- prerender:bills:start -->" in bills_html:
        bills_html = _fill(
            BILLS,
            "<!-- prerender:bills:start -->",
            _bills_html(root),
            "<!-- prerender:bills:end -->",
            bills_html,
        )
        featured = len((_load(root / "docs" / "bills" / "bills.json").get("items") or []))
        count_label = (
            "Showing 1 featured bill" if featured == 1 else f"Showing {featured} featured bills"
        )
        bills_html = re.sub(
            r'(<p id="updated" class="result-count">).*?(</p>)',
            rf"\1{count_label}\2",
            bills_html,
            count=1,
        )
        if "<!-- prerender:billindex:start -->" in bills_html:
            bills_html = _fill(
                BILL_INDEX,
                "<!-- prerender:billindex:start -->",
                _bill_index_html(root),
                "<!-- prerender:billindex:end -->",
                bills_html,
            )
            index = _load(root / "docs" / "data" / "bills-index.json")
            total = int(index.get("count") or 0)
            shown = min(25, total)
            index_label = (
                f"Showing 1–{shown} of {total:,} bills" if total else "Showing 0 bills"
            )
            bills_html = re.sub(
                r'(<p id="bill-index-count" class="result-count">).*?(</p>)',
                rf"\1{index_label}\2",
                bills_html,
                count=1,
            )
        bills.write_text(bills_html, encoding="utf-8")

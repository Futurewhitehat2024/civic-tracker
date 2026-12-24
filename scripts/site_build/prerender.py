"""Pre-render public briefing lists so core pages stay readable without scripts."""

from __future__ import annotations

import html
import json
import re
from pathlib import Path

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
            f'<div class="id">{_esc(item.get("id"))} · {_esc(item.get("date"))}</div></td>'
            f'<td><span class="src">{_esc(item.get("source"))}</span></td>'
            f"<td>{_esc(agency)}</td>"
            f'<td>{_esc(item.get("place") or "United States")}</td>'
            f'<td class="r val">{_esc(value)}</td>'
            f'<td><span class="badge awarded">{status}</span></td>'
            f'<td class="r"><a class="pill" href="{_esc(href)}">Open</a></td>'
            "</tr>"
        )
    return "".join(rows)


def _federal_html(root: Path) -> str:
    items = (_load(root / "docs" / "data" / "federal-recent.json").get("items") or [])[:8]
    parts = []
    for item in items:
        if not isinstance(item, dict):
            continue
        href = item.get("url") or f"r/{item.get('kind')}/{item.get('id')}.html"
        parts.append(
            '<article class="card">'
            f'<h2><a data-official="1" href="{_esc(href)}">{_esc(item.get("title"))}</a></h2>'
            f'<p class="meta">{_esc(item.get("kind"))} · {_esc(item.get("identifier"))} · '
            f'{_esc(item.get("date"))} · {_esc(item.get("source"))}</p>'
            f'<p class="meta">Source: {_esc(item.get("source"))}. '
            f'Date {_esc(item.get("date"))}.</p>'
            "</article>"
        )
    return "".join(parts)


def _awards_table(root: Path) -> str:
    items = [
        item
        for item in (_load(root / "docs" / "data" / "awards.json").get("items") or [])
        if isinstance(item, dict)
    ][:12]
    rows = []
    for item in items:
        href = item.get("url") or "awards.html"
        agency = item.get("agency") or item.get("naics") or "Listed on the official record"
        sam = "SAM.gov entity" if item.get("samUrl") else "No UEI on this USAspending row"
        rows.append(
            "<tr>"
            '<th scope="row">'
            f'<a data-official="1" href="{_esc(href)}">{_esc(item.get("title"))}</a>'
            "</th>"
            f'<td>{_esc(item.get("kind"))}</td>'
            f"<td>{_esc(agency)}</td>"
            f'<td>{_esc(item.get("place") or "United States")}</td>'
            f'<td class="num">{_esc(_money(item.get("amount")))}</td>'
            f'<td>{_esc(item.get("date") or item.get("asOf"))}</td>'
            f"<td>{sam}</td>"
            "</tr>"
        )
    caption = "USAspending obligations. Each name links to the official record."
    return (
        f'<table class="money-table"><caption>{caption}</caption>'
        "<thead><tr><th>Record</th><th>Type</th><th>Agency or NAICS sector</th>"
        "<th>Place</th><th>Amount</th><th>Date</th><th>SAM.gov</th></tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table>"
    )


def _fill(pattern: re.Pattern[str], start: str, body: str, end: str, text: str) -> str:
    return pattern.sub(start + body + end, text, count=1)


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

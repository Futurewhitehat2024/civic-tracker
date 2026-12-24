"""Write robots, the sitemap, and per-page SEO tags from the site config.

The public origin and the site name each live in docs/js/config.js.
Run this after either value changes. Flag-off intel pages stay out of the
sitemap and carry noindex while intelProducts is false.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
CONFIG = DOCS / "js" / "config.js"
FLAGS = DOCS / "js" / "flags.js"

DESCRIPTIONS = {
    "index.html": "Daily briefing of federal rules, contracts, bills, and Florida county coverage.",
    "federal.html": "Federal records, each linked to the official source.",
    "about.html": "Sources this site uses, and what it does not do.",
    "status.html": "Last run, record counts, and errors for each source.",
    "corrections.html": "How to report a record that disagrees with its source.",
    "coverage.html": "Each public source, its terms, and its latest record date.",
    "methodology.html": "How records are collected, dated, and linked to the source.",
    "bills/index.html": "Federal and Florida bills, with status and official links.",
    "bills/bill.html": "One bill: status, sponsors, votes, and the official source.",
    "money/index.html": "Federal spending, awards, and interest rates.",
    "money/spending.html": "Treasury receipts, outlays, deficit, and debt.",
    "money/awards.html": "Award totals by organization, agency, or sector.",
    "money/rates.html": "Published federal interest rates and the official source.",
    "place/index.html": (
        "Florida county coverage: live meeting feeds and statewide plus federal coverage."
    ),
    "search/index.html": (
        "Search Congress bills, Federal Register rules, awards, Florida bills, and county meetings."
    ),
    "search.html": (
        "Search Congress bills, Federal Register rules, awards, Florida bills, and county meetings."
    ),
    "account.html": "Create a free account for watchlists, saved searches, and alert preferences.",
    "watch.html": "Follow rulemaking, awards, bills, comment deadlines, and Florida counties.",
    "alerts.html": "Choose email and SMS alert preferences for rulemaking, awards, bills, and comment deadlines.",
    "plans.html": "Free, Pro, and Business plans based on datasets, jurisdictions, and history.",
    "widgets/feeds/index.html": "RSS, JSON Feed, and a calendar of stated comment deadlines.",
    "widgets/embed.html": "Votes, rules, and comment-deadline widgets that credit this site.",
    "widgets/votes.html": "Latest House and Senate votes, each linked to its record page.",
    "widgets/rules.html": "Latest final rules, each linked to its record page.",
    "widgets/deadlines.html": "Open comment deadlines from the official close date.",
    "offline.html": "Record pages already opened in this browser, available without the network.",
    "legal/terms.html": "Draft terms of use, pending attorney review.",
    "legal/privacy.html": "Draft privacy policy, pending attorney review.",
    "legal/acceptable-use.html": "Draft acceptable use policy, pending attorney review.",
    "legal/disclaimer.html": "Draft disclaimer, pending attorney review.",
    "legal/dmca.html": "Draft copyright complaint policy, pending attorney review.",
    "legal/fcra.html": "Draft notice: this site is not a consumer reporting agency.",
    "legal/accessibility.html": "Draft accessibility statement, pending attorney review.",
    "legal/contact.html": "Draft contact page, pending attorney review.",
    "briefs/index.html": "Brief archive. Not published while intel products are off.",
    "briefs/brief.html": "One brief. Not published while intel products are off.",
    "briefs/context.html": "Brief context. Not published while intel products are off.",
    "briefs/digest.html": "Brief digest. Not published while intel products are off.",
    "forecasts/index.html": "Forecast page. Not published while intel products are off.",
    "forecasts/bill.html": "Bill forecasts. Not published while intel products are off.",
    "forecasts/methodology.html": "Forecast method. Not published while intel products are off.",
    "reports/index.html": "Reports. Not published while intel products are off.",
    "watch/topics.html": "Topic watch. Not published while intel products are off.",
    "watch/trade.html": "Trade orders. Not published while intel products are off.",
    "eo/index.html": "Executive orders. Not published while intel products are off.",
}

INTEL_PREFIXES = ("briefs/", "forecasts/", "reports/", "watch/", "eo/")
SEO_BLOCK = re.compile(r"\n?  <!-- seo:start -->.*?<!-- seo:end -->\n?", re.DOTALL)


def _config_value(source: str, key: str) -> str:
    match = re.search(rf'{key}:\s*"([^"]+)"', source)
    if not match:
        raise SystemExit(f"docs/js/config.js must set {key}")
    return match.group(1)


def _intel_on() -> bool:
    text = FLAGS.read_text(encoding="utf-8")
    match = re.search(r'"intelProducts":\s*(true|false)', text)
    return bool(match and match.group(1) == "true")


def _pages() -> list[Path]:
    pages = []
    for path in sorted(DOCS.rglob("*.html")):
        if "partials" in path.relative_to(DOCS).parts:
            continue
        pages.append(path)
    return pages


def _canonical(origin: str, rel: str) -> str:
    if rel == "index.html":
        return origin.rstrip("/") + "/"
    return origin.rstrip("/") + "/" + rel


def _block(origin: str, brand: str, rel: str, title: str, noindex: bool) -> str:
    description = DESCRIPTIONS[rel]
    url = _canonical(origin, rel)
    robots = '  <meta name="robots" content="noindex">\n' if noindex else ""
    return (
        "  <!-- seo:start -->\n"
        f'  <meta name="description" content="{description}">\n'
        f"{robots}"
        f'  <link rel="canonical" href="{url}">\n'
        f'  <meta property="og:title" content="{title}">\n'
        f'  <meta property="og:description" content="{description}">\n'
        f'  <meta property="og:url" content="{url}">\n'
        '  <meta property="og:type" content="website">\n'
        f'  <meta property="og:site_name" content="{brand}">\n'
        f'  <meta property="og:image" content="{origin.rstrip("/")}/r/og-card.png">\n'
        '  <meta name="twitter:card" content="summary">\n'
        f'  <meta name="twitter:title" content="{title}">\n'
        f'  <meta name="twitter:description" content="{description}">\n'
        "  <script type=\"application/ld+json\">"
        f"{_jsonld(origin, brand, rel, title, description)}</script>\n"
        "  <!-- seo:end -->\n"
    )


def _jsonld(origin: str, brand: str, rel: str, title: str, description: str) -> str:
    url = _canonical(origin, rel)
    graph = [
        {
            "@type": "WebSite",
            "name": brand,
            "url": origin.rstrip("/") + "/",
            "description": description,
        },
        {
            "@type": "GovernmentService",
            "name": title,
            "url": url,
            "serviceType": "Public civic briefing",
            "provider": {"@type": "Organization", "name": brand},
        },
    ]
    if rel in {"index.html", "federal.html", "money/awards.html", "coverage.html", "search.html"}:
        graph.append(
            {
                "@type": "Dataset",
                "name": title,
                "description": description,
                "url": url,
                "creator": {"@type": "Organization", "name": brand},
            }
        )
    return json.dumps({"@context": "https://schema.org", "@graph": graph}, separators=(",", ":"))


OLD_RECORD_PREFIX = "https://futurewhitehat2024.github.io/civic-tracker/"


def _rewrite_record_origin(path: Path, origin: str) -> None:
    html = path.read_text(encoding="utf-8")
    updated = html.replace(OLD_RECORD_PREFIX, origin.rstrip("/") + "/")
    if updated != html:
        path.write_text(updated, encoding="utf-8")


def sync() -> None:
    config = CONFIG.read_text(encoding="utf-8")
    origin = _config_value(config, "siteOrigin")
    brand = _config_value(config, "name")
    intel_on = _intel_on()
    sitemap_urls: list[str] = []
    for path in _pages():
        rel = path.relative_to(DOCS).as_posix()
        if rel.startswith("r/"):
            _rewrite_record_origin(path, origin)
            sitemap_urls.append(_canonical(origin, rel))
            continue
        if rel not in DESCRIPTIONS:
            if rel.startswith("place/") and rel.endswith(".html"):
                DESCRIPTIONS[rel] = (
                    "Florida county coverage, meeting records, and official sources."
                )
            else:
                raise SystemExit(f"missing SEO description for {rel}")
        html = path.read_text(encoding="utf-8")
        title_match = re.search(r"<title>(.*?)</title>", html, re.DOTALL)
        if not title_match:
            raise SystemExit(f"{rel} has no title")
        noindex = (not intel_on) and rel.startswith(INTEL_PREFIXES)
        block = _block(origin, brand, rel, title_match.group(1).strip(), noindex)
        html = SEO_BLOCK.sub("\n", html)
        if 'name="viewport"' not in html:
            raise SystemExit(f"{rel} has no viewport meta")
        viewport = '<meta name="viewport" content="width=device-width, initial-scale=1">'
        html = html.replace(viewport, viewport + "\n" + block.rstrip("\n"), 1)
        path.write_text(html, encoding="utf-8")
        if not noindex:
            sitemap_urls.append(_canonical(origin, rel))

    robots = [
        "User-agent: *",
        "Allow: /",
    ]
    if not intel_on:
        for prefix in INTEL_PREFIXES:
            robots.append(f"Disallow: /{prefix}")
    robots.append(f"Sitemap: {origin.rstrip('/')}/sitemap.xml")
    (DOCS / "robots.txt").write_text("\n".join(robots) + "\n", encoding="utf-8")

    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ]
    for url in sitemap_urls:
        lines.append("  <url>")
        lines.append(f"    <loc>{url}</loc>")
        lines.append("  </url>")
    lines.append("</urlset>")
    (DOCS / "sitemap.xml").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sync()

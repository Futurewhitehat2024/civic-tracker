"""Shared public-site chrome: navigation, breadcrumbs, footer, and page stamping."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from scripts.site_build.titles import apply_title, title_for

NAV_ITEMS = (
    ("Briefing", "index.html"),
    ("Contracts & Awards", "money/awards.html"),
    ("Rulemaking", "federal.html"),
    ("Legislation", "bills/index.html"),
    ("Florida Counties", "place/index.html"),
    ("Coverage", "coverage.html"),
    ("Search", "search.html"),
)

NAV_GROUPS = (
    ("Briefing", "index.html", ()),
    (
        "Federal",
        None,
        (
            ("Rulemaking", "federal.html"),
            ("Legislation", "bills/index.html"),
            ("Contracts & Awards", "money/awards.html"),
            ("Federal Spending", "money/spending.html"),
        ),
    ),
    (
        "Florida",
        None,
        (
            ("Florida Counties", "place/index.html"),
            ("Collier County", "place/collier.html"),
            ("Live Meeting Feeds", "place/index.html#live-counties"),
        ),
    ),
    (
        "Coverage & Data",
        None,
        (
            ("Coverage", "coverage.html"),
            ("Exports & API", "widgets/feeds/index.html"),
            ("Plans", "plans.html"),
        ),
    ),
    ("Search", "search.html", ()),
)

BREADCRUMBS = {
    "index.html": None,
    "money/awards.html": "Contracts & Awards",
    "money/index.html": "Federal spending",
    "money/rates.html": "Interest rates",
    "money/spending.html": "Federal spending",
    "federal.html": "Federal Rulemaking",
    "bills/index.html": "Legislation",
    "bills/bill.html": "Legislation",
    "place/index.html": "Florida Counties",
    "coverage.html": "Coverage & Freshness",
    "search.html": "Search",
    "search/index.html": "Search",
    "account.html": "Account & Alerts",
    "watch.html": "Account & Alerts",
    "alerts.html": "Account & Alerts",
    "plans.html": "Plans",
    "status.html": "Freshness Status",
    "about.html": "About",
    "methodology.html": "Data Sources",
    "corrections.html": "Corrections",
    "widgets/feeds/index.html": "Export, RSS & ICS",
    "widgets/embed.html": "Widgets",
    "widgets/votes.html": "Widgets",
    "widgets/rules.html": "Widgets",
    "widgets/deadlines.html": "Widgets",
    "r/index.html": "Records",
    "offline.html": "Offline",
}

HEADER_RE = re.compile(r"<header\b[^>]*>.*?</header>", re.DOTALL | re.IGNORECASE)
FOOTER_RE = re.compile(r"<footer\b[^>]*>.*?</footer>", re.DOTALL | re.IGNORECASE)
CRUMB_RE = re.compile(
    r'<nav\b[^>]*aria-label="Breadcrumb"[^>]*>.*?</nav>',
    re.DOTALL | re.IGNORECASE,
)
SKIP_RE = re.compile(
    r'<a class="skip(?:-link)?" href="#[^"]+">.*?</a>',
    re.DOTALL | re.IGNORECASE,
)
MAIN_RE = re.compile(r"<main\b", re.IGNORECASE)
BODY_RE = re.compile(r"<body\b([^>]*)>", re.IGNORECASE)
SCRIPT_CHROME_RE = re.compile(r'<script src="[^"]*js/chrome\.js"></script>')
SCRIPT_CONFIG_RE = re.compile(r'<script src="[^"]*js/config\.js"></script>')
THEME_RE = re.compile(r'<script src="[^"]*js/theme\.js"></script>')
CSS_RE = re.compile(r'<link rel="stylesheet" href="[^"]*css/site\.css">')

THEME_BUTTON = (
    '<button type="button" class="icon-btn" id="theme-toggle" '
    'aria-label="Switch to dark theme" aria-pressed="false">'
    '<svg class="theme-icon moon" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="1.8" stroke-linecap="round" aria-hidden="true">'
    '<path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5Z"/></svg>'
    "</button>"
)
MENU_BUTTON = (
    '<button type="button" class="icon-btn menu-btn" aria-label="Menu" '
    'aria-expanded="false">'
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
    'stroke-linecap="round" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16"/></svg>'
    "</button>"
)


def prefix_for(rel: str) -> str:
    depth = rel.count("/")
    return "../" * depth


def current_nav(rel: str) -> str | None:
    if rel in {"index.html"}:
        return "index.html"
    if rel.startswith("money/awards"):
        return "money/awards.html"
    if rel == "federal.html" or rel.startswith("r/federal_register/"):
        return "federal.html"
    if rel.startswith("bills/") or rel.startswith("r/bill/") or rel.startswith("r/vote/"):
        return "bills/index.html"
    if rel.startswith("place/"):
        return "place/index.html"
    if rel in {"coverage.html", "status.html"}:
        return "coverage.html"
    if rel in {"search.html", "search/index.html"}:
        return "search.html"
    if rel in {"money/spending.html", "money/index.html", "money/rates.html"}:
        return "money/spending.html"
    if rel in {"plans.html", "widgets/feeds/index.html"}:
        return rel
    return None


def breadcrumb_label(rel: str, html: str) -> str | None:
    if rel == "index.html":
        return None
    if rel in BREADCRUMBS:
        return BREADCRUMBS[rel]
    if rel.startswith("place/") and rel.endswith(".html") and rel != "place/index.html":
        title = re.search(r'data-page-title="([^"]+)"', html)
        if title:
            return title.group(1)
        heading = re.search(r"<h1>([^<]+)</h1>", html)
        if heading:
            return heading.group(1)
        slug = Path(rel).stem.replace("-", " ")
        return slug.title() + " County"
    if rel.startswith("legal/"):
        return Path(rel).stem.replace("-", " ").title()
    if rel.startswith("r/"):
        return "Records"
    title = re.search(r'data-page-title="([^"]+)"', html)
    if title:
        return title.group(1)
    heading = re.search(r"<title>([^<]+)</title>", html)
    return heading.group(1) if heading else "Page"


def nav_html(prefix: str, rel: str) -> str:
    current = current_nav(rel)
    parts = ['<nav aria-label="Primary">']
    for label, href, children in NAV_GROUPS:
        if not children:
            attr = ' aria-current="page"' if current == href else ""
            parts.append(f'      <a href="{prefix}{href}"{attr}>{label}</a>')
            continue
        child_html = []
        group_current = False
        for child_label, child_href in children:
            child_path = child_href.split("#", 1)[0]
            is_current = current == child_path or (
                child_path == "place/index.html" and rel.startswith("place/")
            )
            if is_current and child_label != "Live Meeting Feeds":
                group_current = True
            attr = ' aria-current="page"' if is_current and child_label != "Live Meeting Feeds" else ""
            child_html.append(f'          <a href="{prefix}{child_href}"{attr}>{child_label}</a>')
        current_attr = ' aria-current="true"' if group_current else ""
        parts.append('      <div class="nav-drop">')
        parts.append(
            f'        <button type="button" class="nav-drop-btn" aria-expanded="false" '
            f'aria-haspopup="true"{current_attr}>{label}</button>'
        )
        parts.append('        <div class="nav-drop-menu">')
        parts.extend(child_html)
        parts.append("        </div>")
        parts.append("      </div>")
    parts.append("    </nav>")
    return "\n".join(parts)


def header_html(prefix: str, rel: str) -> str:
    return (
        '<header class="site-header wrap">\n'
        f'    <a class="site-name" href="{prefix}index.html" data-site-name></a>\n'
        f"    {nav_html(prefix, rel)}\n"
        '    <div class="mast-actions">\n'
        f'      <a class="icon-btn header-search" href="{prefix}search.html" '
        'aria-label="Search public records">'
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
        'aria-hidden="true"><circle cx="11" cy="11" r="7"/>'
        '<path d="m20 20-3.5-3.5"/></svg></a>\n'
        f'      <a class="btn btn-ghost mast-account" href="{prefix}account.html">Account</a>\n'
        f"      {THEME_BUTTON}\n"
        f'      <a class="btn btn-primary mast-start" href="{prefix}watch.html">Start monitoring</a>\n'
        f"      {MENU_BUTTON}\n"
        "    </div>\n"
        '    <div class="drawer-actions">\n'
        f'      <a class="btn btn-ghost" href="{prefix}account.html">Account</a>\n'
        f'      <a class="btn btn-primary" href="{prefix}watch.html">Start monitoring</a>\n'
        "    </div>\n"
        "  </header>"
    )


def breadcrumb_html(prefix: str, rel: str, html: str) -> str:
    label = breadcrumb_label(rel, html)
    if not label:
        return ""
    parts = [f'<a href="{prefix}index.html">Briefing</a>']
    if rel.startswith("place/") and rel.endswith(".html") and rel != "place/index.html":
        parts.append('<span aria-hidden="true">/</span>')
        parts.append('<a href="index.html">Florida Counties</a>')
    parts.append('<span aria-hidden="true">/</span>')
    parts.append(f"<span>{label}</span>")
    return (
        '<nav class="crumbs wrap" aria-label="Breadcrumb">\n    '
        + "".join(parts)
        + "\n  </nav>"
    )


def footer_html(prefix: str) -> str:
    return f"""<footer class="site-footer wrap">
    <div class="footer-grid">
      <div>
        <p data-disclosure="d5"><span data-site-name></span> is a private service. It is not affiliated with, operated by or endorsed by any government agency.</p>
        <p data-disclosure="d4"><span data-site-name></span> is nonpartisan and independent. It does not endorse or oppose any candidate, party, measure, or official.</p>
        <p data-disclosure="d1">Information only. Not legal, financial, tax, insurance or investment advice. Data may be delayed or wrong; verify at the official source.</p>
      </div>
      <nav aria-label="Legal" data-legal-nav>
        <a href="{prefix}legal/disclaimer.html">Disclaimer</a>
        <a href="{prefix}legal/privacy.html">Privacy</a>
        <a href="{prefix}legal/terms.html">Terms</a>
        <a href="{prefix}legal/acceptable-use.html">Acceptable use</a>
        <a href="{prefix}legal/dmca.html">DMCA</a>
        <a href="{prefix}legal/fcra.html">FCRA</a>
        <a href="{prefix}legal/accessibility.html">Accessibility</a>
        <a href="{prefix}corrections.html">Corrections</a>
      </nav>
      <nav aria-label="Data and feeds">
        <a href="{prefix}methodology.html">Data Sources</a>
        <a href="{prefix}coverage.html">Coverage</a>
        <a href="{prefix}status.html">Freshness Status</a>
        <a href="{prefix}widgets/feeds/index.html">Export / RSS / ICS feeds</a>
        <a href="{prefix}data/v1/federal.csv">Federal CSV</a>
        <a href="{prefix}data/awards.json">Awards JSON</a>
        <a href="{prefix}widgets/feeds/actions.xml">RSS</a>
        <a href="{prefix}widgets/feeds/deadlines.ics">Comment deadlines ICS</a>
        <a href="{prefix}widgets/feeds/meetings.ics">County meetings ICS</a>
        <a href="{prefix}legal/contact.html">Contact</a>
        <a href="{prefix}about.html">About</a>
        <a href="{prefix}plans.html">Plans</a>
        <a href="{prefix}money/index.html">Federal spending</a>
        <a href="{prefix}r/index.html">Records</a>
      </nav>
    </div>
    <p><a data-repository
      href="https://github.com/Futurewhitehat2024/civic-tracker">Source code</a></p>
  </footer>"""


def stamp_html(html: str, rel: str) -> str:
    if "partials/" in rel:
        return html
    prefix = prefix_for(rel)
    if not CSS_RE.search(html) and "css/site.css" not in html:
        css = f'  <link rel="stylesheet" href="{prefix}css/site.css">'
        html = html.replace("</head>", css + "\n</head>", 1)
    if not THEME_RE.search(html):
        html = html.replace("</head>", f'  <script src="{prefix}js/theme.js"></script>\n</head>', 1)
    if HEADER_RE.search(html):
        html = HEADER_RE.sub(header_html(prefix, rel), html, count=1)
    else:
        html = SKIP_RE.sub(
            lambda match: match.group(0) + "\n  " + header_html(prefix, rel),
            html,
            count=1,
        )
        if not HEADER_RE.search(html):
            html = BODY_RE.sub(
                lambda match: match.group(0) + "\n  " + header_html(prefix, rel),
                html,
                count=1,
            )
    html = CRUMB_RE.sub("", html)
    html = re.sub(r"\n{3,}", "\n\n", html)
    crumb = breadcrumb_html(prefix, rel, html)
    if crumb:
        html = HEADER_RE.sub(lambda match: match.group(0) + "\n  " + crumb, html, count=1)
    if FOOTER_RE.search(html):
        html = FOOTER_RE.sub(footer_html(prefix), html, count=1)
    else:
        html = html.replace("</body>", footer_html(prefix) + "\n</body>", 1)
    if not SCRIPT_CHROME_RE.search(html):
        chrome = f'<script src="{prefix}js/chrome.js"></script>'
        if SCRIPT_CONFIG_RE.search(html):
            extra = chrome if f'{prefix}js/common.js' in html or "js/common.js" in html else (
                f'<script src="{prefix}js/common.js"></script>\n  {chrome}'
            )
            html = SCRIPT_CONFIG_RE.sub(
                lambda match: match.group(0) + f"\n  {extra}",
                html,
                count=1,
            )
        else:
            html = html.replace(
                "</body>",
                f'  <script src="{prefix}js/config.js"></script>\n'
                f'  <script src="{prefix}js/common.js"></script>\n'
                f"  {chrome}\n</body>",
                1,
            )
    html = BODY_RE.sub(_ensure_page_shell, html, count=1)
    html = re.sub(r"</nav>\s+<main", "</nav>\n  <main", html)
    html = re.sub(r"</header>\s+<main", "</header>\n  <main", html)
    title = title_for(rel, html)
    if title:
        html = apply_title(html, title)
    return html


def _ensure_page_shell(match: re.Match[str]) -> str:
    attrs = match.group(1)
    if "page-shell" in attrs:
        return match.group(0)
    if 'class="' in attrs:
        attrs = attrs.replace('class="', 'class="page-shell ', 1)
    else:
        attrs = ' class="page-shell"' + attrs
    return f"<body{attrs}>"


def stamp_docs(docs: Path) -> int:
    count = 0
    for path in sorted(docs.rglob("*.html")):
        rel = path.relative_to(docs).as_posix()
        if rel.startswith("partials/"):
            continue
        original = path.read_text(encoding="utf-8")
        updated = stamp_html(original, rel)
        if updated != original:
            path.write_text(updated, encoding="utf-8")
            count += 1
    _refresh_legal_hashes(docs)
    return count


def _refresh_legal_hashes(docs: Path) -> None:
    manifest_path = docs / "legal" / "versions.json"
    if not manifest_path.exists():
        return
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    for doc in manifest.get("documents") or []:
        page = docs / doc["path"]
        if page.exists():
            doc["sha256"] = hashlib.sha256(page.read_bytes()).hexdigest()
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


def stamp_from_repo(root: Path) -> int:
    return stamp_docs(root / "docs")

"""Public copy rules: no teasers, no trade features, no industry wording, links resolve."""

from __future__ import annotations

import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
BANNED = re.compile(
    r"\b(coming[\s-]+(soon|later)|planned|in\s+the\s+future|added\s+later|"
    r"not\s+live|waitlist|teaser|stay[\s-]+tuned|launching[\s-]+soon)\b",
    re.IGNORECASE,
)
TRADE = re.compile(
    r"stock[\s-]+trades?|periodic[\s-]+transaction|trades\.html|trades\.json|"
    r"house-ptr|senate-efd|congressional\s+trade",
    re.IGNORECASE,
)
INDUSTRY = re.compile(r"industr", re.IGNORECASE)
VISIBLE_ATTRS = {"alt", "aria-label", "content", "placeholder", "title", "data-page-title"}
# Official Federal Register and bill text is quoted. Those feeds are not site copy.
QUOTED_FEEDS = {"federal.json", "federal-notices.json"}


class _Visible(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.links: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):  # noqa: ANN001
        if tag in ("script", "style"):
            self._skip += 1
        attr_map = {key: value for key, value in attrs}
        if attr_map.get("data-official") == "1":
            self._skip += 1
        for key, value in attrs:
            if not value:
                continue
            if key in VISIBLE_ATTRS:
                self.parts.append(value)
            if key in {"href", "src"}:
                self.links.append(value)

    def handle_endtag(self, tag):  # noqa: ANN001
        if tag in ("script", "style") and self._skip:
            self._skip -= 1
        elif self._skip and tag not in ("script", "style"):
            self._skip -= 1

    def handle_data(self, data):  # noqa: ANN001
        if not self._skip:
            self.parts.append(data)


def _parse(html: str) -> _Visible:
    parser = _Visible()
    parser.feed(html)
    return parser


def _visible(html: str) -> str:
    return " ".join(_parse(html).parts)


def _quoted_record(path: Path) -> bool:
    """Record pages quote official titles. Those words are not site copy."""
    return path.suffix == ".html" and "r" in path.relative_to(DOCS).parts[:1]


def _quoted_data(path: Path) -> bool:
    """Shard, feed, deadline, and county meeting files quote official records."""
    rel = path.relative_to(DOCS).as_posix()
    return rel.startswith(
        (
            "data/feeds/",
            "data/shards/",
            "data/revisions/",
            "data/hooks/",
            "data/v1/",
            "data/deadlines.json",
            "data/deadlines-recent.json",
            "data/federal-recent.json",
            "data/home-bootstrap.json",
            "data/bills-index.json",
            "data/bills-recent.json",
            "data/activity-velocity.json",
            "data/counties.json",
        )
    )


def _site_files() -> list[Path]:
    files = (
        sorted(DOCS.rglob("*.html"))
        + sorted(DOCS.rglob("*.js"))
        + sorted(DOCS.rglob("*.css"))
        + sorted(DOCS.rglob("*.md"))
        + sorted(DOCS.rglob("*.txt"))
    )
    for path in sorted((DOCS / "data").rglob("*.json")):
        if path.name not in QUOTED_FEEDS:
            files.append(path)
    return files


def test_no_teaser_wording() -> None:
    hits = []
    for path in sorted(DOCS.rglob("*.html")) + sorted((DOCS / "js").glob("*.js")):
        if _quoted_record(path):
            continue
        raw = path.read_text(encoding="utf-8")
        text = raw if path.suffix == ".js" else _visible(raw)
        for match in BANNED.finditer(text):
            hits.append(f"{path.relative_to(DOCS)}: {match.group(0)!r}")
    assert not hits, "teaser wording on public pages:\n" + "\n".join(hits)


def test_teaser_scan_sees_attributes_and_entities() -> None:
    samples = [
        '<body data-page-title="Coming soon"></body>',
        "<p>coming&nbsp;soon</p>",
        "<p>not&#32;live</p>",
        "<p>coming later</p>",
    ]
    missed = [sample for sample in samples if not BANNED.search(_visible(sample))]
    assert not missed, missed


def test_no_congressional_trade_features() -> None:
    assert not (DOCS / "trades.html").exists()
    assert not (DOCS / "js" / "trades.js").exists()
    assert not (DOCS / "data" / "trades.json").exists()
    redirects = (DOCS / "_redirects").read_text(encoding="utf-8")
    assert "/trades / 301" in redirects
    assert "/trades.html / 301" in redirects
    assert "/search /search.html" not in redirects
    hits = []
    for path in sorted(DOCS.rglob("*.html")):
        if _quoted_record(path):
            continue
        raw = path.read_text(encoding="utf-8")
        text = _visible(raw) + " " + " ".join(_parse(raw).links)
        for match in TRADE.finditer(text):
            hits.append(f"{path.relative_to(DOCS)}: {match.group(0)!r}")
    route = re.compile(r"trades\.html|trades\.json|/trades(?:/|\b)", re.IGNORECASE)
    for path in sorted(DOCS.rglob("*.js")):
        raw = path.read_text(encoding="utf-8")
        for match in route.finditer(raw):
            hits.append(f"{path.relative_to(DOCS)}: {match.group(0)!r}")
    assert not hits, "trade feature wording on the site:\n" + "\n".join(hits)


def test_no_industry_wording_in_site_copy() -> None:
    hits = []
    for path in _site_files():
        if _quoted_record(path) or _quoted_data(path):
            continue
        text = path.read_text(encoding="utf-8")
        if path.suffix == ".html":
            text = _visible(text)
        for match in INDUSTRY.finditer(text):
            hits.append(f"{path.relative_to(DOCS)}: {match.group(0)!r}")
    scraper = (ROOT / "scrapers" / "sources" / "usaspending.py").read_text(encoding="utf-8")
    if INDUSTRY.search(scraper):
        hits.append("scrapers/sources/usaspending.py")
    assert not hits, "industry wording in site copy:\n" + "\n".join(hits)
    assert INDUSTRY.search("industrial")
    assert INDUSTRY.search("Industries")


def test_empty_feed_sentence() -> None:
    js = (DOCS / "js" / "common.js").read_text(encoding="utf-8")
    assert 'EMPTY: "No records in this feed."' in js


def test_corrections_link_keeps_the_issue_template() -> None:
    page = (DOCS / "corrections.html").read_text(encoding="utf-8")
    assert "title=Record%20correction" in page
    script = (DOCS / "js" / "common.js").read_text(encoding="utf-8")
    assert "function contactHref" in script
    assert 'indexOf("?")' in script


def test_internal_links_resolve_from_the_site_root() -> None:
    missing = []
    for path in sorted(DOCS.rglob("*.html")):
        for href in _parse(path.read_text(encoding="utf-8")).links:
            parsed = urlparse(href)
            if parsed.scheme or href.startswith("#") or href.startswith("mailto:"):
                continue
            if href.startswith("/civic-tracker"):
                missing.append(f"{path.relative_to(DOCS)} uses a GitHub Pages prefix: {href}")
                continue
            target = unquote(parsed.path)
            if not target:
                continue
            if target.startswith("/"):
                resolved = DOCS / target.lstrip("/")
            else:
                resolved = (path.parent / target).resolve()
            if not str(resolved).startswith(str(DOCS.resolve())):
                missing.append(f"{path.relative_to(DOCS)} escapes the site: {href}")
            elif not resolved.exists():
                missing.append(f"{path.relative_to(DOCS)} -> {href}")
    assert not missing, "broken internal links:\n" + "\n".join(missing)

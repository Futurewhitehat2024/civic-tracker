"""Public site copy and link checks.

GovWatcher launches only with features that work today, so the public pages must not
promise future features. This test fails on teaser wording and on internal links or
assets that point at files missing from docs/.
"""

from __future__ import annotations

import re
from html.parser import HTMLParser
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"

BANNED = re.compile(
    r"\b(coming\s+(soon|later)|planned|in\s+the\s+future|added\s+later|"
    r"not\s+live|waitlist|teaser|stay\s+tuned|launching\s+soon)\b",
    re.IGNORECASE,
)

TRADE_FILING = re.compile(
    r"stock\s+act|periodic\s+transaction|congressional\s+trades?",
    re.IGNORECASE,
)


def _site_files() -> list[Path]:
    files = sorted(DOCS.glob("*.html")) + sorted((DOCS / "js").glob("*.js"))
    assert files, "no site files found under docs/"
    return files


class _Refs(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.refs: list[str] = []

    def handle_starttag(self, tag, attrs):  # noqa: ANN001
        for key, value in attrs:
            if key in ("href", "src") and value:
                self.refs.append(value)


def _visible_text(html: str) -> str:
    html = re.sub(r"<(script|style)\b.*?</\1>", " ", html, flags=re.S | re.I)
    return re.sub(r"<[^>]+>", " ", html)


def test_no_teaser_wording() -> None:
    hits = []
    for path in _site_files():
        raw = path.read_text(encoding="utf-8")
        text = raw if path.suffix == ".js" else _visible_text(raw)
        for match in BANNED.finditer(text):
            hits.append(f"{path.relative_to(DOCS)}: {match.group(0)!r}")
    assert not hits, "teaser wording on public pages:\n" + "\n".join(hits)


def test_about_omits_trade_filings() -> None:
    text = _visible_text((DOCS / "about.html").read_text(encoding="utf-8"))
    hits = [match.group(0) for match in TRADE_FILING.finditer(text)]
    assert not hits, "About still mentions trade filings:\n" + "\n".join(hits)


def test_internal_links_resolve() -> None:
    missing = []
    for page in sorted(DOCS.glob("*.html")):
        parser = _Refs()
        parser.feed(page.read_text(encoding="utf-8"))
        for ref in parser.refs:
            if re.match(r"^(https?:|mailto:|tel:|#|data:)", ref):
                continue
            target = (page.parent / ref.split("#")[0].split("?")[0]).resolve()
            if not target.exists():
                missing.append(f"{page.name} -> {ref}")
    assert not missing, "broken internal links:\n" + "\n".join(missing)

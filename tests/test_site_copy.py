"""Public copy must not use teaser wording, and internal links must resolve."""

from __future__ import annotations

import re
from html.parser import HTMLParser
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"
BANNED = re.compile(
    r"\b(coming[\s-]+(soon|later)|planned|in\s+the\s+future|added\s+later|"
    r"not\s+live|waitlist|teaser|stay[\s-]+tuned|launching[\s-]+soon)\b",
    re.IGNORECASE,
)
VISIBLE_ATTRS = {"alt", "aria-label", "content", "placeholder", "title", "data-page-title"}


class _Visible(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):  # noqa: ANN001
        if tag in ("script", "style"):
            self._skip += 1
        for key, value in attrs:
            if value and key in VISIBLE_ATTRS:
                self.parts.append(value)

    def handle_endtag(self, tag):  # noqa: ANN001
        if tag in ("script", "style") and self._skip:
            self._skip -= 1

    def handle_data(self, data):  # noqa: ANN001
        if not self._skip:
            self.parts.append(data)


def _visible(html: str) -> str:
    parser = _Visible()
    parser.feed(html)
    return " ".join(parser.parts)


def test_no_teaser_wording() -> None:
    hits = []
    for path in sorted(DOCS.rglob("*.html")) + sorted((DOCS / "js").glob("*.js")):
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
    ]
    missed = [sample for sample in samples if not BANNED.search(_visible(sample))]
    assert not missed, missed


def test_empty_feed_sentence() -> None:
    js = (DOCS / "js" / "common.js").read_text(encoding="utf-8")
    assert 'EMPTY: "No records in this feed."' in js


def test_corrections_link_keeps_the_issue_template() -> None:
    page = (DOCS / "corrections.html").read_text(encoding="utf-8")
    assert "title=Record%20correction" in page
    script = (DOCS / "js" / "common.js").read_text(encoding="utf-8")
    assert "function contactHref" in script
    assert 'indexOf("?")' in script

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

HANDLE = re.compile(
    r"@TheGovWatcher|thegovwatcher|twitter\.com/\w*govwatcher|x\.com/\w*govwatcher",
    re.IGNORECASE,
)


def _site_files() -> list[Path]:
    files = sorted(DOCS.rglob("*.html")) + sorted((DOCS / "js").glob("*.js"))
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


def _config_value(key: str) -> str:
    raw = (DOCS / "js" / "config.js").read_text(encoding="utf-8")
    match = re.search(rf"{key}:\s*\"([^\"]*)\"", raw)
    assert match, f"config.js missing {key}"
    return match.group(1)


def test_no_govwatcher_handle() -> None:
    hits = []
    for path in _site_files():
        raw = path.read_text(encoding="utf-8")
        for match in HANDLE.finditer(raw):
            hits.append(f"{path.relative_to(DOCS)}: {match.group(0)!r}")
    assert not hits, "GovWatcher social handle on public pages:\n" + "\n".join(hits)


def test_display_name_only_in_config() -> None:
    name = _config_value("name")
    assert name.strip(), "config name is empty"
    hits = []
    for path in _site_files():
        if path.name == "config.js":
            continue
        if name in path.read_text(encoding="utf-8"):
            hits.append(str(path.relative_to(DOCS)))
    assert not hits, "display name hardcoded outside config.js:\n" + "\n".join(hits)


def test_brand_config_fields() -> None:
    assert _config_value("repository").startswith(
        "https://github.com/Futurewhitehat2024/civic-tracker"
    )
    assert _config_value("contactUrl").startswith(
        "https://github.com/Futurewhitehat2024/civic-tracker/issues"
    )
    email = _config_value("contactEmail")
    if email:
        assert re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email), email
        assert "example." not in email.lower()
        assert "thegovwatcher" not in email.lower()
    common = (DOCS / "js" / "common.js").read_text(encoding="utf-8")
    assert "config.repository" in common
    assert "config.contactUrl" in common
    assert "config.contactEmail" in common


def test_static_source_link_matches_config() -> None:
    url = _config_value("repository")
    missing = []
    for name in ("index.html", "about.html", "federal.html", "status.html"):
        text = (DOCS / name).read_text(encoding="utf-8")
        if f'href="{url}"' not in text:
            missing.append(name)
    assert not missing, "source link missing:\n" + "\n".join(missing)


def test_internal_links_resolve() -> None:
    missing = []
    for page in sorted(DOCS.rglob("*.html")):
        parser = _Refs()
        parser.feed(page.read_text(encoding="utf-8"))
        for ref in parser.refs:
            if re.match(r"^(https?:|mailto:|tel:|#|data:)", ref):
                continue
            target = (page.parent / ref.split("#")[0].split("?")[0]).resolve()
            if not target.exists():
                missing.append(f"{page.name} -> {ref}")
    assert not missing, "broken internal links:\n" + "\n".join(missing)

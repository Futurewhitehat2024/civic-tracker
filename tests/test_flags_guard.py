"""A flag that is off must not show a call to action or a published ledger."""

from __future__ import annotations

import json
import re
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
FLAGS_JS = DOCS / "js" / "flags.js"
PRODUCTION = ROOT / "platform" / "flags" / "production.json"

INTEL_PREFIXES = ("briefs/", "forecasts/", "reports/", "watch/", "eo/")
OFF_ROUTE = re.compile(
    r"(?:^|/)(?:forecasts|briefs|reports|watch|eo)/|forecasts/index\.html",
    re.IGNORECASE,
)
SIGNUP = re.compile(r"\b(?:sign[\s-]*up|create\s+(?:an?\s+)?account)\b", re.IGNORECASE)


def _flags() -> dict[str, bool]:
    payload = json.loads(PRODUCTION.read_text(encoding="utf-8"))
    client = FLAGS_JS.read_text(encoding="utf-8")
    for key, value in payload.items():
        assert isinstance(value, bool)
        assert f'"{key}": {str(value).lower()}' in client
    return payload


class _Links(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.hrefs: list[str] = []
        self.visible: list[str] = []
        self._hidden: list[bool] = []

    def _is_hidden(self) -> bool:
        return any(self._hidden)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr = {key: "" if value is None else value for key, value in attrs}
        hidden = "hidden" in attr or tag in {"script", "style", "template"}
        self._hidden.append(hidden)
        if self._is_hidden():
            return
        if tag == "a" and attr.get("href"):
            self.hrefs.append(attr["href"])
        for key in ("aria-label", "title", "placeholder", "value"):
            if attr.get(key):
                self.visible.append(attr[key])

    def handle_endtag(self, tag: str) -> None:
        if self._hidden:
            self._hidden.pop()

    def handle_data(self, data: str) -> None:
        if not self._is_hidden():
            self.visible.append(data)


def test_client_flags_match_production() -> None:
    flags = _flags()
    assert flags["accounts"] is True
    assert flags["watchlists"] is True
    assert flags["savedSearches"] is True
    assert flags["billing"] is False
    assert flags["alerts.sms"] is False
    assert flags["intelProducts"] is False
    assert flags["alerts.ledger"] is False
    assert flags["alerts.forecasts"] is False


def test_off_flag_pages_do_not_offer_a_visible_call_to_action() -> None:
    flags = _flags()
    failures: list[str] = []
    for path in sorted(DOCS.rglob("*.html")):
        if "partials" in path.relative_to(DOCS).parts:
            continue
        rel = path.relative_to(DOCS).as_posix()
        parser = _Links()
        parser.feed(path.read_text(encoding="utf-8"))
        text = " ".join(parser.visible)
        cta = " ".join(parser.hrefs) + " " + text
        if flags.get("accounts") is not True and SIGNUP.search(cta):
            # Legal drafts may say the site does not offer signup. That is not a control.
            controls = " ".join(
                part for part in parser.visible if SIGNUP.search(part) and len(part) < 40
            )
            if SIGNUP.search(controls):
                failures.append(f"{rel}: signup call to action while accounts are off")
        if flags.get("intelProducts") is not True:
            for href in parser.hrefs:
                if OFF_ROUTE.search(href) and not rel.startswith(INTEL_PREFIXES):
                    failures.append(f"{rel}: links to {href} while intel products are off")
            if "forecast ledger" in text.lower() and not rel.startswith("forecasts/"):
                failures.append(f"{rel}: forecast ledger call to action")
    assert failures == [], "off-flag call to action:\n" + "\n".join(failures)


def test_unpublished_intel_files_stay_unpublished_while_flag_is_off() -> None:
    flags = _flags()
    if flags.get("intelProducts") is True:
        return
    failures = []
    for path in sorted((DOCS / "data" / "intel").glob("*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        if payload.get("published") is not False:
            failures.append(path.name)
        if path.name == "ledger.json" and payload.get("items"):
            failures.append("ledger.json publishes forecast items")
    for path in sorted(DOCS.rglob("*.html")):
        html = path.read_text(encoding="utf-8")
        if 'data-intel-page="' in html and not re.search(r"<main\b[^>]*\bhidden\b", html):
            failures.append(f"{path.relative_to(DOCS)} main is visible")
    assert failures == [], "intel products are off but published:\n" + "\n".join(failures)

"""Public money pages stay free of teaser copy, and off flags have no UI."""

import json
import re
from pathlib import Path

from scrapers.flags import FLAGS_PATH

DOCS = Path(__file__).resolve().parents[1] / "docs"
BANNED = re.compile(
    r"\b(coming\s+(soon|later)|planned|in\s+the\s+future|added\s+later|"
    r"not\s+live|waitlist|teaser|stay\s+tuned|launching\s+soon|"
    r"people[- ]search|background\s+check)\b",
    re.IGNORECASE,
)


def _html_files() -> list[Path]:
    return sorted(DOCS.rglob("*.html"))


def test_money_pages_avoid_banned_wording() -> None:
    hits = []
    files = list((DOCS / "money").rglob("*")) + [DOCS / "js" / "flags.js"]
    for path in files:
        if path.suffix not in {".html", ".js", ".css"}:
            continue
        text = path.read_text(encoding="utf-8")
        if path.suffix == ".html":
            text = re.sub(r"<(script|style)\b.*?</\1>", " ", text, flags=re.S | re.I)
            text = re.sub(r"<[^>]+>", " ", text)
        for match in BANNED.finditer(text):
            hits.append(f"{path.relative_to(DOCS)}: {match.group(0)!r}")
    assert not hits, "banned wording:\n" + "\n".join(hits)


def test_spending_page_names_its_source_and_advice_limit() -> None:
    text = (DOCS / "money" / "spending.html").read_text(encoding="utf-8")
    assert "Treasury" in text
    assert "not legal, financial, or investment advice" in text.lower()
    assert 'data-flag="money.spending"' in text
    assert "arbitration" not in text.lower()


def test_money_pages_take_the_brand_from_config() -> None:
    config = (DOCS / "js" / "config.js").read_text(encoding="utf-8")
    names = re.findall(r"name:\s*[\"']([^\"']+)[\"']", config)
    assert names == ["GovWatcher"]
    for path in (DOCS / "money").rglob("*"):
        if path.suffix not in {".html", ".js", ".css"}:
            continue
        text = path.read_text(encoding="utf-8")
        text = re.sub(r"<!-- seo:start -->.*?<!-- seo:end -->", "", text, flags=re.DOTALL)
        text = re.sub(r"<title>.*?</title>", "", text, flags=re.DOTALL)
        assert "GovWatcher" not in text
        assert "Civic Tracker" not in text
        if path.suffix == ".html":
            assert "data-site-name" in text


def test_client_flags_match_production_file() -> None:
    production = json.loads(FLAGS_PATH.read_text(encoding="utf-8"))
    script = (DOCS / "js" / "flags.js").read_text(encoding="utf-8")
    pairs = re.findall(r'"([^"]+)":\s*(true|false)', script)
    found = {key: value == "true" for key, value in pairs}
    assert found == production
    assert production["money.spending"] is True


def test_spending_feed_has_no_individual_donor_or_person_fields() -> None:
    payload = json.loads((DOCS / "data" / "spending.json").read_text(encoding="utf-8"))
    banned = {"donor", "contributor", "firstName", "lastName", "individualName", "person"}
    for item in payload["items"]:
        assert banned.isdisjoint(item)
        blob = json.dumps(item).lower()
        assert "background check" not in blob
        assert "people search" not in blob


def test_off_flags_are_not_rendered() -> None:
    production = json.loads(FLAGS_PATH.read_text(encoding="utf-8"))
    pages = "\n".join(path.read_text(encoding="utf-8") for path in _html_files())
    for name, enabled in production.items():
        if enabled is True:
            continue
        assert f'data-flag="{name}"' not in pages

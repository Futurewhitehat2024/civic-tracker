"""Public static search over federal record pages."""

import json
import re
from pathlib import Path

from scripts.site_build.policy import brand_name_from_config, load_policy
from scripts.site_build.records import collect_records
from scripts.site_build.search_index import build_search_index, tokenize

ROOT = Path(__file__).resolve().parents[1]
POLICY = load_policy(ROOT / "scripts" / "site_build" / "source_policy.json")
AS_OF = "2026-12-04T16:36:24-05:00"
BANNED = ("coming soon", "beta soon", "launching", "sign up", "subscribe")


def _item(**overrides) -> dict:
    base = {
        "id": "hr-1-119",
        "kind": "bill",
        "title": "Example Act",
        "date": "2026-01-15",
        "url": "https://www.congress.gov/bill/119th-congress/house-bill/1",
        "source": "Congress.gov",
        "summary": "Housing assistance.",
        "identifier": "H.R. 1",
        "chamber": "house",
        "documentType": None,
    }
    base.update(overrides)
    return base


def _feed(*items: dict) -> dict:
    return {"updated": AS_OF, "items": list(items)}


def test_tokenize_matches_the_browser_rules() -> None:
    assert tokenize("H.R. 3495") == ["hr", "3495"]
    assert tokenize("H R 3495") == ["hr", "3495"]
    assert tokenize("") == []


def test_index_points_at_record_pages_and_skips_disabled_sources() -> None:
    policy = json.loads(json.dumps(POLICY))
    federal = _feed(
        _item(),
        _item(
            id="house-vote-1",
            kind="vote",
            title="On Passage",
            date="2026-02-01",
            source="House Clerk",
            identifier="Roll 1",
            url="https://clerk.house.gov/evs/2026/roll1.xml",
            summary=None,
        ),
        _item(id="hidden", title="Hidden bill", source="Congress.gov"),
    )
    policy["sources"]["Congress.gov"]["enabled"] = False
    records = collect_records(federal, _feed(), policy)
    index = build_search_index(records)
    assert index["asOf"] == AS_OF
    assert [doc["id"] for doc in index["docs"]] == ["house-vote-1"]
    assert index["docs"][0]["href"] == "../r/vote/house-vote-1.html"
    assert "example" not in index["terms"]
    assert index["terms"]["passage"] == [0]


def test_newer_record_is_the_first_doc() -> None:
    records = collect_records(
        _feed(
            _item(),
            _item(
                id="hr-2-119",
                title="Later Act",
                date="2026-03-01",
                identifier="H.R. 2",
                summary="A later bill.",
            ),
        ),
        _feed(),
        POLICY,
    )
    index = build_search_index(records)
    assert index["docs"][0]["id"] == "hr-2-119"
    assert index["terms"]["housing"] == [1]


def test_brand_comes_only_from_the_site_config() -> None:
    config = (ROOT / "docs" / "js" / "config.js").read_text(encoding="utf-8")
    assert brand_name_from_config(config) == "GovWatcher"
    assert config.count("name:") == 1
    package = "\n".join(
        path.read_text(encoding="utf-8") for path in (ROOT / "scripts" / "site_build").rglob("*.py")
    )
    page = (ROOT / "docs" / "search" / "index.html").read_text(encoding="utf-8")
    page = re.sub(r"<!-- seo:start -->.*?<!-- seo:end -->", "", page, flags=re.DOTALL)
    page = re.sub(r"<title>.*?</title>", "", page, flags=re.DOTALL)
    script = (ROOT / "docs" / "search" / "query.js").read_text(encoding="utf-8")
    package = package.replace("GovWatcher", "")
    for banned in ("Civic Tracker", "GovWatcher"):
        assert banned not in package
        assert banned not in page
        assert banned not in script


def test_search_page_is_a_real_form_without_teaser_copy() -> None:
    page = (ROOT / "docs" / "search" / "index.html").read_text(encoding="utf-8").lower()
    assert "<label" in page
    assert 'type="search"' in page
    assert "record page" in page
    for phrase in BANNED:
        assert phrase not in page
    assert "trades" not in page
    assert "chrome web store" not in page
    assert "civic-tracker/" not in page
    assert "industry" not in page
    assert 'class="skip-link"' in page
    assert 'href="../legal/terms.html"' in page

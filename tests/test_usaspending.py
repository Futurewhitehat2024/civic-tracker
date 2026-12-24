"""USAspending contracts and grants for organizations, agencies, and NAICS sectors."""

import json
from datetime import date
from pathlib import Path

from scrapers.sources.usaspending import build_award_items, is_organization, run_usaspending
from scrapers.store import load_feed
from tests.support import make_context

FIXTURES = Path(__file__).parent / "fixtures"
WINDOW = (date(2026, 10, 1), date(2026, 12, 5))


def _load(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def test_individual_recipient_names_are_not_published() -> None:
    assert is_organization("NATIONAL TECHNOLOGY & ENGINEERING SOLUTIONS OF SANDIA, LLC")
    assert is_organization("TEXAS OFFICE OF THE GOVERNOR")
    assert is_organization("PUBLIC, JANE Q") is False
    items = build_award_items(
        contracts=_load("usaspending_awards.json"),
        grants=_load("usaspending_grants.json"),
        agencies=_load("usaspending_agencies.json"),
        naics=_load("usaspending_naics.json"),
        window=WINDOW,
    )
    names = " ".join(item.get("company") or "" for item in items)
    assert "JANE" not in names
    assert "PUBLIC" not in names
    assert any(item["company"].endswith("LLC") for item in items if item["kind"] == "award")
    assert any(item["kind"] == "grant" for item in items)
    agency = next(item for item in items if item["kind"] == "agency")
    assert agency["agency"] == "Department of Health and Human Services"
    assert agency["url"].startswith("https://www.usaspending.gov/agency/")
    sector = next(item for item in items if item["kind"] == "naics")
    assert sector["naics"] == "336411"
    assert sector["source"] == "USAspending"


class RouteClient:
    def __init__(self) -> None:
        self.calls: list[str] = []
        self.secrets: list[str] = []

    def post_json(self, url: str, *, body: dict, headers=None) -> dict:
        self.calls.append(url)
        codes = body.get("filters", {}).get("award_type_codes")
        if codes == ["A", "B", "C", "D"]:
            return _load("usaspending_awards.json")
        if codes == ["02", "03", "04", "05"]:
            return _load("usaspending_grants.json")
        if url.endswith("/naics/"):
            return _load("usaspending_naics.json")
        if url.endswith("/awarding_agency/"):
            return _load("usaspending_agencies.json")
        raise AssertionError(url)

    def get_json(self, url: str, *, params=None, headers=None) -> dict:
        return {"_embedded": {"results": []}}


def test_run_publishes_organization_awards(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr("scrapers.sources.usaspending.flag_enabled", lambda name: True)
    ctx = make_context(tmp_path, RouteClient(), data_dir=tmp_path, today=date(2026, 12, 5))
    outcome = run_usaspending(ctx)
    assert outcome.checked is True
    assert outcome.errors == []
    feed = load_feed(tmp_path / "awards.json")
    assert feed["items"]
    blob = json.dumps(feed["items"])
    assert "JANE" not in blob
    assert "donor" not in blob.lower()


def test_run_skips_when_awards_flag_is_off(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr("scrapers.sources.usaspending.flag_enabled", lambda name: False)
    client = RouteClient()
    ctx = make_context(tmp_path, client, data_dir=tmp_path, today=date(2026, 12, 5))
    outcome = run_usaspending(ctx)
    assert outcome.checked is True
    assert outcome.records == 0
    assert client.calls == []
    assert not (tmp_path / "awards.json").exists()

"""Treasury Fiscal Data: debt, the Monthly Treasury Statement, and reconciliation.

The fixtures are recorded responses. A check matches only when the components
add up to the total on that same Treasury response.
"""

import json
from decimal import Decimal
from pathlib import Path

import pytest

from scrapers.sources.treasury import (
    build_treasury_items,
    run_treasury,
)
from scrapers.store import load_feed
from tests.support import make_context

FIXTURES = Path(__file__).parent / "fixtures"
TOLERANCE = Decimal("1.00")


class RouteClient:
    def __init__(self, routes: dict[str, dict]):
        self.routes = routes
        self.calls: list[tuple[str, object]] = []
        self.secrets: list[str] = []

    def get_json(self, url: str, *, params=None, headers=None) -> dict:
        self.calls.append((url, params))
        query = ""
        if isinstance(params, dict):
            query = "&".join(f"{key}={value}" for key, value in params.items())
        target = f"{url}?{query}"
        for fragment, body in self.routes.items():
            if fragment in target:
                return body
        raise AssertionError(f"unexpected URL {target}")


def _load(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def _debt_routes() -> dict[str, dict]:
    debt = _load("treasury_debt.json")
    mts = _load("treasury_mts.json")
    latest_row = mts["data"][0]
    return {
        "debt_to_penny": debt,
        "record_date:eq:": mts,
        "mts_table_1": {"data": [latest_row], "meta": {"count": 1}},
    }


def test_reconciliation_matches_treasury_totals() -> None:
    debt = _load("treasury_debt.json")["data"][0]
    public = Decimal(debt["debt_held_public_amt"])
    intra = Decimal(debt["intragov_hold_amt"])
    total = Decimal(debt["tot_pub_debt_out_amt"])
    assert public + intra == total

    items = build_treasury_items(_load("treasury_debt.json"), _load("treasury_mts.json"))
    checks = [item for item in items if item["kind"] == "reconciliation"]
    assert checks
    assert all(item["matched"] is True for item in checks)

    debt_check = next(item for item in checks if item["check"] == "debt-components")
    assert Decimal(debt_check["actual"]) == public + intra
    assert Decimal(debt_check["expected"]) == total
    assert abs(Decimal(debt_check["difference"])) <= TOLERANCE

    months = [item for item in items if item["kind"] == "treasury-month"]
    by_year: dict[str, list[dict]] = {}
    for item in months:
        by_year.setdefault(item["fiscalYear"], []).append(item)
    ytd_checks = [item for item in checks if item["check"] == "year-to-date"]
    assert {item["fiscalYear"] for item in ytd_checks} == set(by_year)
    for check in ytd_checks:
        year_months = by_year[check["fiscalYear"]]
        summed = sum((Decimal(item["outlays"]) for item in year_months), Decimal("0"))
        assert Decimal(check["actual"]) == summed
        assert Decimal(check["expected"]) == summed


def test_reconciliation_flags_when_debt_components_do_not_add_up() -> None:
    debt = _load("treasury_debt.json")
    broken = json.loads(json.dumps(debt))
    broken["data"][0]["tot_pub_debt_out_amt"] = str(
        Decimal(broken["data"][0]["tot_pub_debt_out_amt"]) + Decimal("5.00")
    )
    items = build_treasury_items(broken, _load("treasury_mts.json"))
    checks = [item for item in items if item["kind"] == "reconciliation"]
    debt_check = next(item for item in checks if item["check"] == "debt-components")
    assert debt_check["matched"] is False
    assert Decimal(debt_check["difference"]) == Decimal("-5.00")
    assert "Treasury" in debt_check["source"]
    assert debt_check["url"].startswith("https://")


def test_month_identity_uses_outlays_minus_receipts() -> None:
    items = build_treasury_items(_load("treasury_debt.json"), _load("treasury_mts.json"))
    month = next(
        item
        for item in items
        if item["title"].endswith("October") and item["fiscalYear"] == "2026"
    )
    assert Decimal(month["outlays"]) - Decimal(month["receipts"]) == Decimal(month["deficit"])
    identity = next(
        item
        for item in items
        if item["kind"] == "reconciliation"
        and item["check"] == "month-identity"
        and item["fiscalYear"] == "2026"
        and "October" in item["title"]
    )
    assert identity["matched"] is True


def test_run_publishes_spending_feed_and_rerun_replaces(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr("scrapers.sources.treasury.flag_enabled", lambda name: True)
    client = RouteClient(_debt_routes())
    ctx = make_context(tmp_path, client, data_dir=tmp_path)
    first = run_treasury(ctx)
    assert first.checked is True
    assert first.errors == []
    assert first.records > 0
    feed = load_feed(tmp_path / "spending.json")
    assert feed["updated"] == ctx.now
    assert len(feed["items"]) == first.records
    second = run_treasury(ctx)
    assert second.records == first.records
    assert len(load_feed(tmp_path / "spending.json")["items"]) == first.records


def test_run_skips_when_the_spending_flag_is_off(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr("scrapers.sources.treasury.flag_enabled", lambda name: False)
    client = RouteClient(_debt_routes())
    ctx = make_context(tmp_path, client, data_dir=tmp_path)
    outcome = run_treasury(ctx)
    assert outcome.checked is True
    assert outcome.records == 0
    assert outcome.errors == []
    assert not (tmp_path / "spending.json").exists()
    assert client.calls == []


def test_runner_accepts_treasury_source() -> None:
    from scrapers.runner import parse_sources

    assert "treasury" in parse_sources("money")
    assert "treasury" in parse_sources("all")
    assert "treasury" not in parse_sources("federal")
    with pytest.raises(SystemExit):
        parse_sources("not-a-source")

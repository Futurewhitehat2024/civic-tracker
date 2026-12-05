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


def _raw_amount(value: object) -> Decimal | None:
    if not isinstance(value, str) or value.strip().lower() in {"", "null"}:
        return None
    return Decimal(value)


def _raw_sections(rows: list[dict]) -> list[dict]:
    """Group the recorded statement without using the scraper's own parser."""
    sections: list[dict] = []
    current: dict | None = None
    ordered = sorted(rows, key=lambda row: int(row["src_line_nbr"]))
    for row in ordered:
        desc = str(row["classification_desc"]).strip().rstrip(":")
        receipts = _raw_amount(row["current_month_gross_rcpt_amt"])
        outlays = _raw_amount(row["current_month_gross_outly_amt"])
        deficit = _raw_amount(row["current_month_dfct_sur_amt"])
        if row["record_type_cd"] == "SL" and "year-to-date" in desc.lower():
            if current is None:
                raise AssertionError("year-to-date row before a fiscal year")
            current["ytd"] = row
            continue
        if row["record_type_cd"] == "SL" and receipts is None:
            year = desc.removeprefix("FY").strip()
            current = {"year": year, "months": [], "ytd": None}
            sections.append(current)
            continue
        if row["record_type_cd"] == "MTH" and None not in {receipts, outlays, deficit}:
            if current is None:
                raise AssertionError("month before a fiscal year")
            current["months"].append(row)
    return sections


def _sum_field(months: list[dict], field: str) -> Decimal:
    return sum((Decimal(month[field]) for month in months), Decimal("0"))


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

    sections = _raw_sections(_load("treasury_mts.json")["data"])
    assert [section["year"] for section in sections] == ["2026", "2027"]
    assert sections[0]["ytd"]["src_line_nbr"] == "14"
    assert sections[1]["ytd"]["src_line_nbr"] == "17"
    fields = {
        "year-to-date": "current_month_gross_outly_amt",
        "year-to-date-receipts": "current_month_gross_rcpt_amt",
        "year-to-date-deficit": "current_month_dfct_sur_amt",
    }
    for section in sections:
        for check_name, field in fields.items():
            check = next(
                item
                for item in checks
                if item["check"] == check_name and item["fiscalYear"] == section["year"]
            )
            assert Decimal(check["actual"]) == _sum_field(section["months"], field)
            assert Decimal(check["expected"]) == Decimal(section["ytd"][field])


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


def test_month_identity_uses_the_statement_deficit() -> None:
    raw = next(
        row
        for row in _load("treasury_mts.json")["data"]
        if row["src_line_nbr"] == "2" and row["classification_desc"] == "October"
    )
    assert Decimal(raw["current_month_dfct_sur_amt"]) == Decimal("284332743998.37")
    items = build_treasury_items(_load("treasury_debt.json"), _load("treasury_mts.json"))
    month = next(
        item
        for item in items
        if item["title"].endswith("October") and item["fiscalYear"] == "2026"
    )
    assert Decimal(month["outlays"]) == Decimal(raw["current_month_gross_outly_amt"])
    assert Decimal(month["receipts"]) == Decimal(raw["current_month_gross_rcpt_amt"])
    assert Decimal(month["deficit"]) == Decimal(raw["current_month_dfct_sur_amt"])
    identity = next(
        item
        for item in items
        if item["kind"] == "reconciliation"
        and item["check"] == "month-identity"
        and item["fiscalYear"] == "2026"
        and "October" in item["title"]
    )
    outlays = Decimal(raw["current_month_gross_outly_amt"])
    receipts = Decimal(raw["current_month_gross_rcpt_amt"])
    assert Decimal(identity["actual"]) == outlays - receipts
    assert Decimal(identity["expected"]) == Decimal(raw["current_month_dfct_sur_amt"])
    assert identity["matched"] is True


def test_reconciliation_flags_a_bad_year_to_date_and_month_deficit() -> None:
    mts = json.loads(json.dumps(_load("treasury_mts.json")))
    ytd = next(row for row in mts["data"] if row["src_line_nbr"] == "14")
    october = next(row for row in mts["data"] if row["src_line_nbr"] == "2")
    ytd["current_month_gross_outly_amt"] = str(
        Decimal(ytd["current_month_gross_outly_amt"]) + Decimal("5.00")
    )
    october["current_month_dfct_sur_amt"] = str(
        Decimal(october["current_month_dfct_sur_amt"]) + Decimal("5.00")
    )
    items = build_treasury_items(_load("treasury_debt.json"), mts)
    checks = [item for item in items if item["kind"] == "reconciliation"]
    outlays = next(
        item
        for item in checks
        if item["check"] == "year-to-date" and item["fiscalYear"] == "2026"
    )
    identity = next(
        item
        for item in checks
        if item["check"] == "month-identity"
        and item["fiscalYear"] == "2026"
        and "October" in item["title"]
    )
    assert outlays["matched"] is False
    assert Decimal(outlays["difference"]) == Decimal("-5.00")
    assert identity["matched"] is False
    assert Decimal(identity["difference"]) == Decimal("-5.00")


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

"""Published Treasury and New York Fed rates. Not a forecast."""

import json
from pathlib import Path

from scrapers.sources.rates import build_rate_items, run_rates
from scrapers.store import load_feed
from tests.support import make_context

FIXTURES = Path(__file__).parent / "fixtures"


def _load(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def test_rates_keep_the_latest_published_figures() -> None:
    items = build_rate_items(
        treasury=_load("treasury_rates.json"),
        sofr=_load("nyfed_sofr.json"),
        effr=_load("nyfed_effr.json"),
    )
    by_id = {item["id"]: item for item in items}
    bills = by_id["rate-treasury-treasury-bills-2026-11-30"]
    assert bills["amount"] == "4.101"
    assert bills["unit"] == "percent"
    assert bills["asOf"] == "2026-11-30"
    assert bills["source"] == "Treasury Fiscal Data"
    assert "rate-treasury-treasury-bills-2026-10-31" not in by_id
    savings = [item for item in items if "Savings" in item["title"]]
    assert savings == []
    assert by_id["rate-sofr-2026-12-03"]["amount"] == "3.93"
    assert by_id["rate-effr-2026-12-03"]["amount"] == "3.89"
    blob = json.dumps(items).lower()
    assert "donor" not in blob
    assert "forecast" not in blob or "not a forecast" in blob


class RouteClient:
    def __init__(self) -> None:
        self.calls: list[str] = []
        self.secrets: list[str] = []

    def get_json(self, url: str, *, params=None, headers=None) -> dict:
        self.calls.append(url)
        if "avg_interest_rates" in url:
            return _load("treasury_rates.json")
        if "sofr" in url:
            return _load("nyfed_sofr.json")
        if "effr" in url:
            return _load("nyfed_effr.json")
        raise AssertionError(url)


def test_run_publishes_rates(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr("scrapers.sources.rates.flag_enabled", lambda name: True)
    ctx = make_context(tmp_path, RouteClient(), data_dir=tmp_path)
    outcome = run_rates(ctx)
    assert outcome.checked is True
    assert outcome.errors == []
    assert outcome.records == 4
    assert len(load_feed(tmp_path / "rates.json")["items"]) == 4


def test_run_skips_when_rates_flag_is_off(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr("scrapers.sources.rates.flag_enabled", lambda name: False)
    client = RouteClient()
    ctx = make_context(tmp_path, client, data_dir=tmp_path)
    outcome = run_rates(ctx)
    assert outcome.checked is True
    assert outcome.records == 0
    assert client.calls == []

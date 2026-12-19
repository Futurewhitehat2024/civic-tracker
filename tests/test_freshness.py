"""Staleness alarms and the public coverage map."""

import json

import scrapers.runner as runner
from scrapers.context import Outcome
from scrapers.freshness import apply_freshness
from scrapers.registry import load_registry
from scrapers.runner import run_sources
from scrapers.store import load_feed, save_json
from tests.support import make_context
from tests.test_federal import RouteClient


def _federal(record_id: str, day: str) -> dict:
    return {
        "id": record_id,
        "kind": "federal_register",
        "title": "Example",
        "date": day,
        "url": "https://www.federalregister.gov/documents/example",
        "source": "Federal Register",
        "summary": None,
        "identifier": record_id,
        "chamber": None,
    }


def _write_status(ctx, rows: list[dict]) -> None:
    save_json(ctx.status_path, {"updated": ctx.now, "items": rows})


def test_old_run_is_stale_and_a_fresh_run_is_not(tmp_path) -> None:
    ctx = make_context(tmp_path, RouteClient({}), now="2026-12-05T12:00:00-05:00")
    save_json(ctx.federal_path, {"updated": ctx.now, "items": [_federal("fr-1", "2026-12-01")]})
    _write_status(
        ctx,
        [
            {
                "id": "federal-register",
                "name": "Federal Register",
                "lastRun": "2026-12-01T12:00:00-05:00",
                "records": 1,
                "errors": [],
            },
            {
                "id": "house-votes",
                "name": "House roll-call votes",
                "lastRun": "2026-12-05T11:00:00-05:00",
                "records": 0,
                "errors": [],
            },
        ],
    )
    coverage = apply_freshness(ctx, load_registry())
    by_id = {item["id"]: item for item in coverage["sources"]}
    stale = by_id["federal-register"]
    fresh = by_id["house-votes"]
    assert stale["stale"] is True
    assert stale["alarm"]
    assert "36" in stale["alarm"]
    assert stale["latestRecordDate"] == "2026-12-01"
    assert stale["recordCount"] == 1
    assert fresh["stale"] is False
    assert fresh["alarm"] is None
    assert fresh["latestRecordDate"] is None
    status = {item["id"]: item for item in load_feed(ctx.status_path)["items"]}
    assert status["federal-register"]["stale"] is True
    assert status["federal-register"]["alarm"] == stale["alarm"]
    assert "coming soon" not in stale["alarm"].lower()
    assert "planned" not in stale["alarm"].lower()


def test_disabled_source_is_not_a_staleness_alarm(tmp_path) -> None:
    ctx = make_context(tmp_path, RouteClient({}), now="2026-12-05T12:00:00-05:00")
    registry = load_registry()
    for source in registry["sources"]:
        if source["id"] == "senate-votes":
            source["enabled"] = False
    path = tmp_path / "registry.json"
    path.write_text(json.dumps(registry), encoding="utf-8")
    _write_status(
        ctx,
        [
            {
                "id": "senate-votes",
                "name": "Senate roll-call votes",
                "lastRun": None,
                "records": 0,
                "errors": [],
                "enabled": False,
            }
        ],
    )
    coverage = apply_freshness(ctx, load_registry(path))
    row = next(item for item in coverage["sources"] if item["id"] == "senate-votes")
    assert row["enabled"] is False
    assert row["stale"] is False
    assert row["alarm"] is None
    assert row["latestRecordDate"] is None


def test_failed_fetch_keeps_the_previous_run_and_stays_stale(tmp_path, monkeypatch) -> None:
    def failed(ctx):
        return Outcome(records=0, errors=["Federal Register timed out"], checked=False)

    monkeypatch.setattr(
        runner,
        "SOURCES",
        [("federal-register", "Federal Register", failed)],
    )
    ctx = make_context(tmp_path, RouteClient({}), now="2026-12-05T12:00:00-05:00")
    _write_status(
        ctx,
        [
            {
                "id": "federal-register",
                "name": "Federal Register",
                "lastRun": "2026-12-01T12:00:00-05:00",
                "records": 4,
                "errors": [],
            }
        ],
    )
    finished = run_sources(ctx, ["federal-register"])
    coverage = apply_freshness(ctx, load_registry())
    row = next(item for item in coverage["sources"] if item["id"] == "federal-register")
    status = load_feed(ctx.status_path)["items"][0]
    assert finished == []
    assert status["lastRun"] == "2026-12-01T12:00:00-05:00"
    assert "timed out" in status["errors"][0]
    assert row["stale"] is True
    assert row["lastRun"] == "2026-12-01T12:00:00-05:00"


def test_public_coverage_omits_trade_only_sources_and_does_not_invent_dates(tmp_path) -> None:
    ctx = make_context(tmp_path, RouteClient({}), now="2026-12-05T12:00:00-05:00")
    save_json(
        ctx.trades_path,
        {
            "updated": ctx.now,
            "items": [{"id": "house-ptr-1", "filingDate": "2026-11-01"}],
        },
    )
    _write_status(
        ctx,
        [
            {
                "id": "congress-bills",
                "name": "Congress.gov bills",
                "lastRun": "2026-12-05T11:00:00-05:00",
                "records": 0,
                "errors": [],
            }
        ],
    )
    coverage = apply_freshness(ctx, load_registry())
    ids = [item["id"] for item in coverage["sources"]]
    assert "house-ptr" not in ids
    assert "senate-efd" not in ids
    assert "collier-meetings" not in ids
    assert "lee-meetings" not in ids
    assert "congress-bills" in ids
    bills = next(item for item in coverage["sources"] if item["id"] == "congress-bills")
    assert bills["latestRecordDate"] is None
    assert bills["recordCount"] == 0
    assert coverage["updated"] == ctx.now
    for source in coverage["sources"]:
        assert source["attribution"]
        assert source["termsUrl"].startswith("https://")
        assert source["license"]

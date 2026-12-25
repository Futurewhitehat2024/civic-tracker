"""Source registry: license, attribution, terms, and the kill switch."""

import json
from pathlib import Path

import pytest

from scrapers.registry import (
    REGISTRY_PATH,
    load_registry,
    owning_source,
    purge_disabled,
    stamp_last_updated,
)
from scrapers.runner import run_sources
from scrapers.store import load_feed, save_json
from tests.support import make_context
from tests.test_federal import RouteClient

ROOT = Path(__file__).resolve().parents[1]


def _item(record_id: str, **extra) -> dict:
    item = {
        "id": record_id,
        "kind": "federal_register",
        "title": "Example",
        "date": "2026-11-12",
        "url": "https://www.federalregister.gov/documents/2026/11/12/example",
        "source": "Federal Register",
        "summary": None,
        "identifier": record_id,
        "chamber": None,
    }
    item.update(extra)
    return item


def test_registry_has_one_auditable_entry_per_source() -> None:
    registry = load_registry()
    ids = [source["id"] for source in registry["sources"]]
    assert ids == [
        "federal-register",
        "house-votes",
        "senate-votes",
        "congress-bills",
        "house-ptr",
        "senate-efd",
        "collier-meetings",
        "lee-meetings",
        "miami-dade-meetings",
        "broward-meetings",
        "palm-beach-meetings",
        "orange-meetings",
        "hillsborough-meetings",
        "pinellas-meetings",
        "sarasota-meetings",
        "duval-meetings",
        "polk-meetings",
        "brevard-meetings",
        "pasco-meetings",
        "volusia-meetings",
        "seminole-meetings",
        "marion-meetings",
        "lake-meetings",
        "st-lucie-meetings",
        "escambia-meetings",
        "alachua-meetings",
        "charlotte-meetings",
        "st-johns-meetings",
        "manatee-meetings",
        "osceola-meetings",
        "leon-meetings",
        "clay-meetings",
        "hernando-meetings",
        "okaloosa-meetings",
        "bay-meetings",
        "santa-rosa-meetings",
        "martin-meetings",
        "indian-river-meetings",
        "citrus-meetings",
        "sumter-meetings",
        "highlands-meetings",
        "nassau-meetings",
        "monroe-meetings",
        "putnam-meetings",
        "columbia-meetings",
        "walton-meetings",
        "flagler-meetings",
        "suwannee-meetings",
        "hendry-meetings",
        "levy-meetings",
        "okeechobee-meetings",
        "wakulla-meetings",
        "desoto-meetings",
        "hardee-meetings",
        "jackson-meetings",
        "washington-meetings",
        "taylor-meetings",
        "gadsden-meetings",
        "holmes-meetings",
        "jefferson-meetings",
        "glades-meetings",
        "franklin-meetings",
        "liberty-meetings",
        "dixie-meetings",
        "gulf-meetings",
        "madison-meetings",
        "calhoun-meetings",
    ]
    assert len(ids) == len(set(ids))
    for source in registry["sources"]:
        if source["id"].endswith("-meetings"):
            assert source["license"].startswith("Public record")
        else:
            assert source["license"].startswith("Public domain")
        assert source["attribution"].strip()
        assert source["termsUrl"].startswith("https://")
        assert source["enabled"] is True
        assert "lastUpdated" in source
        assert isinstance(source["idPrefixes"], list) and source["idPrefixes"]
        assert isinstance(source["staleAfterHours"], int) and source["staleAfterHours"] > 0


def test_registry_rejects_a_duplicate_id(tmp_path: Path) -> None:
    path = tmp_path / "registry.json"
    path.write_text(
        json.dumps(
            {
                "sources": [
                    {
                        "id": "federal-register",
                        "name": "Federal Register",
                        "license": "Public domain. U.S. government work.",
                        "attribution": "Federal Register",
                        "termsUrl": "https://www.federalregister.gov/reader-aids/policy/legal-status",
                        "sourceUrl": "https://www.federalregister.gov/",
                        "enabled": True,
                        "lastUpdated": None,
                        "staleAfterHours": 36,
                        "idPrefixes": ["fr-"],
                        "kinds": ["federal_register"],
                        "feeds": ["federal"],
                    },
                    {
                        "id": "federal-register",
                        "name": "Again",
                        "license": "Public domain. U.S. government work.",
                        "attribution": "Federal Register",
                        "termsUrl": "https://www.federalregister.gov/reader-aids/policy/legal-status",
                        "sourceUrl": "https://www.federalregister.gov/",
                        "enabled": True,
                        "lastUpdated": None,
                        "staleAfterHours": 36,
                        "idPrefixes": ["fr-"],
                        "kinds": ["federal_register"],
                        "feeds": ["federal"],
                    },
                ]
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="duplicate"):
        load_registry(path)


def test_longest_prefix_owns_the_record() -> None:
    registry = load_registry()
    assert owning_source("fr-2026-10001", registry)["id"] == "federal-register"
    assert owning_source("house-vote-2026-1", registry)["id"] == "house-votes"
    assert owning_source("senate-vote-119-2-1", registry)["id"] == "senate-votes"
    assert owning_source("hr-1-119", registry)["id"] == "congress-bills"
    assert owning_source("s-1-119", registry)["id"] == "congress-bills"
    assert owning_source("sres-1-119", registry)["id"] == "congress-bills"
    assert owning_source("house-ptr-1", registry)["id"] == "house-ptr"
    assert owning_source("senate-efd-a", registry)["id"] == "senate-efd"
    assert owning_source("not-a-record", registry) is None


def test_disabling_a_source_removes_it_from_the_outputs(tmp_path, monkeypatch) -> None:
    registry = load_registry()
    for source in registry["sources"]:
        if source["id"] == "federal-register":
            source["enabled"] = False
    path = tmp_path / "registry.json"
    path.write_text(json.dumps(registry), encoding="utf-8")
    monkeypatch.setattr("scrapers.registry.REGISTRY_PATH", path)
    monkeypatch.setattr("scrapers.runner.load_registry", lambda: load_registry(path))

    client = RouteClient({})
    ctx = make_context(tmp_path, client)
    save_json(
        ctx.federal_path,
        {
            "updated": "2026-11-16T12:00:00-05:00",
            "items": [_item("fr-2026-10001"), _item("hr-1-119", kind="bill", chamber="house")],
        },
    )
    save_json(
        ctx.federal_path.with_name("federal-notices.json"),
        {"updated": "2026-11-16T12:00:00-05:00", "items": [_item("fr-2026-notice")]},
    )
    save_json(
        ctx.trades_path,
        {
            "updated": "2026-11-16T12:00:00-05:00",
            "items": [
                {
                    "id": "house-ptr-1",
                    "filingDate": "2026-11-12",
                    "member": "Example",
                }
            ],
        },
    )

    run_sources(ctx, ["federal-register"])

    federal_ids = [item["id"] for item in load_feed(ctx.federal_path)["items"]]
    notices = load_feed(ctx.federal_path.with_name("federal-notices.json"))
    notice_ids = [item["id"] for item in notices["items"]]
    trade_ids = [item["id"] for item in load_feed(ctx.trades_path)["items"]]
    assert federal_ids == ["hr-1-119"]
    assert notice_ids == []
    assert trade_ids == ["house-ptr-1"]
    status = {item["id"]: item for item in load_feed(ctx.status_path)["items"]}
    assert status["federal-register"]["enabled"] is False
    assert status["federal-register"]["records"] == 0
    assert status["federal-register"]["errors"] == []
    assert client.calls == []


def test_enabled_source_records_stay_published(tmp_path) -> None:
    client = RouteClient({})
    ctx = make_context(tmp_path, client)
    save_json(
        ctx.federal_path,
        {"updated": "2026-11-16T12:00:00-05:00", "items": [_item("fr-2026-10001")]},
    )
    removed = purge_disabled(ctx, load_registry())
    assert removed == []
    assert [item["id"] for item in load_feed(ctx.federal_path)["items"]] == ["fr-2026-10001"]


def test_stamp_updates_only_finished_sources(tmp_path: Path) -> None:
    registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    for source in registry["sources"]:
        if source["id"] == "federal-register":
            source["lastUpdated"] = None
    path = tmp_path / "registry.json"
    path.write_text(json.dumps(registry), encoding="utf-8")
    stamp_last_updated(path, ["house-votes"], "2026-12-05T08:00:00-05:00")
    stamped = load_registry(path)
    by_id = {source["id"]: source for source in stamped["sources"]}
    assert by_id["house-votes"]["lastUpdated"] == "2026-12-05T08:00:00-05:00"
    assert by_id["federal-register"]["lastUpdated"] is None
    assert by_id["house-votes"]["enabled"] is True

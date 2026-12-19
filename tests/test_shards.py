"""Monthly shards use the shared feed envelope and official dates only."""

from scrapers.feeds import FEED_SCHEMA, build_envelope
from scrapers.registry import load_registry
from scrapers.shards import write_shards
from scrapers.store import load_json, save_json
from tests.support import make_context
from tests.test_federal import RouteClient


def _record(record_id: str, kind: str, day: str) -> dict:
    return {
        "id": record_id,
        "kind": kind,
        "title": record_id,
        "date": day,
        "url": "https://www.congress.gov/bill/119th-congress/house-bill/1",
        "source": "Congress.gov",
        "summary": None,
        "identifier": record_id,
        "chamber": "house",
    }


def test_shards_follow_kind_and_official_month_and_drop_empty_months(tmp_path) -> None:
    ctx = make_context(tmp_path, RouteClient({}))
    save_json(
        ctx.federal_path,
        {
            "updated": ctx.now,
            "items": [
                _record("hr-1-119", "bill", "2026-11-02"),
                _record("hr-2-119", "bill", "2026-12-01"),
                _record("hr-3-119", "bill", "2026-02-31"),
                _record("house-vote-2026-1", "vote", "2026-11-12"),
                {"id": "undated", "kind": "bill", "title": "No date"},
            ],
        },
    )
    save_json(
        ctx.trades_path,
        {
            "updated": ctx.now,
            "items": [{"id": "house-ptr-1", "kind": "bill", "date": "2026-11-02"}],
        },
    )
    rates = tmp_path / "shards" / "rates" / "2026-11.json"
    save_json(rates, {"schema": FEED_SCHEMA, "kind": "rates", "items": []})

    first = write_shards(ctx, load_registry())
    assert first["skipped"] == 2
    november = load_json(tmp_path / "shards" / "bill" / "2026-11.json", {})
    december = load_json(tmp_path / "shards" / "bill" / "2026-12.json", {})
    votes = load_json(tmp_path / "shards" / "vote" / "2026-11.json", {})
    assert november["schema"] == FEED_SCHEMA
    assert november["kind"] == "bill"
    assert [item["id"] for item in november["items"]] == ["hr-1-119"]
    assert november["source"]["termsUrl"].startswith("https://")
    assert november["source"]["attribution"]
    assert [item["id"] for item in december["items"]] == ["hr-2-119"]
    assert [item["id"] for item in votes["items"]] == ["house-vote-2026-1"]
    assert "house-ptr-1" not in json_ids(tmp_path)
    assert rates.exists()

    save_json(
        ctx.federal_path,
        {"updated": ctx.now, "items": [_record("hr-2-119", "bill", "2026-12-01")]},
    )
    write_shards(ctx, load_registry())
    assert not (tmp_path / "shards" / "bill" / "2026-11.json").exists()
    assert (tmp_path / "shards" / "bill" / "2026-12.json").exists()
    assert rates.exists()


def test_envelope_requires_the_shared_item_fields() -> None:
    payload = build_envelope(
        kind="series",
        updated="2026-12-05T12:00:00-05:00",
        source={
            "id": "example-series",
            "name": "Example official series",
            "attribution": "Example Agency",
            "termsUrl": "https://www.federalregister.gov/reader-aids/policy/legal-status",
            "asOf": "2026-12-05T12:00:00-05:00",
        },
        items=[
            {
                "id": "example-series-2026-12-05",
                "kind": "series",
                "title": "Example observation",
                "date": "2026-12-05",
                "url": "https://www.federalregister.gov/",
                "source": "Example Agency",
            }
        ],
    )
    assert payload["schema"] == FEED_SCHEMA
    assert payload["source"]["asOf"] == "2026-12-05T12:00:00-05:00"
    assert payload["items"][0]["date"] == "2026-12-05"


def json_ids(root) -> set[str]:
    found = set()
    for path in (root / "shards").rglob("*.json"):
        if "rates" in path.parts:
            continue
        payload = load_json(path, {})
        for item in payload.get("items") or []:
            found.add(item.get("id"))
    return found

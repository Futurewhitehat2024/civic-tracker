"""Extension indexes link bills and current officials, not private people."""

import json
from pathlib import Path

from scripts.site_build.extension_data import (
    bill_index,
    extension_manifest,
    officials_from_roster,
)
from scripts.site_build.policy import brand_name_from_config, load_policy
from scripts.site_build.records import collect_records

ROOT = Path(__file__).resolve().parents[1]
POLICY = load_policy(ROOT / "scripts" / "site_build" / "source_policy.json")


def _item(**overrides) -> dict:
    base = {
        "id": "hr-3495-119",
        "kind": "bill",
        "title": "Harmonization Act",
        "date": "2026-12-03",
        "url": "https://www.congress.gov/bill/119th-congress/house-bill/3495",
        "source": "Congress.gov",
        "summary": None,
        "identifier": "H.R. 3495",
        "chamber": "house",
        "documentType": None,
    }
    base.update(overrides)
    return base


def _member() -> dict:
    return {
        "id": {"bioguide": "C000127"},
        "name": {"official_full": "Maria Cantwell"},
        "bio": {"birthday": "1958-10-13"},
        "terms": [
            {
                "type": "sen",
                "state": "WA",
                "party": "Democrat",
                "url": "https://www.cantwell.senate.gov",
                "address": "511 Hart Senate Office Building",
                "phone": "202-224-3441",
            }
        ],
    }


def test_bill_index_uses_the_latest_matching_record() -> None:
    records = collect_records(
        {
            "updated": "2026-12-04T16:36:24-05:00",
            "items": [
                _item(id="hr-3495-118", date="2024-01-01", title="Older"),
                _item(),
                _item(id="trade-1", kind="trade", title="Not indexed", source="House Clerk"),
            ],
        },
        {"updated": None, "items": []},
        POLICY,
    )
    index = bill_index(records, POLICY)
    assert index["hr3495"]["title"] == "Harmonization Act"
    assert index["hr3495"]["href"].endswith("/r/bill/hr-3495-119.html")
    assert "trade-1" not in json.dumps(index)


def test_official_roster_drops_private_fields_and_duplicate_names() -> None:
    twin = _member()
    twin["id"] = {"bioguide": "C000999"}
    roster = [_member(), twin, {"id": {"bioguide": "X"}, "name": {"official_full": "Pat"}}]
    officials = officials_from_roster(roster, POLICY, "2026-12-05")
    assert [official["id"] for official in officials] == ["C000127", "C000999"]
    blob = json.dumps(officials)
    assert "1958-10-13" not in blob
    assert "Hart" not in blob
    assert "202-224" not in blob
    assert officials[0]["party"] == "Democrat"
    assert officials[0]["href"].endswith("/r/official/C000127.html")


def test_manifest_name_comes_from_config_and_the_site_does_not_link_the_store() -> None:
    config = (ROOT / "docs" / "js" / "config.js").read_text(encoding="utf-8")
    name = brand_name_from_config(config)
    manifest = extension_manifest(name, POLICY)
    assert manifest["name"] == f"{name} records"
    assert manifest["manifest_version"] == 3
    home = (ROOT / "docs" / "index.html").read_text(encoding="utf-8").lower()
    assert "webstore" not in home
    assert "chrome.google.com" not in home
    source = (ROOT / "scripts" / "site_build" / "extension_data.py").read_text(encoding="utf-8")
    assert "GovWatcher" not in source

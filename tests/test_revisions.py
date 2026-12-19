"""Per-record revision history for the public trust layer."""

from scrapers.publish import publish_federal, publish_trades
from scrapers.registry import load_registry, purge_disabled
from scrapers.revisions import load_history, note_changes
from scrapers.store import load_json, save_json
from tests.support import make_context
from tests.test_federal import RouteClient


def _federal(title: str = "Example") -> dict:
    return {
        "id": "fr-1",
        "kind": "federal_register",
        "title": title,
        "date": "2026-11-12",
        "url": "https://www.federalregister.gov/documents/2026/11/12/fr-1/example",
        "source": "Federal Register",
        "summary": None,
        "identifier": "fr-1",
        "chamber": None,
        "documentType": "Rule",
    }


def _trade() -> dict:
    return {
        "id": "house-ptr-1",
        "member": "Example Member",
        "chamber": "house",
        "transactionType": "purchase",
        "asset": "Example Fund",
        "amountRange": "$1,001 - $15,000",
        "filingDate": "2026-11-12",
        "url": "https://disclosures-clerk.house.gov/public_disc/ptr-pdfs/2026/example.pdf",
    }


def test_changes_are_recorded_once_and_identical_writes_are_not(tmp_path) -> None:
    ctx = make_context(tmp_path, RouteClient({}))
    publish_federal(ctx, "federal-register", [_federal()])
    added = load_history(ctx, "fr-1")
    assert added["revisions"][0]["action"] == "added"
    assert added["revisions"][0]["revision"] == 1
    assert added["revisions"][0]["previousHash"] is None
    assert added["revisions"][0]["fields"]["title"]["to"] == "Example"

    publish_federal(ctx, "federal-register", [_federal()])
    assert len(load_history(ctx, "fr-1")["revisions"]) == 1

    publish_federal(ctx, "federal-register", [_federal("Example revised")])
    changed = load_history(ctx, "fr-1")
    last = changed["revisions"][-1]
    assert last["revision"] == 2
    assert last["action"] == "changed"
    assert last["changed"] == ["title"]
    assert last["previousHash"] == added["revisions"][0]["hash"]
    assert last["fields"]["title"] == {"from": "Example", "to": "Example revised"}

    index = load_json(tmp_path / "revisions" / "index.json", {})
    assert index["items"][0]["id"] == "fr-1"
    assert index["items"][0]["revision"] == 2
    assert index["items"][0]["path"] == "revisions/records/fr-1.json"


def test_kill_switch_removal_is_a_revision(tmp_path) -> None:
    ctx = make_context(tmp_path, RouteClient({}))
    save_json(
        ctx.federal_path,
        {
            "updated": ctx.now,
            "items": [
                _federal(),
                {**_federal(), "id": "hr-1-119", "kind": "bill", "chamber": "house"},
            ],
        },
    )
    registry = load_registry()
    for source in registry["sources"]:
        if source["id"] == "federal-register":
            source["enabled"] = False
    purge_disabled(ctx, registry)
    removed = load_history(ctx, "fr-1")
    assert removed["revisions"][0]["action"] == "removed"
    assert removed["revisions"][0]["reason"] == "source-disabled"
    assert load_history(ctx, "hr-1-119") is None


def test_trade_publishes_do_not_write_a_revision_history(tmp_path) -> None:
    ctx = make_context(tmp_path, RouteClient({}))
    publish_trades(ctx, "house-ptr", [_trade()])
    assert list((tmp_path / "revisions").glob("**/*.json")) == []


def test_a_missing_field_and_an_explicit_null_are_the_same_record(tmp_path) -> None:
    ctx = make_context(tmp_path, RouteClient({}))
    stored = _federal()
    del stored["documentType"]
    incoming = _federal()
    incoming["documentType"] = None
    save_json(ctx.federal_path, {"updated": ctx.now, "items": [stored]})
    publish_federal(ctx, "federal-register", [incoming])
    assert load_history(ctx, "fr-1") is None


def test_note_changes_ignores_a_record_without_an_id(tmp_path) -> None:
    ctx = make_context(tmp_path, RouteClient({}))
    written = note_changes(ctx, [], [{"title": "no id"}])
    assert written == []

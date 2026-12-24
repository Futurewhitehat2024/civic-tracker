"""Record pages: one static HTML file per public federal record."""

import json
from pathlib import Path

import pytest

from scripts.site_build.guard import guard_record_pages
from scripts.site_build.policy import load_policy
from scripts.site_build.records import (
    build_record_site,
    collect_records,
    content_hash,
    merge_revisions,
)

ROOT = Path(__file__).resolve().parents[1]
POLICY_PATH = ROOT / "scripts" / "site_build" / "source_policy.json"

AS_OF = "2026-12-04T16:36:24-05:00"
BANNED = ("coming soon", "beta soon", "launching", "sign up", "subscribe now")


def _item(**overrides) -> dict:
    base = {
        "id": "hr-1-119",
        "kind": "bill",
        "title": "Example Act",
        "date": "2026-01-15",
        "url": "https://www.congress.gov/bill/119th-congress/house-bill/1",
        "source": "Congress.gov",
        "summary": "A short summary.",
        "identifier": "H.R. 1",
        "chamber": "house",
        "documentType": None,
    }
    base.update(overrides)
    return base


def _feed(*items: dict, updated: str = AS_OF) -> dict:
    return {"updated": updated, "items": list(items)}


def _policy(**source_enabled: bool) -> dict:
    policy = load_policy(POLICY_PATH)
    for name, enabled in source_enabled.items():
        policy["sources"][name]["enabled"] = enabled
    return policy


def test_collect_skips_unsafe_ids_unknown_kinds_and_disabled_sources() -> None:
    federal = _feed(
        _item(),
        _item(id="../secrets", title="Bad path"),
        _item(
            id="fr-C1-2026-22307",
            kind="federal_register",
            title="Correction",
            source="Federal Register",
        ),
        _item(id="trade-1", kind="trade", title="Not a trade page", source="House Clerk"),
        _item(id="secret-bill", title="Hidden", source="Congress.gov"),
    )
    policy = _policy()
    policy["sources"]["Congress.gov"]["enabled"] = False
    records = collect_records(federal, _feed(), policy)
    assert [record.id for record in records] == ["fr-C1-2026-22307"]
    assert records[0].kind == "federal_register"


def test_notices_fill_ids_that_are_not_already_in_the_federal_feed() -> None:
    federal = _feed(
        _item(id="fr-1", kind="federal_register", title="From federal", source="Federal Register")
    )
    notices = _feed(
        _item(id="fr-1", kind="federal_register", title="Duplicate", source="Federal Register"),
        _item(
            id="fr-2",
            kind="federal_register",
            title="Notice only",
            source="Federal Register",
            documentType="Notice",
        ),
        updated="2026-12-04T18:00:00-05:00",
    )
    records = collect_records(federal, notices, _policy())
    by_id = {record.id: record for record in records}
    assert by_id["fr-1"].title == "From federal"
    assert by_id["fr-1"].feed_name == "federal actions feed"
    assert by_id["fr-2"].title == "Notice only"
    assert by_id["fr-2"].as_of == "2026-12-04T18:00:00-05:00"


def test_javascript_urls_are_not_linked() -> None:
    records = collect_records(
        _feed(_item(url="javascript:alert(1)")),
        _feed(),
        _policy(),
    )
    assert records[0].url is None
    assert records[0].title == "Example Act"


def test_vote_page_shows_party_counts_without_member_names() -> None:
    record = collect_records(
        _feed(
            _item(
                id="house-vote-2026-339",
                kind="vote",
                title="On Passage",
                source="House Clerk",
                partyTallies={
                    "democratic": {"yea": 10, "nay": 2, "present": 0, "notVoting": 1},
                    "republican": {"yea": 8, "nay": 4, "present": 0, "notVoting": 0},
                },
            )
        ),
        _feed(),
        _policy(),
    )[0]
    page = build_record_site(
        records=[record],
        revisions=merge_revisions({}, [record]),
        policy=_policy(),
        out_dir=Path("/tmp/does-not-matter"),
        write=False,
    ).pages["vote/house-vote-2026-339.html"]
    assert "Party breakdown" in page
    assert "democratic: yea 10, nay 2, present 0, notVoting 1" in page
    assert "member" not in page.lower()
    changed = collect_records(
        _feed(
            _item(
                id="house-vote-2026-339",
                kind="vote",
                title="On Passage",
                source="House Clerk",
                partyTallies={"democratic": {"yea": 11, "nay": 2, "present": 0, "notVoting": 1}},
            )
        ),
        _feed(),
        _policy(),
    )[0]
    assert content_hash(record) != content_hash(changed)


def test_page_cites_source_escapes_text_and_has_share_card() -> None:
    record = collect_records(
        _feed(_item(title='Example <Act> & "Co"', summary="<script>alert(1)</script>")),
        _feed(),
        _policy(),
    )[0]
    revisions = merge_revisions({}, [record])
    result = build_record_site(
        records=[record],
        revisions=revisions,
        policy=_policy(),
        out_dir=Path("/tmp/does-not-matter"),
        write=False,
    )
    page = result.pages[f"bill/{record.id}.html"]
    assert page.count("<h1>") == 1
    assert "Example &lt;Act&gt; &amp; &quot;Co&quot;" in page
    assert "<script>alert" not in page
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in page
    assert "https://www.congress.gov/" in page
    assert f'<time datetime="{AS_OF}">' in page
    assert "https://www.congress.gov/bill/119th-congress/house-bill/1" in page
    assert "https://govwatcher.pages.dev/r/bill/hr-1-119.html" in page
    assert 'property="og:title"' in page
    assert 'rel="canonical"' in page
    assert "Not legal, financial, tax, insurance or investment advice" in page
    assert 'href="../../legal/terms.html"' in page
    assert 'href="../../money/awards.html"' in page
    assert 'href="../../bills/index.html"' in page
    assert 'href="../../place/index.html"' in page
    assert 'aria-label="Breadcrumb"' in page
    assert "U.S. government work" in page
    assert "Permanent link" in page
    assert "../../css/site.css" in page
    assert "js/config.js" in page
    assert "data-site-name></a>" in page
    assert "GovWatcher" not in page
    assert "Civic Tracker" not in page
    assert 'aria-current="page"' in page
    for phrase in BANNED:
        assert phrase not in page.lower()
    assert "trades.json" not in page
    assert "ticker" not in page


def test_revisions_append_only_when_the_recorded_fields_change(tmp_path: Path) -> None:
    policy = _policy()
    first = collect_records(_feed(_item()), _feed(), policy)[0]
    opened = merge_revisions({}, [first])
    assert len(opened["bill/hr-1-119"]) == 1
    assert opened["bill/hr-1-119"][0]["hash"] == content_hash(first)

    again = merge_revisions(opened, [first])
    assert again == opened

    renamed = collect_records(_feed(_item(title="Renamed Act")), _feed(), policy)[0]
    updated = merge_revisions(opened, [renamed])
    assert len(updated["bill/hr-1-119"]) == 2
    assert updated["bill/hr-1-119"][1]["title"] == "Renamed Act"

    build_record_site(
        records=[renamed],
        revisions=updated,
        policy=policy,
        out_dir=tmp_path,
    )
    page = (tmp_path / "bill" / "hr-1-119.html").read_text(encoding="utf-8")
    assert page.count("<li>") >= 2
    assert "Renamed Act" in page
    assert "Example Act" in page
    stored = json.loads((tmp_path / "revisions.json").read_text(encoding="utf-8"))
    assert stored["bill/hr-1-119"][0]["title"] == "Example Act"


def test_rebuild_removes_stale_pages_and_writes_an_index(tmp_path: Path) -> None:
    policy = _policy()
    vote = collect_records(
        _feed(
            _item(
                id="house-vote-1",
                kind="vote",
                title="On Passage",
                source="House Clerk",
                url="https://clerk.house.gov/evs/2026/roll1.xml",
                identifier="Roll 1",
                chamber="house",
                summary="Passed. yeas 1, nays 0.",
            )
        ),
        _feed(),
        policy,
    )
    build_record_site(
        records=vote,
        revisions=merge_revisions({}, vote),
        policy=policy,
        out_dir=tmp_path,
    )
    assert (tmp_path / "vote" / "house-vote-1.html").is_file()

    bill = collect_records(_feed(_item()), _feed(), policy)
    build_record_site(
        records=bill,
        revisions=merge_revisions({}, bill),
        policy=policy,
        out_dir=tmp_path,
    )
    assert not (tmp_path / "vote" / "house-vote-1.html").exists()
    assert (tmp_path / "bill" / "hr-1-119.html").is_file()
    index = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert "Example Act" in index
    assert "On Passage" not in index
    assert "Briefing" in index
    assert 'aria-label="Breadcrumb"' in index
    catalog = json.loads((tmp_path / "catalog.json").read_text(encoding="utf-8"))
    assert catalog["items"][0]["href"] == "bill/hr-1-119.html"
    assert catalog["asOf"] == AS_OF


def test_disabled_source_drops_its_history_from_new_pages_but_keeps_the_log(tmp_path: Path) -> None:
    policy = _policy()
    records = collect_records(_feed(_item()), _feed(), policy)
    revisions = merge_revisions({}, records)
    policy["sources"]["Congress.gov"]["enabled"] = False
    result = build_record_site(records=[], revisions=revisions, policy=policy, out_dir=tmp_path)
    assert result.page_count == 0
    assert not (tmp_path / "bill" / "hr-1-119.html").exists()
    stored = json.loads((tmp_path / "revisions.json").read_text(encoding="utf-8"))
    assert "bill/hr-1-119" in stored


def test_empty_feed_still_writes_an_index(tmp_path: Path) -> None:
    result = build_record_site(records=[], revisions={}, policy=_policy(), out_dir=tmp_path)
    assert result.page_count == 0
    index = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert "No records in this snapshot" in index
    assert 'rel="canonical"' in index


def test_live_feeds_are_all_publishable() -> None:
    federal = json.loads((ROOT / "docs" / "data" / "federal.json").read_text(encoding="utf-8"))
    notices_path = ROOT / "docs" / "data" / "federal-notices.json"
    notices = json.loads(notices_path.read_text(encoding="utf-8"))
    records = collect_records(federal, notices, load_policy(POLICY_PATH))
    assert len(records) == len(federal["items"]) + len(notices["items"])
    kinds = {record.kind for record in records}
    assert kinds <= {"bill", "vote", "executive_order", "federal_register"}
    assert "trade" not in kinds


def test_live_pages_omit_restricted_data_and_read_the_brand(tmp_path: Path) -> None:
    federal = json.loads((ROOT / "docs" / "data" / "federal.json").read_text(encoding="utf-8"))
    notices_path = ROOT / "docs" / "data" / "federal-notices.json"
    notices = json.loads(notices_path.read_text(encoding="utf-8"))
    policy = load_policy(POLICY_PATH)
    records = collect_records(federal, notices, policy)
    build_record_site(
        records=records,
        revisions=merge_revisions({}, records),
        policy=policy,
        out_dir=tmp_path,
    )
    guard_record_pages(tmp_path)
    sample = next((tmp_path / "bill").glob("*.html"))
    text = sample.read_text(encoding="utf-8")
    assert "js/config.js" in text
    assert "data-site-name></a>" in text


def test_guard_allows_subscriber_and_rejects_a_subscribe_control(tmp_path: Path) -> None:
    page = tmp_path / "bill"
    page.mkdir()
    (page / "ok.html").write_text(
        '<script src="js/config.js"></script><p>A subscriber notice.</p>',
        encoding="utf-8",
    )
    guard_record_pages(tmp_path)
    (page / "bad.html").write_text(
        '<script src="js/config.js"></script><button>Subscribe</button>',
        encoding="utf-8",
    )
    with pytest.raises(SystemExit):
        guard_record_pages(tmp_path)


def test_builder_source_does_not_name_trade_files() -> None:
    package = ROOT / "scripts" / "site_build"
    names = ("records.py", "policy.py", "__main__.py")
    text = "\n".join((package / name).read_text(encoding="utf-8") for name in names)
    assert "trades.json" not in text
    assert "house_ptr" not in text
    assert "senate_efd" not in text
    assert "GovWatcher" not in text
    assert "Civic Tracker" not in text


def test_merge_revisions_keeps_records_missing_from_this_run() -> None:
    policy = _policy()
    record = collect_records(_feed(_item()), _feed(), policy)[0]
    previous = merge_revisions({}, [record])
    assert merge_revisions(previous, []) == previous


def test_content_hash_changes_when_the_official_url_changes() -> None:
    policy = _policy()
    left = collect_records(_feed(_item()), _feed(), policy)[0]
    right = collect_records(
        _feed(_item(url="https://www.congress.gov/bill/119th-congress/house-bill/1?s=1")),
        _feed(),
        policy,
    )[0]
    assert content_hash(left) != content_hash(right)


@pytest.mark.parametrize(
    "kind,folder",
    [
        ("bill", "bill"),
        ("vote", "vote"),
        ("executive_order", "executive_order"),
        ("federal_register", "federal_register"),
    ],
)
def test_kinds_map_to_their_own_directories(tmp_path: Path, kind: str, folder: str) -> None:
    policy = _policy()
    records = collect_records(
        _feed(
            _item(
                id=f"{kind}-1",
                kind=kind,
                source="Federal Register" if kind != "vote" else "House Clerk",
                url="https://www.federalregister.gov/documents/2026/12/04/example"
                if kind != "vote"
                else "https://clerk.house.gov/evs/2026/roll1.xml",
            )
        ),
        _feed(),
        policy,
    )
    build_record_site(
        records=records,
        revisions=merge_revisions({}, records),
        policy=policy,
        out_dir=tmp_path,
    )
    assert (tmp_path / folder / f"{kind}-1.html").is_file()

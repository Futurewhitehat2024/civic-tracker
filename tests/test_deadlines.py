"""Deadline feeds use official Federal Register dates and nothing else."""

import json
from xml.etree import ElementTree

from platform.brand import site_name
from scrapers.deadlines import deadline_items, write_deadlines
from scrapers.feeds import FEED_SCHEMA, write_kind_feeds
from scrapers.register_backfill import backfill_register_fields
from scrapers.register_fields import official_register_fields
from scrapers.store import load_feed, load_json, save_json
from tests.support import make_context
from tests.test_federal import RouteClient


def _record(**extra) -> dict:
    item = {
        "id": "fr-2026-10001",
        "kind": "federal_register",
        "title": "A proposed rule",
        "date": "2026-11-12",
        "url": "https://www.federalregister.gov/documents/2026/11/12/2026-10001/example",
        "source": "Federal Register",
        "summary": "Comments are due 30 days after publication.",
        "identifier": "2026-10001",
        "chamber": None,
        "documentType": "Proposed Rule",
    }
    item.update(extra)
    return item


def test_summary_language_does_not_create_a_deadline() -> None:
    assert deadline_items([_record()]) == []
    assert deadline_items([_record(commentsCloseOn=None, effectiveOn=None)]) == []
    assert deadline_items([_record(commentsCloseOn="2026-02-31")]) == []


def test_official_dates_become_deadlines_ics_and_the_alerts_hook(tmp_path) -> None:
    ctx = make_context(tmp_path, RouteClient({}))
    save_json(
        ctx.federal_path,
        {
            "updated": ctx.now,
            "items": [
                _record(
                    commentsCloseOn="2027-01-06",
                    effectiveOn="2027-02-01",
                    agencies=["Defense Department"],
                    agencyTags=["defense-department"],
                    regulationsGovUrl="https://www.regulations.gov/commenton/FAA-2026-15287-0001",
                )
            ],
        },
    )
    written = write_deadlines(ctx)
    assert [item["date"] for item in written["items"]] == ["2027-02-01", "2027-01-06"]
    by_kind = {item["kind"]: item for item in written["items"]}
    assert by_kind["comment_due"]["dateSource"] == "comments_close_on"
    assert by_kind["comment_due"]["official"] is True
    assert by_kind["effective"]["dateSource"] == "effective_on"
    assert by_kind["comment_due"]["regulationsGovUrl"].endswith("/FAA-2026-15287-0001")

    calendar = (tmp_path / "deadlines.ics").read_bytes().decode("utf-8")
    assert "DTSTART;VALUE=DATE:20270106" in calendar
    assert "DTSTART;VALUE=DATE:20270201" in calendar
    assert "20261112" not in calendar
    assert calendar.endswith("\r\n")
    assert f"PRODID:-//{site_name()}//Official Deadlines//EN" in calendar

    hook = load_json(tmp_path / "hooks" / "deadlines.json", {})
    assert hook["hook"] == "official.deadlines"
    assert hook["version"] == 1
    assert {item["dateSource"] for item in hook["items"]} == {
        "comments_close_on",
        "effective_on",
    }
    assert all(item["official"] is True for item in hook["items"])


def test_only_the_register_regulations_url_is_kept() -> None:
    fields = official_register_fields(
        {
            "comments_close_on": "2027-01-06",
            "effective_on": None,
            "agencies": [{"name": "Defense Department", "slug": "defense-department"}],
            "regulations_dot_gov_url": None,
            "docket_ids": ["COE-2026-0100"],
        }
    )
    assert fields["commentsCloseOn"] == "2027-01-06"
    assert fields["effectiveOn"] is None
    assert fields["agencyTags"] == ["defense-department"]
    assert "regulationsGovUrl" not in fields
    comment = official_register_fields(
        {
            "regulations_dot_gov_url": "http://www.regulations.gov/commenton/FAA-2026-15287-0001",
            "docket_ids": ["Docket No. FAA-2026-15287"],
        }
    )
    assert comment["regulationsGovUrl"] == (
        "https://www.regulations.gov/commenton/FAA-2026-15287-0001"
    )
    prose = official_register_fields(
        {
            "regulations_dot_gov_url": None,
            "docket_ids": ["Docket No. FAA-2026-15287"],
        }
    )
    assert "regulationsGovUrl" not in prose
    empty = official_register_fields(
        {
            "comments_close_on": None,
            "effective_on": None,
            "docket_ids": [],
            "regulations_dot_gov_url": None,
        }
    )
    assert "regulationsGovUrl" not in empty


def test_backfill_dry_run_counts_official_dates_without_writing(tmp_path) -> None:
    payload = {
        "count": 1,
        "results": [
            {
                "document_number": "2026-10001",
                "comments_close_on": "2027-01-06",
                "effective_on": None,
                "agencies": [{"name": "Defense Department", "slug": "defense-department"}],
                "regulations_dot_gov_url": (
                    "https://www.regulations.gov/commenton/FAA-2026-15287-0001"
                ),
            }
        ],
    }
    ctx = make_context(tmp_path, RouteClient({"federalregister.gov": payload}))
    save_json(ctx.federal_path, {"updated": ctx.now, "items": [_record()]})
    before = json.dumps(load_feed(ctx.federal_path))
    counts = backfill_register_fields(ctx, dry_run=True)
    assert counts["examined"] == 1
    assert counts["commentDeadlines"] == 1
    assert counts["effectiveDates"] == 0
    assert counts["regulationsLinks"] == 1
    assert json.dumps(load_feed(ctx.federal_path)) == before
    assert not (tmp_path / "deadlines.json").exists()


def test_backfill_reads_a_single_document_lookup(tmp_path) -> None:
    payload = {
        "document_number": "2026-10001",
        "comments_close_on": "2027-01-06",
        "effective_on": None,
        "agencies": [{"name": "Defense Department", "slug": "defense-department"}],
        "regulations_dot_gov_url": None,
    }
    ctx = make_context(tmp_path, RouteClient({"federalregister.gov": payload}))
    save_json(ctx.federal_path, {"updated": ctx.now, "items": [_record()]})
    counts = backfill_register_fields(ctx, dry_run=True)
    assert counts["examined"] == 1
    assert counts["commentDeadlines"] == 1
    assert counts["errors"] == []


def test_kind_feeds_are_rss_and_json(tmp_path) -> None:
    ctx = make_context(tmp_path, RouteClient({}))
    save_json(
        ctx.federal_path,
        {
            "updated": ctx.now,
            "items": [
                _record(id="hr-1-119", kind="bill", date="2026-11-12", source="Congress.gov"),
                _record(id="hr-2-119", kind="bill", date="not-a-date", source="Congress.gov"),
            ],
        },
    )
    write_kind_feeds(ctx)
    feed = load_json(tmp_path / "feeds" / "bill.json", {})
    assert [item["id"] for item in feed["items"]] == ["hr-1-119"]
    assert feed["schema"] == FEED_SCHEMA
    root = ElementTree.fromstring((tmp_path / "feeds" / "bill.rss").read_text(encoding="utf-8"))
    titles = [node.text for node in root.findall("./channel/item/title")]
    assert titles == ["A proposed rule"]
    guid = root.find("./channel/item/guid")
    assert guid is not None and guid.text == "hr-1-119"

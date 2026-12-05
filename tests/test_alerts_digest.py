"""Digests from the December 4 diffs and the Intel forecast excerpts."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from platform.alerts.digest import Cadence, ItemKind, build_digest
from platform.alerts.flags import production_flags
from platform.alerts.follows import make_follow
from platform.alerts.forecasts import alert_changes, load_forecast_dir, resolution_changes
from platform.alerts.records import DonorRecordRejected, record_from_feed_item
from platform.alerts.staleness import SourceStatus, is_stale
from tests.alert_fixtures import (
    afternoon_as_of,
    afternoon_changes,
    load_json,
    morning_changes,
    status_pair,
)

_ACCURACY = ("brier", "track record", "accuracy", "well calibrated")


def _follow(kind: str, target: str, label: str | None = None):
    return make_follow(
        follow_id=f"follow-{kind}-{target}",
        subscriber_id="subscriber-1",
        kind=kind,
        target_id=target,
        label=label or target,
        created_at="2026-12-04T16:36:24-05:00",
    )


def _digest(**kwargs):
    defaults = {
        "subscriber_id": "subscriber-1",
        "period_start": "2026-12-04T05:37:16-05:00",
        "period_end": "2026-12-04T16:36:24-05:00",
        "generated_at": "2026-12-04T16:36:24-05:00",
        "as_of": afternoon_as_of(),
    }
    defaults.update(kwargs)
    return build_digest(**defaults)


def _assert_no_accuracy_claim(text: str) -> None:
    lowered = text.casefold()
    for phrase in _ACCURACY:
        assert phrase not in lowered


def test_weekly_digest_is_five_real_actions() -> None:
    before, after = status_pair()
    digest = _digest(
        cadence=Cadence.WEEKLY,
        follows=[_follow("bill", "H.R. 2347"), _follow("keyword", "Ukraine")],
        changes=afternoon_changes(),
        statuses_before=before,
        statuses_after=after,
    )
    assert digest.title == "5 things your government did"
    assert digest.advice == "Not legal or financial advice."
    assert [item.item_id for item in digest.items] == [
        "hr-2347-119",
        "hr-2913-119",
        "hr-1493-119",
        "hr-2001-119",
        "hr-2317-119",
    ]
    assert digest.items[0].why == "You follow H.R. 2347."
    assert digest.items[1].why == "You follow Ukraine."
    assert digest.items[2].why == "National record."
    assert digest.items[0].source_url.startswith("https://www.congress.gov/")
    recovery = next(notice for notice in digest.notices if notice.source_id == "congress-bills")
    assert "api.congress.gov returned HTTP 502" in recovery.what_changed
    for item in digest.items + digest.notices:
        assert item.what_changed.strip()
        _assert_no_accuracy_claim(item.what_changed)


def test_morning_weekly_keeps_routine_rules_out() -> None:
    digest = _digest(
        cadence=Cadence.WEEKLY,
        follows=[],
        changes=morning_changes(),
        period_start="2026-12-02T11:45:17-05:00",
        period_end="2026-12-04T05:37:16-05:00",
        generated_at="2026-12-04T05:37:16-05:00",
        as_of=datetime.fromisoformat("2026-12-04T05:37:16-05:00"),
    )
    ids = [item.item_id for item in digest.items]
    assert ids == [
        "house-vote-2026-337",
        "house-vote-2026-339",
        "senate-vote-119-2-291",
        "senate-vote-119-2-283",
        "senate-vote-119-2-284",
    ]
    assert "fr-2026-24634" not in ids
    assert "fr-2026-24601" not in ids


def test_instant_alerts_stay_on_saved_follows() -> None:
    digest = _digest(
        cadence=Cadence.INSTANT,
        follows=[_follow("bill", "H.R. 2347"), _follow("keyword", "Ukraine")],
        changes=afternoon_changes(),
    )
    assert [item.item_id for item in digest.items] == ["hr-2347-119", "hr-2913-119"]


def test_stale_source_holds_bill_alerts() -> None:
    before, _after = status_pair()
    morning = datetime.fromisoformat("2026-12-04T05:37:16-05:00")
    stale = [status for status in before if status.source_id == "congress-bills"]
    assert is_stale(stale[0], as_of=morning, max_age=timedelta(hours=12))
    digest = _digest(
        cadence=Cadence.DAILY,
        follows=[_follow("bill", "H.R. 2347")],
        changes=afternoon_changes(),
        statuses_after=stale,
        as_of=morning,
    )
    assert digest.items == ()
    assert digest.notices[0].kind is ItemKind.STALENESS
    assert "HTTP 502" in digest.notices[0].what_changed


def test_forecast_lines_quote_the_saved_numbers_and_skip_scores() -> None:
    alerts = load_json("forecast_alerts.json")
    changes = alert_changes(alerts["rows"])
    brent = [change for change in changes if change.prediction_id == "F-2026-11-25-54"]
    assert "direction changed from YES to NO" in brent[1].what_changed
    assert "confidence changed from 55 to 62" in brent[1].what_changed
    ledger = load_json("forecast_ledger.json")
    resolved = resolution_changes(ledger)
    huang = next(change for change in resolved if change.prediction_id == "F-2026-11-24-46")
    assert huang.what_changed == (
        "F-2026-11-24-46 resolved YES. Evidence: "
        "https://www.banking.senate.gov/hearings/"
        "protecting-americas-ai-advantage-oversight-of-us-export-controls."
    )
    _assert_no_accuracy_claim(huang.what_changed)
    assert load_forecast_dir(Path("content/intel")).changes == ()


def test_forecast_alerts_stay_off_unless_asked() -> None:
    assert production_flags().forecast_alerts is False
    assert production_flags().ledger_page is False
    alerts = load_json("forecast_alerts.json")
    hidden = _digest(
        cadence=Cadence.DAILY,
        follows=[_follow("forecast", "F-2026-11-25-54")],
        changes=[],
        forecast_changes=alert_changes(alerts["rows"]),
        as_of=datetime(2026, 11, 30, tzinfo=UTC),
    )
    assert hidden.items == ()
    shown = _digest(
        cadence=Cadence.DAILY,
        follows=[_follow("forecast", "F-2026-11-25-54")],
        changes=[],
        forecast_changes=alert_changes(alerts["rows"]),
        as_of=datetime(2026, 11, 30, tzinfo=UTC),
        publish_forecasts=True,
    )
    assert shown.items
    assert all(item.kind is ItemKind.FORECAST for item in shown.items)
    assert all("Forecast, not a fact." in item.why for item in shown.items)
    for item in shown.items:
        _assert_no_accuracy_claim(item.what_changed)
        _assert_no_accuracy_claim(item.why)


def test_trade_sources_do_not_raise_alerts() -> None:
    with pytest.raises(ValueError, match="stock-trade"):
        make_follow(
            follow_id="src-ptr",
            subscriber_id="subscriber-1",
            kind="source",
            target_id="house-ptr",
            label="House periodic transaction reports",
            created_at="2026-12-04T16:36:24-05:00",
        )
    stale = SourceStatus(
        source_id="house-ptr",
        name="House periodic transaction reports",
        last_run="2026-12-03T00:00:00-05:00",
        records=0,
        errors=("late",),
        as_of="2026-12-04T16:36:24-05:00",
    )
    digest = _digest(
        cadence=Cadence.DAILY,
        follows=[_follow("keyword", "Ukraine")],
        changes=[],
        statuses_after=[stale],
    )
    assert digest.notices == ()


def test_public_pages_do_not_publish_a_track_record() -> None:
    banned = ("track record", "brier", "sign up for alerts", "text alerts")
    for path in Path("docs").rglob("*.html"):
        text = path.read_text(encoding="utf-8").casefold()
        for phrase in banned:
            assert phrase not in text


def test_individual_donors_and_donor_follows_are_rejected() -> None:
    with pytest.raises(DonorRecordRejected):
        record_from_feed_item(
            {
                "id": "donor-1",
                "kind": "donor",
                "title": "A named contributor",
                "date": "2026-12-01",
                "url": "https://www.fec.gov/example",
                "source": "FEC",
                "contributorName": "A private person",
            },
            as_of=None,
        )
    with pytest.raises(ValueError, match="donor"):
        make_follow(
            follow_id="d1",
            subscriber_id="subscriber-1",
            kind="donor",
            target_id="A private person",
            label="A private person",
            created_at="2026-12-04T00:00:00-05:00",
        )
    aggregate = record_from_feed_item(
        {
            "id": "donor-total-1",
            "kind": "donor_total",
            "title": "Aggregate contributions reported for a committee",
            "date": "2026-12-01",
            "url": "https://www.fec.gov/example-total",
            "source": "FEC",
        },
        as_of=None,
    )
    assert aggregate.kind == "donor_total"

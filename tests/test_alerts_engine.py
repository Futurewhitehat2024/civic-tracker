"""Replay the Dec 4 feed diffs.

The JSON under tests/fixtures/alerts is copied from git history. These tests
do not invent records.
"""

from __future__ import annotations

from datetime import timedelta

import pytest

from platform.alerts.changes import ChangeKind, what_changed
from platform.alerts.events import EventClass, classify
from platform.alerts.follows import FollowKind, make_follow
from platform.alerts.match import follow_matches
from platform.alerts.records import TradeRecordRejected, record_from_feed_item
from platform.alerts.staleness import is_stale, staleness_between, staleness_what_changed
from tests.alert_fixtures import (
    afternoon_as_of,
    afternoon_changes,
    feed,
    morning_changes,
    status_pair,
)


def _follow(kind: str, target: str, label: str | None = None):
    return make_follow(
        follow_id=f"follow-{kind}-{target}",
        subscriber_id="subscriber-1",
        kind=kind,
        target_id=target,
        label=label or target,
        created_at="2026-12-04T16:36:24-05:00",
    )


def _by_id(changes):
    return {change.current.id: change for change in changes}


def test_trade_records_are_rejected() -> None:
    with pytest.raises(TradeRecordRejected):
        record_from_feed_item(
            {
                "id": "ptr-1",
                "member": "Example",
                "transactionType": "purchase",
                "ticker": "EX",
            },
            as_of=None,
        )


def test_afternoon_diff_quotes_the_official_action() -> None:
    changes = _by_id(afternoon_changes())
    law = changes["hr-2347-119"]
    assert law.kind is ChangeKind.UPDATED
    assert what_changed(law) == (
        "H.R. 2347: the official action changed from "
        '"Presented to President." to "Became Public Law No: 119-155.".'
    )
    assert classify(law.current).event_class is EventClass.BECAME_LAW
    message = changes["hr-185-119"]
    assert "2026-12-02" in what_changed(message)
    assert "2026-12-03" in what_changed(message)
    assert "Message on Senate action sent to the House." in what_changed(message)
    added = changes["s-5848-119"]
    assert added.kind is ChangeKind.ADDED
    assert what_changed(added).startswith("S. 5848 was added to the feed. Latest official action: ")
    assert added.previous is None
    assert "hr-10190-119" not in changes


def test_every_real_change_has_a_what_changed_line() -> None:
    for change in afternoon_changes() + morning_changes():
        line = what_changed(change)
        assert line.strip()
        label = change.current.identifier or change.current.id
        assert label in line


def test_morning_votes_and_rules_are_classified_from_the_text() -> None:
    changes = _by_id(morning_changes())
    passage = classify(changes["house-vote-2026-339"].current)
    confirmation = classify(changes["senate-vote-119-2-283"].current)
    cloture = classify(changes["senate-vote-119-2-293"].current)
    rejected = classify(changes["senate-vote-119-2-292"].current)
    notice = classify(changes["fr-2026-24614"].current)
    assert passage.event_class is EventClass.CHAMBER_PASSAGE
    assert confirmation.event_class is EventClass.CONFIRMATION
    assert cloture.event_class is EventClass.CLOTURE
    assert rejected.event_class is EventClass.VOTE_REJECTED
    assert notice.event_class is EventClass.PRESIDENTIAL_ACTION
    line = what_changed(changes["fr-2026-24614"])
    assert changes["fr-2026-24614"].current.summary is None
    assert changes["fr-2026-24614"].current.title in line
    assert "Presidential Notice" in line
    assert "none published" not in line
    boeing = classify(changes["fr-2026-24634"].current)
    assert boeing.routine is True
    airspace = classify(changes["fr-2026-24601"].current)
    assert airspace.routine is True
    assert classify(changes["fr-2026-24633"].current).event_class is EventClass.PROPOSED_RULE


def test_zero_records_without_an_error_is_not_stale() -> None:
    _before, after = status_pair()
    house = next(status for status in after if status.source_id == "house-votes")
    assert house.records == 0
    assert house.errors == ()
    assert is_stale(house, as_of=afternoon_as_of(), max_age=timedelta(hours=12)) is False


def test_company_follow_includes_a_routine_directive_and_an_agency_follow_does_not() -> None:
    changes = _by_id(morning_changes())
    boeing = changes["fr-2026-24634"].current
    airspace = changes["fr-2026-24601"].current
    fincen = changes["fr-2026-24633"].current
    reserve = changes["fr-2026-24595"].current
    faa = _follow("agency", "Federal Aviation Administration")
    assert follow_matches(_follow("company", "Boeing"), boeing, classify(boeing))
    assert follow_matches(faa, boeing, classify(boeing)) is False
    assert follow_matches(_follow("agency", "FinCEN"), fincen, classify(fincen))
    assert follow_matches(_follow("agency", "Federal Reserve"), reserve, classify(reserve))
    assert follow_matches(faa, airspace, classify(airspace)) is False


def test_county_follow_matches_the_pennington_bill_and_radius_does_not() -> None:
    county = _follow("county", "Pennington County")
    point = make_follow(
        follow_id="radius-1",
        subscriber_id="subscriber-1",
        kind=FollowKind.ADDRESS_RADIUS,
        target_id="ignored",
        label="123 Main Street",
        created_at="2026-12-04T16:36:24-05:00",
        latitude=44.0,
        longitude=-103.7,
        radius_miles=25,
    )
    assert point.label == "Saved location"
    pennington = next(
        record
        for record in feed("federal_afternoon.json", "after")
        if record.id == "hr-10190-119"
    )
    event = classify(pennington)
    assert follow_matches(county, pennington, event)
    assert follow_matches(point, pennington, event) is False


def test_recovery_line_quotes_the_status_error() -> None:
    before, after = status_pair()
    events = staleness_between(
        before,
        after,
        as_of=afternoon_as_of(),
        max_age=timedelta(hours=12),
    )
    recovery = next(event for event in events if event.source_id == "congress-bills")
    text = staleness_what_changed(recovery)
    assert "congress-bills recovered" in text
    assert "HTTP 502" in text

"""Review cases taken from records already in docs/data/federal.json."""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path

from platform.alerts.events import EventClass, classify
from platform.alerts.follows import FollowKind, make_follow
from platform.alerts.match import follow_matches, phrase_in
from platform.alerts.records import record_from_feed_item
from platform.alerts.staleness import SourceStatus, staleness_between, staleness_what_changed

FEED = Path("docs/data/federal.json")


def _record(record_id: str):
    payload = json.loads(FEED.read_text(encoding="utf-8"))
    item = next(row for row in payload["items"] if row["id"] == record_id)
    return record_from_feed_item(item, as_of=payload.get("updated"))


def _follow(kind: str, target: str):
    return make_follow(
        follow_id=f"follow-{kind}-{target}",
        subscriber_id="subscriber-1",
        kind=kind,
        target_id=target,
        label=target,
        created_at="2026-12-05T00:00:00-05:00",
    )


def test_special_rule_is_not_passage_and_does_not_match_the_named_bill() -> None:
    rule = _record("house-vote-2026-331")
    event = classify(rule)
    assert event.event_class is EventClass.PROCEDURAL_VOTE
    assert follow_matches(_follow("bill", "H.R. 2347"), rule, event) is False
    assert follow_matches(_follow("bill", "H.Res. 1678"), rule, event) is True


def test_bill_follow_matches_the_vote_that_names_the_bill() -> None:
    passed = _record("senate-vote-119-2-270")
    concur = _record("house-vote-2026-332")
    assert classify(passed).event_class is EventClass.CHAMBER_PASSAGE
    assert classify(concur).event_class is EventClass.CHAMBER_PASSAGE
    follow = _follow("bill", "H.R. 2347")
    assert follow_matches(follow, passed, classify(passed))
    assert follow_matches(follow, concur, classify(concur))


def test_special_rule_bill_matches_the_resolution_not_the_bill_it_names() -> None:
    rule = _record("hres-1678-119")
    event = classify(rule)
    assert follow_matches(_follow("bill", "H.Res. 1678"), rule, event)
    assert follow_matches(_follow("bill", "H.R. 2347"), rule, event) is False


def test_failed_cloture_is_not_a_national_cloture_event() -> None:
    bill = _record("hr-7008-119")
    event = classify(bill)
    assert event.event_class is EventClass.VOTE_REJECTED
    assert event.rank < 40
    vote = _record("senate-vote-119-2-300")
    vote_event = classify(vote)
    assert vote_event.event_class is EventClass.VOTE_REJECTED
    assert vote_event.rank < 40


def test_keyword_does_not_match_a_longer_bill_number() -> None:
    assert phrase_in("H.R. 1", "H.R. 185") is False
    assert phrase_in("H.R. 1019", "H.R. 10190") is False
    assert phrase_in("Federal Reserve", "the Federal Reserve System") is True


def test_deadline_follow_reads_the_comment_date_and_the_bill_id() -> None:
    notice = _record("fr-2026-24242")
    bill = _record("hr-7008-119")
    assert follow_matches(
        _follow("deadline", "February 3, 2027"),
        notice,
        classify(notice),
    )
    assert follow_matches(_follow("deadline", "h.r. 7008"), bill, classify(bill))


def test_address_follow_does_not_store_the_street() -> None:
    follow = make_follow(
        follow_id="radius-1",
        subscriber_id="subscriber-1",
        kind=FollowKind.ADDRESS_RADIUS,
        target_id="123 Main Street",
        label="123 Main Street",
        created_at="2026-12-05T00:00:00-05:00",
        latitude=44.0,
        longitude=-103.7,
        radius_miles=25,
    )
    assert follow.target_id == "saved-location"
    assert follow.label == "Saved location"


def test_staleness_does_not_invent_a_recovery_or_repeat_the_same_error() -> None:
    prior = SourceStatus(
        source_id="house-votes",
        name="House roll-call votes",
        last_run="2026-12-04T05:37:16-05:00",
        records=0,
        errors=(),
        as_of="2026-12-04T05:37:16-05:00",
    )
    later = SourceStatus(
        source_id="house-votes",
        name="House roll-call votes",
        last_run="2026-12-05T08:00:00-05:00",
        records=0,
        errors=(),
        as_of="2026-12-05T08:00:00-05:00",
    )
    quiet = staleness_between(
        [prior],
        [later],
        as_of=datetime.fromisoformat(later.as_of or ""),
        max_age=timedelta(hours=12),
    )
    assert quiet == []

    failed = SourceStatus(
        source_id="congress-bills",
        name="Congress.gov bills",
        last_run="2026-12-04T05:37:16-05:00",
        records=0,
        errors=("api.congress.gov returned HTTP 502",),
        as_of="2026-12-04T05:37:16-05:00",
    )
    still_failed = SourceStatus(
        source_id="congress-bills",
        name="Congress.gov bills",
        last_run="2026-12-04T16:36:24-05:00",
        records=0,
        errors=("api.congress.gov returned HTTP 502",),
        as_of="2026-12-04T16:36:24-05:00",
    )
    repeated = staleness_between(
        [failed],
        [still_failed],
        as_of=datetime.fromisoformat(still_failed.as_of or ""),
        max_age=timedelta(hours=12),
    )
    assert repeated == []

    late = SourceStatus(
        source_id="house-votes",
        name="House roll-call votes",
        last_run="2026-12-04T05:00:00-05:00",
        records=0,
        errors=(),
        as_of="2026-12-05T08:00:00-05:00",
    )
    fresh = SourceStatus(
        source_id="house-votes",
        name="House roll-call votes",
        last_run="2026-12-05T10:00:00-05:00",
        records=0,
        errors=(),
        as_of="2026-12-05T10:00:00-05:00",
    )
    recovered = staleness_between(
        [late],
        [fresh],
        as_of=datetime.fromisoformat(fresh.as_of or ""),
        max_age=timedelta(hours=12),
    )
    assert len(recovered) == 1
    text = staleness_what_changed(recovered[0])
    assert "an earlier error" not in text
    assert "2026-12-04T05:00:00-05:00" in text

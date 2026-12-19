"""Instant, daily, and weekly digests.

Every item carries a plain-English what-changed line taken from the diff.
The weekly digest is up to five government actions. Staleness is a notice,
not one of the five. Forecast lines are labeled as forecasts.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from typing import assert_never

from platform.alerts.changes import RecordChange, what_changed
from platform.alerts.events import classify, national_candidate
from platform.alerts.flags import production_flags
from platform.alerts.follows import Follow, FollowKind
from platform.alerts.forecasts import ForecastChange, ForecastChangeKind
from platform.alerts.match import change_matches
from platform.alerts.records import source_id_for
from platform.alerts.staleness import (
    SourceStatus,
    StalenessEvent,
    StalenessKind,
    is_stale,
    staleness_between,
    staleness_what_changed,
)

ADVICE = "Not legal or financial advice."
FORECAST_LABEL = "Forecast, not a fact."
TEXT_ORIGIN = "template"


class Cadence(StrEnum):
    INSTANT = "instant"
    DAILY = "daily"
    WEEKLY = "weekly"
    OFF = "off"


class ItemKind(StrEnum):
    RECORD = "record"
    FORECAST = "forecast"
    STALENESS = "staleness"


@dataclass(frozen=True, slots=True)
class AlertItem:
    item_id: str
    kind: ItemKind
    what_changed: str
    title: str
    source: str
    source_url: str
    as_of: str | None
    fact_status: str
    event_class: str
    rank: int
    why: str
    text_origin: str
    source_id: str | None
    follow_id: str | None

    def __post_init__(self) -> None:
        if not self.what_changed.strip():
            raise ValueError("an alert needs a what-changed line")
        if self.text_origin != TEXT_ORIGIN:
            raise ValueError("digest text is assembled from the record, not written fresh")


@dataclass(frozen=True, slots=True)
class Digest:
    subscriber_id: str
    cadence: Cadence
    title: str
    period_start: str
    period_end: str
    generated_at: str
    items: tuple[AlertItem, ...]
    notices: tuple[AlertItem, ...]
    advice: str = ADVICE


def weekly_title(count: int) -> str:
    if count == 0:
        return "No government actions in this digest"
    if count == 5:
        return "5 things your government did"
    noun = "thing" if count == 1 else "things"
    return f"{count} {noun} your government did"


def _why(follow: Follow) -> str:
    kind = follow.kind
    if kind is FollowKind.ADDRESS_RADIUS:
        radius = follow.radius_miles if follow.radius_miles is not None else 0
        return f"You follow a {radius:g} mile radius around a saved location."
    if kind is FollowKind.FORECAST:
        return "You follow this forecast."
    if kind is FollowKind.SOURCE:
        return "You follow records from this source."
    return f"You follow {follow.label}."


def _record_item(
    change: RecordChange,
    *,
    why: str,
    follow_id: str | None,
) -> AlertItem:
    record = change.current
    event = classify(record)
    return AlertItem(
        item_id=record.id,
        kind=ItemKind.RECORD,
        what_changed=what_changed(change),
        title=record.title,
        source=record.source,
        source_url=record.url,
        as_of=record.as_of,
        fact_status=event.fact_status.value,
        event_class=event.event_class.value,
        rank=event.rank,
        why=why,
        text_origin=TEXT_ORIGIN,
        source_id=source_id_for(record),
        follow_id=follow_id,
    )


def _include_follow_match(cadence: Cadence, follow: Follow, event_rank: int, routine: bool) -> bool:
    if follow.kind is FollowKind.COMPANY:
        return True
    if routine and follow.kind is not FollowKind.BILL and follow.kind is not FollowKind.DEADLINE:
        return False
    if follow.kind in {FollowKind.BILL, FollowKind.DEADLINE, FollowKind.SOURCE}:
        return True
    if cadence is Cadence.INSTANT:
        return event_rank >= 15
    if cadence is Cadence.DAILY:
        return event_rank >= 5
    if cadence is Cadence.WEEKLY:
        return event_rank >= 5
    if cadence is Cadence.OFF:
        return False
    assert_never(cadence)


def _sort_key(item: AlertItem) -> tuple[int, int, str]:
    followed = 0 if item.follow_id else 1
    return (followed, -item.rank, item.item_id)


def _forecast_item(change: ForecastChange, follow: Follow | None) -> AlertItem:
    kind = change.kind
    if kind is ForecastChangeKind.RESOLVED:
        event_class = "forecast_resolved"
        rank = 85
    elif kind is ForecastChangeKind.PROBABILITY:
        event_class = "forecast_probability"
        rank = 45
    elif kind is ForecastChangeKind.OPENED:
        event_class = "forecast_opened"
        rank = 20
    else:
        assert_never(kind)
    title = change.claim or change.prediction_id
    return AlertItem(
        item_id=change.prediction_id,
        kind=ItemKind.FORECAST,
        what_changed=change.what_changed,
        title=title,
        source="Forecast ledger",
        source_url=change.evidence_url or "",
        as_of=change.as_of,
        fact_status="forecast",
        event_class=event_class,
        rank=rank,
        why=FORECAST_LABEL if follow is None else f"{_why(follow)} {FORECAST_LABEL}",
        text_origin=TEXT_ORIGIN,
        source_id=None,
        follow_id=follow.follow_id if follow else None,
    )


def _notice(event: StalenessEvent) -> AlertItem:
    if event.kind is StalenessKind.STALE:
        event_class = "source_stale"
        title = f"{event.name} is late"
    elif event.kind is StalenessKind.RECOVERED:
        event_class = "source_recovered"
        title = f"{event.name} recovered"
    else:
        assert_never(event.kind)
    return AlertItem(
        item_id=f"staleness-{event.source_id}-{event.kind.value}",
        kind=ItemKind.STALENESS,
        what_changed=staleness_what_changed(event),
        title=title,
        source="Scraper status",
        source_url="status.html",
        as_of=event.as_of,
        fact_status="notice",
        event_class=event_class,
        rank=0,
        why="You follow records from this source.",
        text_origin=TEXT_ORIGIN,
        source_id=event.source_id,
        follow_id=None,
    )


_TRADE_SOURCES = frozenset({"house-ptr", "senate-efd"})
_ACTION_SOURCES = frozenset(
    {"congress-bills", "house-votes", "senate-votes", "federal-register"}
)


def _cares_about_source(follows: list[Follow], source_id: str) -> bool:
    if source_id in _TRADE_SOURCES or source_id not in _ACTION_SOURCES:
        return False
    for follow in follows:
        if follow.kind is FollowKind.SOURCE and follow.target_id == source_id:
            return True
        if follow.kind is FollowKind.BILL and source_id == "congress-bills":
            return True
        if follow.kind is FollowKind.COMPANY and source_id == "federal-register":
            return True
        if follow.kind in {
            FollowKind.TOPIC,
            FollowKind.AGENCY,
            FollowKind.OFFICIAL,
            FollowKind.COUNTY,
        }:
            return True
    return False


def _select_records(
    cadence: Cadence,
    follows: list[Follow],
    changes: list[RecordChange],
) -> list[AlertItem]:
    followed: list[AlertItem] = []
    seen: set[str] = set()
    for change in changes:
        event = classify(change.current)
        match = None
        for follow in follows:
            if follow.kind in {FollowKind.FORECAST, FollowKind.SOURCE}:
                continue
            if not change_matches(follow, change, event):
                continue
            if not _include_follow_match(cadence, follow, event.rank, event.routine):
                continue
            match = follow
            break
        if match is None:
            continue
        if change.current.id in seen:
            continue
        seen.add(change.current.id)
        followed.append(_record_item(change, why=_why(match), follow_id=match.follow_id))
    if cadence is not Cadence.WEEKLY:
        followed.sort(key=lambda item: (-item.rank, item.item_id))
        return followed[:20]
    national: list[AlertItem] = []
    for change in changes:
        event = classify(change.current)
        if change.current.id in seen or not national_candidate(event):
            continue
        national.append(_record_item(change, why="National record.", follow_id=None))
    combined = followed + national
    combined.sort(key=_sort_key)
    return combined[:5]


def _select_forecasts(
    follows: list[Follow],
    forecast_changes: list[ForecastChange],
) -> list[AlertItem]:
    watched = {
        follow.target_id: follow
        for follow in follows
        if follow.kind is FollowKind.FORECAST
    }
    if not watched:
        return []
    items: list[AlertItem] = []
    for change in forecast_changes:
        follow = watched.get(change.prediction_id)
        if follow is None or not change.what_changed:
            continue
        items.append(_forecast_item(change, follow))
    return items


def _hold_stale_sources(items: list[AlertItem], stale_ids: set[str]) -> list[AlertItem]:
    if not stale_ids:
        return items
    return [item for item in items if item.source_id not in stale_ids]


def build_digest(
    *,
    subscriber_id: str,
    cadence: Cadence,
    follows: list[Follow],
    changes: list[RecordChange],
    statuses_before: list[SourceStatus] | None = None,
    statuses_after: list[SourceStatus] | None = None,
    forecast_changes: list[ForecastChange] | None = None,
    period_start: str,
    period_end: str,
    generated_at: str,
    as_of: datetime,
    max_age_hours: int = 12,
    publish_forecasts: bool | None = None,
) -> Digest:
    if cadence is Cadence.OFF:
        return Digest(
            subscriber_id=subscriber_id,
            cadence=cadence,
            title="No digest",
            period_start=period_start,
            period_end=period_end,
            generated_at=generated_at,
            items=(),
            notices=(),
        )
    notices: list[AlertItem] = []
    stale_ids: set[str] = set()
    if statuses_after is not None:
        events = staleness_between(
            statuses_before,
            statuses_after,
            as_of=as_of,
            max_age=timedelta(hours=max_age_hours),
        )
        for event in events:
            if not _cares_about_source(follows, event.source_id):
                continue
            notices.append(_notice(event))
            if event.kind is StalenessKind.STALE:
                stale_ids.add(event.source_id)
        if statuses_before is None:
            for status in statuses_after:
                if is_stale(status, as_of=as_of, max_age=timedelta(hours=max_age_hours)):
                    stale_ids.add(status.source_id)
    records = _hold_stale_sources(_select_records(cadence, follows, changes), stale_ids)
    if publish_forecasts is None:
        publish_forecasts = production_flags().forecast_alerts
    forecasts = (
        _select_forecasts(follows, forecast_changes or []) if publish_forecasts else []
    )
    items = records + forecasts
    if cadence is Cadence.WEEKLY:
        government = [item for item in items if item.kind is ItemKind.RECORD]
        title = weekly_title(len(government))
    elif cadence is Cadence.DAILY:
        title = "Daily digest"
    elif cadence is Cadence.INSTANT:
        title = "Instant alerts"
    else:
        assert_never(cadence)
    return Digest(
        subscriber_id=subscriber_id,
        cadence=cadence,
        title=title,
        period_start=period_start,
        period_end=period_end,
        generated_at=generated_at,
        items=tuple(items),
        notices=tuple(notices),
    )

"""Staleness alarms for scraper status.

A source with an error, or a last run older than the allowed age, is stale.
Content alerts from a stale source are held. A later clean run is a recovery.
A run that collected zero records and reported no error is not stale.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from typing import Any, assert_never


class StalenessKind(StrEnum):
    STALE = "stale"
    RECOVERED = "recovered"


@dataclass(frozen=True, slots=True)
class SourceStatus:
    source_id: str
    name: str
    last_run: str | None
    records: int
    errors: tuple[str, ...]
    as_of: str | None


@dataclass(frozen=True, slots=True)
class StalenessEvent:
    kind: StalenessKind
    source_id: str
    name: str
    records: int
    errors: tuple[str, ...]
    previous_records: int | None
    previous_errors: tuple[str, ...]
    previous_last_run: str | None
    last_run: str | None
    as_of: str | None


def status_from_item(item: dict[str, Any], *, as_of: str | None) -> SourceStatus:
    source_id = item.get("id")
    name = item.get("name")
    records = item.get("records")
    errors = item.get("errors")
    if not isinstance(source_id, str) or not source_id.strip():
        raise ValueError("status item is missing id")
    if not isinstance(name, str) or not name.strip():
        raise ValueError("status item is missing name")
    if isinstance(records, bool) or not isinstance(records, int):
        raise ValueError("status records must be an integer")
    if not isinstance(errors, list) or not all(isinstance(error, str) for error in errors):
        raise ValueError("status errors must be a list of strings")
    last_run = item.get("lastRun")
    if last_run is not None and not isinstance(last_run, str):
        raise ValueError("status lastRun must be a string or null")
    return SourceStatus(
        source_id=source_id.strip(),
        name=name.strip(),
        last_run=last_run,
        records=records,
        errors=tuple(errors),
        as_of=as_of,
    )


def statuses_from_feed(payload: dict[str, Any]) -> list[SourceStatus]:
    updated = payload.get("updated")
    as_of = updated if isinstance(updated, str) else None
    items = payload.get("items")
    if not isinstance(items, list):
        raise ValueError("status feed is missing an items array")
    return [
        status_from_item(item, as_of=as_of)
        for item in items
        if isinstance(item, dict)
    ]


def _parse_time(value: str | None) -> datetime | None:
    if not value:
        return None
    text = value.replace("Z", "+00:00")
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        return None


def is_stale(
    status: SourceStatus,
    *,
    as_of: datetime,
    max_age: timedelta,
) -> bool:
    if status.errors:
        return True
    last_run = _parse_time(status.last_run)
    if last_run is None:
        return True
    if last_run.tzinfo is None or as_of.tzinfo is None:
        raise ValueError("staleness times must include a timezone")
    return as_of - last_run > max_age


def staleness_what_changed(event: StalenessEvent) -> str:
    if event.kind is StalenessKind.RECOVERED:
        if event.previous_errors:
            reported = "; ".join(event.previous_errors)
            earlier = f'reported "{reported}"'
        else:
            when = event.previous_last_run or "an unknown time"
            earlier = f"last finished at {when}"
        return (
            f"{event.source_id} recovered. The previous run collected "
            f"{event.previous_records} records and {earlier}. "
            f"This run collected {event.records} records and reported no errors."
        )
    if event.kind is StalenessKind.STALE:
        if event.errors:
            reported = "; ".join(event.errors)
            return (
                f"{event.source_id} is stale. The latest run collected {event.records} "
                f'records and reported "{reported}".'
            )
        finished = event.last_run or "an unknown time"
        return (
            f"{event.source_id} is stale. It last finished at {finished}, "
            "which is outside the allowed window."
        )
    assert_never(event.kind)


def staleness_between(
    before: list[SourceStatus] | None,
    after: list[SourceStatus],
    *,
    as_of: datetime,
    max_age: timedelta,
) -> list[StalenessEvent]:
    previous = {status.source_id: status for status in before or []}
    events: list[StalenessEvent] = []
    for status in after:
        stale = is_stale(status, as_of=as_of, max_age=max_age)
        prior = previous.get(status.source_id)
        prior_stale = False
        if prior is not None:
            prior_as_of = _parse_time(prior.as_of) or _parse_time(prior.last_run) or as_of
            prior_stale = is_stale(prior, as_of=prior_as_of, max_age=max_age)
        if stale and not prior_stale:
            events.append(
                StalenessEvent(
                    kind=StalenessKind.STALE,
                    source_id=status.source_id,
                    name=status.name,
                    records=status.records,
                    errors=status.errors,
                    previous_records=prior.records if prior else None,
                    previous_errors=prior.errors if prior else (),
                    previous_last_run=prior.last_run if prior else None,
                    last_run=status.last_run,
                    as_of=status.as_of,
                )
            )
            continue
        if prior is not None and prior_stale and not stale:
            events.append(
                StalenessEvent(
                    kind=StalenessKind.RECOVERED,
                    source_id=status.source_id,
                    name=status.name,
                    records=status.records,
                    errors=(),
                    previous_records=prior.records,
                    previous_errors=prior.errors,
                    previous_last_run=prior.last_run,
                    last_run=status.last_run,
                    as_of=status.as_of,
                )
            )
    return events

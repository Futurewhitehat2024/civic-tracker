"""Diff two feeds and describe each change in plain English.

The sentence quotes the official fields that changed. It does not rewrite them.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import assert_never

from platform.alerts.records import GovernmentRecord


class ChangeKind(StrEnum):
    ADDED = "added"
    UPDATED = "updated"
    REMOVED = "removed"


@dataclass(frozen=True, slots=True)
class RecordChange:
    kind: ChangeKind
    record: GovernmentRecord
    previous: GovernmentRecord | None

    @property
    def current(self) -> GovernmentRecord:
        if self.kind is ChangeKind.REMOVED:
            if self.previous is None:
                raise ValueError("a removal has no previous record")
            return self.previous
        return self.record


def diff_records(
    before: list[GovernmentRecord],
    after: list[GovernmentRecord],
) -> list[RecordChange]:
    previous_by_id = {record.id: record for record in before}
    seen: set[str] = set()
    changes: list[RecordChange] = []
    for record in after:
        seen.add(record.id)
        previous = previous_by_id.get(record.id)
        if previous is None:
            changes.append(RecordChange(ChangeKind.ADDED, record, None))
            continue
        if _materially_changed(previous, record):
            changes.append(RecordChange(ChangeKind.UPDATED, record, previous))
    for record in before:
        if record.id not in seen:
            changes.append(RecordChange(ChangeKind.REMOVED, record, record))
    return changes


def _materially_changed(previous: GovernmentRecord, record: GovernmentRecord) -> bool:
    return (
        previous.title != record.title
        or previous.summary != record.summary
        or previous.date != record.date
        or previous.url != record.url
        or previous.identifier != record.identifier
        or previous.document_type != record.document_type
    )


def _label(record: GovernmentRecord) -> str:
    return record.identifier or record.id


def _quoted(value: str | None) -> str:
    return value if value else "none published"


def _without_summary(record: GovernmentRecord) -> str:
    if record.document_type:
        return f"{record.document_type}: {record.title}"
    return record.title


def _arrival(record: GovernmentRecord, *, added: bool) -> str:
    label = _label(record)
    if record.summary:
        if added:
            return f"{label} was added to the feed. Latest official action: {record.summary}"
        return (
            f"{label} was removed from the feed. "
            f'The last official action on file was "{record.summary}".'
        )
    described = _without_summary(record)
    if added:
        return f"{label} was added to the feed. {described}"
    return f"{label} was removed from the feed. The last record on file was {described}."


def what_changed(change: RecordChange) -> str:
    if change.kind is ChangeKind.ADDED:
        return _arrival(change.record, added=True)
    if change.kind is ChangeKind.REMOVED:
        return _arrival(change.previous or change.record, added=False)
    if change.kind is ChangeKind.UPDATED:
        previous = change.previous
        if previous is None:
            raise ValueError("an update is missing the previous record")
        parts: list[str] = []
        if previous.summary != change.record.summary:
            before = previous.summary or _without_summary(previous)
            after = change.record.summary or _without_summary(change.record)
            parts.append(
                "the official action changed from "
                f'"{before}" to "{after}"'
            )
        if previous.title != change.record.title:
            parts.append(
                f'the title changed from "{previous.title}" to "{change.record.title}"'
            )
        if previous.date != change.record.date:
            parts.append(
                f"the action date changed from {previous.date} to {change.record.date}"
            )
        if previous.url != change.record.url:
            parts.append(
                f'the official link changed from "{previous.url}" to "{change.record.url}"'
            )
        if previous.identifier != change.record.identifier:
            parts.append(
                "the identifier changed from "
                f'"{_quoted(previous.identifier)}" to "{_quoted(change.record.identifier)}"'
            )
        if previous.document_type != change.record.document_type:
            parts.append(
                "the document type changed from "
                f'"{_quoted(previous.document_type)}" to "{_quoted(change.record.document_type)}"'
            )
        if not parts:
            parts.append(f"the title remains {change.record.title}")
        return f"{_label(change.record)}: " + "; ".join(parts) + "."
    assert_never(change.kind)

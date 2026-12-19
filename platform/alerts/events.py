"""Which official changes are worth a briefing.

Routine airworthiness directives, airspace edits, and penalty-inflation
notices stay out of the national digest unless someone follows that company.
Referrals stay out of the national "5 things" list. A person who follows that
exact bill still hears about them.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import assert_never

from platform.alerts.records import GovernmentRecord


class EventClass(StrEnum):
    BECAME_LAW = "became_law"
    VETO = "veto"
    EXECUTIVE_ORDER = "executive_order"
    CHAMBER_PASSAGE = "chamber_passage"
    CONFIRMATION = "confirmation"
    PRESIDENTIAL_ACTION = "presidential_action"
    CLOTURE = "cloture"
    FINAL_RULE = "final_rule"
    PROPOSED_RULE = "proposed_rule"
    VOTE_REJECTED = "vote_rejected"
    CALENDAR = "calendar"
    CHAMBER_MESSAGE = "chamber_message"
    REFERRAL = "referral"
    PROCEDURAL_VOTE = "procedural_vote"
    OTHER = "other"


class FactStatus(StrEnum):
    DONE = "done"
    PROPOSED = "proposed"
    PROCEDURAL = "procedural"


@dataclass(frozen=True, slots=True)
class ClassifiedEvent:
    event_class: EventClass
    fact_status: FactStatus
    rank: int
    routine: bool


_PRESIDENTIAL = frozenset(
    {"Presidential Notice", "Proclamation", "Memorandum", "Determination"}
)


def is_routine(record: GovernmentRecord) -> bool:
    title = record.title.casefold()
    if title.startswith("airworthiness directives"):
        return True
    if "airspace" in title and "class " in title:
        return True
    if "inflation" in title and "civil money penalt" in title:
        return True
    return False


def _blob(record: GovernmentRecord) -> str:
    return f"{record.title}\n{record.summary or ''}".casefold()


def classify(record: GovernmentRecord) -> ClassifiedEvent:
    title = record.title.strip()
    summary = (record.summary or "").strip()
    blob = _blob(record)
    title_key = title.casefold()
    summary_key = summary.casefold()
    routine = is_routine(record)

    if "became public law" in blob:
        return ClassifiedEvent(EventClass.BECAME_LAW, FactStatus.DONE, 100, False)
    if "veto message" in blob or summary_key.startswith("vetoed"):
        return ClassifiedEvent(EventClass.VETO, FactStatus.DONE, 95, False)
    if record.kind == "executive_order" or record.document_type == "Executive Order":
        return ClassifiedEvent(EventClass.EXECUTIVE_ORDER, FactStatus.DONE, 90, False)
    if title_key.startswith("on ordering the previous question") or "motion to table" in title_key:
        return ClassifiedEvent(EventClass.PROCEDURAL_VOTE, FactStatus.PROCEDURAL, 10, True)
    if "providing for consideration" in title_key:
        return ClassifiedEvent(EventClass.PROCEDURAL_VOTE, FactStatus.PROCEDURAL, 10, True)
    if "cloture" in blob and (
        "not invoked" in blob or "rejected" in blob or summary_key.startswith("failed")
    ):
        return ClassifiedEvent(EventClass.VOTE_REJECTED, FactStatus.DONE, 35, False)
    if "cloture" in blob:
        return ClassifiedEvent(EventClass.CLOTURE, FactStatus.PROCEDURAL, 40, False)
    if title_key.startswith("confirmation") or "nomination confirmed" in blob:
        return ClassifiedEvent(EventClass.CONFIRMATION, FactStatus.DONE, 75, False)
    if (
        title_key.startswith("on passage")
        or title_key.startswith("on motion to suspend the rules and pass")
        or title_key.startswith("on agreeing to the resolution")
        or summary_key.startswith("passed")
        or "bill passed" in summary_key
        or "joint resolution passed" in blob
        or "\npassed " in f"\n{summary_key}"
        or " and passed " in summary_key
    ):
        return ClassifiedEvent(EventClass.CHAMBER_PASSAGE, FactStatus.DONE, 80, False)
    if "rejected" in blob or summary_key.startswith("failed"):
        return ClassifiedEvent(EventClass.VOTE_REJECTED, FactStatus.DONE, 35, False)
    if record.document_type in _PRESIDENTIAL:
        return ClassifiedEvent(EventClass.PRESIDENTIAL_ACTION, FactStatus.DONE, 70, False)
    if record.document_type == "Proposed Rule":
        return ClassifiedEvent(EventClass.PROPOSED_RULE, FactStatus.PROPOSED, 30, routine)
    if record.document_type == "Rule":
        rank = 5 if routine else 55
        return ClassifiedEvent(EventClass.FINAL_RULE, FactStatus.DONE, rank, routine)
    if summary_key.startswith("referred") or "read twice and referred" in summary_key:
        return ClassifiedEvent(EventClass.REFERRAL, FactStatus.PROCEDURAL, 5, True)
    if "message on senate action" in summary_key or "message on house action" in summary_key:
        return ClassifiedEvent(EventClass.CHAMBER_MESSAGE, FactStatus.PROCEDURAL, 20, False)
    if "placed on" in summary_key and "calendar" in summary_key:
        return ClassifiedEvent(EventClass.CALENDAR, FactStatus.PROCEDURAL, 15, False)
    if "read the first time" in summary_key:
        return ClassifiedEvent(EventClass.CALENDAR, FactStatus.PROCEDURAL, 15, False)
    return ClassifiedEvent(EventClass.OTHER, FactStatus.PROCEDURAL, 0, False)


def national_candidate(event: ClassifiedEvent) -> bool:
    """True when a change can fill the weekly national list."""
    if event.routine:
        return False
    return event.rank >= 40


def rank_of(event_class: EventClass) -> int:
    match event_class:
        case EventClass.BECAME_LAW:
            return 100
        case EventClass.VETO:
            return 95
        case EventClass.EXECUTIVE_ORDER:
            return 90
        case EventClass.CHAMBER_PASSAGE:
            return 80
        case EventClass.CONFIRMATION:
            return 75
        case EventClass.PRESIDENTIAL_ACTION:
            return 70
        case EventClass.FINAL_RULE:
            return 55
        case EventClass.CLOTURE:
            return 40
        case EventClass.VOTE_REJECTED:
            return 35
        case EventClass.PROPOSED_RULE:
            return 30
        case EventClass.CHAMBER_MESSAGE:
            return 20
        case EventClass.CALENDAR:
            return 15
        case EventClass.PROCEDURAL_VOTE:
            return 10
        case EventClass.REFERRAL:
            return 5
        case EventClass.OTHER:
            return 0
        case _ as unreachable:
            assert_never(unreachable)

"""Signed-in archive. Private individuals and individual donors are not indexed."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Literal

from platform.entitlements.catalog import DISCLAIMER
from platform.entitlements.local import LocalEntitlements
from platform.errors import ValidationError
from platform.jsonstore import load_json, save_json
from platform.paths import assert_outside_repo, resolved_store

SubjectKind = Literal["official", "candidate", "institution", "aggregate"]
RecordKind = Literal["record", "stated_plan"]
Level = Literal["record", "aggregate"]
_SUBJECTS = frozenset({"official", "candidate", "institution", "aggregate"})
_ADVICE = frozenset({"investing", "legal"})


@dataclass(frozen=True)
class ArchiveRecord:
    id: str
    dataset: str
    county: str | None
    record_date: date
    title: str
    body: str
    source: str
    source_url: str
    as_of: str
    kind: RecordKind
    subject_kind: SubjectKind
    person_name: str | None = None
    ai_written: bool = False
    disclaimer: str | None = None
    level: Level = "record"


@dataclass(frozen=True)
class SearchHit:
    id: str
    dataset: str
    title: str
    source: str
    source_url: str
    as_of: str
    kind: str
    subject_kind: str
    ai_written: bool
    disclaimer: str | None
    person_name: str | None


class LocalArchive:
    def __init__(self, root: Path, entitlements: LocalEntitlements) -> None:
        self._path = resolved_store(root) / "archive.json"
        self._entitlements = entitlements

    def index(self, records: list[ArchiveRecord]) -> None:
        store = self._load()
        for record in records:
            _validate(record)
            store["records"][record.id] = _dump(record)
        self._save(store)

    def search(
        self,
        account_id: str,
        query: str,
        *,
        today: date,
    ) -> list[SearchHit]:
        terms = [part.casefold() for part in query.split() if part]
        if not terms:
            return []
        hits: list[SearchHit] = []
        for raw in self._load()["records"].values():
            record = _load_record(raw)
            haystack = f"{record.title}\n{record.body}".casefold()
            if record.subject_kind in {"official", "candidate"} and record.person_name:
                haystack = f"{haystack}\n{record.person_name.casefold()}"
            if not all(term in haystack for term in terms):
                continue
            person_query = _query_names_a_person(query)
            public_subject = record.subject_kind in {"official", "candidate"}
            if person_query and not public_subject:
                continue
            if not self._entitlements.allows(
                account_id,
                dataset=record.dataset,
                county=record.county,
                record_date=record.record_date,
                today=today,
            ):
                continue
            hits.append(
                SearchHit(
                    id=record.id,
                    dataset=record.dataset,
                    title=record.title,
                    source=record.source,
                    source_url=record.source_url,
                    as_of=record.as_of,
                    kind=record.kind,
                    subject_kind=record.subject_kind,
                    ai_written=record.ai_written,
                    disclaimer=record.disclaimer,
                    person_name=record.person_name
                    if record.subject_kind in {"official", "candidate"}
                    else None,
                )
            )
        return hits

    def records_for(self, account_id: str, dataset: str, *, today: date) -> list[ArchiveRecord]:
        rows = []
        for raw in self._load()["records"].values():
            record = _load_record(raw)
            if record.dataset != dataset:
                continue
            if self._entitlements.allows(
                account_id,
                dataset=record.dataset,
                county=record.county,
                record_date=record.record_date,
                today=today,
            ):
                rows.append(record)
        return rows

    def _load(self) -> dict:
        assert_outside_repo(self._path)
        loaded = load_json(self._path, {"version": 1, "records": {}})
        loaded.setdefault("records", {})
        return loaded

    def _save(self, store: dict) -> None:
        assert_outside_repo(self._path)
        save_json(self._path, store)


def _validate(record: ArchiveRecord) -> None:
    if record.dataset in {"fec_donors", "fec_individuals", "pacer"}:
        raise ValidationError("that dataset is not available")
    if not record.source.strip() or not record.source_url.strip() or not record.as_of.strip():
        raise ValidationError("a record needs a source, a link, and an as-of time")
    if record.subject_kind not in _SUBJECTS:
        raise ValidationError("that subject is not available")
    if record.person_name and record.subject_kind not in {"official", "candidate"}:
        raise ValidationError("people search is limited to officials and candidates")
    if record.subject_kind == "aggregate" and (record.person_name or record.level != "aggregate"):
        raise ValidationError("aggregate rows cannot name a person")
    if record.dataset == "fec_aggregates" and (
        record.level != "aggregate" or record.person_name or record.subject_kind != "aggregate"
    ):
        raise ValidationError("donor data is aggregate totals only")
    if record.dataset == "fec_aggregates" and not _aggregate_text(record):
        raise ValidationError("donor data is aggregate totals only")
    if record.subject_kind == "institution" and (
        _contains_person_name(record.title) or _contains_person_name(record.body)
    ):
        raise ValidationError("people search is limited to officials and candidates")
    if record.dataset == "fec_aggregates" and not _aggregate_words_only(record):
        raise ValidationError("donor data is aggregate totals only")
    if record.dataset == "permits" and (record.level != "aggregate" or record.person_name):
        raise ValidationError("permit rows are aggregate only")
    if record.dataset in _ADVICE and record.disclaimer != DISCLAIMER:
        raise ValidationError("finance and law records need the advice line")
    if record.kind not in {"record", "stated_plan"}:
        raise ValidationError("a record kind is record or stated_plan")


_CIVIC_WORDS = frozenset(
    {
        "united",
        "states",
        "white",
        "house",
        "supreme",
        "court",
        "new",
        "york",
        "federal",
        "register",
        "north",
        "south",
        "east",
        "west",
        "county",
        "city",
        "state",
        "department",
        "office",
        "committee",
        "congress",
        "senate",
        "los",
        "angeles",
        "rhode",
        "island",
        "the",
        "and",
        "for",
        "was",
        "were",
        "with",
        "from",
        "that",
        "this",
        "notice",
        "filing",
        "budget",
        "statement",
        "bridge",
        "appropriation",
        "official",
        "published",
        "approved",
        "committee",
    }
)


def _clean_word(part: str) -> str:
    return part.strip(".,;:")


def _capitalized_name(part: str) -> bool:
    cleaned = _clean_word(part).casefold()
    return len(cleaned) >= 3 and cleaned.isalpha() and cleaned not in _CIVIC_WORDS


def _query_word(part: str) -> bool:
    cleaned = _clean_word(part).casefold()
    return len(cleaned) >= 2 and cleaned.isalpha() and cleaned not in _CIVIC_WORDS


def _contains_person_name(text: str) -> bool:
    parts = [part for part in text.split() if part]
    pairs = zip(parts, parts[1:])
    return any(_capitalized_name(left) and _capitalized_name(right) for left, right in pairs)


def _query_names_a_person(query: str) -> bool:
    parts = [part for part in query.split() if part]
    return len(parts) >= 2 and all(_query_word(part) for part in parts)


_AGGREGATE_WORDS = frozenset(
    {
        "aggregate",
        "total",
        "receipts",
        "cycle",
        "were",
        "the",
        "and",
        "for",
        "amount",
        "dollars",
        "committee",
        "contributions",
    }
)


def _aggregate_words_only(record: ArchiveRecord) -> bool:
    text = f"{record.title} {record.body}"
    for part in text.split():
        cleaned = _clean_word(part).casefold()
        if cleaned.isdigit():
            continue
        if cleaned not in _AGGREGATE_WORDS:
            return False
    return True


def _aggregate_text(record: ArchiveRecord) -> bool:
    text = f"{record.title} {record.body}".casefold()
    return "aggregate" in text or "total" in text


def _dump(record: ArchiveRecord) -> dict:
    return {
        "id": record.id,
        "dataset": record.dataset,
        "county": record.county,
        "record_date": record.record_date.isoformat(),
        "title": record.title,
        "body": record.body,
        "source": record.source,
        "source_url": record.source_url,
        "as_of": record.as_of,
        "kind": record.kind,
        "subject_kind": record.subject_kind,
        "person_name": record.person_name,
        "ai_written": record.ai_written,
        "disclaimer": record.disclaimer,
        "level": record.level,
    }


def _load_record(raw: dict) -> ArchiveRecord:
    return ArchiveRecord(
        id=raw["id"],
        dataset=raw["dataset"],
        county=raw["county"],
        record_date=date.fromisoformat(raw["record_date"]),
        title=raw["title"],
        body=raw["body"],
        source=raw["source"],
        source_url=raw["source_url"],
        as_of=raw["as_of"],
        kind=raw["kind"],
        subject_kind=raw["subject_kind"],
        person_name=raw["person_name"],
        ai_written=raw["ai_written"],
        disclaimer=raw["disclaimer"],
        level=raw["level"],
    )

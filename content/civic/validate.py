"""Validate civic records before they are copied into the static site."""

import re
from datetime import date
from urllib.parse import urlsplit

IMPACT_TAGS = frozenset(
    {
        "taxes",
        "insurance",
        "real_estate",
        "lending",
        "small_business",
        "rights",
    }
)
CHAMBERS = frozenset({"house", "senate"})
BILL_ID = re.compile(r"^(us|fl)-(\d+)-([a-z0-9]+)$")
BILL_FIELDS = frozenset(
    {
        "id",
        "citation",
        "title",
        "plain_summary",
        "who_affected",
        "what_changes",
        "fiscal",
        "impact_tags",
        "status_timeline",
        "votes",
        "sponsors",
        "sources",
    }
)


class CivicRecordError(ValueError):
    """A civic record is missing a source or does not match the schema."""


def validate_bill(item: dict) -> dict:
    if not isinstance(item, dict):
        raise CivicRecordError("bill must be an object")
    unknown = set(item) - BILL_FIELDS
    if unknown:
        names = ", ".join(sorted(unknown))
        raise CivicRecordError(f"unknown bill field {names}")
    bill_id = _text(item.get("id"), "id")
    match = BILL_ID.fullmatch(bill_id)
    if match is None:
        raise CivicRecordError("id must look like us-119-hr8552 or fl-2026-sb100")
    jurisdiction, session, number = match.group(1), match.group(2), match.group(3)
    citation = item.get("citation")
    if citation is not None:
        citation = _text(citation, "citation")
    title = _sourced(item.get("title"), "title")
    summary = _sourced(item.get("plain_summary"), "plain_summary")
    fiscal = item.get("fiscal")
    if fiscal is not None:
        fiscal = _fiscal(fiscal)
    tags = _tags(item.get("impact_tags"))
    return {
        "id": bill_id,
        "jurisdiction": jurisdiction,
        "session": session,
        "number": number,
        "citation": citation,
        "title": title,
        "plain_summary": summary,
        "who_affected": _claims(item.get("who_affected"), "who_affected"),
        "what_changes": _claims(item.get("what_changes"), "what_changes"),
        "fiscal": fiscal,
        "impact_tags": tags,
        "status_timeline": _events(item.get("status_timeline")),
        "votes": _votes(item.get("votes")),
        "sponsors": _sponsors(item.get("sponsors")),
        "sources": _sources(item.get("sources")),
    }


def _sourced(value: object, field: str) -> dict:
    if not isinstance(value, dict):
        raise CivicRecordError(f"{field} needs text and source_url")
    _only(value, {"text", "source_url"}, field)
    text = _text(value.get("text"), field)
    _no_endorsement(text, field)
    return {"text": text, "source_url": _url(value.get("source_url"), field)}


def _no_endorsement(text: str, field: str) -> None:
    lowered = text.lower()
    for phrase in ("we endorse", "we oppose"):
        if phrase in lowered:
            raise CivicRecordError(f"{field} must not endorse or oppose")


def _fiscal(value: object) -> dict:
    if not isinstance(value, dict):
        raise CivicRecordError("fiscal must be an object or null")
    allowed = {"amount_text", "source_url"}
    unknown = set(value) - allowed
    if unknown or set(value) != allowed:
        raise CivicRecordError("fiscal needs amount_text and source_url")
    return {
        "amount_text": _text(value.get("amount_text"), "fiscal.amount_text"),
        "source_url": _url(value.get("source_url"), "fiscal"),
    }


def _tags(value: object) -> list[str]:
    if not isinstance(value, list):
        raise CivicRecordError("impact_tags must be a list")
    tags: list[str] = []
    for tag in value:
        if tag not in IMPACT_TAGS:
            raise CivicRecordError(f"impact_tags value {tag!r} is not allowed")
        if tag not in tags:
            tags.append(tag)
    return sorted(tags)


def _claims(value: object, field: str) -> list[dict]:
    rows = _rows(value, field)
    if not rows:
        raise CivicRecordError(f"{field} needs at least one sourced statement")
    cleaned = []
    for row in rows:
        _only(row, {"text", "source_url"}, field)
        text = _text(row.get("text"), field)
        _no_endorsement(text, field)
        cleaned.append(
            {
                "text": text,
                "source_url": _url(row.get("source_url"), field),
            }
        )
    return cleaned


def _events(value: object) -> list[dict]:
    rows = _rows(value, "status_timeline")
    if not rows:
        raise CivicRecordError("status_timeline needs at least one event")
    cleaned = []
    for row in rows:
        _only(row, {"date", "event", "source_url"}, "status_timeline")
        cleaned.append(
            {
                "date": _day(row.get("date"), "status_timeline"),
                "event": _text(row.get("event"), "status_timeline"),
                "source_url": _url(row.get("source_url"), "status_timeline"),
            }
        )
    return cleaned


def _votes(value: object) -> list[dict]:
    rows = _rows(value, "votes")
    cleaned = []
    for row in rows:
        _only(row, {"date", "chamber", "result", "source_url"}, "votes")
        chamber = row.get("chamber")
        if chamber not in CHAMBERS:
            raise CivicRecordError("votes chamber must be house or senate")
        cleaned.append(
            {
                "date": _day(row.get("date"), "votes"),
                "chamber": chamber,
                "result": _text(row.get("result"), "votes"),
                "source_url": _url(row.get("source_url"), "votes"),
            }
        )
    return cleaned


def _sponsors(value: object) -> list[dict]:
    rows = _rows(value, "sponsors")
    cleaned = []
    for row in rows:
        _only(row, {"name", "source_url"}, "sponsors")
        cleaned.append(
            {
                "name": _text(row.get("name"), "sponsors"),
                "source_url": _url(row.get("source_url"), "sponsors"),
            }
        )
    return cleaned


def _sources(value: object) -> list[dict]:
    rows = _rows(value, "sources")
    if not rows:
        raise CivicRecordError("at least one source is required")
    cleaned = []
    for row in rows:
        _only(row, {"label", "url", "retrieved"}, "sources")
        cleaned.append(
            {
                "label": _text(row.get("label"), "sources"),
                "url": _url(row.get("url"), "sources"),
                "retrieved": _day(row.get("retrieved"), "sources"),
            }
        )
    return cleaned


def _rows(value: object, field: str) -> list[dict]:
    if not isinstance(value, list):
        raise CivicRecordError(f"{field} must be a list")
    rows = []
    for row in value:
        if not isinstance(row, dict):
            raise CivicRecordError(f"{field} entries must be objects")
        rows.append(row)
    return rows


def _only(row: dict, allowed: set[str], field: str) -> None:
    unknown = set(row) - allowed
    if unknown:
        names = ", ".join(sorted(unknown))
        raise CivicRecordError(f"{field} has unknown field {names}")


def _text(value: object, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise CivicRecordError(f"{field} is required")
    return value.strip()


def _day(value: object, field: str) -> str:
    if not isinstance(value, str) or len(value) != 10:
        raise CivicRecordError(f"{field} date must be YYYY-MM-DD")
    try:
        date.fromisoformat(value)
    except ValueError as exc:
        raise CivicRecordError(f"{field} date must be YYYY-MM-DD") from exc
    return value


def _url(value: object, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise CivicRecordError(f"{field} source_url is required")
    text = value.strip()
    parts = urlsplit(text)
    if parts.scheme not in {"http", "https"} or not parts.netloc:
        raise CivicRecordError(f"{field} source_url must be an http(s) URL")
    if parts.username or parts.password:
        raise CivicRecordError(f"{field} source_url must not include credentials")
    return text

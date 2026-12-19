"""Government records an alert can describe.

Congressional stock-trade filings are rejected. They are not part of GovWatcher.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


class TradeRecordRejected(ValueError):
    """A stock-trade filing was passed to the alert engine."""


class DonorRecordRejected(ValueError):
    """An individual donor record was passed to the alert engine."""


@dataclass(frozen=True, slots=True)
class GovernmentRecord:
    id: str
    kind: str
    title: str
    date: str
    url: str
    source: str
    summary: str | None
    identifier: str | None
    chamber: str | None
    document_type: str | None
    as_of: str | None
    latitude: float | None = None
    longitude: float | None = None

    def searchable_text(self) -> str:
        parts = (
            self.title,
            self.summary or "",
            self.identifier or "",
            self.source,
            self.document_type or "",
            self.chamber or "",
        )
        return " ".join(parts)


def _text(value: object) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError("expected a string or null")
    stripped = value.strip()
    return stripped or None


def _required(item: dict[str, Any], key: str) -> str:
    value = _text(item.get(key))
    if value is None:
        raise ValueError(f"record is missing {key}")
    return value


def _is_trade(item: dict[str, Any]) -> bool:
    kind = item.get("kind")
    if isinstance(kind, str) and kind.casefold() in {"trade", "ptr", "stock_trade"}:
        return True
    return "transactionType" in item and "member" in item


_DONOR_KEYS = {
    "contributorName",
    "contributor_name",
    "donorName",
    "donor_name",
    "individualName",
}
_DONOR_KINDS = {"donor", "contributor", "fec_donor", "individual_donor"}


def _is_individual_donor(item: dict[str, Any]) -> bool:
    kind = item.get("kind")
    if isinstance(kind, str) and kind.casefold() in _DONOR_KINDS:
        return True
    return any(key in item for key in _DONOR_KEYS)


def _coordinates(item: dict[str, Any]) -> tuple[float | None, float | None]:
    lat = item.get("latitude")
    lon = item.get("longitude")
    if lat is None and lon is None:
        return None, None
    if not isinstance(lat, (int, float)) or not isinstance(lon, (int, float)):
        return None, None
    if isinstance(lat, bool) or isinstance(lon, bool):
        return None, None
    return float(lat), float(lon)


def record_from_feed_item(item: dict[str, Any], *, as_of: str | None) -> GovernmentRecord:
    if _is_trade(item):
        raise TradeRecordRejected("Congressional stock-trade records are not alerted.")
    if _is_individual_donor(item):
        raise DonorRecordRejected("Individual donor records are not alerted.")
    latitude, longitude = _coordinates(item)
    return GovernmentRecord(
        id=_required(item, "id"),
        kind=_required(item, "kind"),
        title=_required(item, "title"),
        date=_required(item, "date"),
        url=_required(item, "url"),
        source=_required(item, "source"),
        summary=_text(item.get("summary")),
        identifier=_text(item.get("identifier")),
        chamber=_text(item.get("chamber")),
        document_type=_text(item.get("documentType")),
        as_of=as_of,
        latitude=latitude,
        longitude=longitude,
    )


def records_from_feed(payload: dict[str, Any]) -> list[GovernmentRecord]:
    updated = payload.get("updated")
    as_of = updated if isinstance(updated, str) else None
    items = payload.get("items")
    if not isinstance(items, list):
        raise ValueError("feed is missing an items array")
    records: list[GovernmentRecord] = []
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("feed item is not an object")
        records.append(record_from_feed_item(item, as_of=as_of))
    return records


def source_id_for(record: GovernmentRecord) -> str:
    """Scraper id that publishes this record, used for staleness."""
    if record.kind == "bill":
        return "congress-bills"
    if record.kind == "vote":
        if record.chamber == "senate":
            return "senate-votes"
        if record.chamber == "house":
            return "house-votes"
        return "votes"
    if record.kind in {"federal_register", "executive_order"}:
        return "federal-register"
    return record.kind

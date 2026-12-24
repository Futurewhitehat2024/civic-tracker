"""Validate and publish money and regulator records."""

import re
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import urlsplit

from scrapers.config import DATA_DIR
from scrapers.store import quarantine, upsert_items

_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_MONEY = re.compile(r"^-?\d+\.\d{2}$")
_RATE = re.compile(r"^-?\d+\.\d{1,3}$")
_YEAR = re.compile(r"^\d{4}$")
_NAICS = re.compile(r"^\d{2,6}$")

KINDS = frozenset(
    {
        "debt",
        "treasury-month",
        "reconciliation",
        "award",
        "grant",
        "agency",
        "naics",
        "rate",
    }
)
CHECKS = frozenset(
    {
        "debt-components",
        "month-identity",
        "year-to-date",
        "year-to-date-receipts",
        "year-to-date-deficit",
    }
)


def feed_path(ctx, name: str) -> Path:
    base = ctx.data_dir if getattr(ctx, "data_dir", None) is not None else DATA_DIR
    return Path(base) / name


def publish_records(
    ctx,
    source_id: str,
    items: list[dict],
    path: Path,
    *,
    date_key: str = "date",
    replace_prefix: str | None = None,
) -> tuple[int, list[str]]:
    good: list[dict] = []
    for item in items:
        try:
            good.append(validate_record(item))
        except ValueError as exc:
            record_id = str(item.get("id") or "record")
            quarantine(ctx.state_dir, source_id, record_id, item, str(exc))
    if good:
        upsert_items(
            path,
            good,
            updated=ctx.now,
            date_key=date_key,
            replace_prefix=replace_prefix,
        )
    errors: list[str] = []
    if len(good) != len(items):
        failed = len(items) - len(good)
        errors.append(f"{failed} {source_id} records failed validation and were quarantined.")
    return len(good), errors


def validate_record(item: dict) -> dict:
    kind = _required(item, "kind")
    if kind not in KINDS:
        raise ValueError(f"kind {kind!r} is not a money feed kind")
    record = {
        "id": _required(item, "id"),
        "kind": kind,
        "title": _required(item, "title"),
        "date": _date(item.get("date"), "date"),
        "url": _url(item.get("url")),
        "source": _required(item, "source"),
        "asOf": _date(item.get("asOf"), "asOf"),
    }
    summary = item.get("summary")
    if isinstance(summary, str) and summary.strip():
        record["summary"] = summary.strip()
    if kind == "debt":
        record["amount"] = _money(item.get("amount"), "amount")
        unit = _required(item, "unit")
        if unit != "USD":
            raise ValueError("debt unit must be USD")
        record["unit"] = unit
    elif kind == "treasury-month":
        record["fiscalYear"] = _year(item.get("fiscalYear"))
        record["receipts"] = _money(item.get("receipts"), "receipts")
        record["outlays"] = _money(item.get("outlays"), "outlays")
        record["deficit"] = _money(item.get("deficit"), "deficit")
    elif kind == "reconciliation":
        check = _required(item, "check")
        if check not in CHECKS:
            raise ValueError(f"check {check!r} is not a reconciliation check")
        matched = item.get("matched")
        if not isinstance(matched, bool):
            raise ValueError("matched must be true or false")
        record["check"] = check
        record["matched"] = matched
        record["expected"] = _money(item.get("expected"), "expected")
        record["actual"] = _money(item.get("actual"), "actual")
        record["difference"] = _money(item.get("difference"), "difference")
        if item.get("fiscalYear"):
            record["fiscalYear"] = _year(item.get("fiscalYear"))
    elif kind in {"award", "grant"}:
        record["company"] = _required(item, "company")
        record["agency"] = _required(item, "agency")
        record["amount"] = _money(item.get("amount"), "amount")
        record["unit"] = _usd(item)
        if item.get("naics"):
            record["naics"] = _naics(item.get("naics"))
        _copy_award_extras(item, record)
    elif kind == "agency":
        record["agency"] = _required(item, "agency")
        record["amount"] = _money(item.get("amount"), "amount")
        record["unit"] = _usd(item)
        _copy_award_extras(item, record)
    elif kind == "naics":
        record["naics"] = _naics(item.get("naics"))
        record["amount"] = _money(item.get("amount"), "amount")
        record["unit"] = _usd(item)
        _copy_award_extras(item, record)
    elif kind == "rate":
        record["amount"] = _rate(item.get("amount"))
        unit = _required(item, "unit")
        if unit != "percent":
            raise ValueError("rate unit must be percent")
        record["unit"] = unit
    else:
        raise ValueError(f"kind {kind!r} is not a money feed kind")
    return record


def _copy_award_extras(item: dict, record: dict) -> None:
    for field in ("place", "recipientUei", "samUrl", "samExclusion", "startDate"):
        value = item.get(field)
        if isinstance(value, str) and value.strip():
            record[field] = value.strip()


def _required(item: dict, field: str) -> str:
    value = item.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} is required")
    return value.strip()


def _date(value: object, field: str) -> str:
    if not isinstance(value, str) or not _DATE.match(value):
        raise ValueError(f"{field} must be YYYY-MM-DD")
    return value


def _year(value: object) -> str:
    if not isinstance(value, str) or not _YEAR.match(value):
        raise ValueError("fiscalYear must be a four-digit year")
    return value


def _money(value: object, field: str) -> str:
    if not isinstance(value, str) or not _MONEY.match(value):
        raise ValueError(f"{field} must be a dollar amount with cents")
    try:
        Decimal(value)
    except InvalidOperation as exc:
        raise ValueError(f"{field} must be a dollar amount with cents") from exc
    return value


def _rate(value: object) -> str:
    if not isinstance(value, str) or not _RATE.match(value):
        raise ValueError("amount must be a percent with 1 to 3 decimal places")
    return value


def _usd(item: dict) -> str:
    unit = _required(item, "unit")
    if unit != "USD":
        raise ValueError("unit must be USD")
    return unit


def _naics(value: object) -> str:
    if not isinstance(value, str) or not _NAICS.match(value):
        raise ValueError("naics must be a 2 to 6 digit code")
    return value


def _url(value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("url is required")
    parts = urlsplit(value.strip())
    if parts.scheme not in {"http", "https"} or not parts.netloc:
        raise ValueError("url must be an http or https link")
    return value.strip()

"""Treasury Fiscal Data: debt to the penny and the Monthly Treasury Statement.

No API key. Reconciliation compares Treasury's published total with the sum of
the components on the same response. A match is that identity, not a forecast.
"""

import logging
import re
from decimal import Decimal, InvalidOperation

from scrapers.context import Outcome, RunContext
from scrapers.flags import flag_enabled
from scrapers.http_client import HttpError
from scrapers.records import feed_path, publish_records

log = logging.getLogger(__name__)

SOURCE_ID = "treasury"
SOURCE_NAME = "Treasury Fiscal Data"
DEBT_URL = (
    "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/"
    "v2/accounting/od/debt_to_penny"
)
MTS_URL = (
    "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/"
    "v1/accounting/mts/mts_table_1"
)
DEBT_PAGE = "https://fiscaldata.treasury.gov/datasets/debt-to-the-penny/debt-to-the-penny"
MTS_PAGE = (
    "https://fiscaldata.treasury.gov/datasets/monthly-treasury-statement/"
    "summary-of-receipts-outlays-and-the-deficit-surplus-of-the-u-s-government"
)
SOURCE_LABEL = "Treasury Fiscal Data"
FLAG = "money.spending"
TOLERANCE = Decimal("1.00")
TWOPLACES = Decimal("0.01")
_YEAR = re.compile(r"(\d{4})")


def run_treasury(ctx: RunContext) -> Outcome:
    if not flag_enabled(FLAG):
        log.info("treasury skipped because %s is off", FLAG)
        return Outcome(records=0, errors=[], checked=True)
    outcome = Outcome(checked=False)
    try:
        debt_payload = ctx.client.get_json(
            DEBT_URL,
            params={"sort": "-record_date", "page[number]": "1", "page[size]": "1"},
        )
        probe = ctx.client.get_json(
            MTS_URL,
            params={"sort": "-record_date", "page[number]": "1", "page[size]": "1"},
        )
        record_date = _latest_row(probe, "Monthly Treasury Statement")["record_date"]
        if not isinstance(record_date, str) or not record_date:
            raise ValueError("Monthly Treasury Statement row has no record date")
        mts_payload = ctx.client.get_json(
            MTS_URL,
            params={
                "filter": f"record_date:eq:{record_date}",
                "page[size]": "100",
                "sort": "src_line_nbr",
            },
        )
        items = build_treasury_items(debt_payload, mts_payload)
    except (HttpError, ValueError) as exc:
        outcome.errors.append(str(exc))
        return outcome
    accepted, problems = publish_records(
        ctx,
        SOURCE_ID,
        items,
        feed_path(ctx, "spending.json"),
        replace_prefix="treasury-",
    )
    outcome.records = accepted
    outcome.errors.extend(problems)
    outcome.checked = True
    log.info("treasury published %s records", accepted)
    return outcome


def build_treasury_items(debt_payload: dict, mts_payload: dict) -> list[dict]:
    debt = _latest_row(debt_payload, "Debt to the Penny")
    items = _debt_items(debt)
    items.extend(_mts_items(_rows(mts_payload, "Monthly Treasury Statement")))
    return items


def _debt_items(row: dict) -> list[dict]:
    as_of = _record_date(row, "Debt to the Penny")
    public = _amount(row.get("debt_held_public_amt"), "debt held by the public")
    intra = _amount(row.get("intragov_hold_amt"), "intragovernmental holdings")
    total = _amount(row.get("tot_pub_debt_out_amt"), "total public debt outstanding")
    if public is None or intra is None or total is None:
        raise ValueError(f"Debt to the Penny row for {as_of} is missing an amount")
    parts = (
        ("1-public", "Debt held by the public", public),
        ("2-intragov", "Intragovernmental holdings", intra),
        ("3-total", "Total public debt outstanding", total),
    )
    items = [
        {
            "id": f"treasury-debt-{key}-{as_of}",
            "kind": "debt",
            "title": title,
            "date": as_of,
            "amount": _text(amount),
            "unit": "USD",
            "url": DEBT_PAGE,
            "source": SOURCE_LABEL,
            "asOf": as_of,
            "summary": "Debt to the Penny, published by Treasury Fiscal Data.",
        }
        for key, title, amount in parts
    ]
    items.append(
        _check(
            check_id=f"treasury-reconcile-debt-{as_of}",
            check="debt-components",
            title="Debt outstanding equals the two published components",
            as_of=as_of,
            actual=public + intra,
            expected=total,
            url=DEBT_PAGE,
            summary=(
                "Debt held by the public plus intragovernmental holdings, "
                "compared with total public debt outstanding on the same row."
            ),
        )
    )
    return items


def _mts_items(rows: list[dict]) -> list[dict]:
    dated = [row for row in rows if isinstance(row.get("record_date"), str)]
    if not dated:
        raise ValueError("Monthly Treasury Statement response did not include a statement date")
    latest = max(str(row["record_date"]) for row in dated)
    selected = [row for row in dated if row["record_date"] == latest]
    selected.sort(key=lambda row: _line(row))
    sections: list[dict] = []
    current: dict | None = None
    for row in selected:
        desc = _desc(row)
        amounts = _month_amounts(row)
        if row.get("record_type_cd") == "SL" and "year-to-date" in desc.lower():
            if current is None or amounts is None:
                raise ValueError(f"Year-to-date row {_line(row)} has no fiscal-year section")
            if current["ytd"] is not None:
                raise ValueError(f"Fiscal year {current['fiscal_year']} has two year-to-date rows")
            current["ytd"] = {**amounts, "line": _line(row)}
            continue
        if row.get("record_type_cd") == "SL" and amounts is None:
            year = _YEAR.search(desc)
            if year is None:
                raise ValueError(f"Monthly Treasury Statement section {desc!r} has no fiscal year")
            current = {"fiscal_year": year.group(1), "months": [], "ytd": None}
            sections.append(current)
            continue
        if row.get("record_type_cd") == "MTH":
            if amounts is None:
                continue
            if current is None:
                raise ValueError(f"Month {desc!r} appears before a fiscal-year header")
            current["months"].append({**amounts, "month": desc, "line": _line(row)})
    items: list[dict] = []
    for section in sections:
        if not section["months"] or section["ytd"] is None:
            raise ValueError(
                f"Fiscal year {section['fiscal_year']} on {latest} "
                "has no months or no year-to-date total"
            )
        for month in section["months"]:
            title = f"FY {section['fiscal_year']} · {month['month']}"
            items.append(
                {
                    "id": f"treasury-mts-{latest}-{month['line']:03d}",
                    "kind": "treasury-month",
                    "title": title,
                    "date": latest,
                    "fiscalYear": section["fiscal_year"],
                    "receipts": _text(month["receipts"]),
                    "outlays": _text(month["outlays"]),
                    "deficit": _text(month["deficit"]),
                    "url": MTS_PAGE,
                    "source": SOURCE_LABEL,
                    "asOf": latest,
                    "summary": (
                        "Monthly Treasury Statement, Table 1. A negative deficit is a surplus."
                    ),
                }
            )
            items.append(
                _check(
                    check_id=f"treasury-reconcile-month-{latest}-{month['line']:03d}",
                    check="month-identity",
                    title=f"{title} identity",
                    as_of=latest,
                    actual=month["outlays"] - month["receipts"],
                    expected=month["deficit"],
                    url=MTS_PAGE,
                    fiscal_year=section["fiscal_year"],
                    summary=(
                        "Outlays minus receipts, compared with the deficit or surplus "
                        "on this Monthly Treasury Statement row."
                    ),
                )
            )
        ytd = section["ytd"]
        summed = sum((month["outlays"] for month in section["months"]), Decimal("0"))
        receipt_sum = sum((month["receipts"] for month in section["months"]), Decimal("0"))
        deficit_sum = sum((month["deficit"] for month in section["months"]), Decimal("0"))
        year = section["fiscal_year"]
        line = f"{ytd['line']:03d}"
        totals = (
            (
                "year-to-date",
                f"treasury-reconcile-ytd-{latest}-{line}",
                f"FY {year} year-to-date outlays",
                summed,
                ytd["outlays"],
                "Sum of the monthly outlays in this fiscal year on the statement, "
                "compared with the year-to-date outlays Treasury published.",
            ),
            (
                "year-to-date-receipts",
                f"treasury-reconcile-ytd-receipts-{latest}-{line}",
                f"FY {year} year-to-date receipts",
                receipt_sum,
                ytd["receipts"],
                "Sum of the monthly receipts in this fiscal year on the statement, "
                "compared with the year-to-date receipts Treasury published.",
            ),
            (
                "year-to-date-deficit",
                f"treasury-reconcile-ytd-deficit-{latest}-{line}",
                f"FY {year} year-to-date deficit",
                deficit_sum,
                ytd["deficit"],
                "Sum of the monthly deficits in this fiscal year on the statement, "
                "compared with the year-to-date deficit Treasury published.",
            ),
        )
        for check_name, check_id, title, actual, expected, summary in totals:
            items.append(
                _check(
                    check_id=check_id,
                    check=check_name,
                    title=title,
                    as_of=latest,
                    actual=actual,
                    expected=expected,
                    url=MTS_PAGE,
                    fiscal_year=year,
                    summary=summary,
                )
            )
    if not items:
        raise ValueError(
            f"Monthly Treasury Statement {latest} did not include a fiscal-year section"
        )
    return items


def _check(
    *,
    check_id: str,
    check: str,
    title: str,
    as_of: str,
    actual: Decimal,
    expected: Decimal,
    url: str,
    summary: str,
    fiscal_year: str | None = None,
) -> dict:
    difference = actual - expected
    item = {
        "id": check_id,
        "kind": "reconciliation",
        "check": check,
        "title": title,
        "date": as_of,
        "matched": abs(difference) <= TOLERANCE,
        "expected": _text(expected),
        "actual": _text(actual),
        "difference": _text(difference),
        "url": url,
        "source": SOURCE_LABEL,
        "asOf": as_of,
        "summary": summary,
    }
    if fiscal_year:
        item["fiscalYear"] = fiscal_year
    return item


def _rows(payload: dict, label: str) -> list[dict]:
    rows = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(rows, list):
        raise ValueError(f"{label} response did not include rows")
    return [row for row in rows if isinstance(row, dict)]


def _latest_row(payload: dict, label: str) -> dict:
    rows = _rows(payload, label)
    if not rows:
        raise ValueError(f"{label} response did not include rows")
    return max(rows, key=lambda row: str(row.get("record_date") or ""))


def _record_date(row: dict, label: str) -> str:
    value = row.get("record_date")
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError(f"{label} row has no record date")
    return value


def _amount(value: object, label: str) -> Decimal | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError(f"{label} amount was not text")
    text = value.strip()
    if text == "" or text.lower() == "null":
        return None
    try:
        return Decimal(text)
    except InvalidOperation as exc:
        raise ValueError(f"{label} amount {value!r} is not a number") from exc


def _month_amounts(row: dict) -> dict[str, Decimal] | None:
    receipts = _amount(row.get("current_month_gross_rcpt_amt"), "receipts")
    outlays = _amount(row.get("current_month_gross_outly_amt"), "outlays")
    deficit = _amount(row.get("current_month_dfct_sur_amt"), "deficit")
    present = [receipts, outlays, deficit]
    if all(amount is None for amount in present):
        return None
    if any(amount is None for amount in present):
        raise ValueError(f"Monthly Treasury Statement line {_line(row)} has a partial amount")
    return {"receipts": receipts, "outlays": outlays, "deficit": deficit}


def _desc(row: dict) -> str:
    value = row.get("classification_desc")
    if not isinstance(value, str):
        return ""
    return value.strip().rstrip(":")


def _line(row: dict) -> int:
    try:
        return int(str(row.get("src_line_nbr")))
    except (TypeError, ValueError):
        return 0


def _text(value: Decimal) -> str:
    return format(value.quantize(TWOPLACES), "f")

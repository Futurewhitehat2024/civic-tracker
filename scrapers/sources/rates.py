"""Published interest rates. No API key and no forecast.

Treasury average rates and New York Fed reference rates are the rates those
sources published. They are not a prediction and not a savings offer.
"""

import logging
from decimal import Decimal, InvalidOperation

from scrapers.context import Outcome, RunContext
from scrapers.flags import flag_enabled
from scrapers.http_client import HttpError
from scrapers.records import feed_path, publish_records

log = logging.getLogger(__name__)

SOURCE_ID = "rates"
SOURCE_NAME = "Interest rates"
FLAG = "money.rates"
TREASURY_URL = (
    "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/"
    "v2/accounting/od/avg_interest_rates"
)
SOFR_URL = "https://markets.newyorkfed.org/api/rates/secured/sofr/last/1.json"
EFFR_URL = "https://markets.newyorkfed.org/api/rates/unsecured/effr/last/1.json"
TREASURY_PAGE = (
    "https://fiscaldata.treasury.gov/datasets/average-interest-rates-treasury-securities/"
    "average-interest-rates-on-u-s-treasury-securities"
)
SOFR_PAGE = "https://www.newyorkfed.org/markets/reference-rates/sofr"
EFFR_PAGE = "https://www.newyorkfed.org/markets/reference-rates/effr"


def run_rates(ctx: RunContext) -> Outcome:
    if not flag_enabled(FLAG):
        log.info("rates skipped because %s is off", FLAG)
        return Outcome(records=0, errors=[], checked=True)
    outcome = Outcome(checked=False)
    try:
        treasury = ctx.client.get_json(
            TREASURY_URL,
            params={"sort": "-record_date", "page[size]": "40"},
        )
        sofr = ctx.client.get_json(SOFR_URL)
        effr = ctx.client.get_json(EFFR_URL)
        items = build_rate_items(treasury=treasury, sofr=sofr, effr=effr)
    except (HttpError, ValueError) as exc:
        outcome.errors.append(str(exc))
        return outcome
    accepted, problems = publish_records(
        ctx,
        SOURCE_ID,
        items,
        feed_path(ctx, "rates.json"),
        replace_prefix="rate-",
    )
    outcome.records = accepted
    outcome.errors.extend(problems)
    outcome.checked = True
    return outcome


def build_rate_items(*, treasury: dict, sofr: dict, effr: dict) -> list[dict]:
    items = _treasury_rates(treasury)
    items.append(_nyfed(sofr, "SOFR", "Secured Overnight Financing Rate", SOFR_PAGE))
    items.append(_nyfed(effr, "EFFR", "Effective Federal Funds Rate", EFFR_PAGE))
    return items


def _treasury_rates(payload: dict) -> list[dict]:
    rows = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(rows, list):
        raise ValueError("Treasury average-rate response did not include rows")
    marketable = [
        row
        for row in rows
        if isinstance(row, dict) and row.get("security_type_desc") == "Marketable"
    ]
    if not marketable:
        raise ValueError("Treasury average-rate response had no marketable securities")
    latest = max(str(row.get("record_date") or "") for row in marketable)
    items: list[dict] = []
    for row in marketable:
        if str(row.get("record_date") or "") != latest:
            continue
        name = row.get("security_desc")
        rate = _percent(row.get("avg_interest_rate_amt"))
        if not isinstance(name, str) or not name.strip() or rate is None:
            continue
        slug = _slug(name)
        items.append(
            {
                "id": f"rate-treasury-{slug}-{latest}",
                "kind": "rate",
                "title": name.strip(),
                "date": latest,
                "amount": rate,
                "unit": "percent",
                "url": TREASURY_PAGE,
                "source": "Treasury Fiscal Data",
                "asOf": latest,
                "summary": (
                    "Average interest rate on marketable Treasury securities. "
                    "This is the rate Treasury published, not a forecast."
                ),
            }
        )
    if not items:
        raise ValueError(f"Treasury average rates for {latest} had no usable rows")
    return items


def _nyfed(payload: dict, code: str, title: str, page: str) -> dict:
    rows = payload.get("refRates") if isinstance(payload, dict) else None
    if not isinstance(rows, list) or not rows or not isinstance(rows[0], dict):
        raise ValueError(f"{code} response did not include a rate")
    row = rows[0]
    as_of = row.get("effectiveDate")
    rate = _percent(row.get("percentRate"))
    if not isinstance(as_of, str) or rate is None:
        raise ValueError(f"{code} response did not include a date and rate")
    return {
        "id": f"rate-{code.lower()}-{as_of}",
        "kind": "rate",
        "title": title,
        "date": as_of,
        "amount": rate,
        "unit": "percent",
        "url": page,
        "source": "Federal Reserve Bank of New York",
        "asOf": as_of,
        "summary": (
            f"{code} as published by the New York Fed. "
            "This is not a forecast and not a savings offer."
        ),
    }


def _percent(value: object) -> str | None:
    if value is None or value == "":
        return None
    try:
        amount = Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError(f"rate {value!r} is not a number") from exc
    text = format(amount, "f")
    if "." not in text:
        text = text + ".0"
    whole, fraction = text.split(".", 1)
    fraction = fraction[:3].rstrip("0") or "0"
    return f"{whole}.{fraction}"


def _slug(name: str) -> str:
    cleaned = "".join(ch.lower() if ch.isalnum() else "-" for ch in name)
    while "--" in cleaned:
        cleaned = cleaned.replace("--", "-")
    return cleaned.strip("-")

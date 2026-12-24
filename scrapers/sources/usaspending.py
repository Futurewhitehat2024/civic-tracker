"""Contract and grant awards from USAspending. No API key.

Rows are organizations, agencies, and NAICS sectors. A recipient name that does
not look like an organization is left out, so this feed is not a person list.
Florida place-of-performance awards are collected beside the national totals.
Public SAM.gov links are added when a UEI is present.
"""

import logging
import re
from datetime import date
from decimal import Decimal, InvalidOperation

from scrapers.context import Outcome, RunContext
from scrapers.flags import flag_enabled
from scrapers.http_client import HttpError
from scrapers.records import feed_path, publish_records
from scrapers.sources.sam_gov import entity_url, exclusion_for_uei

log = logging.getLogger(__name__)

SOURCE_ID = "usaspending"
SOURCE_NAME = "USAspending"
SEARCH_URL = "https://api.usaspending.gov/api/v2/search/spending_by_award/"
NAICS_URL = "https://api.usaspending.gov/api/v2/search/spending_by_category/naics/"
AGENCY_URL = "https://api.usaspending.gov/api/v2/search/spending_by_category/awarding_agency/"
EXPLORER = "https://www.usaspending.gov/explorer"
FLAG = "money.awards"
SOURCE_LABEL = "USAspending"
CONTRACT_CODES = ["A", "B", "C", "D"]
GRANT_CODES = ["02", "03", "04", "05"]
AWARD_LIMIT = 20
FLORIDA_LIMIT = 15
CATEGORY_LIMIT = 5
TWOPLACES = Decimal("0.01")
_ORG = re.compile(
    r"\b(LLC|L\.L\.C|INC|CORP|CORPORATION|COMPANY|UNIVERSITY|COLLEGE|INSTITUTE|"
    r"HOSPITAL|LABORATORY|LABS|CITY|COUNTY|STATE|OFFICE|DEPARTMENT|AGENCY|"
    r"AUTHORITY|DISTRICT|BOARD|COMMISSION|FOUNDATION|ASSOCIATION|SYSTEM|BANK|"
    r"TRIBE|TRIBAL|SCHOOL|GOVERNMENT|PARTNERS|GROUP|SERVICES|LLP|LP|PLC)\b",
    re.IGNORECASE,
)
_AWARD_FIELDS = [
    "Award ID",
    "Recipient Name",
    "Award Amount",
    "Awarding Agency",
    "NAICS Code",
    "Description",
    "Start Date",
    "Last Modified Date",
    "generated_internal_id",
    "agency_slug",
    "Place of Performance State Code",
    "Place of Performance County Name",
    "Recipient UEI",
]


def run_usaspending(ctx: RunContext) -> Outcome:
    if not flag_enabled(FLAG):
        log.info("usaspending skipped because %s is off", FLAG)
        return Outcome(records=0, errors=[], checked=True)
    window = trailing_year(ctx.today)
    outcome = Outcome(checked=False)
    try:
        contracts = ctx.client.post_json(
            SEARCH_URL, body=_award_body(window, CONTRACT_CODES, AWARD_LIMIT)
        )
        grants = ctx.client.post_json(
            SEARCH_URL, body=_award_body(window, GRANT_CODES, AWARD_LIMIT)
        )
        florida_contracts = ctx.client.post_json(
            SEARCH_URL,
            body=_award_body(window, CONTRACT_CODES, FLORIDA_LIMIT, state="FL"),
        )
        florida_grants = ctx.client.post_json(
            SEARCH_URL,
            body=_award_body(window, GRANT_CODES, FLORIDA_LIMIT, state="FL"),
        )
        agencies = ctx.client.post_json(AGENCY_URL, body=_category_body(window))
        naics = ctx.client.post_json(NAICS_URL, body=_category_body(window))
        items = build_award_items(
            contracts=contracts,
            grants=grants,
            agencies=agencies,
            naics=naics,
            window=window,
            florida_contracts=florida_contracts,
            florida_grants=florida_grants,
        )
        try:
            items = enrich_with_sam(ctx, items)
        except Exception as exc:  # Public SAM.gov search is optional.
            log.info("SAM.gov enrichment skipped: %s", exc)
    except (HttpError, ValueError) as exc:
        outcome.errors.append(str(exc))
        return outcome
    accepted, problems = publish_records(
        ctx,
        SOURCE_ID,
        items,
        feed_path(ctx, "awards.json"),
        replace_prefix="usa-",
    )
    outcome.records = accepted
    outcome.errors.extend(problems)
    outcome.checked = True
    log.info("usaspending published %s records", accepted)
    return outcome


def trailing_year(today: date) -> tuple[date, date]:
    """The 12 months ending on today, including today."""
    try:
        start = today.replace(year=today.year - 1)
    except ValueError:
        start = today.replace(year=today.year - 1, day=28)
    return start, today


def is_organization(name: str) -> bool:
    """True when the official recipient name reads as an organization."""
    text = name.strip()
    if not text or _ORG.search(text) is None:
        return False
    return True


def build_award_items(
    *,
    contracts: dict,
    grants: dict,
    agencies: dict,
    naics: dict,
    window: tuple[date, date],
    florida_contracts: dict | None = None,
    florida_grants: dict | None = None,
) -> list[dict]:
    as_of = window[1].isoformat()
    period = f"{window[0].isoformat()} to {as_of}"
    items: list[dict] = []
    seen: set[str] = set()
    for payload, kind, label, limit, place in (
        (contracts, "award", "contract", AWARD_LIMIT, None),
        (grants, "grant", "grant", AWARD_LIMIT, None),
        (florida_contracts, "award", "contract", FLORIDA_LIMIT, "FL"),
        (florida_grants, "grant", "grant", FLORIDA_LIMIT, "FL"),
    ):
        if not payload:
            continue
        for item in _awards(payload, kind, label, as_of, period, limit, place):
            if item["id"] in seen:
                continue
            seen.add(item["id"])
            items.append(item)
    for row in _results(agencies)[:CATEGORY_LIMIT]:
        name = _text(row.get("name"))
        slug = _text(row.get("agency_slug"))
        amount = _money(row.get("amount"))
        if not name or not slug or amount is None:
            continue
        items.append(
            {
                "id": f"usa-agency-{slug}",
                "kind": "agency",
                "title": name,
                "agency": name,
                "date": as_of,
                "amount": amount,
                "unit": "USD",
                "url": f"https://www.usaspending.gov/agency/{slug}",
                "source": SOURCE_LABEL,
                "asOf": as_of,
                "place": "United States",
                "summary": f"Award obligations for {period}. USAspending awarding-agency total.",
            }
        )
    for row in _results(naics)[:CATEGORY_LIMIT]:
        code = _text(row.get("code"))
        name = _text(row.get("name")) or code
        amount = _money(row.get("amount"))
        if not code or amount is None or name is None:
            continue
        items.append(
            {
                "id": f"usa-naics-{code}",
                "kind": "naics",
                "title": name,
                "naics": code,
                "date": as_of,
                "amount": amount,
                "unit": "USD",
                "url": EXPLORER,
                "source": SOURCE_LABEL,
                "asOf": as_of,
                "place": "United States",
                "summary": (
                    f"NAICS {code} obligations for {period}. "
                    "NAICS titles follow the Census classification. "
                    "Dollars are USAspending obligations."
                ),
            }
        )
    if not items:
        raise ValueError("USAspending returned no organization awards or category totals")
    return items


def enrich_with_sam(ctx: RunContext, items: list[dict]) -> list[dict]:
    """Attach public SAM.gov entity links. Skip quietly when the public search fails."""
    checked = 0
    for item in items:
        uei = item.get("recipientUei")
        if not isinstance(uei, str) or not uei.strip():
            continue
        key = uei.strip().upper()
        item["samUrl"] = entity_url(key)
        if checked >= 8:
            item["samExclusion"] = (
                "Public SAM.gov entity page linked. "
                "Exclusion search was not repeated for every row."
            )
            continue
        hit = exclusion_for_uei(ctx.client, key)
        checked += 1
        if hit:
            item["samExclusion"] = "Listed on the public SAM.gov exclusions search"
        else:
            item["samExclusion"] = "No public SAM.gov exclusion match for this UEI"
    return items


def _awards(
    payload: dict,
    kind: str,
    label: str,
    as_of: str,
    period: str,
    limit: int,
    place: str | None,
) -> list[dict]:
    items: list[dict] = []
    for row in _results(payload):
        if len(items) >= limit:
            break
        company = _text(row.get("Recipient Name"))
        agency = _text(row.get("Awarding Agency"))
        identifier = _text(row.get("generated_internal_id"))
        amount = _money(row.get("Award Amount"))
        if not company or not agency or not identifier or amount is None:
            continue
        if not is_organization(company):
            continue
        naics = _text(row.get("NAICS Code"))
        state = _text(row.get("Place of Performance State Code")) or place
        county = _text(row.get("Place of Performance County Name"))
        modified = _day(row.get("Last Modified Date")) or _day(row.get("Start Date")) or as_of
        item = {
            "id": f"usa-{kind}-{identifier}",
            "kind": kind,
            "title": company,
            "company": company,
            "agency": agency,
            "date": modified,
            "amount": amount,
            "unit": "USD",
            "url": f"https://www.usaspending.gov/award/{identifier}",
            "source": SOURCE_LABEL,
            "asOf": as_of,
            "summary": _summary(label, period, row),
            "place": _place_label(state, county),
        }
        start = _day(row.get("Start Date"))
        if start:
            item["startDate"] = start
        uei = _text(row.get("Recipient UEI"))
        if uei:
            item["recipientUei"] = uei
            item["samUrl"] = entity_url(uei)
        if naics and naics.isdigit():
            item["naics"] = naics
        items.append(item)
    return items


def _place_label(state: str | None, county: str | None) -> str:
    if county and state:
        return f"{county} County, {state}"
    if state == "FL":
        return "Florida"
    if state:
        return state
    return "United States"


def _summary(label: str, period: str, row: dict) -> str:
    started = _text(row.get("Start Date"))
    description = _text(row.get("Description")) or ""
    description = re.sub(r"\s+", " ", description)[:240]
    parts = [f"USAspending {label} with an action in {period}."]
    if started:
        parts.append(f"Start date {started}.")
    if description:
        parts.append(description)
    return " ".join(parts)


def _period(window: tuple[date, date]) -> dict[str, str]:
    return {"start_date": window[0].isoformat(), "end_date": window[1].isoformat()}


def _award_body(
    window: tuple[date, date],
    codes: list[str],
    limit: int,
    *,
    state: str | None = None,
) -> dict:
    filters: dict = {
        "time_period": [_period(window)],
        "award_type_codes": codes,
    }
    if state:
        filters["place_of_performance_locations"] = [{"country": "USA", "state": state}]
    return {
        "filters": filters,
        "fields": _AWARD_FIELDS,
        "limit": limit,
        "page": 1,
        "sort": "Award Amount",
        "order": "desc",
    }


def _category_body(window: tuple[date, date]) -> dict:
    return {
        "filters": {"time_period": [_period(window)]},
        "limit": CATEGORY_LIMIT,
        "page": 1,
    }


def _results(payload: dict) -> list[dict]:
    rows = payload.get("results") if isinstance(payload, dict) else None
    if not isinstance(rows, list):
        raise ValueError("USAspending response did not include results")
    return [row for row in rows if isinstance(row, dict)]


def _text(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    text = value.strip()
    return text or None


def _day(value: object) -> str | None:
    text = _text(value)
    if not text or len(text) < 10:
        return None
    day = text[:10]
    if day[4] != "-" or day[7] != "-":
        return None
    return day


def _money(value: object) -> str | None:
    if value is None or value == "":
        return None
    try:
        amount = Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError(f"USAspending amount {value!r} is not a number") from exc
    return format(amount.quantize(TWOPLACES), "f")

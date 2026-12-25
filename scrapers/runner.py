"""Run the selected sources. One source failing does not stop the others."""

import logging

from scrapers.context import Outcome, RunContext
from scrapers.publish import publish_status
from scrapers.redact import redact
from scrapers.registry import disabled_ids, load_registry, purge_disabled
from scrapers.sources.congress_bills import SOURCE_ID as BILLS_ID
from scrapers.sources.congress_bills import SOURCE_NAME as BILLS_NAME
from scrapers.sources.congress_bills import run_congress_bills
from scrapers.sources.county_meetings import (
    ALACHUA,
    BREVARD,
    BROWARD,
    CHARLOTTE,
    COLLIER,
    COUNTIES,
    DUVAL,
    ESCAMBIA,
    HILLSBOROUGH,
    LAKE,
    LEE,
    MARION,
    MIAMI_DADE,
    ORANGE,
    PALM_BEACH,
    PASCO,
    PINELLAS,
    POLK,
    SARASOTA,
    SEMINOLE,
    ST_LUCIE,
    VOLUSIA,
    run_alachua_meetings,
    run_brevard_meetings,
    run_broward_meetings,
    run_charlotte_meetings,
    run_collier_meetings,
    run_duval_meetings,
    run_escambia_meetings,
    run_hillsborough_meetings,
    run_lake_meetings,
    run_lee_meetings,
    run_marion_meetings,
    run_miami_dade_meetings,
    run_orange_meetings,
    run_palm_beach_meetings,
    run_pasco_meetings,
    run_pinellas_meetings,
    run_polk_meetings,
    run_sarasota_meetings,
    run_seminole_meetings,
    run_st_lucie_meetings,
    run_volusia_meetings,
)
from scrapers.sources.federal_register import SOURCE_ID as REGISTER_ID
from scrapers.sources.federal_register import SOURCE_NAME as REGISTER_NAME
from scrapers.sources.federal_register import run_federal_register
from scrapers.sources.house_ptr import SOURCE_ID as PTR_ID
from scrapers.sources.house_ptr import SOURCE_NAME as PTR_NAME
from scrapers.sources.house_ptr import run_house_ptr
from scrapers.sources.house_votes import SOURCE_ID as HOUSE_ID
from scrapers.sources.house_votes import SOURCE_NAME as HOUSE_NAME
from scrapers.sources.house_votes import run_house_votes
from scrapers.sources.rates import SOURCE_ID as RATES_ID
from scrapers.sources.rates import SOURCE_NAME as RATES_NAME
from scrapers.sources.rates import run_rates
from scrapers.sources.senate_efd import SOURCE_ID as EFD_ID
from scrapers.sources.senate_efd import SOURCE_NAME as EFD_NAME
from scrapers.sources.senate_efd import run_senate_efd
from scrapers.sources.senate_votes import SOURCE_ID as SENATE_ID
from scrapers.sources.senate_votes import SOURCE_NAME as SENATE_NAME
from scrapers.sources.senate_votes import run_senate_votes
from scrapers.sources.treasury import SOURCE_ID as TREASURY_ID
from scrapers.sources.treasury import SOURCE_NAME as TREASURY_NAME
from scrapers.sources.treasury import run_treasury
from scrapers.sources.usaspending import SOURCE_ID as USA_ID
from scrapers.sources.usaspending import SOURCE_NAME as USA_NAME
from scrapers.sources.usaspending import run_usaspending
from scrapers.store import load_feed

log = logging.getLogger(__name__)

SOURCES: list[tuple[str, str, object]] = [
    (REGISTER_ID, REGISTER_NAME, run_federal_register),
    (HOUSE_ID, HOUSE_NAME, run_house_votes),
    (SENATE_ID, SENATE_NAME, run_senate_votes),
    (BILLS_ID, BILLS_NAME, run_congress_bills),
    (PTR_ID, PTR_NAME, run_house_ptr),
    (EFD_ID, EFD_NAME, run_senate_efd),
    (TREASURY_ID, TREASURY_NAME, run_treasury),
    (USA_ID, USA_NAME, run_usaspending),
    (RATES_ID, RATES_NAME, run_rates),
    (COLLIER["id"], COLLIER["name"], run_collier_meetings),
    (LEE["id"], LEE["name"], run_lee_meetings),
    (MIAMI_DADE["id"], MIAMI_DADE["name"], run_miami_dade_meetings),
    (BROWARD["id"], BROWARD["name"], run_broward_meetings),
    (PALM_BEACH["id"], PALM_BEACH["name"], run_palm_beach_meetings),
    (ORANGE["id"], ORANGE["name"], run_orange_meetings),
    (HILLSBOROUGH["id"], HILLSBOROUGH["name"], run_hillsborough_meetings),
    (PINELLAS["id"], PINELLAS["name"], run_pinellas_meetings),
    (SARASOTA["id"], SARASOTA["name"], run_sarasota_meetings),
    (DUVAL["id"], DUVAL["name"], run_duval_meetings),
    (POLK["id"], POLK["name"], run_polk_meetings),
    (BREVARD["id"], BREVARD["name"], run_brevard_meetings),
    (PASCO["id"], PASCO["name"], run_pasco_meetings),
    (VOLUSIA["id"], VOLUSIA["name"], run_volusia_meetings),
    (SEMINOLE["id"], SEMINOLE["name"], run_seminole_meetings),
    (MARION["id"], MARION["name"], run_marion_meetings),
    (LAKE["id"], LAKE["name"], run_lake_meetings),
    (ST_LUCIE["id"], ST_LUCIE["name"], run_st_lucie_meetings),
    (ESCAMBIA["id"], ESCAMBIA["name"], run_escambia_meetings),
    (ALACHUA["id"], ALACHUA["name"], run_alachua_meetings),
    (CHARLOTTE["id"], CHARLOTTE["name"], run_charlotte_meetings),
]

FEDERAL_IDS = [REGISTER_ID, HOUSE_ID, SENATE_ID, BILLS_ID]
TRADE_IDS = [PTR_ID, EFD_ID]
MONEY_IDS = [TREASURY_ID, USA_ID, RATES_ID]
COUNTY_IDS = [county["id"] for county in COUNTIES]


def parse_sources(raw: str | None) -> list[str]:
    text = (raw or "all").strip().lower()
    known = {source_id for source_id, _name, _fn in SOURCES}
    if text in {"", "all"}:
        return [source_id for source_id, _name, _fn in SOURCES]
    if text == "federal":
        return list(FEDERAL_IDS)
    if text == "trades":
        return list(TRADE_IDS)
    if text == "money":
        return list(MONEY_IDS)
    if text == "counties":
        return list(COUNTY_IDS)
    selected: list[str] = []
    for part in text.split(","):
        name = part.strip().lower()
        if not name:
            continue
        if name == "federal":
            for source_id in FEDERAL_IDS:
                if source_id not in selected:
                    selected.append(source_id)
            continue
        if name == "money":
            for source_id in MONEY_IDS:
                if source_id not in selected:
                    selected.append(source_id)
            continue
        if name == "counties":
            for source_id in COUNTY_IDS:
                if source_id not in selected:
                    selected.append(source_id)
            continue
        if name not in known:
            known_list = ", ".join(
                sorted(known | {"all", "federal", "trades", "money", "counties"})
            )
            raise SystemExit(f"Unknown source {name!r}. Choose from: {known_list}")
        if name not in selected:
            selected.append(name)
    if not selected:
        raise SystemExit("No sources selected")
    return selected


def run_sources(ctx: RunContext, source_ids: list[str]) -> list[str]:
    """Run each selected source. Disabled sources are skipped and purged.

    Returns the ids that were allowed to run, so the caller can stamp
    last-updated without treating a kill switch as a successful fetch.
    """
    registry = load_registry()
    turned_off = disabled_ids(registry)
    finished: list[str] = []
    by_id = {source_id: (name, fn) for source_id, name, fn in SOURCES}
    for source_id in source_ids:
        name, fn = by_id[source_id]
        if source_id in turned_off:
            log.info("kill switch off for %s", source_id)
            publish_status(
                ctx,
                {
                    "id": source_id,
                    "name": name,
                    "lastRun": _previous_last_run(ctx, source_id),
                    "records": 0,
                    "errors": [],
                    "enabled": False,
                },
            )
            continue
        log.info("starting %s", source_id)
        try:
            outcome = fn(ctx)
        except Exception as exc:
            secrets = list(getattr(ctx.client, "secrets", []) or [])
            message = redact(str(exc), secrets) or f"{source_id} failed"
            log.error("%s failed: %s", source_id, message)
            outcome = Outcome(records=0, errors=[message], checked=False)
        secrets = list(getattr(ctx.client, "secrets", []) or [])
        errors = [redact(error, secrets) for error in (outcome.errors or [])]
        # A failed fetch must not look like a fresh run. Keep the previous time.
        if outcome.checked:
            finished.append(source_id)
            last_run = ctx.now
        else:
            last_run = _previous_last_run(ctx, source_id)
        publish_status(
            ctx,
            {
                "id": source_id,
                "name": name,
                "lastRun": last_run,
                "records": outcome.records,
                "errors": errors,
            },
        )
        log.info("%s records %s errors %s", source_id, outcome.records, len(errors))
    purge_disabled(ctx, registry)
    return finished


def _previous_last_run(ctx: RunContext, source_id: str) -> str | None:
    if not ctx.status_path.exists():
        return None
    for item in load_feed(ctx.status_path)["items"]:
        if isinstance(item, dict) and item.get("id") == source_id:
            last_run = item.get("lastRun")
            return last_run if isinstance(last_run, str) and last_run else None
    return None

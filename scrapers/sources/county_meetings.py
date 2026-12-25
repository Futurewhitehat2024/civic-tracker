"""Florida county meeting collectors from public CivicClerk, Legistar, Granicus, and agenda pages.

A county is marked live in county-coverage.json only after its collector publishes
meeting records. Listed counties stay on the map without a live meeting feed.
"""

from __future__ import annotations

import html
import json
import logging
import re
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from email.utils import parsedate_to_datetime
from urllib.parse import urlencode, urlsplit

from scrapers.context import Outcome, RunContext
from scrapers.geo import county_jurisdiction
from scrapers.http_client import HttpError
from scrapers.publish import publish_counties
from scrapers.store import load_state, save_state

log = logging.getLogger(__name__)

PAGE_SIZE = 100
AHEAD_DAYS = 90
BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, application/rss+xml, text/xml, text/html;q=0.9, */*;q=0.8",
}
COUNTY_LOOKBACK_DAYS = 45

COLLIER = {
    "id": "collier-meetings",
    "name": "Collier County meetings",
    "slug": "collier",
    "kind": "civicclerk",
    "tenant": "colliercofl",
    "fips": "12021",
    "state": "FL",
    "label": "Collier County CivicClerk",
    "api": "https://colliercofl.api.civicclerk.com/v1/Events",
    "portal": "https://colliercofl.portal.civicclerk.com",
}

LEE = {
    "id": "lee-meetings",
    "name": "Lee County meetings",
    "slug": "lee",
    "kind": "civicclerk",
    "tenant": "leecofl",
    "fips": "12071",
    "state": "FL",
    "label": "Lee County CivicClerk",
    "api": "https://leecofl.api.civicclerk.com/v1/Events",
    "portal": "https://leecofl.portal.civicclerk.com",
}

MIAMI_DADE = {
    "id": "miami-dade-meetings",
    "name": "Miami-Dade County meetings",
    "slug": "miami-dade",
    "kind": "granicus",
    "fips": "12086",
    "state": "FL",
    "label": "Miami-Dade County Granicus",
    "api": "https://miamidade.granicus.com/ViewPublisherRSS.php?view_id=3&mode=agendas",
    "portal": "https://miamidade.granicus.com/ViewPublisher.php?view_id=3",
}

BROWARD = {
    "id": "broward-meetings",
    "name": "Broward County meetings",
    "slug": "broward",
    "kind": "legistar",
    "fips": "12011",
    "state": "FL",
    "label": "Broward County Legistar",
    "api": "https://webapi.legistar.com/v1/broward/events",
    "portal": "https://broward.legistar.com/Calendar.aspx",
}

PALM_BEACH = {
    "id": "palm-beach-meetings",
    "name": "Palm Beach County meetings",
    "slug": "palm-beach",
    "kind": "pbc-agenda",
    "fips": "12099",
    "state": "FL",
    "label": "Palm Beach County Commission",
    "api": "https://discover.pbc.gov/countycommissioners/Pages/Agenda.aspx",
    "portal": "https://discover.pbc.gov/countycommissioners/Pages/Agenda.aspx",
}

ORANGE = {
    "id": "orange-meetings",
    "name": "Orange County meetings",
    "slug": "orange",
    "kind": "orange-meetings",
    "fips": "12095",
    "state": "FL",
    "label": "Orange County Commission",
    "api": "https://netapps.ocfl.net/Mod/meetings/1",
    "portal": "https://netapps.ocfl.net/Mod/meetings/1",
}

HILLSBOROUGH = {
    "id": "hillsborough-meetings",
    "name": "Hillsborough County meetings",
    "slug": "hillsborough",
    "kind": "legistar",
    "fips": "12057",
    "state": "FL",
    "label": "Hillsborough County Legistar",
    "api": "https://webapi.legistar.com/v1/hillsboroughcounty/events",
    "portal": "https://hillsboroughcounty.legistar.com/Calendar.aspx",
    "fallback": {
        "kind": "granicus",
        "api": "https://hillsboroughcounty.granicus.com/ViewPublisherRSS.php?view_id=1&mode=agendas",
        "portal": "https://hillsboroughcounty.granicus.com/ViewPublisher.php?view_id=1",
        "label": "Hillsborough County Granicus",
    },
}

PINELLAS = {
    "id": "pinellas-meetings",
    "name": "Pinellas County meetings",
    "slug": "pinellas",
    "kind": "granicus",
    "fips": "12103",
    "state": "FL",
    "label": "Pinellas County Granicus",
    "api": "https://pinellas.granicus.com/ViewPublisherRSS.php?view_id=1&mode=agendas",
    "portal": "https://pinellas.granicus.com/ViewPublisher.php?view_id=1",
}

SARASOTA = {
    "id": "sarasota-meetings",
    "name": "Sarasota County meetings",
    "slug": "sarasota",
    "kind": "granicus",
    "fips": "12115",
    "state": "FL",
    "label": "Sarasota County Granicus",
    "api": "https://sarasotacounty.granicus.com/ViewPublisherRSS.php?view_id=52&mode=agendas",
    "portal": "https://sarasotacounty.granicus.com/ViewPublisher.php?view_id=52",
}

DUVAL = {
    "id": "duval-meetings",
    "name": "Duval County meetings",
    "slug": "duval",
    "kind": "legistar",
    "fips": "12031",
    "state": "FL",
    "label": "Jacksonville City Council Legistar",
    "api": "https://webapi.legistar.com/v1/jaxcityc/events",
    "portal": "https://jaxcityc.legistar.com/Calendar.aspx",
}

POLK = {
    "id": "polk-meetings",
    "name": "Polk County meetings",
    "slug": "polk",
    "kind": "legistar",
    "fips": "12105",
    "state": "FL",
    "label": "Polk County Legistar",
    "api": "https://webapi.legistar.com/v1/polkcountyfl/events",
    "portal": "https://polkcountyfl.legistar.com/Calendar.aspx",
}

BREVARD = {
    "id": "brevard-meetings",
    "name": "Brevard County meetings",
    "slug": "brevard",
    "kind": "legistar",
    "fips": "12009",
    "state": "FL",
    "label": "Brevard County Legistar",
    "api": "https://webapi.legistar.com/v1/brevardfl/events",
    "portal": "https://brevardfl.legistar.com/Calendar.aspx",
}

PASCO = {
    "id": "pasco-meetings",
    "name": "Pasco County meetings",
    "slug": "pasco",
    "kind": "civicclerk",
    "tenant": "pascocofl",
    "fips": "12101",
    "state": "FL",
    "label": "Pasco County CivicClerk",
    "api": "https://pascocofl.api.civicclerk.com/v1/Events",
    "portal": "https://pascocofl.portal.civicclerk.com",
}

VOLUSIA = {
    "id": "volusia-meetings",
    "name": "Volusia County meetings",
    "slug": "volusia",
    "kind": "volusia-agenda",
    "fips": "12127",
    "state": "FL",
    "label": "Volusia County Council",
    "api": "https://vcservices.vcgov.org/agenda/agenda-minutes.asp",
    "portal": "https://www.volusia.org/government/county-council/county-council-meetings/agendas/",
}

SEMINOLE = {
    "id": "seminole-meetings",
    "name": "Seminole County meetings",
    "slug": "seminole",
    "kind": "legistar",
    "fips": "12117",
    "state": "FL",
    "label": "Seminole County Legistar",
    "api": "https://webapi.legistar.com/v1/seminolecountyfl/events",
    "portal": "https://seminolecountyfl.legistar.com/Calendar.aspx",
}

MARION = {
    "id": "marion-meetings",
    "name": "Marion County meetings",
    "slug": "marion",
    "kind": "legistar",
    "fips": "12083",
    "state": "FL",
    "label": "Marion County Legistar",
    "api": "https://webapi.legistar.com/v1/marionfl/events",
    "portal": "https://marionfl.legistar.com/Calendar.aspx",
}

LAKE = {
    "id": "lake-meetings",
    "name": "Lake County meetings",
    "slug": "lake",
    "kind": "civicclerk",
    "tenant": "lakecountyfl",
    "fips": "12069",
    "state": "FL",
    "label": "Lake County CivicClerk",
    "api": "https://lakecountyfl.api.civicclerk.com/v1/Events",
    "portal": "https://lakecountyfl.portal.civicclerk.com",
}

ST_LUCIE = {
    "id": "st-lucie-meetings",
    "name": "St. Lucie County meetings",
    "slug": "st-lucie",
    "kind": "civicclerk",
    "tenant": "stluciecofl",
    "fips": "12111",
    "state": "FL",
    "label": "St. Lucie County CivicClerk",
    "api": "https://stluciecofl.api.civicclerk.com/v1/Events",
    "portal": "https://stluciecofl.portal.civicclerk.com",
}

ESCAMBIA = {
    "id": "escambia-meetings",
    "name": "Escambia County meetings",
    "slug": "escambia",
    "kind": "civicclerk",
    "tenant": "escambiacofl",
    "fips": "12033",
    "state": "FL",
    "label": "Escambia County CivicClerk",
    "api": "https://escambiacofl.api.civicclerk.com/v1/Events",
    "portal": "https://escambiacofl.portal.civicclerk.com",
}

ALACHUA = {
    "id": "alachua-meetings",
    "name": "Alachua County meetings",
    "slug": "alachua",
    "kind": "granicus",
    "fips": "12001",
    "state": "FL",
    "label": "Alachua County Granicus",
    "api": "https://alachua.granicus.com/ViewPublisherRSS.php?view_id=3&mode=agendas",
    "portal": "https://alachua.granicus.com/ViewPublisher.php?view_id=3",
}

CHARLOTTE = {
    "id": "charlotte-meetings",
    "name": "Charlotte County meetings",
    "slug": "charlotte",
    "kind": "legistar",
    "fips": "12015",
    "state": "FL",
    "label": "Charlotte County Legistar",
    "api": "https://webapi.legistar.com/v1/charlottecountyfl/events",
    "portal": "https://charlottecountyfl.legistar.com/Calendar.aspx",
}

ST_JOHNS = {
    "id": "st-johns-meetings",
    "name": "St. Johns County meetings",
    "slug": "st-johns",
    "kind": "stjohns-agenda",
    "fips": "12109",
    "state": "FL",
    "label": "St. Johns County Clerk agendas",
    "api": "https://stjohnsclerk.com/board-records/agendas/",
    "portal": "https://stjohnsclerk.com/board-records/agendas/",
}

MANATEE = {
    "id": "manatee-meetings",
    "name": "Manatee County meetings",
    "slug": "manatee",
    "kind": "onbase",
    "dropid": "11",
    "fips": "12081",
    "state": "FL",
    "label": "Manatee County OnBase Agenda Online",
    "api": "https://agendaonline.mymanatee.org/OnBaseAgendaOnline/Meetings/Search",
    "portal": "https://agendaonline.mymanatee.org/OnBaseAgendaOnline/",
}

OSCEOLA = {
    "id": "osceola-meetings",
    "name": "Osceola County meetings",
    "slug": "osceola",
    "kind": "onbase",
    "dropid": "4",
    "fips": "12097",
    "state": "FL",
    "label": "Osceola County OnBase Agenda Online",
    "api": "https://docs.osceola.org/OnBaseAgendaOnline/Meetings/Search",
    "portal": "https://docs.osceola.org/OnBaseAgendaOnline/",
}

LEON = {
    "id": "leon-meetings",
    "name": "Leon County meetings",
    "slug": "leon",
    "kind": "leon-agenda",
    "fips": "12073",
    "state": "FL",
    "label": "Leon County Commission agendas",
    "api": "https://www2.leoncountyfl.gov/coadmin/agenda/list.asp",
    "portal": "https://www2.leoncountyfl.gov/coadmin/agenda/list.asp",
}

CLAY = {
    "id": "clay-meetings",
    "name": "Clay County meetings",
    "slug": "clay",
    "kind": "primegov",
    "fips": "12019",
    "state": "FL",
    "label": "Clay County PrimeGov",
    "api": "https://clay.primegov.com/api/v2/PublicPortal/ListArchivedMeetings",
    "portal": "https://clay.primegov.com/public/portal",
    "upcoming": "https://clay.primegov.com/api/v2/PublicPortal/ListUpcomingMeetings",
}

HERNANDO = {
    "id": "hernando-meetings",
    "name": "Hernando County meetings",
    "slug": "hernando",
    "kind": "legistar",
    "fips": "12053",
    "state": "FL",
    "label": "Hernando County Legistar",
    "api": "https://webapi.legistar.com/v1/hernandocountyfl/events",
    "portal": "https://hernandocountyfl.legistar.com/Calendar.aspx",
}

OKALOOSA = {
    "id": "okaloosa-meetings",
    "name": "Okaloosa County meetings",
    "slug": "okaloosa",
    "kind": "iqm2",
    "fips": "12091",
    "state": "FL",
    "label": "Okaloosa County IQM2",
    "api": "https://okaloosacountyfl.iqm2.com/Citizens/calendar.aspx",
    "portal": "https://okaloosacountyfl.iqm2.com/Citizens/calendar.aspx",
}

BAY = {
    "id": "bay-meetings",
    "name": "Bay County meetings",
    "slug": "bay",
    "kind": "primegov",
    "fips": "12005",
    "state": "FL",
    "label": "Bay County PrimeGov",
    "api": "https://baycountyfl.primegov.com/api/v2/PublicPortal/ListArchivedMeetings",
    "portal": "https://baycountyfl.primegov.com/public/portal",
    "upcoming": "https://baycountyfl.primegov.com/api/v2/PublicPortal/ListUpcomingMeetings",
}

SANTA_ROSA = {
    "id": "santa-rosa-meetings",
    "name": "Santa Rosa County meetings",
    "slug": "santa-rosa",
    "kind": "civicclerk",
    "tenant": "santarosacofl",
    "fips": "12113",
    "state": "FL",
    "label": "Santa Rosa County CivicClerk",
    "api": "https://santarosacofl.api.civicclerk.com/v1/Events",
    "portal": "https://santarosacofl.portal.civicclerk.com",
}

MARTIN = {
    "id": "martin-meetings",
    "name": "Martin County meetings",
    "slug": "martin",
    "kind": "legistar",
    "fips": "12085",
    "state": "FL",
    "label": "Martin County Legistar",
    "api": "https://webapi.legistar.com/v1/martin/events",
    "portal": "https://martin.legistar.com/Calendar.aspx",
}

INDIAN_RIVER = {
    "id": "indian-river-meetings",
    "name": "Indian River County meetings",
    "slug": "indian-river",
    "kind": "civicclerk",
    "tenant": "indianrivercofl",
    "fips": "12061",
    "state": "FL",
    "label": "Indian River County CivicClerk",
    "api": "https://indianrivercofl.api.civicclerk.com/v1/Events",
    "portal": "https://indianrivercofl.portal.civicclerk.com",
}

CITRUS = {
    "id": "citrus-meetings",
    "name": "Citrus County meetings",
    "slug": "citrus",
    "kind": "civicclerk",
    "tenant": "citrusclerk",
    "fips": "12017",
    "state": "FL",
    "label": "Citrus County CivicClerk",
    "api": "https://citrusclerk.api.civicclerk.com/v1/Events",
    "portal": "https://citrusclerk.portal.civicclerk.com",
}

SUMTER = {
    "id": "sumter-meetings",
    "name": "Sumter County meetings",
    "slug": "sumter",
    "kind": "civicclerk",
    "tenant": "sumterclerkfl",
    "fips": "12119",
    "state": "FL",
    "label": "Sumter County CivicClerk",
    "api": "https://sumterclerkfl.api.civicclerk.com/v1/Events",
    "portal": "https://sumterclerkfl.portal.civicclerk.com",
}

HIGHLANDS = {
    "id": "highlands-meetings",
    "name": "Highlands County meetings",
    "slug": "highlands",
    "kind": "civicclerk",
    "tenant": "highlandscofl",
    "fips": "12055",
    "state": "FL",
    "label": "Highlands County CivicClerk",
    "api": "https://highlandscofl.api.civicclerk.com/v1/Events",
    "portal": "https://highlandscofl.portal.civicclerk.com",
}

COUNTIES = (
    COLLIER,
    LEE,
    MIAMI_DADE,
    BROWARD,
    PALM_BEACH,
    ORANGE,
    HILLSBOROUGH,
    PINELLAS,
    SARASOTA,
    DUVAL,
    POLK,
    BREVARD,
    PASCO,
    VOLUSIA,
    SEMINOLE,
    MARION,
    LAKE,
    ST_LUCIE,
    ESCAMBIA,
    ALACHUA,
    CHARLOTTE,
    ST_JOHNS,
    MANATEE,
    OSCEOLA,
    LEON,
    CLAY,
    HERNANDO,
    OKALOOSA,
    BAY,
    SANTA_ROSA,
    MARTIN,
    INDIAN_RIVER,
    CITRUS,
    SUMTER,
    HIGHLANDS,
)

_MONTHS = {
    "january": 1,
    "february": 2,
    "march": 3,
    "april": 4,
    "may": 5,
    "june": 6,
    "july": 7,
    "august": 8,
    "september": 9,
    "october": 10,
    "november": 11,
    "december": 12,
    "jan": 1,
    "feb": 2,
    "mar": 3,
    "apr": 4,
    "jun": 6,
    "jul": 7,
    "aug": 8,
    "sep": 9,
    "oct": 10,
    "nov": 11,
    "dec": 12,
}


def run_collier_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, COLLIER)


def run_lee_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, LEE)


def run_miami_dade_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, MIAMI_DADE)


def run_broward_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, BROWARD)


def run_palm_beach_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, PALM_BEACH)


def run_orange_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, ORANGE)


def run_hillsborough_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, HILLSBOROUGH)


def run_pinellas_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, PINELLAS)


def run_sarasota_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, SARASOTA)


def run_duval_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, DUVAL)


def run_polk_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, POLK)


def run_brevard_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, BREVARD)


def run_pasco_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, PASCO)


def run_volusia_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, VOLUSIA)


def run_seminole_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, SEMINOLE)


def run_marion_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, MARION)


def run_lake_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, LAKE)


def run_st_lucie_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, ST_LUCIE)


def run_escambia_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, ESCAMBIA)


def run_alachua_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, ALACHUA)


def run_charlotte_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, CHARLOTTE)


def run_st_johns_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, ST_JOHNS)


def run_manatee_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, MANATEE)


def run_osceola_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, OSCEOLA)


def run_leon_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, LEON)


def run_clay_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, CLAY)


def run_hernando_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, HERNANDO)


def run_okaloosa_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, OKALOOSA)


def run_bay_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, BAY)


def run_santa_rosa_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, SANTA_ROSA)


def run_martin_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, MARTIN)


def run_indian_river_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, INDIAN_RIVER)


def run_citrus_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, CITRUS)


def run_sumter_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, SUMTER)


def run_highlands_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, HIGHLANDS)


def run_county_meetings(ctx: RunContext, county: dict) -> Outcome:
    state_path = ctx.state_dir / f"{county['id']}.json"
    state = load_state(state_path)
    start, end = _window(ctx, state)
    outcome = Outcome(checked=False)
    try:
        raw_events = _fetch_events(ctx, county, start, end)
    except HttpError as exc:
        fallback = county.get("fallback")
        if not fallback:
            outcome.errors.append(str(exc))
            save_state(state_path, {**state, "window": [start.isoformat(), end.isoformat()]})
            return outcome
        try:
            raw_events = _fetch_events(ctx, {**county, **fallback}, start, end)
            county = {**county, "label": fallback.get("label") or county["label"]}
        except HttpError as fallback_exc:
            outcome.errors.append(str(exc))
            outcome.errors.append(str(fallback_exc))
            save_state(state_path, {**state, "window": [start.isoformat(), end.isoformat()]})
            return outcome
    items: list[dict] = []
    rejected = 0
    for raw in raw_events:
        try:
            mapped = map_event(raw, county)
        except ValueError:
            rejected += 1
            continue
        if mapped is None:
            continue
        items.append(mapped)
    accepted, problems = publish_counties(ctx, county["id"], items)
    outcome.records += accepted
    outcome.errors.extend(problems)
    if rejected:
        outcome.errors.append(
            f"{rejected} {county['id']} events were skipped because they were incomplete."
        )
    state = {
        "window": [start.isoformat(), end.isoformat()],
        "completed_through": min(end, ctx.today).isoformat(),
        "fetched": len(raw_events),
    }
    save_state(state_path, state)
    outcome.checked = True
    log.info(
        "%s %s..%s: fetched %s published %s",
        county["id"],
        start,
        end,
        len(raw_events),
        accepted,
    )
    return outcome


def map_event(raw: dict, county: dict) -> dict | None:
    kind = county.get("kind") or "civicclerk"
    if kind == "civicclerk":
        return _map_civicclerk(raw, county)
    return _map_generic(raw, county)


def _map_civicclerk(raw: dict, county: dict) -> dict | None:
    if raw.get("isDeleted") is True:
        return None
    if str(raw.get("isPublished") or "").strip() != "Published":
        return None
    event_id = raw.get("id")
    if event_id is None or event_id == "":
        raise ValueError("CivicClerk event is missing id")
    title = _title(raw)
    if not title:
        raise ValueError(f"CivicClerk event {event_id} is missing a name")
    if title.lower().startswith("it test"):
        return None
    start = raw.get("startDateTime") or raw.get("eventDate")
    day = _event_date(start)
    if not day:
        raise ValueError(f"CivicClerk event {event_id} is missing a date")
    portal = county["portal"].rstrip("/")
    url = f"{portal}/event/{event_id}"
    category = raw.get("eventCategoryName") or raw.get("categoryName")
    summary = _plain(raw.get("eventDescription")) or _plain(category)
    return _meeting_item(
        county,
        event_id=str(event_id),
        title=title,
        day=day,
        url=url,
        summary=summary,
        document_type=_plain(raw.get("meetingTypeName")) or "Meeting",
    )


def _map_generic(raw: dict, county: dict) -> dict | None:
    event_id = raw.get("id")
    title = _plain(raw.get("title"))
    day = _event_date(raw.get("date"))
    url = _plain(raw.get("url"))
    if event_id is None or event_id == "" or not title or not day or not url:
        raise ValueError(f"{county['id']} event is missing id, title, date, or url")
    return _meeting_item(
        county,
        event_id=str(event_id),
        title=title,
        day=day,
        url=url,
        summary=_plain(raw.get("summary")),
        document_type=_plain(raw.get("documentType")) or "Meeting",
    )


def _meeting_item(
    county: dict,
    *,
    event_id: str,
    title: str,
    day: str,
    url: str,
    summary: str | None,
    document_type: str,
) -> dict:
    return {
        "id": f"fl-{county['slug']}-{event_id}",
        "kind": "meeting",
        "title": title,
        "date": day,
        "url": url,
        "source": county["label"],
        "summary": summary,
        "identifier": event_id,
        "chamber": None,
        "documentType": document_type,
        "commentsCloseOn": None,
        "effectiveOn": None,
        "agencies": None,
        "tags": [],
        "jurisdiction": county_jurisdiction(county["state"], county["fips"]),
    }


def _title(raw: dict) -> str:
    for key in ("eventName", "agendaName", "eventCategoryName"):
        value = raw.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def _plain(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    text = " ".join(value.split()).strip()
    return text or None


def _event_date(value: object) -> str | None:
    """CivicClerk stores the county's local wall time and suffixes it with Z."""
    if not isinstance(value, str) or len(value) < 10:
        return None
    day = value.strip()[:10]
    if len(day) != 10 or day[4] != "-" or day[7] != "-":
        parsed = _parse_human_date(value)
        return parsed
    year, month, date_day = day.split("-")
    if not (year.isdigit() and month.isdigit() and date_day.isdigit()):
        return None
    return day


def _parse_human_date(value: str) -> str | None:
    text = " ".join(value.replace(",", " ").split())
    match = re.search(
        r"\b([A-Za-z]+)\s+(\d{1,2})\s+(\d{4})\b",
        text,
    )
    if match:
        month = _MONTHS.get(match.group(1).lower())
        if month:
            return f"{int(match.group(3)):04d}-{month:02d}-{int(match.group(2)):02d}"
    match = re.search(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b", text)
    if match:
        return f"{int(match.group(3)):04d}-{int(match.group(1)):02d}-{int(match.group(2)):02d}"
    try:
        parsed = parsedate_to_datetime(value)
    except (TypeError, ValueError, IndexError):
        parsed = None
    if parsed:
        return parsed.date().isoformat()
    return None


def _window(ctx: RunContext, state: dict) -> tuple[date, date]:
    start = ctx.cli_start
    end = ctx.cli_end
    if start is None:
        cursor = state.get("completed_through")
        if isinstance(cursor, str) and len(cursor) >= 10:
            start = date.fromisoformat(cursor[:10]) - timedelta(days=1)
        else:
            start = ctx.today - timedelta(days=COUNTY_LOOKBACK_DAYS)
    if end is None:
        end = ctx.today + timedelta(days=AHEAD_DAYS)
    if end < start:
        raise SystemExit("County meeting --to date is before --from")
    return start, end


def _fetch_events(ctx: RunContext, county: dict, start: date, end: date) -> list[dict]:
    kind = county.get("kind") or "civicclerk"
    if kind == "civicclerk":
        return _fetch_civicclerk(ctx, county["api"], start, end)
    if kind == "legistar":
        return _fetch_legistar(ctx, county, start, end)
    if kind == "granicus":
        return _fetch_granicus(ctx, county, start, end)
    if kind == "pbc-agenda":
        return _fetch_pbc(ctx, county, start, end)
    if kind == "orange-meetings":
        return _fetch_orange(ctx, county, start, end)
    if kind == "volusia-agenda":
        return _fetch_volusia(ctx, county, start, end)
    if kind == "stjohns-agenda":
        return _fetch_stjohns(ctx, county, start, end)
    if kind == "onbase":
        return _fetch_onbase(ctx, county, start, end)
    if kind == "leon-agenda":
        return _fetch_leon(ctx, county, start, end)
    if kind == "primegov":
        return _fetch_primegov(ctx, county, start, end)
    if kind == "iqm2":
        return _fetch_iqm2(ctx, county, start, end)
    raise HttpError(f"{county['id']} has no collector")


def _fetch_civicclerk(ctx: RunContext, api: str, start: date, end: date) -> list[dict]:
    events: list[dict] = []
    seen: set[object] = set()
    skip = 0
    pages = 0
    while True:
        url = _events_url(api, start, end, skip)
        chunk_added = 0
        while url:
            pages += 1
            if pages > 200:
                raise HttpError(f"{api} county meeting paging did not finish")
            payload = ctx.client.get_json(url)
            rows = payload.get("value") if isinstance(payload, dict) else None
            if not isinstance(rows, list):
                raise HttpError(f"{api} did not return an OData value array")
            added = 0
            for row in rows:
                if not isinstance(row, dict):
                    continue
                event_id = row.get("id")
                if event_id in seen:
                    continue
                seen.add(event_id)
                events.append(row)
                added += 1
            chunk_added += added
            next_link = payload.get("@odata.nextLink") if isinstance(payload, dict) else None
            if isinstance(next_link, str) and next_link.strip():
                url = _same_host_link(api, next_link.strip())
                continue
            break
        if chunk_added < PAGE_SIZE:
            break
        skip = len(events)
    return events


def _fetch_legistar(ctx: RunContext, county: dict, start: date, end: date) -> list[dict]:
    params = {
        "$filter": (
            f"EventDate ge datetime'{start.isoformat()}' and "
            f"EventDate le datetime'{end.isoformat()}'"
        ),
        "$orderby": "EventDate desc",
        "$top": "200",
    }
    url = f"{county['api']}?{urlencode(params)}"
    payload = ctx.client.get_json_value(url, headers=BROWSER_HEADERS)
    if not isinstance(payload, list):
        raise HttpError(f"{county['api']} did not return a Legistar event array")
    events: list[dict] = []
    for row in payload:
        if not isinstance(row, dict):
            continue
        event_id = row.get("EventId")
        title = _plain(row.get("EventBodyName")) or _plain(row.get("EventComment"))
        day = _event_date(row.get("EventDate"))
        link = _plain(row.get("EventInSiteURL")) or county["portal"]
        if event_id is None or not title or not day:
            continue
        agenda = _plain(row.get("EventAgendaFile"))
        events.append(
            {
                "id": str(event_id),
                "title": title,
                "date": day,
                "url": agenda or link,
                "summary": _plain(row.get("EventComment")),
                "documentType": "Meeting",
            }
        )
    return events


def _fetch_granicus(ctx: RunContext, county: dict, start: date, end: date) -> list[dict]:
    xml_text = ctx.client.get_text(county["api"], headers=BROWSER_HEADERS)
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise HttpError(f"{county['api']} did not return RSS") from exc
    events: list[dict] = []
    for item in root.findall("./channel/item"):
        title = _plain(item.findtext("title"))
        link = _plain(item.findtext("link"))
        guid = _plain(item.findtext("guid")) or link
        day = _parse_human_date(title or "") or _event_date(item.findtext("pubDate") or "")
        if not title or not link or not day or not guid:
            continue
        if day < start.isoformat() or day > end.isoformat():
            continue
        events.append(
            {
                "id": re.sub(r"[^A-Za-z0-9_-]+", "-", guid)[:80],
                "title": title,
                "date": day,
                "url": link,
                "summary": _plain(item.findtext("description")),
                "documentType": "Agenda",
            }
        )
    return events


def _fetch_pbc(ctx: RunContext, county: dict, start: date, end: date) -> list[dict]:
    html = ctx.client.get_text(county["api"], headers=BROWSER_HEADERS)
    events: list[dict] = []
    seen: set[str] = set()
    pattern = re.compile(
        r'href="(https?://[^"]*Agenda(?:_Master)?/?(20\d{6})[^"]*\.pdf)"[^>]*>([^<]+)',
        re.IGNORECASE,
    )
    for match in pattern.finditer(html):
        href, stamp, label = match.group(1), match.group(2), match.group(3)
        day = f"{stamp[0:4]}-{stamp[4:6]}-{stamp[6:8]}"
        if day < start.isoformat() or day > end.isoformat():
            continue
        if stamp in seen:
            continue
        seen.add(stamp)
        url = href.replace("http://", "https://")
        title = _plain(label) or f"Palm Beach County agenda {day}"
        events.append(
            {
                "id": stamp,
                "title": title,
                "date": day,
                "url": url,
                "summary": "Official Palm Beach County Commission agenda.",
                "documentType": "Agenda",
            }
        )
    master = re.compile(
        r'href="(https://discover\.pbc\.gov/countycommissioners/Agenda_Master/(20\d{6})\.pdf)"',
        re.IGNORECASE,
    )
    for match in master.finditer(html):
        href, stamp = match.group(1), match.group(2)
        if stamp in seen:
            continue
        day = f"{stamp[0:4]}-{stamp[4:6]}-{stamp[6:8]}"
        if day < start.isoformat() or day > end.isoformat():
            continue
        seen.add(stamp)
        events.append(
            {
                "id": stamp,
                "title": f"Palm Beach County Commission agenda {day}",
                "date": day,
                "url": href,
                "summary": "Official Palm Beach County Commission agenda.",
                "documentType": "Agenda",
            }
        )
    return events


def _fetch_orange(ctx: RunContext, county: dict, start: date, end: date) -> list[dict]:
    html = ctx.client.get_text(county["api"], headers=BROWSER_HEADERS)
    events: list[dict] = []
    pattern = re.compile(
        r'href="(/Mod/meetings/1/\d+)"[^>]*>([^<]+)</a>',
        re.IGNORECASE,
    )
    for match in pattern.finditer(html):
        path, label = match.group(1), match.group(2)
        day = _parse_human_date(label)
        if not day or day < start.isoformat() or day > end.isoformat():
            continue
        meeting_id = path.rsplit("/", 1)[-1]
        events.append(
            {
                "id": meeting_id,
                "title": f"Orange County Commission meeting {label.strip()}",
                "date": day,
                "url": f"https://netapps.ocfl.net{path}",
                "summary": "Official Orange County Board of County Commissioners meeting.",
                "documentType": "Meeting",
            }
        )
    return events


def _fetch_volusia(ctx: RunContext, county: dict, start: date, end: date) -> list[dict]:
    html = ctx.client.get_text(county["api"], headers=BROWSER_HEADERS)
    events: list[dict] = []
    seen: set[str] = set()
    pattern = re.compile(
        r'<option value="(20\d{6})">(\d{1,2}/\d{1,2}/\d{4})</option>',
        re.IGNORECASE,
    )
    for match in pattern.finditer(html):
        stamp, label = match.group(1), match.group(2)
        day = f"{stamp[0:4]}-{stamp[4:6]}-{stamp[6:8]}"
        if day < start.isoformat() or day > end.isoformat():
            continue
        if stamp in seen:
            continue
        seen.add(stamp)
        events.append(
            {
                "id": stamp,
                "title": f"Volusia County Council agenda {label}",
                "date": day,
                "url": f"https://vcservices.vcgov.org/agenda/agendas/{stamp}/agenda.htm",
                "summary": "Official Volusia County Council meeting agenda.",
                "documentType": "Agenda",
            }
        )
    return events


def _fetch_stjohns(ctx: RunContext, county: dict, start: date, end: date) -> list[dict]:
    page = ctx.client.get_text(county["api"], headers=BROWSER_HEADERS)
    events: list[dict] = []
    seen: set[str] = set()
    for row in re.findall(r"<tr[\s\S]*?</tr>", page, re.IGNORECASE):
        text = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", row)).split())
        day = _parse_human_date(text)
        if not day or day < start.isoformat() or day > end.isoformat():
            continue
        agenda = re.search(
            r'href="(https://stjohnsclerk.com/wp-content/uploads/[^"]+\.pdf)"[^>]*>\s*Agenda',
            row,
            re.IGNORECASE,
        )
        if not agenda:
            continue
        url = agenda.group(1)
        event_id = url.rsplit("/", 1)[-1].removesuffix(".pdf")
        if event_id in seen:
            continue
        seen.add(event_id)
        special = "(Special)" in text
        title = (
            f"St. Johns County Board of County Commissioners special meeting {day}"
            if special
            else f"St. Johns County Board of County Commissioners agenda {day}"
        )
        events.append(
            {
                "id": event_id,
                "title": title,
                "date": day,
                "url": url,
                "summary": "Official St. Johns County Clerk Board of County Commissioners agenda.",
                "documentType": "Agenda",
            }
        )
    return events


def _fetch_onbase(ctx: RunContext, county: dict, start: date, end: date) -> list[dict]:
    params = {
        "dropid": str(county.get("dropid") or "4"),
        "dropsv": f"{start.month:02d}/{start.day:02d}/{start.year} 00:00:00",
        "dropev": f"{end.month:02d}/{end.day:02d}/{end.year} 00:00:00",
    }
    html = ctx.client.get_text(f"{county['api']}?{urlencode(params)}", headers=BROWSER_HEADERS)
    meetings = _onbase_meetings(html)
    portal = county["portal"].rstrip("/")
    events: list[dict] = []
    for row in meetings:
        if not isinstance(row, dict):
            continue
        event_id = row.get("ID")
        title = _plain(row.get("Name"))
        day = _event_date(row.get("Time") or row.get("TimeString") or "")
        if event_id is None or not title or not day:
            continue
        if "test meeting" in title.lower():
            continue
        if day < start.isoformat() or day > end.isoformat():
            continue
        if row.get("IsAgendaAvailable"):
            url = f"{portal}/Meetings/ViewMeeting?id={event_id}&doctype=1"
        else:
            url = f"{portal}/"
        events.append(
            {
                "id": str(event_id),
                "title": title,
                "date": day,
                "url": url,
                "summary": _plain(row.get("MeetingTypeName")),
                "documentType": "Meeting",
            }
        )
    return events


def _onbase_meetings(html: str) -> list[dict]:
    marker = '"Meetings":'
    idx = html.find(marker)
    if idx < 0:
        raise HttpError("OnBase Agenda Online search did not include a Meetings array")
    try:
        payload, _end = json.JSONDecoder().raw_decode(html[idx + len(marker) :])
    except ValueError as exc:
        raise HttpError("OnBase Agenda Online Meetings array was not valid JSON") from exc
    if not isinstance(payload, list):
        raise HttpError("OnBase Agenda Online Meetings value was not an array")
    return [row for row in payload if isinstance(row, dict)]


def _fetch_leon(ctx: RunContext, county: dict, start: date, end: date) -> list[dict]:
    page = ctx.client.get_text(county["api"])
    events: list[dict] = []
    seen: set[str] = set()
    for row in re.findall(r"<tr[\s\S]*?</tr>", page, re.IGNORECASE):
        view = re.search(r"view\('(\d+)'\)", row)
        if not view:
            continue
        cells = [
            " ".join(html.unescape(re.sub(r"<[^>]+>", " ", cell)).split())
            for cell in re.findall(r"<td[\s\S]*?</td>", row, re.IGNORECASE)
        ]
        if len(cells) < 5:
            continue
        day = _parse_human_date(cells[1])
        item_no = cells[2]
        title = cells[3]
        kind = cells[4]
        if item_no != "0" or kind != "Agenda" or not day or not title:
            continue
        if day < start.isoformat() or day > end.isoformat():
            continue
        event_id = view.group(1)
        if event_id in seen:
            continue
        seen.add(event_id)
        events.append(
            {
                "id": event_id,
                "title": f"Leon County Commission {title}",
                "date": day,
                "url": f"https://www2.leoncountyfl.gov/coadmin/agenda/view.asp?id={event_id}",
                "summary": "Official Leon County Board of County Commissioners agenda.",
                "documentType": "Agenda",
            }
        )
    return events


def _fetch_primegov(ctx: RunContext, county: dict, start: date, end: date) -> list[dict]:
    rows: list[dict] = []
    seen: set[object] = set()
    for year in range(start.year, end.year + 1):
        url = f"{county['api']}?year={year}"
        payload = ctx.client.get_json_value(url, headers=BROWSER_HEADERS)
        if not isinstance(payload, list):
            raise HttpError(f"{county['api']} did not return a PrimeGov meeting array")
        for row in payload:
            if isinstance(row, dict) and row.get("id") not in seen:
                seen.add(row.get("id"))
                rows.append(row)
    upcoming = county.get("upcoming")
    if upcoming:
        payload = ctx.client.get_json_value(upcoming, headers=BROWSER_HEADERS)
        if isinstance(payload, list):
            for row in payload:
                if isinstance(row, dict) and row.get("id") not in seen:
                    seen.add(row.get("id"))
                    rows.append(row)
    events: list[dict] = []
    host = urlsplit(county["portal"]).netloc
    for row in rows:
        event_id = row.get("id")
        title = _plain(row.get("title"))
        day = _event_date(row.get("dateTime") or row.get("date") or "")
        if event_id is None or not title or not day:
            continue
        if day < start.isoformat() or day > end.isoformat():
            continue
        template_id = None
        for document in row.get("documentList") or []:
            if isinstance(document, dict) and document.get("templateId") is not None:
                template_id = document.get("templateId")
                break
        if template_id is not None:
            url = f"https://{host}/Portal/Meeting?meetingTemplateId={template_id}"
        else:
            url = county["portal"]
        events.append(
            {
                "id": str(event_id),
                "title": title,
                "date": day,
                "url": url,
                "summary": _plain(row.get("location")),
                "documentType": "Meeting",
            }
        )
    return events


def _fetch_iqm2(ctx: RunContext, county: dict, start: date, end: date) -> list[dict]:
    events: list[dict] = []
    seen: set[str] = set()
    host = urlsplit(county["portal"]).scheme + "://" + urlsplit(county["portal"]).netloc
    for year in range(start.year, end.year + 1):
        url = f"{county['api']}?From=1/1/{year}&To=12/31/{year}"
        html = ctx.client.get_text(url, headers=BROWSER_HEADERS)
        pattern = re.compile(
            r'href="(/Citizens/Detail_Meeting\.aspx\?ID=(\d+))"[^>]*title="([^"]*)"[^>]*>'
            r"([^<]+)</a>",
            re.IGNORECASE,
        )
        for match in pattern.finditer(html):
            path, event_id, info, label = match.groups()
            day = _parse_human_date(label)
            if not day or day < start.isoformat() or day > end.isoformat():
                continue
            if event_id in seen:
                continue
            seen.add(event_id)
            board = _iqm2_field(info, "Board")
            meeting_type = _iqm2_field(info, "Type")
            title = " - ".join(part for part in (board, meeting_type) if part) or _plain(label)
            if not title:
                continue
            events.append(
                {
                    "id": event_id,
                    "title": title,
                    "date": day,
                    "url": f"{host}{path}",
                    "summary": _plain(label),
                    "documentType": "Meeting",
                }
            )
    return events


def _iqm2_field(info: str, label: str) -> str | None:
    text = html.unescape(info).replace("\xa0", " ")
    match = re.search(
        rf"{label}:\s*(.+?)(?=\s+(?:Board|Type|Status):|\s*$)",
        text,
        re.IGNORECASE | re.DOTALL,
    )
    return _plain(match.group(1)) if match else None


def _events_url(api: str, start: date, end: date, skip: int) -> str:
    filt = (
        f"startDateTime ge {start.isoformat()}T00:00:00Z and "
        f"startDateTime le {end.isoformat()}T23:59:59Z"
    )
    params = {
        "$filter": filt,
        "$orderby": "startDateTime",
        "$top": str(PAGE_SIZE),
        "$skip": str(skip),
    }
    return f"{api}?{urlencode(params)}"


def _same_host_link(api: str, link: str) -> str:
    api_host = urlsplit(api).netloc
    link_parts = urlsplit(link)
    if link_parts.scheme != "https" or link_parts.netloc != api_host:
        raise HttpError(f"{api} returned a next link for another host")
    return link

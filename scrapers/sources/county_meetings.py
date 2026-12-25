"""Florida county meeting collectors from official public portals.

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
from urllib.parse import quote, urlencode, urljoin, urlsplit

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

NASSAU = {
    "id": "nassau-meetings",
    "name": "Nassau County meetings",
    "slug": "nassau",
    "kind": "primegov",
    "fips": "12089",
    "state": "FL",
    "label": "Nassau County PrimeGov",
    "api": "https://nassaucountyfl.primegov.com/api/v2/PublicPortal/ListArchivedMeetings",
    "portal": "https://nassaucountyfl.primegov.com/public/portal",
    "upcoming": "https://nassaucountyfl.primegov.com/api/v2/PublicPortal/ListUpcomingMeetings",
}

MONROE = {
    "id": "monroe-meetings",
    "name": "Monroe County meetings",
    "slug": "monroe",
    "kind": "granicus",
    "fips": "12087",
    "state": "FL",
    "label": "Monroe County Granicus",
    "api": "https://monroecounty-fl.granicus.com/ViewPublisherRSS.php?view_id=1&mode=agendas",
    "portal": "https://monroecounty-fl.granicus.com/ViewPublisher.php?view_id=1",
}

PUTNAM = {
    "id": "putnam-meetings",
    "name": "Putnam County meetings",
    "slug": "putnam",
    "kind": "putnam-agenda",
    "fips": "12107",
    "state": "FL",
    "label": "Putnam County document viewer",
    "api": "https://apps.putnam-fl.com/bocc/putFileUploadViewer/main.php",
    "portal": "https://apps.putnam-fl.com/bocc/putFileUploadViewer/",
}

COLUMBIA = {
    "id": "columbia-meetings",
    "name": "Columbia County meetings",
    "slug": "columbia",
    "kind": "ical",
    "fips": "12023",
    "state": "FL",
    "label": "Columbia County meeting calendar",
    "api": "https://www.columbiacountyfla.com/MeetingCalendarFeed.ashx",
    "portal": "https://www.columbiacountyfla.com/MeetingCalendar.aspx",
}

WALTON = {
    "id": "walton-meetings",
    "name": "Walton County meetings",
    "slug": "walton",
    "kind": "civicweb",
    "fips": "12131",
    "state": "FL",
    "label": "Walton County CivicWeb",
    "api": "https://walton.civicweb.net/Services/MeetingsService.svc/meetings",
    "portal": "https://walton.civicweb.net/Portal/MeetingInformation.aspx",
}

FLAGLER = {
    "id": "flagler-meetings",
    "name": "Flagler County meetings",
    "slug": "flagler",
    "kind": "civicclerk",
    "tenant": "flaglercofl",
    "fips": "12035",
    "state": "FL",
    "label": "Flagler County CivicClerk",
    "api": "https://flaglercofl.api.civicclerk.com/v1/Events",
    "portal": "https://flaglercofl.portal.civicclerk.com",
}

SUWANNEE = {
    "id": "suwannee-meetings",
    "name": "Suwannee County meetings",
    "slug": "suwannee",
    "kind": "civicclerk",
    "tenant": "suwanneecofl",
    "fips": "12121",
    "state": "FL",
    "label": "Suwannee County CivicClerk",
    "api": "https://suwanneecofl.api.civicclerk.com/v1/Events",
    "portal": "https://suwanneecofl.portal.civicclerk.com",
}

HENDRY = {
    "id": "hendry-meetings",
    "name": "Hendry County meetings",
    "slug": "hendry",
    "kind": "civicweb",
    "fips": "12051",
    "state": "FL",
    "label": "Hendry County CivicWeb",
    "api": "https://hendryfla.civicweb.net/Services/MeetingsService.svc/meetings",
    "portal": "https://hendryfla.civicweb.net/Portal/MeetingInformation.aspx",
}

LEVY = {
    "id": "levy-meetings",
    "name": "Levy County meetings",
    "slug": "levy",
    "kind": "civicclerk",
    "tenant": "levycofl",
    "fips": "12075",
    "state": "FL",
    "label": "Levy County CivicClerk",
    "api": "https://levycofl.api.civicclerk.com/v1/Events",
    "portal": "https://levycofl.portal.civicclerk.com",
}

OKEECHOBEE = {
    "id": "okeechobee-meetings",
    "name": "Okeechobee County meetings",
    "slug": "okeechobee",
    "kind": "granicus",
    "fips": "12093",
    "state": "FL",
    "label": "Okeechobee County Granicus",
    "api": "https://okeechobee.granicus.com/ViewPublisherRSS.php?view_id=1&mode=agendas",
    "portal": "https://okeechobee.granicus.com/ViewPublisher.php?view_id=1",
}

WAKULLA = {
    "id": "wakulla-meetings",
    "name": "Wakulla County meetings",
    "slug": "wakulla",
    "kind": "wakulla-agenda",
    "fips": "12129",
    "state": "FL",
    "label": "Wakulla County board meetings",
    "api": "https://www.mywakulla.com/board_meetings/2026_board_meetings.php",
    "portal": "https://www.mywakulla.com/board_meetings/",
    "pages": (
        "https://www.mywakulla.com/board_meetings/2026_board_meetings.php",
        "https://www.mywakulla.com/board_meetings/2027_board_meetings.php",
    ),
}

DESOTO = {
    "id": "desoto-meetings",
    "name": "DeSoto County meetings",
    "slug": "desoto",
    "kind": "legistar",
    "fips": "12027",
    "state": "FL",
    "label": "DeSoto County Legistar",
    "api": "https://webapi.legistar.com/v1/desotobocc/events",
    "portal": "https://desotobocc.legistar.com/Calendar.aspx",
}

HARDEE = {
    "id": "hardee-meetings",
    "name": "Hardee County meetings",
    "slug": "hardee",
    "kind": "granicus",
    "fips": "12049",
    "state": "FL",
    "label": "Hardee County Granicus",
    "api": "https://hardeecountyfl.granicus.com/ViewPublisherRSS.php?view_id=1&mode=agendas",
    "portal": "https://hardeecountyfl.granicus.com/ViewPublisher.php?view_id=1",
}

JACKSON = {
    "id": "jackson-meetings",
    "name": "Jackson County meetings",
    "slug": "jackson",
    "kind": "civicclerk",
    "tenant": "jacksoncofl",
    "fips": "12063",
    "state": "FL",
    "label": "Jackson County CivicClerk",
    "api": "https://jacksoncofl.api.civicclerk.com/v1/Events",
    "portal": "https://jacksoncofl.portal.civicclerk.com",
}

WASHINGTON = {
    "id": "washington-meetings",
    "name": "Washington County meetings",
    "slug": "washington",
    "kind": "civicweb",
    "fips": "12133",
    "state": "FL",
    "label": "Washington County CivicWeb",
    "api": "https://washingtonfl.community.diligentoneplatform.com/Services/MeetingsService.svc/meetings",
    "portal": "https://washingtonfl.community.diligentoneplatform.com/Portal/MeetingInformation.aspx",
}

TAYLOR = {
    "id": "taylor-meetings",
    "name": "Taylor County meetings",
    "slug": "taylor",
    "kind": "civicclerk",
    "tenant": "taylorcofl",
    "fips": "12123",
    "state": "FL",
    "label": "Taylor County CivicClerk",
    "api": "https://taylorcofl.api.civicclerk.com/v1/Events",
    "portal": "https://taylorcofl.portal.civicclerk.com",
}

GADSDEN = {
    "id": "gadsden-meetings",
    "name": "Gadsden County meetings",
    "slug": "gadsden",
    "kind": "granicus",
    "fips": "12039",
    "state": "FL",
    "label": "Gadsden County Granicus",
    "api": "https://gadsdencountyfl.granicus.com/ViewPublisherRSS.php?view_id=1&mode=agendas",
    "portal": "https://gadsdencountyfl.granicus.com/ViewPublisher.php?view_id=1",
}

HOLMES = {
    "id": "holmes-meetings",
    "name": "Holmes County meetings",
    "slug": "holmes",
    "kind": "holmes-agenda",
    "fips": "12059",
    "state": "FL",
    "label": "Holmes County Commission agendas",
    "api": "https://holmescountyfla.com/agendas/",
    "portal": "https://holmescountyfla.com/agendas/",
}

JEFFERSON = {
    "id": "jefferson-meetings",
    "name": "Jefferson County meetings",
    "slug": "jefferson",
    "kind": "towncloud",
    "tenant": "jefferson-county-fl",
    "fips": "12065",
    "state": "FL",
    "label": "Jefferson County TownCloud agendas",
    "api": "https://towncloud.io/go/jefferson-county-fl/agendas/archive",
    "portal": "https://towncloud.io/go/jefferson-county-fl/agendas/archive",
}

GLADES = {
    "id": "glades-meetings",
    "name": "Glades County meetings",
    "slug": "glades",
    "kind": "glades-agenda",
    "fips": "12043",
    "state": "FL",
    "label": "Glades County Commission agendas",
    "api": "https://www.myglades.com/commissioners/current_agenda.php",
    "portal": "https://www.myglades.com/commissioners/current_agenda.php",
}

FRANKLIN = {
    "id": "franklin-meetings",
    "name": "Franklin County meetings",
    "slug": "franklin",
    "kind": "franklin-agenda",
    "fips": "12037",
    "state": "FL",
    "label": "Franklin County Commission agendas",
    "api": "https://www.franklincountyflorida.com/resources/agendas-minutes/",
    "portal": "https://www.franklincountyflorida.com/resources/agendas-minutes/",
}

LIBERTY = {
    "id": "liberty-meetings",
    "name": "Liberty County meetings",
    "slug": "liberty",
    "kind": "liberty-agenda",
    "fips": "12077",
    "state": "FL",
    "label": "Liberty County Commission agendas",
    "api": "https://libertycountyfl.org/clerk-to-the-board/agendas-minutes/",
    "portal": "https://libertycountyfl.org/clerk-to-the-board/agendas-minutes/",
}

DIXIE = {
    "id": "dixie-meetings",
    "name": "Dixie County meetings",
    "slug": "dixie",
    "kind": "dixie-agenda",
    "fips": "12029",
    "state": "FL",
    "label": "Dixie County Clerk board records",
    "api": "https://dixieclerk.com/departments-services/clerk-services/board-minutes/",
    "portal": "https://dixieclerk.com/departments-services/clerk-services/board-minutes/",
}

GULF = {
    "id": "gulf-meetings",
    "name": "Gulf County meetings",
    "slug": "gulf",
    "kind": "civiclive",
    "fips": "12045",
    "state": "FL",
    "label": "Gulf County Commission agendas",
    "api": "https://www.gulfcounty-fl.gov/meeting/agendas",
    "portal": "https://www.gulfcounty-fl.gov/meeting/agendas",
    "service": "https://www.gulfcounty-fl.gov/portal/svc/ContentItemSvc.asmx/GetItemList",
}

MADISON = {
    "id": "madison-meetings",
    "name": "Madison County meetings",
    "slug": "madison",
    "kind": "civicweb",
    "fips": "12079",
    "state": "FL",
    "label": "Madison County CivicWeb",
    "api": "https://madisoncountyfl.community.diligentoneplatform.com/Services/MeetingsService.svc/meetings",
    "portal": "https://madisoncountyfl.community.diligentoneplatform.com/Portal/MeetingInformation.aspx",
}

CALHOUN = {
    "id": "calhoun-meetings",
    "name": "Calhoun County meetings",
    "slug": "calhoun",
    "kind": "towncloud",
    "tenant": "calhoun-county-fl",
    "fips": "12013",
    "state": "FL",
    "label": "Calhoun County TownCloud agendas",
    "api": "https://towncloud.io/go/calhoun-county-fl/agendas/archive",
    "portal": "https://towncloud.io/go/calhoun-county-fl/agendas/archive",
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
    NASSAU,
    MONROE,
    PUTNAM,
    COLUMBIA,
    WALTON,
    FLAGLER,
    SUWANNEE,
    HENDRY,
    LEVY,
    OKEECHOBEE,
    WAKULLA,
    DESOTO,
    HARDEE,
    JACKSON,
    WASHINGTON,
    TAYLOR,
    GADSDEN,
    HOLMES,
    JEFFERSON,
    GLADES,
    FRANKLIN,
    LIBERTY,
    DIXIE,
    GULF,
    MADISON,
    CALHOUN,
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


def run_nassau_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, NASSAU)


def run_monroe_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, MONROE)


def run_putnam_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, PUTNAM)


def run_columbia_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, COLUMBIA)


def run_walton_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, WALTON)


def run_flagler_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, FLAGLER)


def run_suwannee_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, SUWANNEE)


def run_hendry_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, HENDRY)


def run_levy_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, LEVY)


def run_okeechobee_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, OKEECHOBEE)


def run_wakulla_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, WAKULLA)


def run_desoto_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, DESOTO)


def run_hardee_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, HARDEE)


def run_jackson_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, JACKSON)


def run_washington_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, WASHINGTON)


def run_taylor_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, TAYLOR)


def run_gadsden_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, GADSDEN)


def run_holmes_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, HOLMES)


def run_jefferson_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, JEFFERSON)


def run_glades_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, GLADES)


def run_franklin_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, FRANKLIN)


def run_liberty_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, LIBERTY)


def run_dixie_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, DIXIE)


def run_gulf_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, GULF)


def run_madison_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, MADISON)


def run_calhoun_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, CALHOUN)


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
    if kind == "civicweb":
        return _fetch_civicweb(ctx, county, start, end)
    if kind == "ical":
        return _fetch_ical(ctx, county, start, end)
    if kind == "putnam-agenda":
        return _fetch_putnam(ctx, county, start, end)
    if kind == "wakulla-agenda":
        return _fetch_wakulla(ctx, county, start, end)
    if kind == "holmes-agenda":
        return _fetch_holmes(ctx, county, start, end)
    if kind == "towncloud":
        return _fetch_towncloud(ctx, county, start, end)
    if kind == "glades-agenda":
        return _fetch_glades(ctx, county, start, end)
    if kind == "franklin-agenda":
        return _fetch_franklin(ctx, county, start, end)
    if kind == "liberty-agenda":
        return _fetch_liberty(ctx, county, start, end)
    if kind == "dixie-agenda":
        return _fetch_dixie(ctx, county, start, end)
    if kind == "civiclive":
        return _fetch_civiclive(ctx, county, start, end)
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


def _fetch_civicweb(ctx: RunContext, county: dict, start: date, end: date) -> list[dict]:
    params = {"from": start.isoformat(), "to": end.isoformat()}
    payload = ctx.client.get_json_value(
        f"{county['api']}?{urlencode(params)}",
        headers=BROWSER_HEADERS,
    )
    if not isinstance(payload, list):
        raise HttpError(f"{county['api']} did not return a CivicWeb meeting array")
    portal = county["portal"]
    events: list[dict] = []
    for row in payload:
        if not isinstance(row, dict):
            continue
        event_id = row.get("Id")
        title = _plain(row.get("Name")) or _plain(row.get("CleanName"))
        day = _event_date(row.get("MeetingDate") or row.get("MeetingDateTime") or "")
        if event_id is None or not title or not day:
            continue
        if day < start.isoformat() or day > end.isoformat():
            continue
        events.append(
            {
                "id": str(event_id),
                "title": title,
                "date": day,
                "url": f"{portal}?Org=Cal&id={event_id}",
                "summary": _plain(row.get("MeetingLocation")),
                "documentType": "Meeting",
            }
        )
    return events


def _fetch_ical(ctx: RunContext, county: dict, start: date, end: date) -> list[dict]:
    text = ctx.client.get_text(county["api"], headers=BROWSER_HEADERS)
    unfolded = re.sub(r"\r?\n[ \t]", "", text)
    events: list[dict] = []
    seen: set[str] = set()
    for block in unfolded.split("BEGIN:VEVENT")[1:]:
        body = block.split("END:VEVENT", 1)[0]
        fields = _ical_fields(body)
        title = _plain(fields.get("SUMMARY"))
        day = _ical_day(fields.get("DTSTART"))
        url = _ical_url(fields) or county["portal"]
        uid = _plain(fields.get("UID")) or f"{day}-{title}"
        status = (fields.get("STATUS") or "").strip().upper()
        if not title or not day or not uid:
            continue
        if status == "CANCELLED":
            continue
        if _ical_skip_title(title):
            continue
        if day < start.isoformat() or day > end.isoformat():
            continue
        event_id = re.sub(r"[^A-Za-z0-9_-]+", "-", uid)[:80]
        if event_id in seen:
            continue
        seen.add(event_id)
        events.append(
            {
                "id": event_id,
                "title": title.replace("\\,", ",").replace("\\n", " "),
                "date": day,
                "url": url,
                "summary": _plain(fields.get("LOCATION")),
                "documentType": "Meeting",
            }
        )
    return events


def _ical_fields(block: str) -> dict[str, str]:
    fields: dict[str, str] = {}
    for line in block.splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        name = key.split(";", 1)[0].strip().upper()
        if name and name not in fields:
            fields[name] = value.strip()
    return fields


def _ical_day(value: str | None) -> str | None:
    if not value:
        return None
    digits = re.sub(r"[^0-9]", "", value)
    if len(digits) < 8:
        return None
    return f"{digits[0:4]}-{digits[4:6]}-{digits[6:8]}"


def _ical_url(fields: dict[str, str]) -> str | None:
    direct = _plain(fields.get("URL"))
    if direct and direct.startswith("http"):
        return direct
    description = fields.get("DESCRIPTION") or ""
    match = re.search(r"URL:\s*(https://[^\s\\]+)", description)
    return _plain(match.group(1)) if match else None


def _ical_skip_title(title: str) -> bool:
    lowered = title.lower()
    return (
        lowered.startswith("holiday")
        or "county offices closed" in lowered
        or lowered.startswith("n/a")
    )


def _fetch_putnam(ctx: RunContext, county: dict, start: date, end: date) -> list[dict]:
    events: list[dict] = []
    seen: set[str] = set()
    for year in range(start.year, end.year + 1):
        page = 1
        while page <= 20:
            params = {
                "request": "SEARCHUPLOADS",
                "step": "search",
                "year": str(year),
                "DocumentType": "1",
                "MeetingType": "1",
                "show": "100",
                "page": str(page),
            }
            html_text = ctx.client.get_text(
                f"{county['api']}?{urlencode(params)}",
                headers=BROWSER_HEADERS,
            )
            rows = _putnam_rows(html_text)
            if not rows:
                break
            for event_id, label in rows:
                day = _parse_human_date(label)
                title = _plain(label)
                if not day or not title or event_id in seen:
                    continue
                if day < start.isoformat() or day > end.isoformat():
                    continue
                url = _putnam_document_url(ctx, county, event_id)
                if not url:
                    continue
                seen.add(event_id)
                events.append(
                    {
                        "id": event_id,
                        "title": title,
                        "date": day,
                        "url": url,
                        "summary": "Official Putnam County Board of County Commissioners agenda.",
                        "documentType": "Agenda",
                    }
                )
            if f"page={page + 1}" not in html_text and f"page={page + 1}&" not in html_text:
                if len(rows) < 100:
                    break
            page += 1
    return events


def _putnam_rows(html_text: str) -> list[tuple[str, str]]:
    rows: list[tuple[str, str]] = []
    pattern = re.compile(
        r'<td class="hidden" id="id">(\d+)</td>\s*'
        r'<td class="docLabel">([^<]*)</td>',
        re.IGNORECASE,
    )
    for match in pattern.finditer(html_text):
        event_id, label = match.group(1), html.unescape(match.group(2)).strip()
        if label:
            rows.append((event_id, label))
    return rows


def _putnam_document_url(ctx: RunContext, county: dict, event_id: str) -> str | None:
    post_form = getattr(ctx.client, "post_form", None)
    if post_form is None:
        return None
    raw = post_form(
        f"{county['api']}?request=AJAXCALLS&type=ViewDocument",
        body={"uploadID": event_id},
        headers=BROWSER_HEADERS,
    )
    filename = _plain(raw)
    if not filename or "/" in filename or "\\" in filename:
        return None
    return f"https://apps.putnam-fl.com/imagetmp/{quote(filename)}"


def _fetch_wakulla(ctx: RunContext, county: dict, start: date, end: date) -> list[dict]:
    pages = county.get("pages") or (county["api"],)
    chosen: dict[str, dict] = {}
    for page_url in pages:
        html_text = ctx.client.get_text(page_url, headers=BROWSER_HEADERS)
        for href, label in re.findall(
            r'<a[^>]+href="([^"]+\.pdf[^"]*)"[^>]*>(.*?)</a>',
            html_text,
            re.IGNORECASE | re.DOTALL,
        ):
            text = _plain(html.unescape(re.sub(r"<[^>]+>", " ", label))) or _plain(
                html.unescape(href)
            )
            if not text or "agenda" not in text.lower():
                continue
            day = _parse_wakulla_date(text) or _parse_wakulla_date(href)
            if not day or day < start.isoformat() or day > end.isoformat():
                continue
            filename = href.split("?", 1)[0]
            url = urljoin("https://www.mywakulla.com/", quote(filename, safe="/:"))
            current = chosen.get(day + "|" + _wakulla_meeting_key(text))
            final = "final" in text.lower()
            if current and current.get("final") and not final:
                continue
            event_id = re.sub(r"[^A-Za-z0-9_-]+", "-", filename)[:80]
            chosen[day + "|" + _wakulla_meeting_key(text)] = {
                "id": event_id,
                "title": text,
                "date": day,
                "url": url,
                "summary": "Official Wakulla County Board of County Commissioners agenda.",
                "documentType": "Agenda",
                "final": final,
            }
    events = []
    for row in chosen.values():
        row.pop("final", None)
        events.append(row)
    return events


def _wakulla_meeting_key(text: str) -> str:
    lowered = text.lower()
    if "special" in lowered:
        return "special"
    if "swearing" in lowered:
        return "swearing"
    return "regular"


def _parse_wakulla_date(value: str) -> str | None:
    text = " ".join(value.replace(".", " ").replace(",", " ").split())
    parsed = _parse_human_date(text)
    if parsed:
        return parsed
    match = re.search(
        r"\b(\d{1,2})[./-](\d{1,2})[./-](\d{2,4})\b",
        text,
    )
    if not match:
        return None
    month, day, year = (int(match.group(1)), int(match.group(2)), int(match.group(3)))
    if year < 100:
        year += 2000
    if not (1 <= month <= 12 and 1 <= day <= 31):
        return None
    return f"{year:04d}-{month:02d}-{day:02d}"


def _fetch_holmes(ctx: RunContext, county: dict, start: date, end: date) -> list[dict]:
    events: list[dict] = []
    seen: set[str] = set()
    page = 1
    while page <= 30:
        url = county["api"] if page == 1 else f"{county['api']}?sf_paged={page}"
        html_text = ctx.client.get_text(url, headers=BROWSER_HEADERS)
        rows = re.findall(r"<tr[\s\S]*?</tr>", html_text, re.IGNORECASE)
        added = 0
        oldest: str | None = None
        for row in rows:
            text = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", row)).split())
            day = _parse_human_date(text)
            if not day:
                continue
            oldest = day if oldest is None or day < oldest else oldest
            if day < start.isoformat() or day > end.isoformat():
                continue
            hrefs = re.findall(r'href="(https://holmescountyfla.com/[^"]+)"', row, re.IGNORECASE)
            document = next(
                (
                    href
                    for href in hrefs
                    if "/wp-content/uploads/" in href
                    and "docs.google.com" not in href
                ),
                None,
            )
            detail = next((href for href in hrefs if "/agendas/" in href), None)
            link = document or detail
            title = _plain(text.replace(" Agenda", " "))
            if not link or not title:
                continue
            event_id = re.sub(r"[^A-Za-z0-9_-]+", "-", link.rsplit("/", 1)[-1])[:80]
            if event_id in seen:
                continue
            seen.add(event_id)
            events.append(
                {
                    "id": event_id,
                    "title": title,
                    "date": day,
                    "url": link,
                    "summary": "Official Holmes County Board of County Commissioners agenda.",
                    "documentType": "Agenda",
                }
            )
            added += 1
        if added == 0 and page > 1:
            break
        if oldest and oldest < start.isoformat():
            break
        if f"sf_paged={page + 1}" not in html_text:
            break
        page += 1
    return events


def _fetch_towncloud(ctx: RunContext, county: dict, start: date, end: date) -> list[dict]:
    page = ctx.client.get_text(county["api"], headers=BROWSER_HEADERS)
    token_match = re.search(r'csrf-token" content="([^"]+)"', page)
    class_match = re.search(r'data-table-class="([^"]+)"', page)
    context_match = re.search(r'data-context="([^"]+)"', page)
    if not token_match or not class_match or not context_match:
        raise HttpError(f"{county['api']} did not include a TownCloud agenda table")
    post_form = getattr(ctx.client, "post_form", None)
    if post_form is None:
        raise HttpError(f"{county['id']} TownCloud collector needs form POST support")
    tenant = county["tenant"]
    table_url = f"https://towncloud.io/go/{tenant}/agendas/table_data"
    events: list[dict] = []
    seen: set[str] = set()
    offset = 0
    total = None
    while offset <= 500:
        body = {
            "draw": "1",
            "start": str(offset),
            "length": "50",
            "order[0][column]": "1",
            "order[0][dir]": "desc",
            "columns[0][data]": "name",
            "columns[1][data]": "meeting_date",
            "columns[2][data]": "downloads",
            "table_class": class_match.group(1),
            "context": html.unescape(context_match.group(1)),
            "menu_filters": "{}",
        }
        raw = post_form(
            table_url,
            body=body,
            headers={
                **BROWSER_HEADERS,
                "Accept": "application/json, text/javascript, */*; q=0.01",
                "X-Requested-With": "XMLHttpRequest",
                "X-CSRF-Token": token_match.group(1),
                "Referer": county["api"],
                "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
            },
        )
        try:
            payload = json.loads(raw)
        except ValueError as exc:
            raise HttpError(f"{table_url} did not return TownCloud agenda JSON") from exc
        rows = payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(rows, list):
            raise HttpError(f"{table_url} did not return a TownCloud agenda array")
        if total is None:
            total = int(payload.get("recordsTotal") or 0)
        if not rows:
            break
        oldest: str | None = None
        for row in rows:
            if not isinstance(row, dict):
                continue
            title = _plain(row.get("name"))
            day = _parse_human_date(str(row.get("meeting_date") or ""))
            downloads = str(row.get("downloads") or "")
            agenda = re.search(
                rf'href="(/go/{re.escape(tenant)}/agendas/(\d+)/[^"]*)"',
                downloads,
            )
            if not title or not day or not agenda:
                continue
            oldest = day if oldest is None or day < oldest else oldest
            if day < start.isoformat() or day > end.isoformat():
                continue
            event_id = agenda.group(2)
            if event_id in seen:
                continue
            seen.add(event_id)
            events.append(
                {
                    "id": event_id,
                    "title": title,
                    "date": day,
                    "url": f"https://towncloud.io/go/{tenant}/agendas/{event_id}",
                    "summary": _plain(row.get("meeting_date")),
                    "documentType": "Agenda",
                }
            )
        offset += len(rows)
        if total is not None and offset >= total:
            break
        if oldest and oldest < start.isoformat():
            break
    return events


def _fetch_glades(ctx: RunContext, county: dict, start: date, end: date) -> list[dict]:
    html_text = ctx.client.get_text(county["api"], headers=BROWSER_HEADERS)
    text = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", html_text)).split())
    day = _parse_human_date(text)
    if not day or day < start.isoformat() or day > end.isoformat():
        return []
    amended = re.search(
        r'href=\s*"([^"]*Amended Agenda[^"]+\.pdf[^"]*)"',
        html_text,
        re.IGNORECASE,
    )
    agenda = re.search(
        r'href=\s*"([^"]*Agenda[^"]+\.pdf[^"]*)"',
        html_text,
        re.IGNORECASE,
    )
    chosen = amended or agenda
    if not chosen:
        raise HttpError(f"{county['api']} did not include a current agenda PDF")
    href = html.unescape(chosen.group(1)).strip()
    url = urljoin("https://www.myglades.com/", quote(href, safe="/:?=&%"))
    title = (
        f"Glades County Board of County Commissioners amended agenda {day}"
        if amended
        else f"Glades County Board of County Commissioners agenda {day}"
    )
    event_id = re.sub(r"[^A-Za-z0-9_-]+", "-", href.split("?", 1)[0])[:80]
    return [
        {
            "id": event_id,
            "title": title,
            "date": day,
            "url": url,
            "summary": "Official Glades County Board of County Commissioners agenda.",
            "documentType": "Agenda",
        }
    ]


def _fetch_franklin(ctx: RunContext, county: dict, start: date, end: date) -> list[dict]:
    html_text = ctx.client.get_text(county["api"], headers=BROWSER_HEADERS)
    events: list[dict] = []
    seen: set[str] = set()
    for row in re.findall(r"<tr[\s\S]*?</tr>", html_text, re.IGNORECASE):
        cells = [
            " ".join(html.unescape(re.sub(r"<[^>]+>", " ", cell)).split())
            for cell in re.findall(r"<td[\s\S]*?</td>", row, re.IGNORECASE)
        ]
        if len(cells) < 5:
            continue
        group, meeting_type, date_label, document_type, _download = cells[:5]
        if document_type.lower() != "agenda":
            continue
        day = _parse_human_date(date_label)
        href_match = re.search(r'href="([^"]+)"', row, re.IGNORECASE)
        if not day or not href_match:
            continue
        if day < start.isoformat() or day > end.isoformat():
            continue
        url = urljoin(county["portal"], html.unescape(href_match.group(1)))
        event_id = re.sub(r"[^A-Za-z0-9_-]+", "-", url.rstrip("/").rsplit("/", 1)[-1])[:80]
        if event_id in seen:
            continue
        seen.add(event_id)
        title = f"Franklin County {group} {meeting_type} agenda {day}"
        events.append(
            {
                "id": event_id,
                "title": title,
                "date": day,
                "url": url,
                "summary": "Official Franklin County Board of County Commissioners agenda.",
                "documentType": "Agenda",
            }
        )
    return events


def _meeting_cards(html_text: str) -> list[str]:
    return re.findall(
        r'<div class="flex flex-wrap items-center gap-2[\s\S]*?</div>\s*</div>',
        html_text,
        re.IGNORECASE,
    )


def _fetch_liberty(ctx: RunContext, county: dict, start: date, end: date) -> list[dict]:
    html_text = ctx.client.get_text(county["api"], headers=BROWSER_HEADERS)
    events: list[dict] = []
    seen: set[str] = set()
    for card in _meeting_cards(html_text):
        date_match = re.search(
            r'<span class="uppercase tracking-widest text-sm">([^<]+)</span>',
            card,
        )
        title_match = re.search(
            r'<span class="text-lg font-bold text-primary block">([^<]+)</span>',
            card,
        )
        agenda = re.search(
            r'href="(https://towncloud.io/go/liberty-county-fl/agendas/\d+)"[^>]*>\s*Agenda\s*<',
            card,
            re.IGNORECASE,
        )
        if not date_match or not title_match or not agenda:
            continue
        day = _parse_human_date(date_match.group(1))
        title = _plain(html.unescape(title_match.group(1)))
        url = agenda.group(1)
        if not day or not title:
            continue
        if day < start.isoformat() or day > end.isoformat():
            continue
        event_id = url.rstrip("/").rsplit("/", 1)[-1]
        if event_id in seen:
            continue
        seen.add(event_id)
        events.append(
            {
                "id": event_id,
                "title": title,
                "date": day,
                "url": url,
                "summary": "Official Liberty County Board of County Commissioners agenda.",
                "documentType": "Agenda",
            }
        )
    return events


def _fetch_dixie(ctx: RunContext, county: dict, start: date, end: date) -> list[dict]:
    html_text = ctx.client.get_text(county["api"], headers=BROWSER_HEADERS)
    events: list[dict] = []
    seen: set[str] = set()
    for card in _meeting_cards(html_text):
        date_match = re.search(
            r'<span class="uppercase tracking-widest text-sm"[^>]*>([^<]+)</span>',
            card,
        )
        title_match = re.search(
            r'<span class="text-lg font-bold text-primary block"[^>]*>([^<]+)</span>',
            card,
        )
        pdf = re.search(
            r'href="(https://dixie-clerk\.s3\.amazonaws\.com/uploads/[^"]+\.pdf)"',
            card,
            re.IGNORECASE,
        )
        if not date_match or not title_match or not pdf:
            continue
        title = _plain(html.unescape(title_match.group(1)))
        day = _parse_human_date(date_match.group(1)) or _parse_human_date(title or "")
        url = pdf.group(1)
        if not day or not title:
            continue
        if "cancelled" in title.lower():
            continue
        if day < start.isoformat() or day > end.isoformat():
            continue
        event_id = re.sub(r"[^A-Za-z0-9_-]+", "-", url.rsplit("/", 1)[-1])[:80]
        if event_id in seen:
            continue
        seen.add(event_id)
        events.append(
            {
                "id": event_id,
                "title": title,
                "date": day,
                "url": url,
                "summary": "Official Dixie County Clerk Board of County Commissioners record.",
                "documentType": "Agenda",
            }
        )
    return events


def _fetch_civiclive(ctx: RunContext, county: dict, start: date, end: date) -> list[dict]:
    page = ctx.client.get_text(county["api"], headers=BROWSER_HEADERS)
    match = re.search(
        r"new ContentItemListUI\('(\d+)', null, '\[\]', (\{.*?\})\, selectMultiSwitch",
        page,
    )
    if not match:
        raise HttpError(f"{county['api']} did not include a CivicLive document list")
    folder_id = int(match.group(1))
    params = match.group(2)
    post_json = getattr(ctx.client, "post_json", None)
    if post_json is None:
        raise HttpError(f"{county['id']} CivicLive collector needs JSON POST support")
    headers = {
        **BROWSER_HEADERS,
        "Content-Type": "application/json; charset=utf-8",
        "requestFrom": "contentItem",
        "Accept": "application/json",
    }
    root_items = _civiclive_items(post_json, county["service"], folder_id, params, headers)
    events: list[dict] = []
    seen: set[str] = set()
    years = {str(year) for year in range(start.year, end.year + 1)}
    folders = [
        row
        for row in root_items
        if str(row.get("Type") or "") == "content_folder"
        and any(year in str(row.get("Name") or "") for year in years)
    ]
    files = list(root_items)
    for folder in folders:
        child_id = folder.get("ObjectId") or folder.get("ItemId")
        if child_id is None:
            continue
        files.extend(
            _civiclive_items(post_json, county["service"], int(child_id), params, headers)
        )
    for row in files:
        if str(row.get("Type") or "") != "content_item":
            continue
        title = _plain(row.get("Title") or row.get("Name"))
        day = _parse_human_date(title or "")
        url = _plain(row.get("DownloadLink") or row.get("Link"))
        event_id = row.get("ObjectId") or row.get("ItemId")
        if not title or not day or not url or event_id is None:
            continue
        if day < start.isoformat() or day > end.isoformat():
            continue
        key = str(event_id)
        if key in seen:
            continue
        seen.add(key)
        events.append(
            {
                "id": key,
                "title": title,
                "date": day,
                "url": url,
                "summary": "Official Gulf County Board of County Commissioners agenda.",
                "documentType": "Agenda",
            }
        )
    return events


def _civiclive_items(
    post_json,
    service: str,
    folder_id: int,
    params: str,
    headers: dict[str, str],
) -> list[dict]:
    payload = post_json(
        service,
        body={"parentId": folder_id, "Params": params},
        headers=headers,
    )
    data = payload.get("d") if isinstance(payload, dict) else None
    rows = data.get("DataObject") if isinstance(data, dict) else None
    if not isinstance(rows, list):
        raise HttpError(f"{service} did not return a CivicLive item array")
    return [row for row in rows if isinstance(row, dict)]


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

import json
from datetime import date

from scrapers.geo import county_pack, coverage_payload, load_florida_counties
from scrapers.runner import parse_sources
from scrapers.sources.county_meetings import (
    BAY,
    CLAY,
    COLLIER,
    COLUMBIA,
    COUNTIES,
    DUVAL,
    HIGHLANDS,
    LEON,
    MANATEE,
    OKALOOSA,
    OSCEOLA,
    PUTNAM,
    ST_JOHNS,
    VOLUSIA,
    WAKULLA,
    WALTON,
    map_event,
    run_county_meetings,
)
from scrapers.store import load_feed
from tests.support import make_context


class RouteClient:
    def __init__(self, payload: dict) -> None:
        self.payload = payload
        self.urls: list[str] = []

    def get_json(self, url: str, *, params=None, headers=None) -> dict:
        self.urls.append(url)
        return self.payload


def test_parse_sources_includes_live_county_collectors() -> None:
    selected = parse_sources("all")
    assert "collier-meetings" in selected
    assert parse_sources("counties") == [county["id"] for county in COUNTIES]
    assert "duval-meetings" in parse_sources("counties")
    assert "volusia-meetings" in parse_sources("counties")
    assert "charlotte-meetings" in parse_sources("counties")
    assert "st-johns-meetings" in parse_sources("counties")
    assert "manatee-meetings" in parse_sources("counties")
    assert "leon-meetings" in parse_sources("counties")
    assert "highlands-meetings" in parse_sources("counties")
    assert "nassau-meetings" in parse_sources("counties")
    assert "flagler-meetings" in parse_sources("counties")
    assert "taylor-meetings" in parse_sources("counties")
    assert len(parse_sources("counties")) == 51


def test_florida_registry_lists_every_county() -> None:
    registry = load_florida_counties()
    counties = {row["fips"]: row for row in registry["counties"]}
    assert len(counties) == 67
    assert counties["12021"]["name"] == "Collier"
    assert counties["12021"]["status"] == "live"
    assert counties["12071"]["name"] == "Lee"
    live = [row for row in registry["counties"] if row["status"] == "live"]
    listed = [row for row in registry["counties"] if row["status"] == "listed"]
    assert counties["12003"]["status"] == "listed"
    assert counties["12031"]["status"] == "live"
    assert counties["12001"]["status"] == "live"
    assert counties["12109"]["status"] == "live"
    assert counties["12081"]["status"] == "live"
    assert counties["12073"]["status"] == "live"
    assert counties["12089"]["status"] == "live"
    assert counties["12035"]["status"] == "live"
    assert counties["12123"]["status"] == "live"
    assert counties["12003"]["status"] == "listed"
    assert {row["fips"] for row in live} == {county["fips"] for county in COUNTIES}
    pack = county_pack("12021")
    assert pack[0] == "12021"
    assert "12071" in pack
    payload = coverage_payload("2026-11-25T21:00:00-05:00")
    assert "12021" in payload["summary"]["live"]
    assert "12071" in payload["summary"]["live"]
    assert payload["summary"]["liveCount"] == len(live)
    assert payload["summary"]["listedCount"] == len(listed)
    assert payload["summary"]["liveCount"] + payload["summary"]["listedCount"] == 67


def test_map_event_sets_county_jurisdiction() -> None:
    item = map_event(
        {
            "id": 1507,
            "eventName": "Board of County Commissioners Meeting",
            "eventDescription": "Regular meeting",
            "startDateTime": "2026-01-27T14:00:00Z",
            "isPublished": "Published",
            "isDeleted": False,
            "meetingTypeName": "Regular Meeting",
        },
        COLLIER,
    )
    assert item is not None
    assert item["id"] == "fl-collier-1507"
    assert item["kind"] == "meeting"
    assert item["date"] == "2026-01-27"
    early = map_event(
        {
            "id": 1508,
            "eventName": "Early session",
            "startDateTime": "2026-12-08T00:30:00Z",
            "isPublished": "Published",
            "isDeleted": False,
        },
        COLLIER,
    )
    assert early is not None
    assert early["date"] == "2026-12-08"
    assert item["url"] == "https://colliercofl.portal.civicclerk.com/event/1507"
    assert item["jurisdiction"] == {
        "level": "county",
        "state": "FL",
        "countyFips": "12021",
    }


def test_map_event_skips_unpublished_and_deleted() -> None:
    unpublished = map_event(
        {
            "id": 1,
            "eventName": "Draft",
            "startDateTime": "2026-01-27T14:00:00Z",
            "isPublished": "Draft",
        },
        COLLIER,
    )
    deleted = map_event(
        {
            "id": 2,
            "eventName": "Gone",
            "startDateTime": "2026-01-27T14:00:00Z",
            "isPublished": "Published",
            "isDeleted": True,
        },
        COLLIER,
    )
    assert unpublished is None
    assert deleted is None


def test_county_collector_publishes_meetings(tmp_path) -> None:
    client = RouteClient(
        {
            "value": [
                {
                    "id": 9,
                    "eventName": "Tourist Development Council Meeting",
                    "eventDescription": "",
                    "startDateTime": "2026-11-20T14:00:00Z",
                    "isPublished": "Published",
                    "isDeleted": False,
                    "meetingTypeName": "Meeting",
                    "eventCategoryName": "Tourist Development Council",
                }
            ]
        }
    )
    ctx = make_context(tmp_path, client, cli_start=None, cli_end=None)
    outcome = run_county_meetings(ctx, COLLIER)
    assert outcome.records == 1
    assert outcome.errors == []
    feed = load_feed(tmp_path / "counties.json")
    assert feed["items"][0]["id"] == "fl-collier-9"
    assert "colliercofl.api.civicclerk.com" in client.urls[0]
    state = json.loads((tmp_path / "state" / "collier-meetings.json").read_text(encoding="utf-8"))
    assert state["completed_through"] == "2026-11-16"
    again = run_county_meetings(ctx, COLLIER)
    assert again.checked is True
    assert "2026-11-15" in client.urls[-1]
    assert "2027-02-14" in client.urls[-1]


class PagingClient:
    def __init__(self) -> None:
        self.urls: list[str] = []

    def get_json(self, url: str, *, params=None, headers=None) -> dict:
        self.urls.append(url)
        if "skiptoken" in url or "$skip=15" in url:
            return {
                "value": [
                    {
                        "id": 16,
                        "eventName": "Second page meeting",
                        "startDateTime": "2026-11-21T14:00:00Z",
                        "isPublished": "Published",
                        "isDeleted": False,
                    }
                ]
            }
        return {
            "@odata.nextLink": (
                "https://colliercofl.api.civicclerk.com/v1/Events?$skiptoken=page-2"
            ),
            "value": [
                {
                    "id": number,
                    "eventName": f"Meeting {number}",
                    "startDateTime": "2026-11-20T14:00:00Z",
                    "isPublished": "Published",
                    "isDeleted": False,
                }
                for number in range(1, 16)
            ],
        }


def test_county_collector_follows_civicclerk_next_link(tmp_path) -> None:
    client = PagingClient()
    ctx = make_context(tmp_path, client, cli_start=None, cli_end=None)
    outcome = run_county_meetings(ctx, COLLIER)
    assert outcome.records == 16
    assert outcome.errors == []
    feed = load_feed(tmp_path / "counties.json")
    assert {item["id"] for item in feed["items"]} == {
        *(f"fl-collier-{number}" for number in range(1, 16)),
        "fl-collier-16",
    }
    assert any("skiptoken=page-2" in url for url in client.urls)


class CeilingClient:
    def __init__(self) -> None:
        self.urls: list[str] = []

    def get_json(self, url: str, *, params=None, headers=None) -> dict:
        self.urls.append(url)
        if "skip=100" in url:
            return {"value": [_event(101)]}
        if "skiptoken=chunk-2" in url:
            return {"value": [_event(number) for number in range(16, 101)]}
        return {
            "@odata.nextLink": (
                "https://colliercofl.api.civicclerk.com/v1/Events?$skiptoken=chunk-2"
            ),
            "value": [_event(number) for number in range(1, 16)],
        }


def _event(number: int) -> dict:
    return {
        "id": number,
        "eventName": f"Meeting {number}",
        "startDateTime": "2026-11-20T14:00:00Z",
        "isPublished": "Published",
        "isDeleted": False,
    }


def test_county_collector_continues_after_the_100_event_ceiling(tmp_path) -> None:
    client = CeilingClient()
    ctx = make_context(tmp_path, client, cli_start=None, cli_end=None)
    outcome = run_county_meetings(ctx, COLLIER)
    assert outcome.records == 101
    assert outcome.errors == []
    assert any("skip=100" in url for url in client.urls)
    feed = load_feed(tmp_path / "counties.json")
    assert len(feed["items"]) == 101


class TextClient:
    def __init__(self, payload: str) -> None:
        self.payload = payload
        self.urls: list[str] = []

    def get_text(self, url: str, *, params=None, headers=None) -> str:
        self.urls.append(url)
        return self.payload


class LegistarClient:
    def __init__(self, payload: list[dict]) -> None:
        self.payload = payload
        self.urls: list[str] = []

    def get_json_value(self, url: str, *, params=None, headers=None) -> list[dict]:
        self.urls.append(url)
        return self.payload


def test_volusia_collector_reads_official_agenda_dates(tmp_path) -> None:
    html = """
    <select id="CCMA">
      <option value="-1" selected disabled>Choose a Meeting Date</option>
      <option value="20261215">12/15/2026</option>
      <option value="20261201">12/01/2026</option>
    </select>
    """
    client = TextClient(html)
    ctx = make_context(
        tmp_path,
        client,
        cli_start=date(2026, 11, 10),
        cli_end=date(2026, 12, 31),
    )
    outcome = run_county_meetings(ctx, VOLUSIA)
    assert outcome.records == 2
    assert outcome.errors == []
    feed = load_feed(tmp_path / "counties.json")
    ids = {item["id"] for item in feed["items"]}
    assert ids == {"fl-volusia-20261215", "fl-volusia-20261201"}
    first = next(item for item in feed["items"] if item["id"] == "fl-volusia-20261215")
    assert first["date"] == "2026-12-15"
    assert first["url"] == "https://vcservices.vcgov.org/agenda/agendas/20261215/agenda.htm"
    assert first["jurisdiction"]["countyFips"] == "12127"


def test_legistar_collector_publishes_duval_meetings(tmp_path) -> None:
    client = LegistarClient(
        [
            {
                "EventId": 3816,
                "EventBodyName": "Land Use & Zoning Committee",
                "EventDate": "2026-12-08T00:00:00",
                "EventInSiteURL": "https://jaxcityc.legistar.com/MeetingDetail.aspx?LEGID=3816",
                "EventAgendaFile": "https://jaxcityc.legistar.com/View.ashx?M=A&ID=3816",
                "EventComment": None,
            }
        ]
    )
    ctx = make_context(
        tmp_path,
        client,
        cli_start=date(2026, 11, 10),
        cli_end=date(2026, 12, 31),
    )
    outcome = run_county_meetings(ctx, DUVAL)
    assert outcome.records == 1
    assert outcome.errors == []
    feed = load_feed(tmp_path / "counties.json")
    item = feed["items"][0]
    assert item["id"] == "fl-duval-3816"
    assert item["title"] == "Land Use & Zoning Committee"
    assert item["date"] == "2026-12-08"
    assert item["url"].startswith("https://jaxcityc.legistar.com/")
    assert item["jurisdiction"]["countyFips"] == "12031"
    assert "webapi.legistar.com/v1/jaxcityc/events" in client.urls[0]


def test_st_johns_collector_reads_clerk_agenda_table(tmp_path) -> None:
    html = """
    <table>
      <tr><td>DATE</td><td>AGENDA</td></tr>
      <tr>
        <td>12/15/2026</td>
        <td><a href="https://stjohnsclerk.com/wp-content/uploads/2026/12/121526arbcc.pdf">Agenda</a></td>
      </tr>
      <tr>
        <td>11/17/2026 (Special)</td>
        <td><a href="https://stjohnsclerk.com/wp-content/uploads/2026/11/111726asbcc.pdf">Agenda</a></td>
      </tr>
    </table>
    """
    client = TextClient(html)
    ctx = make_context(
        tmp_path,
        client,
        cli_start=date(2026, 11, 10),
        cli_end=date(2026, 12, 31),
    )
    outcome = run_county_meetings(ctx, ST_JOHNS)
    assert outcome.records == 2
    feed = load_feed(tmp_path / "counties.json")
    ids = {item["id"] for item in feed["items"]}
    assert ids == {"fl-st-johns-121526arbcc", "fl-st-johns-111726asbcc"}
    special = next(item for item in feed["items"] if item["id"] == "fl-st-johns-111726asbcc")
    assert special["date"] == "2026-11-17"
    assert "special meeting" in special["title"]
    assert special["jurisdiction"]["countyFips"] == "12109"


def test_onbase_collector_reads_manatee_and_osceola_search_json(tmp_path) -> None:
    html = """
    <script>
    showSearchResults(new SearchResults({"Meetings":[
      {"ID":815,"Name":"December 16, 2026 - Land Use Meeting",
       "MeetingTypeName":"Board of County Commissioners Land Use",
       "IsAgendaAvailable":true,
       "Time":"2026-12-16T09:00:00-05:00"}
    ]}));
    </script>
    """
    client = TextClient(html)
    ctx = make_context(
        tmp_path,
        client,
        cli_start=date(2026, 11, 10),
        cli_end=date(2026, 12, 31),
    )
    manatee = run_county_meetings(ctx, MANATEE)
    assert manatee.records == 1
    feed = load_feed(tmp_path / "counties.json")
    item = feed["items"][0]
    assert item["id"] == "fl-manatee-815"
    assert item["url"] == (
        "https://agendaonline.mymanatee.org/OnBaseAgendaOnline/Meetings/ViewMeeting?id=815&doctype=1"
    )
    osceola = run_county_meetings(ctx, OSCEOLA)
    assert osceola.records == 1
    feed = load_feed(tmp_path / "counties.json")
    assert any(row["id"] == "fl-osceola-815" for row in feed["items"])


def test_leon_collector_reads_official_agenda_rows(tmp_path) -> None:
    html = """
    <table>
      <tr>
        <td><input type="button" value="View" onclick="view('16103')"></td>
        <td>12/8/2026</td>
        <td>0</td>
        <td>Regular Public Meeting Agenda</td>
        <td>Agenda</td>
      </tr>
      <tr>
        <td><input type="button" value="View" onclick="view('16104')"></td>
        <td>12/8/2026</td>
        <td>1</td>
        <td>Minutes item</td>
        <td>Agenda Item</td>
      </tr>
    </table>
    """
    client = TextClient(html)
    ctx = make_context(
        tmp_path,
        client,
        cli_start=date(2026, 11, 10),
        cli_end=date(2026, 12, 31),
    )
    outcome = run_county_meetings(ctx, LEON)
    assert outcome.records == 1
    item = load_feed(tmp_path / "counties.json")["items"][0]
    assert item["id"] == "fl-leon-16103"
    assert item["date"] == "2026-12-08"
    assert item["url"] == "https://www2.leoncountyfl.gov/coadmin/agenda/view.asp?id=16103"
    assert item["jurisdiction"]["countyFips"] == "12073"


class PrimeGovClient:
    def __init__(self) -> None:
        self.urls: list[str] = []

    def get_json_value(self, url: str, *, params=None, headers=None):
        self.urls.append(url)
        if "year=2026" in url:
            return [
                {
                    "id": 2067,
                    "title": "Board of County Commissioners",
                    "dateTime": "2026-11-10T16:00:00",
                    "location": "",
                    "documentList": [{"templateId": 9321, "templateName": "Packet"}],
                }
            ]
        return []


def test_primegov_collector_reads_clay_and_bay_meetings(tmp_path) -> None:
    client = PrimeGovClient()
    ctx = make_context(
        tmp_path,
        client,
        cli_start=date(2026, 11, 10),
        cli_end=date(2026, 12, 31),
    )
    clay = run_county_meetings(ctx, CLAY)
    assert clay.records == 1
    item = load_feed(tmp_path / "counties.json")["items"][0]
    assert item["id"] == "fl-clay-2067"
    assert item["url"] == "https://clay.primegov.com/Portal/Meeting?meetingTemplateId=9321"
    bay = run_county_meetings(ctx, BAY)
    assert bay.records == 1
    feed = load_feed(tmp_path / "counties.json")
    assert any(row["id"] == "fl-bay-2067" for row in feed["items"])


def test_iqm2_collector_reads_okaloosa_calendar(tmp_path) -> None:
    html = """
    <div class="Row MeetingRow">
      <div class="RowLink">
        <a href="/Citizens/Detail_Meeting.aspx?ID=1973"
           title="TUESDAY, JANUARY 6, 2026 Board: Board of County Commissioners
           Type: Regular Meeting (North)">
           Jan 6, 2026 8:30 AM
        </a>
      </div>
    </div>
    """
    client = TextClient(html)
    ctx = make_context(
        tmp_path,
        client,
        cli_start=date(2026, 1, 1),
        cli_end=date(2026, 1, 31),
    )
    outcome = run_county_meetings(ctx, OKALOOSA)
    assert outcome.records == 1
    item = load_feed(tmp_path / "counties.json")["items"][0]
    assert item["id"] == "fl-okaloosa-1973"
    assert item["date"] == "2026-01-06"
    assert item["title"] == "Board of County Commissioners - Regular Meeting (North)"
    assert item["url"] == "https://okaloosacountyfl.iqm2.com/Citizens/Detail_Meeting.aspx?ID=1973"


def test_highlands_collector_skips_published_it_test_events(tmp_path) -> None:
    client = RouteClient(
        {
            "value": [
                {
                    "id": 6117,
                    "eventName": "IT Test 11-16-2026",
                    "startDateTime": "2026-11-16T14:00:00Z",
                    "isPublished": "Published",
                    "isDeleted": False,
                },
                {
                    "id": 1200,
                    "eventName": "Board of County Commissioners Regular Meeting",
                    "startDateTime": "2026-11-18T09:00:00Z",
                    "isPublished": "Published",
                    "isDeleted": False,
                },
            ]
        }
    )
    ctx = make_context(
        tmp_path,
        client,
        cli_start=date(2026, 11, 10),
        cli_end=date(2026, 12, 31),
    )
    outcome = run_county_meetings(ctx, HIGHLANDS)
    assert outcome.records == 1
    item = load_feed(tmp_path / "counties.json")["items"][0]
    assert item["id"] == "fl-highlands-1200"
    assert item["jurisdiction"]["countyFips"] == "12055"


class CivicWebClient:
    def __init__(self, payload: list[dict]) -> None:
        self.payload = payload
        self.urls: list[str] = []

    def get_json_value(self, url: str, *, params=None, headers=None):
        self.urls.append(url)
        return self.payload


def test_civicweb_collector_reads_walton_meetings(tmp_path) -> None:
    client = CivicWebClient(
        [
            {
                "Id": 7402,
                "Name": "Tourist Development Council - Jan 07 2027",
                "MeetingDate": "2027-01-07",
                "MeetingLocation": "South Walton Annex Board Room",
                "Published": True,
            }
        ]
    )
    ctx = make_context(
        tmp_path,
        client,
        cli_start=date(2026, 11, 10),
        cli_end=date(2027, 3, 25),
    )
    outcome = run_county_meetings(ctx, WALTON)
    assert outcome.records == 1
    item = load_feed(tmp_path / "counties.json")["items"][0]
    assert item["id"] == "fl-walton-7402"
    assert item["date"] == "2027-01-07"
    assert item["url"] == (
        "https://walton.civicweb.net/Portal/MeetingInformation.aspx?Org=Cal&id=7402"
    )
    assert item["jurisdiction"]["countyFips"] == "12131"


def test_ical_collector_reads_columbia_meeting_feed(tmp_path) -> None:
    ical = """BEGIN:VCALENDAR
BEGIN:VEVENT
UID:publicmeetings-3604@columbiacountyfla.com
DTSTART;TZID=America/New_York:20261203T093000
SUMMARY:Board of County Commissioners - Regular Meeting
DESCRIPTION:Board: Board of County Commissioners\\nURL: https://www.columbiacountyfla.com/MeetingDetails.asp?Id=3604
LOCATION:School Board Administrative Complex
STATUS:CONFIRMED
END:VEVENT
BEGIN:VEVENT
UID:publicmeetings-3605@columbiacountyfla.com
DTSTART;TZID=America/New_York:20261217T173000
SUMMARY:Board of County Commissioners - Regular Meeting
DESCRIPTION:URL: https://www.columbiacountyfla.com/MeetingDetails.asp?Id=3605
STATUS:CANCELLED
END:VEVENT
BEGIN:VEVENT
UID:publicmeetings-9001@columbiacountyfla.com
DTSTART;TZID=America/New_York:20261225T000000
SUMMARY:Holiday - COUNTY OFFICES CLOSED -
STATUS:CONFIRMED
END:VEVENT
END:VCALENDAR
"""
    client = TextClient(ical)
    ctx = make_context(
        tmp_path,
        client,
        cli_start=date(2026, 11, 10),
        cli_end=date(2026, 12, 31),
    )
    outcome = run_county_meetings(ctx, COLUMBIA)
    assert outcome.records == 1
    feed = load_feed(tmp_path / "counties.json")
    assert len(feed["items"]) == 1
    item = load_feed(tmp_path / "counties.json")["items"][0]
    assert item["id"] == "fl-columbia-publicmeetings-3604-columbiacountyfla-com"
    assert item["date"] == "2026-12-03"
    assert item["url"] == "https://www.columbiacountyfla.com/MeetingDetails.asp?Id=3604"
    assert item["jurisdiction"]["countyFips"] == "12023"


class PutnamClient:
    def __init__(self) -> None:
        self.urls: list[str] = []

    def get_text(self, url: str, *, params=None, headers=None) -> str:
        self.urls.append(url)
        return """
        <table>
        <tr>
        <td class="hidden" id="id">6401</td>
        <td class="docLabel">12/8/2026 BoCC Regular and Port Authority Meeting Agenda</td>
        </tr>
        </table>
        """

    def post_form(self, url: str, *, body: dict, headers=None) -> str:
        self.urls.append(url)
        assert body["uploadID"] == "6401"
        return "613291.pdf"


def test_putnam_collector_reads_document_viewer_rows(tmp_path) -> None:
    client = PutnamClient()
    ctx = make_context(
        tmp_path,
        client,
        cli_start=date(2026, 11, 10),
        cli_end=date(2026, 12, 31),
    )
    outcome = run_county_meetings(ctx, PUTNAM)
    assert outcome.records == 1
    item = load_feed(tmp_path / "counties.json")["items"][0]
    assert item["id"] == "fl-putnam-6401"
    assert item["date"] == "2026-12-08"
    assert item["url"] == "https://apps.putnam-fl.com/imagetmp/613291.pdf"
    assert item["jurisdiction"]["countyFips"] == "12107"


def test_wakulla_collector_prefers_final_agenda_pdf(tmp_path) -> None:
    html = """
    <a href="December 14 2026 BOCC Draft Agenda Outline.remediated.pdf">Draft</a>
    <a href="December 14 2026 BOCC Final Agenda Outline.remediated.pdf">
      December 14, 2026 BOCC Final Agenda Outline
    </a>
    """
    client = TextClient(html)
    ctx = make_context(
        tmp_path,
        client,
        cli_start=date(2026, 11, 10),
        cli_end=date(2026, 12, 31),
    )
    outcome = run_county_meetings(ctx, WAKULLA)
    assert outcome.records == 1
    item = load_feed(tmp_path / "counties.json")["items"][0]
    assert item["date"] == "2026-12-14"
    assert item["url"] == (
        "https://www.mywakulla.com/December%2014%202026%20BOCC%20Final%20Agenda%20Outline.remediated.pdf"
    )
    assert item["jurisdiction"]["countyFips"] == "12129"

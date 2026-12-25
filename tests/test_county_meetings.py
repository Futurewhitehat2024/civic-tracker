import json
from datetime import date

from scrapers.geo import county_pack, coverage_payload, load_florida_counties
from scrapers.runner import parse_sources
from scrapers.sources.county_meetings import (
    COLLIER,
    COUNTIES,
    DUVAL,
    VOLUSIA,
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

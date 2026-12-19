"""Collier and Lee County meeting collectors (CivicClerk public API, in test).

These sources are not in the default `all` group. Run them with
`--sources counties` or a single source id. A county stays off the public
freshness map until county-coverage.json marks it live.
"""

from __future__ import annotations

import logging
from datetime import date, timedelta
from urllib.parse import urlencode, urlsplit

from scrapers.config import DEFAULT_LOOKBACK_DAYS
from scrapers.context import Outcome, RunContext
from scrapers.geo import county_jurisdiction
from scrapers.http_client import HttpError
from scrapers.publish import publish_counties
from scrapers.store import load_state, save_state

log = logging.getLogger(__name__)

PAGE_SIZE = 100
AHEAD_DAYS = 90

COLLIER = {
    "id": "collier-meetings",
    "name": "Collier County meetings",
    "slug": "collier",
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
    "tenant": "leecofl",
    "fips": "12071",
    "state": "FL",
    "label": "Lee County CivicClerk",
    "api": "https://leecofl.api.civicclerk.com/v1/Events",
    "portal": "https://leecofl.portal.civicclerk.com",
}

COUNTIES = (COLLIER, LEE)


def run_collier_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, COLLIER)


def run_lee_meetings(ctx: RunContext) -> Outcome:
    return run_county_meetings(ctx, LEE)


def run_county_meetings(ctx: RunContext, county: dict) -> Outcome:
    state_path = ctx.state_dir / f"{county['id']}.json"
    state = load_state(state_path)
    start, end = _window(ctx, state)
    outcome = Outcome(checked=False)
    try:
        raw_events = _fetch_events(ctx, county["api"], start, end)
    except HttpError as exc:
        outcome.errors.append(str(exc))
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
    start = raw.get("startDateTime") or raw.get("eventDate")
    day = _event_date(start)
    if not day:
        raise ValueError(f"CivicClerk event {event_id} is missing a date")
    portal = county["portal"].rstrip("/")
    url = f"{portal}/event/{event_id}"
    category = raw.get("eventCategoryName") or raw.get("categoryName")
    summary = _plain(raw.get("eventDescription")) or _plain(category)
    return {
        "id": f"fl-{county['slug']}-{event_id}",
        "kind": "meeting",
        "title": title,
        "date": day,
        "url": url,
        "source": county["label"],
        "summary": summary,
        "identifier": str(event_id),
        "chamber": None,
        "documentType": _plain(raw.get("meetingTypeName")) or "Meeting",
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
        return None
    year, month, date_day = day.split("-")
    if not (year.isdigit() and month.isdigit() and date_day.isdigit()):
        return None
    return day


def _window(ctx: RunContext, state: dict) -> tuple[date, date]:
    start = ctx.cli_start
    end = ctx.cli_end
    if start is None:
        cursor = state.get("completed_through")
        if isinstance(cursor, str) and len(cursor) >= 10:
            start = date.fromisoformat(cursor[:10]) - timedelta(days=1)
        else:
            start = ctx.today - timedelta(days=DEFAULT_LOOKBACK_DAYS)
    if end is None:
        end = ctx.today + timedelta(days=AHEAD_DAYS)
    if end < start:
        raise SystemExit("County meeting --to date is before --from")
    return start, end


def _fetch_events(ctx: RunContext, api: str, start: date, end: date) -> list[dict]:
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
        # CivicClerk ends a next-link chain at 100 events even when more remain.
        if chunk_added < PAGE_SIZE:
            break
        skip = len(events)
    return events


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

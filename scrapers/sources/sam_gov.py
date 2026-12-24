"""Public SAM.gov lookups. No API key and no paid endpoints.

Entity pages, exclusion search, and opportunity search are public. If a
response asks for a key or is not JSON, the caller keeps the USAspending row
and skips the enrichment.
"""

from __future__ import annotations

import logging
from urllib.parse import urlencode

from scrapers.http_client import HttpError

log = logging.getLogger(__name__)

SEARCH_URL = "https://sam.gov/api/prod/sgs/v1/search/"
ENTITY_PAGE = "https://sam.gov/entity/{uei}/coreData?status=Active"
OPP_PAGE = "https://sam.gov/opp/{notice_id}/view"
BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
}


def entity_url(uei: str) -> str:
    return ENTITY_PAGE.format(uei=uei)


def opportunity_url(notice_id: str) -> str:
    return OPP_PAGE.format(notice_id=notice_id)


def exclusion_for_uei(client, uei: str) -> dict | None:
    """Return a public exclusion hit for this UEI, or None when none is listed."""
    if not uei:
        return None
    params = {
        "index": "ex",
        "page": "0",
        "size": "5",
        "mode": "search",
        "q": uei,
    }
    url = f"{SEARCH_URL}?{urlencode(params)}"
    try:
        payload = client.get_json(url, headers=BROWSER_HEADERS)
    except (HttpError, ValueError) as exc:
        log.info("SAM.gov exclusion search skipped: %s", exc)
        return None
    results = _results(payload)
    for row in results:
        found = str(row.get("ueiSam") or row.get("ueiSAM") or "").strip().upper()
        if found == uei.upper():
            return row
    return None


def recent_florida_opportunities(client, *, limit: int = 8) -> list[dict]:
    """Current public SAM.gov opportunities. Empty when the public search is unavailable."""
    params = {
        "index": "opp",
        "page": "0",
        "size": str(limit),
        "sort": "-modifiedDate",
        "mode": "search",
        "is_active": "true",
        "q": "Florida",
    }
    url = f"{SEARCH_URL}?{urlencode(params)}"
    try:
        payload = client.get_json(url, headers=BROWSER_HEADERS)
    except (HttpError, ValueError) as exc:
        log.info("SAM.gov opportunity search skipped: %s", exc)
        return []
    items: list[dict] = []
    for row in _results(payload):
        notice_id = str(row.get("_id") or "").strip()
        title = str(row.get("title") or "").strip()
        if not notice_id or not title:
            continue
        published = str(row.get("publishDate") or row.get("modifiedDate") or "")[:10]
        agency = _agency(row)
        items.append(
            {
                "id": f"sam-opp-{notice_id}",
                "title": title,
                "date": published,
                "url": opportunity_url(notice_id),
                "agency": agency,
                "solicitation": str(row.get("solicitationNumber") or "").strip() or None,
            }
        )
        if len(items) >= limit:
            break
    return items


def _results(payload: dict) -> list[dict]:
    embedded = payload.get("_embedded") if isinstance(payload, dict) else None
    rows = embedded.get("results") if isinstance(embedded, dict) else None
    if not isinstance(rows, list):
        return []
    return [row for row in rows if isinstance(row, dict)]


def _agency(row: dict) -> str | None:
    hierarchy = row.get("organizationHierarchy")
    if not isinstance(hierarchy, list):
        return None
    names = [
        str(part.get("name")).strip()
        for part in hierarchy
        if isinstance(part, dict) and part.get("name")
    ]
    return names[-1] if names else None

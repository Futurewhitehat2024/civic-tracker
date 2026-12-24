"""Add package fields to existing feeds and write derived package files.

Congressional filing records are never rewritten here and are not exported.
"""

from __future__ import annotations

import logging

from scrapers.export import COUNTY_COLUMNS, DEADLINE_COLUMNS, FEDERAL_COLUMNS, write_exports
from scrapers.geo import coverage_payload, federal_jurisdiction, jurisdiction_for
from scrapers.store import load_feed, save_json, sort_items
from scrapers.tags import merge_agency_names, tag_tariff
from scrapers.validate import validate_county, validate_federal

log = logging.getLogger(__name__)

PACKAGE_SCHEMA = "1.1.0"


def enrich_published_feeds(ctx) -> None:
    """Add jurisdiction, agency names, and tariff tags to stored federal feeds."""
    _rewrite_feed(ctx.federal_path, ctx.now)
    notices_path = ctx.federal_path.with_name("federal-notices.json")
    if notices_path.exists():
        _rewrite_feed(notices_path, ctx.now)
    counties_path = ctx.federal_path.with_name("counties.json")
    if counties_path.exists():
        _rewrite_county_feed(counties_path, ctx.now)


def write_package_exports(ctx) -> None:
    """Write versioned CSV and JSON packages from the published feeds."""
    data_dir = ctx.data_dir or ctx.federal_path.parent
    federal = _items(ctx.federal_path)
    notices_path = ctx.federal_path.with_name("federal-notices.json")
    notices = _items(notices_path) if notices_path.exists() else []
    deadlines_path = data_dir / "deadlines.json"
    deadlines = _items(deadlines_path) if deadlines_path.exists() else []
    counties_path = ctx.federal_path.with_name("counties.json")
    counties = _items(counties_path) if counties_path.exists() else []
    live_fips = {
        str((item.get("jurisdiction") or {}).get("countyFips"))
        for item in counties
        if isinstance(item.get("jurisdiction"), dict) and item["jurisdiction"].get("countyFips")
    }
    coverage = coverage_payload(ctx.now, live_fips=live_fips)
    save_json(data_dir / "county-coverage.json", coverage)
    write_exports(
        data_dir / "v1",
        updated=ctx.now,
        manifest_path=data_dir / "manifest.json",
        datasets=[
            {
                "id": "federal",
                "title": "Federal actions",
                "json_name": "federal.json",
                "csv_name": "federal.csv",
                "columns": FEDERAL_COLUMNS,
                "items": federal,
                "lastUpdated": ctx.now,
            },
            {
                "id": "federal-notices",
                "title": "Federal Register notices",
                "json_name": "federal-notices.json",
                "csv_name": "federal-notices.csv",
                "columns": FEDERAL_COLUMNS,
                "items": notices,
                "lastUpdated": ctx.now,
            },
            {
                "id": "deadlines",
                "title": "Comment deadlines and effective dates",
                "json_name": "deadlines.json",
                "csv_name": "deadlines.csv",
                "columns": DEADLINE_COLUMNS,
                "items": deadlines,
                "lastUpdated": ctx.now,
            },
            {
                "id": "counties",
                "title": "Florida county meetings",
                "json_name": "counties.json",
                "csv_name": "counties.csv",
                "columns": COUNTY_COLUMNS,
                "items": counties,
                "lastUpdated": ctx.now,
            },
        ],
    )
    log.info(
        "package exports schema %s: federal %s notices %s deadlines %s",
        PACKAGE_SCHEMA,
        len(federal),
        len(notices),
        len(deadlines),
    )


def enrich_county_record(item: dict) -> dict:
    record = dict(item)
    record["jurisdiction"] = jurisdiction_for(record)
    record["tags"] = list(record.get("tags") or [])
    return validate_county(record)


def enrich_record(item: dict) -> dict:
    record = dict(item)
    if not record.get("jurisdiction"):
        record["jurisdiction"] = federal_jurisdiction()
    else:
        record["jurisdiction"] = jurisdiction_for(record)
    if record.get("agencies"):
        record["agencies"] = merge_agency_names(record["agencies"]) or record["agencies"]
    record["tags"] = tag_tariff(record)
    return validate_federal(record)


def _rewrite_feed(path, updated: str) -> None:
    if not path.exists():
        return
    feed = load_feed(path)
    items: list[dict] = []
    for raw in feed.get("items") or []:
        if not isinstance(raw, dict) or not raw.get("id"):
            continue
        items.append(enrich_record(raw))
    save_json(path, {"updated": updated, "items": sort_items(items, "date")})


def _rewrite_county_feed(path, updated: str) -> None:
    feed = load_feed(path)
    items: list[dict] = []
    for raw in feed.get("items") or []:
        if not isinstance(raw, dict) or not raw.get("id"):
            continue
        items.append(enrich_county_record(raw))
    save_json(path, {"updated": updated, "items": sort_items(items, "date")})


def _items(path) -> list[dict]:
    if not path.exists():
        return []
    return [item for item in load_feed(path)["items"] if isinstance(item, dict)]

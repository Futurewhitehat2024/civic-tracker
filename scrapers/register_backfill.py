"""Fill missing Federal Register fields from the official document API.

A dry run counts comment deadlines, effective dates, and regulations.gov
links and does not write. Dates that are null in the API stay null.
"""

from __future__ import annotations

import logging

from scrapers.http_client import HttpError
from scrapers.publish import publish_federal
from scrapers.register_fields import official_register_fields
from scrapers.store import load_feed

log = logging.getLogger(__name__)

BATCH = 25
DOCUMENT_URL = "https://www.federalregister.gov/api/v1/documents/{numbers}.json"
FIELDS = (
    "document_number",
    "comments_close_on",
    "effective_on",
    "agencies",
        "regulations_dot_gov_url",
    )


def backfill_register_fields(ctx, *, dry_run: bool = False, limit: int | None = 200) -> dict:
    pending = _pending(ctx)
    numbers = list(dict.fromkeys(number for _path, number, _item in pending))
    if limit is not None and not dry_run:
        numbers = numbers[:limit]
    counts = {
        "requested": len(numbers),
        "examined": 0,
        "commentDeadlines": 0,
        "effectiveDates": 0,
        "regulationsLinks": 0,
        "errors": [],
    }
    found: dict[str, dict] = {}
    for start in range(0, len(numbers), BATCH):
        chunk = numbers[start : start + BATCH]
        try:
            payload = ctx.client.get_json(_url(chunk), params=_params())
        except HttpError as exc:
            counts["errors"].append(str(exc))
            break
        results = _results(payload)
        if results is None:
            counts["errors"].append("Federal Register document lookup returned no results")
            break
        for raw in results:
            if not isinstance(raw, dict):
                continue
            counts["examined"] += 1
            number = raw.get("document_number")
            fields = official_register_fields(raw)
            if fields.get("commentsCloseOn"):
                counts["commentDeadlines"] += 1
            if fields.get("effectiveOn"):
                counts["effectiveDates"] += 1
            if fields.get("regulationsGovUrl"):
                counts["regulationsLinks"] += 1
            if isinstance(number, str):
                found[number] = fields
    if dry_run:
        return counts
    _apply(ctx, pending, found)
    log.info(
        "register backfill examined %s comment deadlines %s effective dates %s",
        counts["examined"],
        counts["commentDeadlines"],
        counts["effectiveDates"],
    )
    return counts


def _pending(ctx) -> list[tuple]:
    rows = []
    paths = (ctx.federal_path, ctx.federal_path.with_name("federal-notices.json"))
    for path in paths:
        if not path.exists():
            continue
        for item in load_feed(path)["items"]:
            if not isinstance(item, dict):
                continue
            record_id = str(item.get("id") or "")
            if not record_id.startswith("fr-"):
                continue
            if all(key in item for key in ("commentsCloseOn", "effectiveOn", "agencies")):
                continue
            rows.append((path, record_id[3:], item))
    return rows


def _apply(ctx, pending: list[tuple], found: dict[str, dict]) -> None:
    by_path: dict = {}
    for path, number, item in pending:
        fields = found.get(number)
        if not fields:
            continue
        updated = dict(item)
        updated.update(fields)
        by_path.setdefault(path, []).append(updated)
    for path, items in by_path.items():
        publish_federal(ctx, "federal-register", items, path=path)


def _results(payload: object) -> list | None:
    """A one-document lookup returns the document. A batch returns results."""
    if not isinstance(payload, dict):
        return None
    results = payload.get("results")
    if isinstance(results, list):
        return results
    if isinstance(payload.get("document_number"), str):
        return [payload]
    return None


def _url(numbers: list[str]) -> str:
    return DOCUMENT_URL.format(numbers=",".join(numbers))


def _params() -> list[tuple[str, str]]:
    return [("fields[]", field) for field in FIELDS]

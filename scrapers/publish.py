"""Validate records and merge them into a feed. Invalid ones are quarantined."""

from scrapers.context import RunContext
from scrapers.revisions import note_changes
from scrapers.store import load_feed, quarantine, touch_feed, upsert_items, upsert_status
from scrapers.validate import validate_county, validate_federal, validate_status, validate_trade


def publish_federal(
    ctx: RunContext,
    source_id: str,
    items: list[dict],
    *,
    path=None,
) -> tuple[int, list[str]]:
    return _publish(
        ctx,
        source_id,
        items,
        validate_federal,
        path or ctx.federal_path,
        "date",
        history=True,
    )


def publish_trades(
    ctx: RunContext,
    source_id: str,
    items: list[dict],
    *,
    replace_prefix: str | None = None,
    drop_id: str | None = None,
) -> tuple[int, list[str]]:
    return _publish(
        ctx,
        source_id,
        items,
        validate_trade,
        ctx.trades_path,
        "filingDate",
        replace_prefix=replace_prefix,
        drop_id=drop_id,
    )


def publish_counties(
    ctx: RunContext,
    source_id: str,
    items: list[dict],
) -> tuple[int, list[str]]:
    return _publish(
        ctx,
        source_id,
        items,
        validate_county,
        ctx.federal_path.with_name("counties.json"),
        "date",
        history=True,
    )


# These collectors still run. Their status rows are not written to the public feed.
PUBLIC_STATUS_SKIP_IDS = frozenset({"house-ptr", "senate-efd"})


def publish_status(ctx: RunContext, item: dict) -> None:
    validated = validate_status(item)
    if str(validated.get("id") or "") in PUBLIC_STATUS_SKIP_IDS:
        return
    upsert_status(ctx.status_path, validated, updated=ctx.now)


def mark_checked(ctx: RunContext, path, date_key: str) -> None:
    touch_feed(path, updated=ctx.now, date_key=date_key)


def _publish(
    ctx: RunContext,
    source_id: str,
    items: list[dict],
    validator,
    path,
    date_key: str,
    *,
    replace_prefix: str | None = None,
    drop_id: str | None = None,
    history: bool = False,
) -> tuple[int, list[str]]:
    before = _existing_items(path) if history else []
    good: list[dict] = []
    errors: list[str] = []
    for item in items:
        try:
            good.append(validator(item))
        except ValueError as exc:
            record_id = str(item.get("id") or "record")
            quarantine(ctx.state_dir, source_id, record_id, item, str(exc))
    if good:
        upsert_items(
            path,
            good,
            updated=ctx.now,
            date_key=date_key,
            replace_prefix=replace_prefix,
            drop_id=drop_id,
        )
    if history and good:
        note_changes(ctx, before, good)
    if len(good) != len(items):
        failed = len(items) - len(good)
        errors.append(
            f"{failed} {source_id} records failed validation and were quarantined."
        )
    return len(good), errors


def _existing_items(path) -> list[dict]:
    if not path.exists():
        return []
    return [item for item in load_feed(path)["items"] if isinstance(item, dict)]

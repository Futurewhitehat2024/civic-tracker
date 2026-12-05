"""Assemble Intel documents from the sample store. Nothing here is copied into docs/."""

from __future__ import annotations

import json
from pathlib import Path

from intel_import import SCHEMA_VERSION
from intel_import.bills import bill_watch
from intel_import.briefs import brief_index, parse_brief_file
from intel_import.calibrate import calibrate
from intel_import.digest import parse_digest_file
from intel_import.ledger import public_ledger
from intel_import.lessons import accuracy_document, parse_daily_file, parse_lessons
from intel_import.methodology import methodology_document
from intel_import.orders import eo_tracker
from intel_import.topics import monthly_reports, topic_pages, world_context
from intel_import.trade_watch import trade_watch
from intel_import.validate import validate_named


def build_bundle(sample_dir: Path, federal_path: Path) -> dict:
    raw_ledger = json.loads((sample_dir / "audit" / "ledger.json").read_text(encoding="utf-8"))
    ledger = public_ledger(raw_ledger)
    validate_named(ledger, "ledger")
    calibration = calibrate(ledger["items"], as_of=ledger["as_of"])
    validate_named(calibration, "calibration")
    briefs = [
        parse_brief_file(path) for path in sorted((sample_dir / "briefs").glob("*-brief.md"))
    ]
    for brief in briefs:
        validate_named(brief, "brief")
    digests = [
        parse_digest_file(path) for path in sorted((sample_dir / "data").glob("data-*.md"))
    ]
    for digest in digests:
        validate_named(digest, "digest")
    lessons = parse_lessons((sample_dir / "audit" / "lessons.md").read_text(encoding="utf-8"))
    validate_named(lessons, "lessons")
    daily = [
        parse_daily_file(path) for path in sorted((sample_dir / "audit" / "daily").glob("*.md"))
    ]
    accuracy = accuracy_document(lessons, daily)
    validate_named(accuracy, "accuracy")
    preamble = "\n".join(
        (sample_dir / "audit" / "calibration.md").read_text(encoding="utf-8").splitlines()[:8]
    )
    method = methodology_document(
        probability_rule=raw_ledger.get("probability_rule") or "",
        calibration_preamble=preamble,
    )
    validate_named(method, "methodology")
    federal = json.loads(federal_path.read_text(encoding="utf-8"))
    bills = bill_watch(ledger, federal)
    trade = trade_watch(ledger, federal)
    orders = eo_tracker(federal)
    topics = topic_pages(briefs, digests, trade, bills)
    context = world_context(briefs)
    monthly = monthly_reports()
    validate_named(bills, "bill_watch")
    validate_named(trade, "trade_watch")
    validate_named(orders, "eo_tracker")
    validate_named(topics, "topics")
    validate_named(context, "world_context")
    validate_named(monthly, "monthly_reports")
    index = brief_index(briefs)
    validate_named(index, "brief_index")
    return {
        "ledger": ledger,
        "calibration": calibration,
        "briefs": briefs,
        "brief_index": index,
        "digests": digests,
        "lessons": lessons,
        "accuracy": accuracy,
        "methodology": method,
        "bill_watch": bills,
        "trade_watch": trade,
        "eo_tracker": orders,
        "topics": topics,
        "world_context": context,
        "monthly_reports": monthly,
    }


def public_files(bundle: dict) -> dict[str, dict]:
    """Files the pages can read. Calibration and accuracy stay out of this set."""
    return {
        "ledger.json": bundle["ledger"],
        "brief_index.json": bundle["brief_index"],
        "briefs.json": {
            "schema_version": SCHEMA_VERSION,
            "published": True,
            "items": bundle["briefs"],
        },
        "digests.json": {
            "schema_version": SCHEMA_VERSION,
            "published": True,
            "items": bundle["digests"],
        },
        "methodology.json": bundle["methodology"],
        "bill_watch.json": bundle["bill_watch"],
        "trade_watch.json": bundle["trade_watch"],
        "eo_tracker.json": bundle["eo_tracker"],
        "topics.json": bundle["topics"],
        "world_context.json": bundle["world_context"],
        "monthly_reports.json": bundle["monthly_reports"],
    }

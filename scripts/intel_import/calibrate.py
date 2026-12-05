"""Brier scores and calibration buckets for the forecast ledger.

The scored probability is the first saved value. Revisions are ignored.
Displayed means use half-up rounding to 4 decimal places, which is how the
Auditor's 4 Dec 2026 table is rounded. Bucket "mean predicted" percents in
that table are truncated to one decimal, not rounded.
"""

from __future__ import annotations

from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal

from intel_import import SCHEMA_VERSION

RESOLVED = frozenset({"YES", "NO"})
CATEGORY_ORDER = (
    "policy",
    "markets/rates",
    "geopolitics",
    "tech/AI",
    "legal/enforcement",
    "other",
)
BUCKETS = ("0-20", "20-40", "40-60", "60-80", "80-100")
_FOUR = Decimal("0.0001")
_TENTH = Decimal("0.1")


def verdict_of(item: dict) -> str:
    if "verdict" in item:
        return str(item["verdict"])
    return str(item["my_verdict"])


def scored_probability(item: dict) -> Decimal:
    """First saved probability. ``revisions`` and ``probability_revisions`` are not scored."""
    return Decimal(str(item["probability"]))


def brier_score(probability: Decimal, verdict: str) -> Decimal | None:
    if verdict == "YES":
        outcome = Decimal(1)
    elif verdict == "NO":
        outcome = Decimal(0)
    elif verdict in {"open", "void"}:
        return None
    else:
        raise ValueError(f"unknown verdict {verdict}")
    return (outcome - probability) ** 2


def bucket_name(probability: Decimal) -> str:
    points = int(probability * 100)
    if points >= 80:
        return "80-100"
    if points >= 60:
        return "60-80"
    if points >= 40:
        return "40-60"
    if points >= 20:
        return "20-40"
    if points >= 0:
        return "0-20"
    raise ValueError(f"probability out of range: {probability}")


def round_half_up(value: Decimal, places: int = 4) -> float:
    quant = Decimal("1").scaleb(-places)
    return float(value.quantize(quant, rounding=ROUND_HALF_UP))


def truncate_percent(value: Decimal) -> float:
    """One-decimal percent, truncated, matching the Auditor's bucket table."""
    percent = (value * 100).quantize(_TENTH, rounding=ROUND_DOWN)
    return float(percent)


def calibrate(items: list[dict], *, as_of: str) -> dict:
    tracked = len(items)
    resolved = [item for item in items if verdict_of(item) in RESOLVED]
    scores: list[Decimal] = []
    for item in resolved:
        score = brier_score(scored_probability(item), verdict_of(item))
        if score is None:
            continue
        scores.append(score)
        stored = item.get("brier")
        if stored is not None:
            stored_decimal = Decimal(str(stored))
            if abs(stored_decimal - score) > Decimal("0.0000001"):
                audit_id = item.get("audit_id", "?")
                raise ValueError(f"{audit_id} stored Brier {stored} != recomputed {score}")
    yes = sum(1 for item in resolved if verdict_of(item) == "YES")
    no = sum(1 for item in resolved if verdict_of(item) == "NO")
    open_items = [item for item in items if verdict_of(item) == "open"]
    void = sum(1 for item in items if verdict_of(item) == "void")
    overdue = sum(1 for item in open_items if str(item.get("resolve_by") or "") < as_of)
    mean = sum(scores, Decimal(0)) / len(scores) if scores else None
    return {
        "schema_version": SCHEMA_VERSION,
        "as_of": as_of,
        "timezone": "America/New_York",
        "probability_rule": "first_saved",
        "tracked": tracked,
        "resolved": len(resolved),
        "yes": yes,
        "no": no,
        "open": len(open_items),
        "overdue": overdue,
        "void": void,
        "brier_mean_exact": str(mean) if mean is not None else None,
        "brier_mean": None if mean is None else round_half_up(mean),
        "categories": _categories(items),
        "buckets": _buckets(resolved),
        "rounding": (
            "Category and overall means use half-up rounding to 4 decimals. "
            "Bucket mean-predicted percents are truncated to 1 decimal."
        ),
    }


def _categories(items: list[dict]) -> list[dict]:
    rows = []
    for category in CATEGORY_ORDER:
        grouped = [item for item in items if item.get("category") == category]
        resolved = [item for item in grouped if verdict_of(item) in RESOLVED]
        scores = []
        for item in resolved:
            score = brier_score(scored_probability(item), verdict_of(item))
            if score is not None:
                scores.append(score)
        mean = sum(scores, Decimal(0)) / len(scores) if scores else None
        rows.append(
            {
                "category": category,
                "resolved": len(resolved),
                "open": sum(1 for item in grouped if verdict_of(item) == "open"),
                "brier_mean": None if mean is None else round_half_up(mean),
            }
        )
    unknown = sorted({item.get("category") for item in items} - set(CATEGORY_ORDER))
    if unknown:
        raise ValueError(f"unknown categories: {unknown}")
    return rows


def _buckets(resolved: list[dict]) -> list[dict]:
    grouped: dict[str, list[dict]] = {name: [] for name in BUCKETS}
    for item in resolved:
        grouped[bucket_name(scored_probability(item))].append(item)
    rows = []
    for name in BUCKETS:
        bucket_items = grouped[name]
        count = len(bucket_items)
        if count == 0:
            rows.append(
                {
                    "bucket": name,
                    "count": 0,
                    "mean_predicted": None,
                    "mean_predicted_percent": None,
                    "hit_rate": None,
                    "yes": 0,
                }
            )
            continue
        mean = sum((scored_probability(item) for item in bucket_items), Decimal(0)) / count
        hits = sum(1 for item in bucket_items if verdict_of(item) == "YES")
        rows.append(
            {
                "bucket": name,
                "count": count,
                "mean_predicted": float(mean),
                "mean_predicted_percent": truncate_percent(mean),
                "hit_rate": round_half_up(Decimal(hits) / Decimal(count), 4),
                "yes": hits,
            }
        )
    return rows

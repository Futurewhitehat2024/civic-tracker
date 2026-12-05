"""Tier templates. Individual donor files and PACER are not datasets."""

from __future__ import annotations

from dataclasses import dataclass

from platform.errors import ValidationError, assert_never

DISCLAIMER = "Not legal or financial advice."
BLOCKED_DATASETS = frozenset({"fec_donors", "fec_individuals", "pacer"})


@dataclass(frozen=True)
class Limits:
    requests_per_day: int
    burst_per_minute: int
    export_rows: int
    saved_searches: int
    watchlists: int
    api_keys: int


@dataclass(frozen=True)
class Grant:
    tier: str
    datasets: frozenset[str]
    counties: frozenset[str]
    all_counties: bool
    history_days: int | None
    limits: Limits
    min_age: int


def _grant(
    tier: str,
    datasets: frozenset[str],
    limits: Limits,
    *,
    history_days: int | None,
    all_counties: bool,
) -> Grant:
    overlap = datasets & BLOCKED_DATASETS
    if overlap:
        raise ValidationError("that dataset is not available")
    return Grant(
        tier=tier,
        datasets=datasets,
        counties=frozenset(),
        all_counties=all_counties,
        history_days=history_days,
        limits=limits,
        min_age=18,
    )


_PUBLIC = _grant(
    "public",
    frozenset({"federal"}),
    Limits(100, 20, 0, 5, 0, 0),
    history_days=14,
    all_counties=False,
)
_CREATOR = _grant(
    "x_creator",
    frozenset({"federal", "archive"}),
    Limits(5_000, 60, 10_000, 50, 20, 3),
    history_days=None,
    all_counties=True,
)
_INVESTING = _grant(
    "investing",
    frozenset({"federal", "archive", "investing"}),
    Limits(5_000, 60, 10_000, 50, 20, 3),
    history_days=None,
    all_counties=True,
)
_LEGAL = _grant(
    "legal",
    frozenset({"federal", "archive", "legal", "fec_aggregates"}),
    Limits(5_000, 60, 10_000, 50, 20, 3),
    history_days=None,
    all_counties=True,
)


def tier_template(tier: str) -> Grant:
    match tier:
        case "public":
            return _PUBLIC
        case "x_creator":
            return _CREATOR
        case "investing":
            return _INVESTING
        case "legal":
            return _LEGAL
        case _ as other:
            assert_never(other)

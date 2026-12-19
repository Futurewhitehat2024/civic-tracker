"""Hook for WS-11 forecasts under content/intel.

This module reads a ledger and an alert log. It does not score forecasts,
and it does not invent a probability when the file does not contain one.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any, assert_never


class ForecastChangeKind(StrEnum):
    OPENED = "opened"
    PROBABILITY = "probability"
    RESOLVED = "resolved"


@dataclass(frozen=True, slots=True)
class ForecastChange:
    kind: ForecastChangeKind
    prediction_id: str
    claim: str | None
    what_changed: str
    evidence_url: str | None
    as_of: str | None
    direction: str | None
    confidence: int | None
    forecaster_probability: int | None
    verdict: str | None
    brier: float | None


@dataclass(frozen=True, slots=True)
class ForecastBook:
    changes: tuple[ForecastChange, ...]


def _number(value: object) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    return None


def _int(value: object) -> int | None:
    number = _number(value)
    if number is None:
        return None
    return int(number)


def _text(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    stripped = value.strip()
    return stripped or None


def alert_changes(rows: list[dict[str, Any]]) -> list[ForecastChange]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    order: list[str] = []
    for row in rows:
        prediction_id = _text(row.get("prediction_id"))
        if prediction_id is None:
            continue
        if prediction_id not in grouped:
            order.append(prediction_id)
            grouped[prediction_id] = []
        grouped[prediction_id].append(row)
    changes: list[ForecastChange] = []
    for prediction_id in order:
        series = grouped[prediction_id]
        previous: dict[str, Any] | None = None
        for row in series:
            changes.append(_alert_change(prediction_id, previous, row))
            previous = row
    return [change for change in changes if change.what_changed]


def _alert_change(
    prediction_id: str,
    previous: dict[str, Any] | None,
    row: dict[str, Any],
) -> ForecastChange:
    direction = _text(row.get("direction"))
    confidence = _int(row.get("confidence"))
    probability = _int(row.get("forecaster_probability"))
    claim = _text(row.get("claim"))
    evidence = _text(row.get("evidence_url"))
    as_of = _text(row.get("date_sent"))
    if previous is None:
        line = (
            f"{prediction_id} was saved. Direction {direction or 'not stated'}, "
            f"confidence {confidence if confidence is not None else 'not stated'}, "
            f"forecaster probability {probability if probability is not None else 'not stated'}."
        )
        return ForecastChange(
            kind=ForecastChangeKind.OPENED,
            prediction_id=prediction_id,
            claim=claim,
            what_changed=line,
            evidence_url=evidence,
            as_of=as_of,
            direction=direction,
            confidence=confidence,
            forecaster_probability=probability,
            verdict=None,
            brier=None,
        )
    parts: list[str] = []
    previous_direction = _text(previous.get("direction"))
    previous_confidence = _int(previous.get("confidence"))
    previous_probability = _int(previous.get("forecaster_probability"))
    if previous_direction != direction:
        parts.append(
            "direction changed from "
            f"{previous_direction or 'not stated'} to {direction or 'not stated'}"
        )
    if previous_confidence != confidence:
        parts.append(f"confidence changed from {previous_confidence} to {confidence}")
    if previous_probability != probability:
        parts.append(
            f"forecaster probability changed from {previous_probability} to {probability}"
        )
    if _text(previous.get("claim")) != claim:
        parts.append("the claim text changed")
    line = ""
    if parts:
        line = f"{prediction_id}: " + "; ".join(parts) + "."
    return ForecastChange(
        kind=ForecastChangeKind.PROBABILITY,
        prediction_id=prediction_id,
        claim=claim,
        what_changed=line,
        evidence_url=evidence,
        as_of=as_of,
        direction=direction,
        confidence=confidence,
        forecaster_probability=probability,
        verdict=None,
        brier=None,
    )


def _items_by_prediction(items: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    found: dict[str, dict[str, Any]] = {}
    for item in items:
        if not isinstance(item, dict):
            continue
        source_ids = item.get("source_ids")
        if not isinstance(source_ids, list):
            continue
        for source_id in source_ids:
            if isinstance(source_id, str) and source_id.startswith(("F-", "CTD-")):
                found.setdefault(source_id, item)
    return found


def _update_blocks(payload: dict[str, Any]) -> list[dict[str, Any]]:
    blocks: list[dict[str, Any]] = []
    direct = payload.get("updates")
    if isinstance(direct, list):
        blocks.extend(block for block in direct if isinstance(block, dict))
    inputs = payload.get("inputs")
    if isinstance(inputs, dict) and isinstance(inputs.get("updates"), list):
        blocks.extend(block for block in inputs["updates"] if isinstance(block, dict))
    return blocks


def resolution_changes(payload: dict[str, Any]) -> list[ForecastChange]:
    items = payload.get("items")
    by_id = _items_by_prediction(items if isinstance(items, list) else [])
    changes: list[ForecastChange] = []
    for block in _update_blocks(payload):
        resolved = block.get("resolved")
        if not isinstance(resolved, list):
            continue
        as_of = _text(block.get("date"))
        for row in resolved:
            if not isinstance(row, list) or len(row) < 2:
                continue
            prediction_id = row[0] if isinstance(row[0], str) else None
            verdict = row[1] if isinstance(row[1], str) else None
            if prediction_id is None or verdict is None:
                continue
            brier = _number(row[2]) if len(row) > 2 else None
            item = by_id.get(prediction_id)
            evidence = _text(item.get("evidence_url")) if item else None
            claim = _text(item.get("claim")) if item else None
            if brier is None and item is not None:
                brier = _number(item.get("brier"))
            evidence_text = evidence or "none published"
            line = f"{prediction_id} resolved {verdict}. Evidence: {evidence_text}."
            changes.append(
                ForecastChange(
                    kind=ForecastChangeKind.RESOLVED,
                    prediction_id=prediction_id,
                    claim=claim,
                    what_changed=line,
                    evidence_url=evidence,
                    as_of=as_of,
                    direction=None,
                    confidence=None,
                    forecaster_probability=None,
                    verdict=verdict,
                    brier=brier,
                )
            )
    return changes


def load_forecast_dir(path: Path) -> ForecastBook:
    """Read WS-11 files if they are present. A missing directory yields nothing."""
    if not path.exists():
        return ForecastBook(())
    changes: list[ForecastChange] = []
    alerts_path = path / "alerts.json"
    ledger_path = path / "ledger.json"
    if alerts_path.is_file():
        changes.extend(_alerts_from_file(alerts_path))
    if ledger_path.is_file():
        payload = json.loads(ledger_path.read_text(encoding="utf-8"))
        if isinstance(payload, dict):
            changes.extend(resolution_changes(payload))
    return ForecastBook(tuple(changes))


def _alerts_from_file(path: Path) -> list[ForecastChange]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(payload, list):
        rows = payload
    elif isinstance(payload, dict) and isinstance(payload.get("rows"), list):
        rows = payload["rows"]
    else:
        return []
    return alert_changes([row for row in rows if isinstance(row, dict)])


def describe_kind(kind: ForecastChangeKind) -> str:
    match kind:
        case ForecastChangeKind.OPENED:
            return "opened"
        case ForecastChangeKind.PROBABILITY:
            return "probability"
        case ForecastChangeKind.RESOLVED:
            return "resolved"
        case _ as unreachable:
            assert_never(unreachable)

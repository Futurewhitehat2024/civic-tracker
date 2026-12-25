"""Write the small homepage and federal bootstrap files used for first paint."""

from __future__ import annotations

import json
from pathlib import Path


def _load(path: Path) -> dict:
    if not path.exists():
        return {"updated": None, "items": []}
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        return {"updated": None, "items": []}
    payload.setdefault("items", [])
    return payload


def _recent(items: list[dict], limit: int) -> list[dict]:
    rows = [item for item in items if isinstance(item, dict)]
    rows.sort(key=lambda item: str(item.get("date") or ""), reverse=True)
    return rows[:limit]


def build_bootstrap_from_repo(root: Path) -> None:
    data = root / "docs" / "data"
    status = _load(data / "status.json")
    federal = _load(data / "federal.json")
    awards = _load(data / "awards.json")
    deadlines = _load(data / "deadlines.json")
    counties = _load(data / "counties.json")
    coverage = _load(data / "county-coverage.json")
    bills = _load(root / "docs" / "bills" / "bills.json")
    recent_federal = _recent(federal.get("items") or [], 80)
    recent_deadlines = _recent(deadlines.get("items") or [], 40)
    (data / "federal-recent.json").write_text(
        json.dumps(
            {"updated": federal.get("updated"), "items": recent_federal},
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    (data / "deadlines-recent.json").write_text(
        json.dumps(
            {"updated": deadlines.get("updated"), "items": recent_deadlines},
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    bootstrap = {
        "updated": status.get("updated") or federal.get("updated"),
        "status": status,
        "federalItems": recent_federal[:24],
        "awards": _recent(
            [
                item
                for item in (awards.get("items") or [])
                if item.get("kind") in {"award", "grant"}
            ],
            12,
        ),
        "deadlines": recent_deadlines[:8],
        "meetings": _recent(counties.get("items") or [], 12),
        "bills": (bills.get("items") or [])[:12],
        "coverage": coverage,
    }
    bootstrap["activity"] = _load(data / "activity-velocity.json")
    (data / "home-bootstrap.json").write_text(
        json.dumps(bootstrap, indent=2) + "\n",
        encoding="utf-8",
    )

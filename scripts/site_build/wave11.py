"""Wave 11 compact bill index and official-date activity series."""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

EASTERN = ZoneInfo("America/New_York")
PAGE_SIZE = 25


def _load(path: Path) -> dict:
    if not path.exists():
        return {"items": []}
    payload = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(payload, dict):
        payload.setdefault("items", [])
        return payload
    if isinstance(payload, list):
        return {"items": payload}
    return {"items": []}


def _day(value: object) -> str:
    text = str(value or "")[:10]
    try:
        date.fromisoformat(text)
    except ValueError:
        return ""
    return text


def _jurisdiction(item: dict) -> str:
    raw = item.get("jurisdiction")
    if raw == "fl":
        return "fl"
    if isinstance(raw, dict) and str(raw.get("state") or "").upper() == "FL":
        return "fl"
    return "us"


def _chamber(item: dict) -> str:
    chamber = str(item.get("chamber") or "").strip().lower()
    if chamber in {"house", "senate"}:
        return chamber
    ident = str(item.get("identifier") or item.get("citation") or "").upper()
    if ident.startswith(("H.R", "H R", "HJ", "H.J", "HCON", "H.CON", "HRES", "H.RES")):
        return "house"
    if ident.startswith(("S.", "S ", "SJ", "S.J", "SCON", "S.CON", "SRES", "S.RES")):
        return "senate"
    return ""


def _bill_row(item: dict, jurisdiction: str | None = None) -> dict | None:
    if not isinstance(item, dict):
        return None
    title = item.get("title")
    if isinstance(title, dict):
        title_text = str(title.get("text") or "")
        url = str(title.get("source_url") or item.get("url") or "")
    else:
        title_text = str(title or "")
        url = str(item.get("url") or "")
    ident = str(item.get("identifier") or item.get("citation") or item.get("id") or "")
    day = _day(item.get("date") or item.get("actionDate") or item.get("published"))
    if not title_text and not ident:
        return None
    return {
        "id": str(item.get("id") or ident),
        "t": title_text,
        "d": day,
        "u": url,
        "n": ident,
        "c": _chamber(item),
        "j": jurisdiction or _jurisdiction(item),
        "y": day[:4] if day else "",
    }


def collect_bills(root: Path) -> list[dict]:
    rows: list[dict] = []
    seen: set[str] = set()
    shard_dir = root / "docs" / "data" / "shards" / "bill"
    if shard_dir.exists():
        for path in sorted(shard_dir.glob("*.json")):
            payload = _load(path)
            for item in payload.get("items") or []:
                row = _bill_row(item, "us")
                if not row or row["id"] in seen:
                    continue
                seen.add(row["id"])
                rows.append(row)
    featured = _load(root / "docs" / "bills" / "bills.json")
    for item in featured.get("items") or []:
        if str(item.get("jurisdiction") or "") != "fl":
            continue
        row = _bill_row(item, "fl")
        if not row or row["id"] in seen:
            continue
        seen.add(row["id"])
        rows.append(row)
    rows.sort(key=lambda row: (row.get("d") or "", row.get("n") or ""), reverse=True)
    return rows


def build_bill_index(root: Path) -> dict:
    rows = collect_bills(root)
    status = _load(root / "docs" / "data" / "status.json")
    congress = 0
    for item in status.get("items") or []:
        if item.get("id") == "congress-bills":
            congress = int(item.get("recordCount") or item.get("records") or 0)
            break
    federal_count = sum(1 for row in rows if row.get("j") == "us")
    payload = {
        "updated": status.get("updated"),
        "count": len(rows),
        "congressCount": congress or federal_count,
        "floridaCount": sum(1 for row in rows if row.get("j") == "fl"),
        "pageSize": PAGE_SIZE,
        "items": rows,
    }
    data = root / "docs" / "data"
    (data / "bills-index.json").write_text(
        json.dumps(payload, separators=(",", ":")) + "\n",
        encoding="utf-8",
    )
    recent = {
        "updated": payload["updated"],
        "count": payload["count"],
        "congressCount": payload["congressCount"],
        "floridaCount": payload["floridaCount"],
        "pageSize": PAGE_SIZE,
        "items": rows[:PAGE_SIZE],
    }
    (data / "bills-recent.json").write_text(
        json.dumps(recent, indent=2) + "\n",
        encoding="utf-8",
    )
    return payload


def _window_end(root: Path) -> date:
    status = _load(root / "docs" / "data" / "status.json")
    stamp = str(status.get("updated") or "")
    if stamp:
        try:
            parsed = datetime.fromisoformat(stamp)
            return parsed.astimezone(EASTERN).date()
        except ValueError:
            day = _day(stamp)
            if day:
                return date.fromisoformat(day)
    return datetime.now(EASTERN).date()


def _count_days(items: list[dict], start: date, end: date, pred) -> dict[str, int]:
    counts: dict[str, int] = {}
    cursor = start
    while cursor <= end:
        counts[cursor.isoformat()] = 0
        cursor += timedelta(days=1)
    for item in items:
        if not isinstance(item, dict) or not pred(item):
            continue
        day = _day(item.get("published") or item.get("actionDate") or item.get("date"))
        if day in counts:
            counts[day] += 1
    return counts


def build_activity(root: Path) -> dict:
    end = _window_end(root)
    start = end - timedelta(days=89)
    federal = _load(root / "docs" / "data" / "federal.json").get("items") or []
    counties = _load(root / "docs" / "data" / "counties.json").get("items") or []
    rules = _count_days(
        federal,
        start,
        end,
        lambda item: item.get("kind") == "federal_register",
    )
    bills = _count_days(federal, start, end, lambda item: item.get("kind") == "bill")
    meetings = _count_days(counties, start, end, lambda item: True)
    days = []
    cursor = start
    while cursor <= end:
        key = cursor.isoformat()
        days.append(
            {
                "date": key,
                "rules": rules[key],
                "bills": bills[key],
                "meetings": meetings[key],
            }
        )
        cursor += timedelta(days=1)
    payload = {
        "updated": _load(root / "docs" / "data" / "status.json").get("updated"),
        "caption": (
            "Daily published federal rules, bills, and county agendas by official record date"
        ),
        "days": days,
    }
    (root / "docs" / "data" / "activity-velocity.json").write_text(
        json.dumps(payload, indent=2) + "\n",
        encoding="utf-8",
    )
    return payload


def build_wave11_from_repo(root: Path) -> None:
    build_bill_index(root)
    build_activity(root)

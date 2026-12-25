"""Static search index for the public federal record pages."""

import json
import re
from pathlib import Path

from scripts.site_build.policy import load_policy
from scripts.site_build.records import Record, collect_records

_TOKEN = re.compile(r"[a-z0-9]+")
_POLICY_PATH = Path(__file__).with_name("source_policy.json")


def tokenize(text: str) -> list[str]:
    """Match docs/search/query.js, including H.R. as one token."""
    normalized = re.sub(r"(?<=[a-z])\.(?=[a-z])", "", text.lower())
    for pattern, replacement in (
        (r"\bh\s+r\b", "hr"),
        (r"\bh\s+j\s+res\b", "hjres"),
        (r"\bs\s+j\s+res\b", "sjres"),
        (r"\bh\s+con\s+res\b", "hconres"),
        (r"\bs\s+con\s+res\b", "sconres"),
        (r"\bh\s+res\b", "hres"),
        (r"\bs\s+res\b", "sres"),
    ):
        normalized = re.sub(pattern, replacement, normalized)
    return _TOKEN.findall(normalized)


def build_search_index(records: list[Record]) -> dict:
    """Newest records first, so a smaller doc index is the newer record."""
    ordered = sorted(records, key=lambda record: (record.date, record.id), reverse=True)
    docs = []
    terms: dict[str, list[int]] = {}
    for index, record in enumerate(ordered):
        docs.append(
            {
                "kind": record.kind,
                "id": record.id,
                "title": record.title,
                "identifier": record.identifier,
                "date": record.date,
                "source": record.source,
                "href": f"../r/{record.kind}/{record.id}.html",
            }
        )
        blob = " ".join(
            part
            for part in (
                record.title,
                record.identifier,
                record.source,
                record.id,
                record.document_type,
                record.summary,
            )
            if part
        )
        for token in dict.fromkeys(tokenize(blob)):
            terms.setdefault(token, []).append(index)
    as_of = max((record.as_of for record in ordered), default=None)
    return {"asOf": as_of, "docs": docs, "terms": terms}


def _append_doc(payload: dict, doc: dict, blob: str) -> None:
    index = len(payload["docs"])
    payload["docs"].append(doc)
    for token in dict.fromkeys(tokenize(blob)):
        payload["terms"].setdefault(token, []).append(index)


def _load_items(path: Path) -> list[dict]:
    if not path.exists():
        return []
    payload = json.loads(path.read_text(encoding="utf-8"))
    items = payload.get("items") if isinstance(payload, dict) else None
    return [item for item in items or [] if isinstance(item, dict)]


def add_public_feeds(payload: dict, root: Path) -> dict:
    """Add awards, Florida bills, and county meetings to the public search index."""
    for item in _load_items(root / "docs" / "data" / "awards.json"):
        title = str(item.get("title") or "Award")
        kind = str(item.get("kind") or "award")
        identifier = ""
        if kind == "naics":
            identifier = str(item.get("naics") or item.get("agency") or "")
        elif kind == "agency":
            identifier = str(item.get("agency") or title)
        _append_doc(
            payload,
            {
                "kind": kind,
                "id": item.get("id"),
                "title": title,
                "identifier": identifier,
                "date": item.get("date") or item.get("asOf"),
                "source": item.get("source") or "USAspending",
                "href": "../money/awards.html",
                "official": item.get("url"),
                "place": item.get("place"),
                "agency": item.get("agency") or item.get("naics"),
                "amount": item.get("amount"),
            },
            " ".join(
                str(part)
                for part in (
                    title,
                    item.get("agency"),
                    item.get("place"),
                    item.get("source"),
                    "usaspending award",
                )
                if part
            ),
        )
    bills = json.loads((root / "docs" / "bills" / "bills.json").read_text(encoding="utf-8"))
    for item in bills.get("items") or []:
        if not isinstance(item, dict) or item.get("jurisdiction") != "fl":
            continue
        title_obj = item.get("title") if isinstance(item.get("title"), dict) else {}
        title = str(title_obj.get("text") or item.get("citation") or "Florida bill")
        official = title_obj.get("source_url")
        citation = str(item.get("citation") or item.get("id") or "")
        date = ""
        timeline = item.get("status_timeline") or []
        if timeline and isinstance(timeline[0], dict):
            date = str(timeline[0].get("date") or "")
        _append_doc(
            payload,
            {
                "kind": "fl-bill",
                "id": item.get("id"),
                "title": title,
                "identifier": citation,
                "date": date,
                "source": "Florida Legislature",
                "href": "../bills/bill.html?id=" + str(item.get("id") or ""),
                "official": official,
            },
            " ".join(part for part in (title, citation, "florida legislature bill") if part),
        )
    for item in _load_items(root / "docs" / "data" / "counties.json"):
        title = str(item.get("title") or "County meeting")
        source = str(item.get("source") or "Florida county")
        _append_doc(
            payload,
            {
                "kind": "meeting",
                "id": item.get("id"),
                "title": title,
                "identifier": item.get("identifier") or item.get("id"),
                "date": item.get("date"),
                "source": source,
                "href": item.get("url") or "../place/index.html",
                "official": item.get("url"),
            },
            " ".join(
                part
                for part in (title, source, item.get("summary"), "florida county meeting")
                if part
            ),
        )
    return payload


def build_search_from_repo(root: Path) -> int:
    policy = load_policy(_POLICY_PATH)
    federal = json.loads((root / "docs" / "data" / "federal.json").read_text(encoding="utf-8"))
    notices = json.loads(
        (root / "docs" / "data" / "federal-notices.json").read_text(encoding="utf-8")
    )
    records = collect_records(federal, notices, policy)
    payload = add_public_feeds(build_search_index(records), root)
    out = root / "docs" / "search" / "index.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return len(payload["docs"])

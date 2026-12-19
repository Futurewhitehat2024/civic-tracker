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


def build_search_from_repo(root: Path) -> int:
    policy = load_policy(_POLICY_PATH)
    federal = json.loads((root / "docs" / "data" / "federal.json").read_text(encoding="utf-8"))
    notices = json.loads(
        (root / "docs" / "data" / "federal-notices.json").read_text(encoding="utf-8")
    )
    records = collect_records(federal, notices, policy)
    payload = build_search_index(records)
    out = root / "docs" / "search" / "index.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return len(records)

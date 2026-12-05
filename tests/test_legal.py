"""Published legal pages match the drafts and the version manifest.

WS-4 can log acceptance against docs/legal/versions.json. The sha256 is the
published HTML file. legal/SIGNOFF.md records that counsel has not signed.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
LEGAL = ROOT / "legal"

REQUIRED = (
    "terms",
    "privacy",
    "acceptable-use",
    "disclaimer",
    "dmca",
    "accessibility",
    "contact",
)


def _visible(html: str) -> str:
    html = re.sub(r"<(script|style)\b.*?</\1>", " ", html, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", html)
    return re.sub(r"\s+", " ", text).strip()


def _paragraphs(markdown: str) -> list[str]:
    chunks = re.split(r"\n\s*\n", markdown.strip())
    paragraphs = []
    for chunk in chunks:
        lines = [line.strip() for line in chunk.splitlines() if line.strip()]
        if not lines or lines[0].startswith("#") or lines[0].startswith("Version:"):
            continue
        paragraphs.append(" ".join(lines))
    return paragraphs


def _manifest() -> dict:
    return json.loads((DOCS / "legal" / "versions.json").read_text(encoding="utf-8"))


def test_signoff_note_is_not_a_fake_approval() -> None:
    text = (LEGAL / "SIGNOFF.md").read_text(encoding="utf-8").lower()
    assert "not signed" in text
    assert "counsel" in text
    assert "trademark" in text


def test_manifest_matches_published_pages() -> None:
    manifest = _manifest()
    documents = manifest["documents"]
    assert [doc["id"] for doc in documents] == list(REQUIRED)
    for doc in documents:
        path = DOCS / doc["path"]
        page = path.read_text(encoding="utf-8")
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        assert doc["sha256"] == digest
        assert doc["version"] in page
        assert doc["effective"] == "2026-12-05"
        assert doc["title"]
        assert isinstance(doc["requiresAcceptance"], bool)
        visible = _visible(page)
        assert "Written with automated tools." in visible
        draft = (LEGAL / f"{doc['id']}.md").read_text(encoding="utf-8")
        for paragraph in _paragraphs(draft):
            assert paragraph in visible, f"{doc['id']} missing: {paragraph[:120]}"


def test_acceptance_docs_are_marked() -> None:
    marked = {doc["id"] for doc in _manifest()["documents"] if doc["requiresAcceptance"]}
    assert marked == {"terms", "privacy", "acceptable-use", "disclaimer"}


def test_primary_pages_link_the_legal_nav() -> None:
    for name in ("index.html", "about.html", "federal.html", "status.html"):
        text = (DOCS / name).read_text(encoding="utf-8")
        assert "data-legal-nav" in text
        for doc_id in REQUIRED:
            filename = "acceptable-use.html" if doc_id == "acceptable-use" else f"{doc_id}.html"
            assert f'href="{filename}"' in text


def test_legal_pages_skip_to_content() -> None:
    for doc_id in REQUIRED:
        filename = "acceptable-use.html" if doc_id == "acceptable-use" else f"{doc_id}.html"
        text = (DOCS / filename).read_text(encoding="utf-8")
        assert 'class="skip-link"' in text
        assert 'id="content"' in text
        assert "trades.html" not in text

"""Legal page shells publish placeholders, not uncleared counsel text."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"
PLACEHOLDER = "[Counsel draft not published.]"
REQUIRED = (
    "terms",
    "privacy",
    "acceptable-use",
    "disclaimer",
    "dmca",
    "fcra",
    "accessibility",
    "contact",
)


def _html_files() -> list[Path]:
    return sorted(DOCS.rglob("*.html"))


def test_legal_pages_are_placeholders_with_draft_banner() -> None:
    manifest = json.loads((DOCS / "legal" / "versions.json").read_text(encoding="utf-8"))
    ids = [doc["id"] for doc in manifest["documents"]]
    assert ids == list(REQUIRED)
    for doc in manifest["documents"]:
        path = DOCS / doc["path"]
        text = path.read_text(encoding="utf-8")
        assert "DRAFT, pending licensed Florida attorney review." in text
        assert f'data-legal-slot="{doc["id"]}">{PLACEHOLDER}' in text
        assert "Effective " not in text
        assert doc["text"] == "placeholder"
        assert doc["effective"] is None
        assert doc["requiresAcceptance"] is False
        assert doc["sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
        assert "arbitration" not in text.lower()


def test_disclosure_slots_are_not_the_counsel_short_forms() -> None:
    slotted = []
    for path in _html_files():
        text = path.read_text(encoding="utf-8")
        if 'data-disclosure="d5"' in text:
            slotted.append(path)
    names = {path.name for path in slotted}
    assert {
        "index.html",
        "federal.html",
        "status.html",
        "about.html",
        "corrections.html",
        "methodology.html",
        "terms.html",
        "privacy.html",
        "acceptable-use.html",
        "disclaimer.html",
        "dmca.html",
        "fcra.html",
        "accessibility.html",
        "contact.html",
    } <= names
    for path in slotted:
        text = path.read_text(encoding="utf-8")
        assert "[D5 short form not published.]" in text, path.name
        assert "[D4 short form not published.]" in text, path.name
        assert "[D1 short form not published.]" in text, path.name
    for name in ("federal.html", "status.html"):
        assert "[D1 micro-banner not published.]" in (DOCS / name).read_text(encoding="utf-8")
    for name in ("corrections.html", "methodology.html"):
        text = (DOCS / name).read_text(encoding="utf-8")
        assert "DRAFT, pending licensed Florida attorney review." in text
        assert PLACEHOLDER in text


def test_off_features_are_not_on_the_site() -> None:
    config = (DOCS / "js" / "config.js").read_text(encoding="utf-8")
    for flag in ("sms", "billing", "geocoder", "correctionsForm", "forecasts"):
        assert re.search(rf"{flag}:\s*false", config), flag
    assert not (DOCS / "legal" / "sms.html").exists()
    assert not (DOCS / "legal" / "billing.html").exists()
    blob = "\n".join(path.read_text(encoding="utf-8") for path in _html_files())
    blob += (DOCS / "js" / "config.js").read_text(encoding="utf-8")
    blob += (DOCS / "js" / "common.js").read_text(encoding="utf-8")
    assert "Census geocoder" not in blob
    assert "sms.html" not in blob
    assert "billing.html" not in blob
    assert "arbitration" not in blob.lower()
    assert not re.search(r"\$\s*\d", blob)


def test_brand_name_is_only_in_config() -> None:
    config = (DOCS / "js" / "config.js").read_text(encoding="utf-8")
    assert 'name: "GovWatcher"' in config
    hits = []
    for path in _html_files() + list((DOCS / "js").glob("*.js")):
        if path.name == "config.js":
            continue
        if "GovWatcher" in path.read_text(encoding="utf-8"):
            hits.append(path.name)
    assert not hits, hits


def test_footer_links_resolve() -> None:
    for name in ("index.html", "federal.html", "status.html", "about.html"):
        text = (DOCS / name).read_text(encoding="utf-8")
        for doc_id in REQUIRED:
            assert f'href="legal/{doc_id}.html"' in text
        assert 'href="corrections.html"' in text
        assert 'href="methodology.html"' in text

"""Uncleared counsel text is on this branch only and must not use the arbitration box."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"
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


def test_legal_pages_keep_the_draft_banner_and_courts_clause() -> None:
    manifest = json.loads((DOCS / "legal" / "versions.json").read_text(encoding="utf-8"))
    ids = [doc["id"] for doc in manifest["documents"]]
    assert ids == list(REQUIRED)
    terms = (DOCS / "legal" / "terms.html").read_text(encoding="utf-8")
    assert "state and federal courts located in [VENUE COUNTY, FLORIDA]" in terms
    assert "[OPERATING ENTITY]" in terms
    assert "[CONTACT EMAIL]" in terms
    for doc in manifest["documents"]:
        path = DOCS / doc["path"]
        page = path.read_text(encoding="utf-8")
        assert "DRAFT, pending licensed Florida attorney review." in page
        assert "Effective " not in page
        assert "[Counsel draft not published.]" not in page
        assert doc["text"] == "draft"
        assert doc["effective"] is None
        assert doc["requiresAcceptance"] is False
        assert doc["sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
        assert "arbitration" not in page.lower()


def test_short_forms_follow_the_placement_matrix() -> None:
    for path in _html_files():
        page = path.read_text(encoding="utf-8")
        if 'data-disclosure="d5"' not in page:
            continue
        assert "is a private service. It is not affiliated" in page, path.name
        assert "is nonpartisan and independent." in page, path.name
        assert "Not legal, financial, tax, insurance or investment advice." in page, path.name
        assert "short form not published" not in page, path.name
        assert "[Counsel draft not published.]" not in page, path.name
    federal = (DOCS / "federal.html").read_text(encoding="utf-8")
    assert "May be delayed or inaccurate. Verify at the source. Not advice." in federal


def test_off_features_are_not_on_the_site() -> None:
    config = (DOCS / "js" / "config.js").read_text(encoding="utf-8")
    for flag in ("sms", "billing", "geocoder", "correctionsForm", "forecasts"):
        assert re.search(rf"{flag}:\s*false", config), flag
    assert not (DOCS / "legal" / "sms.html").exists()
    assert not (DOCS / "legal" / "billing.html").exists()
    blob = "\n".join(
        path.read_text(encoding="utf-8")
        for path in _html_files()
        if "r" not in path.relative_to(DOCS).parts[:1]
    )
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
        text = path.read_text(encoding="utf-8")
        text = re.sub(r"<!-- seo:start -->.*?<!-- seo:end -->", "", text, flags=re.DOTALL)
        text = re.sub(r"<title>.*?</title>", "", text, flags=re.DOTALL)
        if "GovWatcher" in text:
            hits.append(path.name)
    assert not hits, hits


def test_footer_links_resolve() -> None:
    for name in ("index.html", "federal.html", "status.html", "about.html"):
        text = (DOCS / name).read_text(encoding="utf-8")
        for doc_id in REQUIRED:
            assert f'href="legal/{doc_id}.html"' in text
        assert 'href="corrections.html"' in text
        assert 'href="methodology.html"' in text

"""Dec 5 decisions: working name, draft legal banner, and no off-feature UI."""

from __future__ import annotations

import re
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"

LEGAL_PAGES = (
    "legal/terms.html",
    "legal/privacy.html",
    "legal/acceptable-use.html",
    "legal/disclaimer.html",
    "legal/dmca.html",
    "legal/fcra.html",
    "legal/accessibility.html",
    "legal/contact.html",
)

BANNER = "DRAFT, pending licensed Florida attorney review."


def _visible(html: str) -> str:
    html = re.sub(r"<(script|style)\b.*?</\1>", " ", html, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", html)
    return re.sub(r"\s+", " ", text)


def _config_name() -> str:
    raw = (DOCS / "js" / "config.js").read_text(encoding="utf-8")
    match = re.search(r'name:\s*"([^"]+)"', raw)
    assert match
    return match.group(1)


def test_working_name_is_only_in_config() -> None:
    assert _config_name() == "GovWatcher"
    hits = []
    for path in list(DOCS.glob("*.html")) + list((DOCS / "js").glob("*.js")):
        if path.name == "config.js":
            continue
        if "GovWatcher" in path.read_text(encoding="utf-8"):
            hits.append(path.name)
    assert not hits, hits


def test_legal_pages_keep_the_draft_banner() -> None:
    for name in LEGAL_PAGES:
        text = _visible((DOCS / name).read_text(encoding="utf-8"))
        assert BANNER in text, name


def test_public_pages_omit_off_feature_controls() -> None:
    for path in DOCS.rglob("*.html"):
        raw = path.read_text(encoding="utf-8")
        text = _visible(raw).lower()
        assert "arbitration" not in text, path.name
        assert not re.search(r"\$\s*\d", text), path.name
        assert "brier" not in text, path.name
        assert "past accuracy" not in text, path.name
        assert 'type="checkbox"' not in raw.lower(), path.name
        assert 'type="password"' not in raw.lower(), path.name
        assert "create an account" not in text, path.name
        assert "sign up" not in text, path.name


def test_donor_people_and_court_rules() -> None:
    privacy = _visible((DOCS / "legal" / "privacy.html").read_text(encoding="utf-8")).lower()
    assert "individual donor names are not published" in privacy
    use = _visible((DOCS / "legal" / "acceptable-use.html").read_text(encoding="utf-8")).lower()
    assert "private individual" in use
    terms = _visible((DOCS / "legal" / "terms.html").read_text(encoding="utf-8")).lower()
    assert "decided in court" in terms
    assert "does not collect a date of birth" in terms
    disclaimer = _visible((DOCS / "legal" / "disclaimer.html").read_text(encoding="utf-8")).lower()
    assert "does not publish a forecast record" in disclaimer

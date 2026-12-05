"""Corrections log is public, and the report form stays off without a backend."""

from __future__ import annotations

import json
import re
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"


def _config_value(key: str) -> str:
    raw = (DOCS / "js" / "config.js").read_text(encoding="utf-8")
    match = re.search(rf"{key}:\s*\"([^\"]*)\"", raw)
    assert match, key
    return match.group(1)


def test_corrections_log_is_linked_and_valid() -> None:
    page = (DOCS / "corrections.html").read_text(encoding="utf-8")
    assert 'href="data/corrections.json"' in page
    assert "js/corrections.js" in page
    data = json.loads((DOCS / "data" / "corrections.json").read_text(encoding="utf-8"))
    assert isinstance(data["items"], list)
    for item in data["items"]:
        assert item["date"]
        assert item["change"]
    home = (DOCS / "index.html").read_text(encoding="utf-8")
    assert 'href="corrections.html"' in home


def test_report_uses_published_contact_and_no_invented_mailbox() -> None:
    page = (DOCS / "corrections.html").read_text(encoding="utf-8")
    contact_url = _config_value("contactUrl")
    assert contact_url in page
    email = _config_value("contactEmail")
    if not email:
        assert "mailto:" not in page


def test_corrections_form_is_not_rendered() -> None:
    html = (DOCS / "corrections.html").read_text(encoding="utf-8").lower()
    assert "<form" not in html
    assert "type=\"email\"" not in html
    script = (DOCS / "js" / "corrections.js").read_text(encoding="utf-8")
    assert "correctionsForm === true" in script
    assert script.index("correctionsForm === true") < script.index('createElement("form")')
    flags = DOCS / "js" / "flags.js"
    if flags.exists():
        raw = "".join(flags.read_text(encoding="utf-8").split())
        assert "correctionsForm:true" not in raw

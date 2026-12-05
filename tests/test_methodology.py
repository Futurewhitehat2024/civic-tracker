"""Methodology page states sources, citation fields, and the automated-text label."""

from __future__ import annotations

import re
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"

TRADE = re.compile(r"stock\s+act|periodic\s+transaction|congressional\s+trades?", re.I)


def _visible(html: str) -> str:
    html = re.sub(r"<(script|style)\b.*?</\1>", " ", html, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", html)
    return re.sub(r"\s+", " ", text)


def test_methodology_names_sources_and_labels_automation() -> None:
    page = (DOCS / "methodology.html").read_text(encoding="utf-8")
    text = _visible(page)
    for phrase in (
        "Congress.gov",
        "Federal Register",
        "House Clerk",
        "Senate Legislative Information System",
        "Written with automated tools.",
        "status.html",
    ):
        assert phrase in page or phrase in text
    assert not TRADE.search(text)
    assert 'href="methodology.html"' in (DOCS / "about.html").read_text(encoding="utf-8")
    federal = _visible((DOCS / "federal.html").read_text(encoding="utf-8"))
    assert "when this feed file was last written" in federal

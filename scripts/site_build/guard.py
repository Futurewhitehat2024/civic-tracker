"""Reject record pages that publish restricted data or skip the site config."""

import re
from pathlib import Path

# Official bill titles may contain the word "trade". These are structure we add,
# not words that appear in a government title.
BANNED = (
    "trades.json",
    "amountRange",
    "contributor_name",
    "individual donor",
    "coming soon",
    "sign up",
)
# Whole word only, so an official title that says "subscriber" still publishes.
BANNED_WORDS = (re.compile(r"\bsubscribe\b", re.IGNORECASE),)
OFF_FLAG_MARKERS = ("data-flag-off", "data-cta")


def guard_record_pages(pages: Path) -> None:
    """Raise if a generated page is missing the brand config or shows restricted data."""
    html_pages = sorted(pages.rglob("*.html"))
    if not html_pages:
        raise SystemExit(f"No record pages under {pages}")
    for path in html_pages:
        text = path.read_text(encoding="utf-8")
        lowered = text.lower()
        for banned in BANNED:
            if banned.lower() in lowered:
                raise SystemExit(f"{path} contains restricted or teaser text: {banned}")
        for pattern in BANNED_WORDS:
            if pattern.search(text):
                raise SystemExit(f"{path} contains restricted or teaser text: subscribe")
        if "js/config.js" not in text:
            raise SystemExit(f"{path} does not load docs/js/config.js")
        for marker in OFF_FLAG_MARKERS:
            if marker in text:
                raise SystemExit(f"{path} renders a flag-off control")

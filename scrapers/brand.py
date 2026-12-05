"""The display name lives in docs/js/config.js. New output uses that value."""

from __future__ import annotations

import re

from scrapers.config import ROOT

_NAME = re.compile(r"""name:\s*"([^"\\]+)"\s*,""")


def site_name() -> str:
    text = (ROOT / "docs" / "js" / "config.js").read_text(encoding="utf-8")
    found = _NAME.search(text)
    if found is None or not found.group(1).strip():
        raise ValueError("docs/js/config.js is missing the site name")
    return found.group(1).strip()

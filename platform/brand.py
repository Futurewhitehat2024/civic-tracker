"""The site name lives in docs/js/config.js and nowhere else."""

from __future__ import annotations

import re
from pathlib import Path

_CONFIG = Path(__file__).resolve().parents[1] / "docs" / "js" / "config.js"
_NAME = re.compile(r"""name:\s*["']([^"']+)["']""")


def site_name() -> str:
    text = _CONFIG.read_text(encoding="utf-8")
    match = _NAME.search(text)
    if match is None or not match.group(1).strip():
        raise RuntimeError("docs/js/config.js has no site name")
    return match.group(1).strip()

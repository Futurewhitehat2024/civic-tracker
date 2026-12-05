"""Read the production flags published in docs/js/flags.js."""

from __future__ import annotations

import re
from pathlib import Path

_FLAG_LINE = re.compile(r"^\s*([A-Za-z][A-Za-z0-9]*)\s*:\s*(true|false)\s*,?\s*$")


def load_client_flags(path: Path) -> dict[str, bool]:
    """Return the boolean flags declared in the client flags file.

    The site renders a product only when its flag is true. Scrapers and tests
    read the same file so the server and the pages cannot drift.
    """
    flags: dict[str, bool] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        match = _FLAG_LINE.match(line)
        if match is None:
            continue
        flags[match.group(1)] = match.group(2) == "true"
    if not flags:
        raise ValueError(f"{path} does not declare any flags")
    return flags

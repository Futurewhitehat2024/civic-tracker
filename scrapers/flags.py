"""Production feature flags.

`platform/flags/production.json` is the server copy. `docs/js/flags.js` mirrors
it for the static pages. A flag that is not exactly true is off.
"""

import json

from scrapers.config import ROOT

FLAGS_PATH = ROOT / "platform" / "flags" / "production.json"


def production_flags() -> dict[str, bool]:
    try:
        payload = json.loads(FLAGS_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    if not isinstance(payload, dict):
        return {}
    return {str(key): value is True for key, value in payload.items()}


def flag_enabled(name: str) -> bool:
    return production_flags().get(name) is True

"""Production flags. Every account feature stays off until a host is approved."""

from __future__ import annotations

import json
from enum import Enum
from pathlib import Path
from types import MappingProxyType

from platform.errors import FeatureDisabledError

_PRODUCTION_PATH = Path(__file__).resolve().parent / "flags" / "production.json"

_JSON_KEYS = {
    "accounts": "accounts",
    "archive_search": "archiveSearch",
    "saved_searches": "savedSearches",
    "watchlists": "watchlists",
    "api_keys": "apiKeys",
    "bulk_export": "bulkExport",
    "billing": "billing",
    "privacy_self_serve": "privacySelfServe",
}


class Flag(Enum):
    ACCOUNTS = "accounts"
    ARCHIVE_SEARCH = "archive_search"
    SAVED_SEARCHES = "saved_searches"
    WATCHLISTS = "watchlists"
    API_KEYS = "api_keys"
    BULK_EXPORT = "bulk_export"
    BILLING = "billing"
    PRIVACY_SELF_SERVE = "privacy_self_serve"


def _load_production() -> MappingProxyType[Flag, bool]:
    payload = json.loads(_PRODUCTION_PATH.read_text(encoding="utf-8"))
    values = {}
    for flag in Flag:
        # Missing or non-true values stay off.
        values[flag] = payload.get(_JSON_KEYS[flag.value]) is True
    return MappingProxyType(values)


# Frozen on purpose: nothing in this process can flip a production flag.
PRODUCTION = _load_production()


def require(flag: Flag, *, surface: str = "production") -> None:
    """Refuse the product entry unless this process is the explicit test surface.

    The test surface is an argument, not an environment variable. Production
    reads ``PRODUCTION`` and that map is false for every flag.
    """
    if surface == "test":
        return
    if PRODUCTION.get(flag) is not True:
        raise FeatureDisabledError(flag.value)

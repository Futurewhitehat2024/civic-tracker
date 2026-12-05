"""Production flags. Every account feature stays off until a host is approved."""

from __future__ import annotations

from enum import Enum
from types import MappingProxyType

from platform.errors import FeatureDisabledError


class Flag(Enum):
    ACCOUNTS = "accounts"
    ARCHIVE_SEARCH = "archive_search"
    SAVED_SEARCHES = "saved_searches"
    WATCHLISTS = "watchlists"
    API_KEYS = "api_keys"
    BULK_EXPORT = "bulk_export"
    BILLING = "billing"
    PRIVACY_SELF_SERVE = "privacy_self_serve"


# Frozen on purpose: nothing in this process can flip a production flag.
PRODUCTION = MappingProxyType({flag: False for flag in Flag})


def require(flag: Flag, *, surface: str = "production") -> None:
    """Refuse the product entry unless this process is the explicit test surface.

    The test surface is an argument, not an environment variable. Production
    reads ``PRODUCTION`` and that map is false for every flag.
    """
    if surface == "test":
        return
    if PRODUCTION.get(flag) is not True:
        raise FeatureDisabledError(flag.value)

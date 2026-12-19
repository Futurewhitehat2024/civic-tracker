import re
from pathlib import Path

import pytest

from platform.flags import PRODUCTION, Flag

REPO = Path(__file__).resolve().parents[2]

SERVER_FLAGS = {
    "accounts": False,
    "archive_search": False,
    "saved_searches": False,
    "watchlists": False,
    "api_keys": False,
    "bulk_export": False,
    "billing": False,
    "privacy_self_serve": False,
}

CLIENT_FLAGS = {
    "accounts": False,
    "archiveSearch": False,
    "savedSearches": False,
    "watchlists": False,
    "apiKeys": False,
    "bulkExport": False,
    "billing": False,
    "privacySelfServe": False,
}

BANNED_PAGE_PHRASES = (
    "create account",
    "sign in",
    "sign up",
    "coming soon",
    "beta soon",
    "launching",
    "api key",
)


def test_production_flags_are_frozen_off() -> None:
    assert {flag.value: PRODUCTION[flag] for flag in Flag} == SERVER_FLAGS
    with pytest.raises(TypeError):
        PRODUCTION[Flag.ACCOUNTS] = True  # type: ignore[index]


def test_client_flags_match_and_stay_off() -> None:
    text = (REPO / "docs" / "js" / "flags.js").read_text(encoding="utf-8")
    production = (REPO / "platform" / "flags" / "production.json").read_text(encoding="utf-8")
    for name, enabled in CLIENT_FLAGS.items():
        assert enabled is False
        assert f'"{name}": false' in text
        assert f'"{name}": false' in production


def test_public_pages_do_not_offer_closed_features() -> None:
    pages = sorted((REPO / "docs").rglob("*.html"))
    assert pages
    offer = re.compile(
        r"<(?:a|button)\b[^>]*>[^<]*(?:sign up|sign in|create account|api key)",
        re.IGNORECASE,
    )
    for path in pages:
        text = path.read_text(encoding="utf-8")
        lowered = text.lower()
        for phrase in ("coming soon", "beta soon", "launching"):
            assert phrase not in lowered, f"{path.name} contains {phrase!r}"
        assert offer.search(text) is None, f"{path.name} offers a closed account feature"


def test_client_config_names_one_brand_and_the_hosted_project() -> None:
    text = (REPO / "docs" / "js" / "config.js").read_text(encoding="utf-8")
    assert text.count('name: "') == 1
    assert "https://wtxnczjtsmxriwystrtg.supabase.co" in text
    assert "supabaseAnonKey" in text
    assert "service_role" not in text


def test_stdlib_platform_still_imports() -> None:
    import platform

    assert platform.python_version().startswith("3.")
    assert callable(platform.system)

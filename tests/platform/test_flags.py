import re
from pathlib import Path

import pytest

from platform.flags import PRODUCTION, Flag

REPO = Path(__file__).resolve().parents[2]

SERVER_FLAGS = {
    "accounts": True,
    "archive_search": True,
    "saved_searches": True,
    "watchlists": True,
    "api_keys": False,
    "bulk_export": True,
    "billing": False,
    "privacy_self_serve": False,
}

CLIENT_FLAGS = {
    "accounts": True,
    "archiveSearch": True,
    "savedSearches": True,
    "watchlists": True,
    "apiKeys": False,
    "bulkExport": True,
    "billing": False,
    "privacySelfServe": False,
}


def test_production_flags_match_wave_two() -> None:
    assert {flag.value: PRODUCTION[flag] for flag in Flag} == SERVER_FLAGS
    with pytest.raises(TypeError):
        PRODUCTION[Flag.ACCOUNTS] = False  # type: ignore[index]


def test_client_flags_match_production() -> None:
    text = (REPO / "docs" / "js" / "flags.js").read_text(encoding="utf-8")
    production = (REPO / "platform" / "flags" / "production.json").read_text(encoding="utf-8")
    for name, enabled in CLIENT_FLAGS.items():
        token = "true" if enabled else "false"
        assert f'"{name}": {token}' in text
        assert f'"{name}": {token}' in production
    assert '"billing": false' in text
    assert '"alerts.sms": false' in text


def test_public_pages_do_not_offer_closed_features() -> None:
    pages = sorted((REPO / "docs").rglob("*.html"))
    assert pages
    offer = re.compile(
        r"<(?:a|button)\b[^>]*>[^<]*(?:api key)",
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

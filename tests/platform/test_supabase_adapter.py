import json
from datetime import UTC, date, datetime

import httpx
import pytest

from platform.auth.supabase import SupabaseAuthProvider, register_with_supabase
from platform.entitlements.supabase import SupabaseEntitlements
from platform.errors import AgeGateError, EntitlementError, FeatureDisabledError, ValidationError
from platform.supabase_env import supabase_settings

NOW = datetime(2026, 12, 5, 18, 0, tzinfo=UTC)
PASSWORD = "correct horse battery"


def test_settings_come_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co/")
    monkeypatch.setenv("SUPABASE_ANON_KEY", "publishable-test-key")
    assert supabase_settings() == ("https://example.supabase.co", "publishable-test-key")
    monkeypatch.setenv("SUPABASE_ANON_KEY", "sb_secret_test")
    with pytest.raises(ValidationError):
        supabase_settings()
    header = "eyJhbGciOiJub25lIn0"
    payload = "eyJyb2xlIjoic2VydmljZV9yb2xlIn0"
    monkeypatch.setenv("SUPABASE_ANON_KEY", f"{header}.{payload}.sig")
    with pytest.raises(ValidationError):
        supabase_settings()


def test_supabase_signup_stays_off_and_profile_omits_plaintext(
    master_key: bytes, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_ANON_KEY", "publishable-test-key")
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.url.path.endswith("/signup"):
            return httpx.Response(
                200,
                json={"user": {"id": "user-1"}, "access_token": "session-token"},
            )
        return httpx.Response(201, json={})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    with pytest.raises(FeatureDisabledError):
        register_with_supabase(
            master_key=master_key,
            client=client,
            email="ada@example.com",
            password=PASSWORD,
            phone=None,
            birth_date=date(1990, 1, 1),
            now=NOW,
        )
    assert seen == []
    with pytest.raises(AgeGateError):
        register_with_supabase(
            master_key=master_key,
            client=client,
            email="ada@example.com",
            password=PASSWORD,
            phone=None,
            birth_date=date(2015, 1, 1),
            now=NOW,
            surface="test",
        )
    register_with_supabase(
        master_key=master_key,
        client=client,
        email="ada@example.com",
        password=PASSWORD,
        phone="+13055550123",
        birth_date=date(1990, 1, 1),
        now=NOW,
        surface="test",
    )
    profile = json.loads(seen[1].content)
    assert "ada@example.com" not in json.dumps(profile)
    assert "3055550123" not in json.dumps(profile)
    assert profile["age_band"] == "adult"
    assert seen[1].headers["apikey"] == "publishable-test-key"
    assert seen[1].url.path.endswith("/account_profiles")


def test_supabase_entitlements_default_to_the_public_tier() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["apikey"] == "publishable-test-key"
        assert "service_role" not in request.headers["authorization"]
        return httpx.Response(200, json=[])

    client = httpx.Client(transport=httpx.MockTransport(handler))
    access = SupabaseEntitlements(
        url="https://example.supabase.co",
        anon_key="publishable-test-key",
        access_token="session-token",
        client=client,
    )
    resolved = access.resolve("user-1")
    assert resolved.tiers == frozenset({"public"})
    assert access.allows(
        "user-1",
        dataset="federal",
        county=None,
        record_date=date(2026, 12, 1),
        today=date(2026, 12, 5),
    )
    assert not access.allows(
        "user-1",
        dataset="fec_donors",
        county=None,
        record_date=date(2026, 12, 1),
        today=date(2026, 12, 5),
    )
    with pytest.raises(EntitlementError):
        access.grant("user-1", "legal")


def test_provider_rejects_a_service_role_key(master_key: bytes) -> None:
    client = httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(500)))
    with pytest.raises(ValidationError):
        SupabaseAuthProvider(
            url="https://example.supabase.co",
            anon_key="service_role-test",
            master_key=master_key,
            client=client,
        )

import json
from datetime import UTC, date, datetime

import httpx
import pytest

from platform.auth.supabase import register_with_supabase
from platform.errors import FeatureDisabledError

NOW = datetime(2026, 12, 5, 18, 0, tzinfo=UTC)
PASSWORD = "correct horse battery"


def test_supabase_signup_stays_off_and_profile_omits_plaintext(master_key: bytes) -> None:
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
            url="https://example.supabase.co",
            anon_key="publishable-test-key",
            master_key=master_key,
            client=client,
            email="ada@example.com",
            password=PASSWORD,
            phone=None,
            birth_date=date(1990, 1, 1),
            now=NOW,
        )
    assert seen == []
    register_with_supabase(
        url="https://example.supabase.co",
        anon_key="publishable-test-key",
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



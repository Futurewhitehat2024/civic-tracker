import secrets
from datetime import UTC, datetime

import pytest

NOW = datetime(2026, 12, 5, 15, 0, tzinfo=UTC)


@pytest.fixture
def master_key() -> bytes:
    return secrets.token_bytes(32)

from datetime import date, timedelta
from pathlib import Path

import pytest

from platform.entitlements.local import LocalEntitlements
from platform.errors import EntitlementError

TODAY = date(2026, 12, 5)


def test_entitlements_history_county_and_blocked_datasets(tmp_path: Path) -> None:
    access = LocalEntitlements(tmp_path / "entitlements")
    access.grant("ada", "public")
    assert access.allows("ada", dataset="federal", county=None, record_date=TODAY, today=TODAY)
    old = TODAY - timedelta(days=30)
    assert not access.allows("ada", dataset="federal", county=None, record_date=old, today=TODAY)
    assert not access.allows("ada", dataset="archive", county=None, record_date=TODAY, today=TODAY)
    hidden = access.allows(
        "ada",
        dataset="fec_donors",
        county=None,
        record_date=TODAY,
        today=TODAY,
    )
    assert not hidden
    assert not access.allows("ada", dataset="pacer", county=None, record_date=TODAY, today=TODAY)
    access.grant("ada", "legal")
    assert access.allows(
        "ada",
        dataset="fec_aggregates",
        county="Miami-Dade",
        record_date=old,
        today=TODAY,
    )
    with pytest.raises(EntitlementError):
        access.export_rows("ada", "fec_donors")

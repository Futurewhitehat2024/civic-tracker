import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def _psql(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["psql", "-v", "ON_ERROR_STOP=1", *args],
        check=False,
        text=True,
        capture_output=True,
    )


def test_entitlement_policies() -> None:
    if shutil.which("psql") is None or _psql("-d", "postgres", "-c", "select 1").returncode != 0:
        if os.environ.get("REQUIRE_RLS") == "1":
            pytest.fail("postgres is required for the entitlement policy test")
        pytest.skip("postgres is not available")
    name = "govwatcher_rls"
    subprocess.run(["dropdb", "--if-exists", name], check=True)
    subprocess.run(["createdb", name], check=True)
    result = _psql(
        "-d",
        name,
        "-f",
        str(ROOT / "tests/platform/sql/prelude.sql"),
        "-f",
        str(ROOT / "supabase/migrations/20261205180000_accounts.sql"),
        "-f",
        str(ROOT / "supabase/tests/entitlements_rls_test.sql"),
    )
    if result.returncode != 0 or "Failed" in result.stdout or "Failed" in result.stderr:
        pytest.fail(result.stdout + "\n" + result.stderr)

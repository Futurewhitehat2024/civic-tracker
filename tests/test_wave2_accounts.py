"""Wave 2 accounts, watchlists, saved searches, alert preferences, and plans."""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
MIGRATION = ROOT / "supabase" / "migrations" / "20261224053000_wave2_profiles_watchlists.sql"
FUNCTIONS = ROOT / "functions"
BANNED = re.compile(r"coming\s+soon|industr(?:y|ies)", re.IGNORECASE)


def test_wave2_migration_is_idempotent_and_covers_rls() -> None:
    sql = MIGRATION.read_text(encoding="utf-8")
    lowered = sql.casefold()
    for table in (
        "public.profiles",
        "public.watchlists",
        "public.saved_searches",
        "public.alert_preferences",
        "public.plan_limits",
        "public.workspaces",
    ):
        assert f"create table if not exists {table}" in lowered
    assert "plan text not null default 'free'" in lowered
    assert "tier text not null default 'free'" in lowered
    assert "enable row level security" in lowered
    assert "profiles_own_select" in lowered
    assert "watchlists_own" in lowered
    assert "saved_searches_own" in lowered
    assert "alert_preferences_own" in lowered
    assert "on conflict (id) do update" in lowered
    assert "sms_alerts boolean not null" in lowered
    assert "false, false, false, false, false, 1" in lowered
    for banned in ("sb_publishable", "twilio", "service_role_key", "trades.json"):
        assert banned not in lowered
    assert BANNED.search(sql) is None


def test_account_watch_alert_and_plans_pages_are_wired() -> None:
    account = (DOCS / "account.html").read_text(encoding="utf-8")
    watch = (DOCS / "watch.html").read_text(encoding="utf-8")
    alerts = (DOCS / "alerts.html").read_text(encoding="utf-8")
    plans = (DOCS / "plans.html").read_text(encoding="utf-8")
    search = (DOCS / "search.html").read_text(encoding="utf-8")
    home = (DOCS / "index.html").read_text(encoding="utf-8")
    assert 'href="watch.html">Start monitoring' in home
    assert 'href="alerts.html">Get alerts' in home
    assert 'href="account.html">Create a free account' in home
    assert "js/session.js" in account
    assert "hosted-form" in account
    assert "watch-form" in watch
    assert "Email alerts use free-tier delivery" in alerts
    assert "SMS alerts require an approved SMS provider" in alerts
    assert "Free" in plans and "Pro" in plans and "Business" in plans
    assert "does not collect payment" in plans
    assert "save-search" in search
    pages = (
        DOCS / "account.html",
        DOCS / "watch.html",
        DOCS / "alerts.html",
        DOCS / "plans.html",
    )
    for path in pages:
        html = path.read_text(encoding="utf-8")
        assert "style=" not in html
        assert BANNED.search(html) is None
        assert "trades.html" not in html


def test_tier_utilities_exist_on_client_and_server() -> None:
    client = (DOCS / "js" / "tiers.js").read_text(encoding="utf-8")
    server = (FUNCTIONS / "_lib" / "tiers.js").read_text(encoding="utf-8")
    assert "history_days: 30" in client
    assert "history_days: 365" in client
    assert "watchlists: \"browser\"" in client
    assert "bulk_export: true" in client
    assert "export function allowsFeature" in server
    assert "sms_alerts: false" in server
    flag_path = ROOT / "platform" / "flags" / "production.json"
    flags = json.loads(flag_path.read_text(encoding="utf-8"))
    assert flags["accounts"] is True
    assert flags["billing"] is False
    assert flags["alerts.sms"] is False
    assert flags["alerts.email"] is True


def test_authored_wave2_files_skip_banned_copy() -> None:
    paths = [
        DOCS / "account.html",
        DOCS / "watch.html",
        DOCS / "alerts.html",
        DOCS / "plans.html",
        DOCS / "js" / "monitor.js",
        DOCS / "js" / "session.js",
        DOCS / "js" / "tiers.js",
        MIGRATION,
        ROOT / "README.md",
        ROOT / "PROGRESS.md",
        ROOT / "CHANGELOG.md",
    ]
    hits = []
    for path in paths:
        if BANNED.search(path.read_text(encoding="utf-8")):
            hits.append(str(path.relative_to(ROOT)))
    assert hits == []

"""The Supabase migration is present and does not send or store a key."""

from pathlib import Path

ROOT = Path(__file__).parents[1]
MIGRATION = ROOT / "supabase" / "migrations" / "20261205170000_ws5_alerts.sql"
FOLLOW_UP = ROOT / "supabase" / "migrations" / "20261219050000_ws5_accounts_tiers.sql"
FUNCTION = ROOT / "supabase" / "functions" / "alerts-digest" / "index.ts"


def test_migration_holds_delivery_and_has_no_vendor() -> None:
    sql = MIGRATION.read_text(encoding="utf-8")
    lowered = sql.casefold()
    assert "create table if not exists alerts.subscribers" in lowered
    assert "create table if not exists alerts.follows" in lowered
    assert "create table if not exists alerts.consent_log" in lowered
    assert "create table if not exists alerts.digest_state" in lowered
    assert "subscribers_are_adults" in lowered
    assert "sms_consent_recorded" in lowered
    assert "confirmed_has_timestamp" in lowered
    assert "sms_window_open" in lowered
    assert "sms_under_cap" in lowered
    assert "raise exception 'sms sends are off'" in lowered
    assert "raise exception 'email sends are off'" in lowered
    assert "'held', 'suppressed', 'deferred'" in lowered
    assert "alerts.run_scheduled_digests" in lowered
    for banned in ("sb_publishable", "twilio", "sendgrid", "mailgun", "trades.json"):
        assert banned not in lowered
    assert "'donor'" not in lowered
    assert "'trade'" not in lowered
    assert "create table if not exists alerts.subscribers" in lowered
    assert "create table if not exists alerts.follows" in lowered
    assert "jobname = 'alerts-build-digests'" in lowered


def test_follow_up_schema_is_idempotent_and_limits_the_public_tier() -> None:
    sql = FOLLOW_UP.read_text(encoding="utf-8")
    lowered = sql.casefold()
    assert "create table if not exists alerts.tier_limits" in lowered
    assert "create or replace view alerts.accounts" in lowered
    assert "values ('public', 18, 25, 5, 100)" in lowered
    assert "on conflict (id) do update" in lowered
    assert "follow limit reached" in lowered
    assert "target_id = 'saved-location'" in lowered
    assert "label = 'saved location'" in lowered
    assert "subscriber_id = auth.uid()" in lowered
    assert "raise exception 'sms sends are off'" not in lowered
    for banned in ("sb_publishable", "twilio", "sendgrid", "mailgun", "trades.json"):
        assert banned not in lowered
    assert "'donor'" not in lowered
    assert "'trade'" not in lowered


def test_edge_function_does_not_send_or_fetch_trades() -> None:
    source = FUNCTION.read_text(encoding="utf-8")
    assert 'const SENDS = "off"' in source
    assert "trades.json" not in source
    assert "sb_publishable" not in source
    assert "federal.json" in source
    assert "status.json" in source
    assert "digest job failed" in source

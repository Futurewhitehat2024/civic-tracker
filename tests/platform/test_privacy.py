import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from platform.errors import TermsError, ValidationError
from platform.privacy.breach import BreachIntake, plan_breach
from platform.privacy.sms import evaluate_sms, record_sms_consent
from platform.privacy.terms import TermsLog

NOW = datetime(2026, 12, 5, 18, 0, tzinfo=UTC)


def test_terms_are_versioned_and_anonymous_after_deletion(tmp_path: Path) -> None:
    log = TermsLog(tmp_path / "terms")
    body = "Disputes are heard in court."
    log.publish(document_id="terms", version="2026-12-05", body=body, effective_on="2026-12-05")
    with pytest.raises(TermsError):
        log.publish(
            document_id="terms",
            version="bad",
            body="Disputes go to arbitration.",
            effective_on="2026-12-05",
        )
    accepted = log.accept(
        account_id="ada",
        document_id="terms",
        version="2026-12-05",
        body=body,
        accepted_at=NOW,
        ip="203.0.113.4",
    )
    assert log.has_accepted_current("ada", "terms")
    assert accepted.body_sha256
    log.delete_personal_data("ada")
    assert log.export_personal_data("ada") is None
    receipt = log.receipts()[0]
    assert "account_id" not in receipt
    assert "203.0.113.4" not in json.dumps(receipt)


def test_breach_plan_does_not_send_and_sms_respects_both_clocks() -> None:
    quiet = plan_breach(
        BreachIntake(
            determined_on=date(2026, 12, 1),
            florida_residents=10,
            individuals=10,
            fields=frozenset({"email", "phone"}),
            encryption_key_exposed=False,
            extension_requested=False,
            harm_unlikely_documented=False,
            third_party_agent=False,
        )
    )
    assert quiet.personal_information is False
    assert quiet.sends_notices is False
    exposed = plan_breach(
        BreachIntake(
            determined_on=date(2026, 12, 1),
            florida_residents=500,
            individuals=1001,
            fields=frozenset({"email", "password"}),
            encryption_key_exposed=True,
            extension_requested=False,
            harm_unlikely_documented=False,
            third_party_agent=True,
        )
    )
    kinds = {step.kind for step in exposed.steps}
    expected = {
        "individuals",
        "department",
        "consumer_reporting_agencies",
        "third_party_to_covered_entity",
    }
    assert expected <= kinds
    assert exposed.sends_notices is False
    open_hour = evaluate_sms(
        now=NOW,
        recipient_zone="America/Los_Angeles",
        sent_at=[],
        consent_active=True,
    )
    assert open_hour.allowed is True
    early = evaluate_sms(
        now=datetime(2026, 12, 5, 12, 30, tzinfo=UTC),
        recipient_zone="America/Los_Angeles",
        sent_at=[],
        consent_active=True,
    )
    assert early.reason == "quiet_hours"
    capped = evaluate_sms(
        now=NOW,
        recipient_zone="America/New_York",
        sent_at=[NOW - timedelta(hours=1), NOW - timedelta(hours=2), NOW - timedelta(hours=3)],
        consent_active=True,
    )
    assert capped.reason == "daily_cap"
    closed = evaluate_sms(
        now=datetime(2026, 12, 6, 1, 0, tzinfo=UTC),
        recipient_zone="America/New_York",
        sent_at=[],
        consent_active=True,
    )
    assert closed.reason == "quiet_hours"
    named = plan_breach(
        BreachIntake(
            determined_on=date(2026, 12, 1),
            florida_residents=1,
            individuals=1,
            fields=frozenset({"name", "ssn"}),
            encryption_key_exposed=True,
            extension_requested=False,
            harm_unlikely_documented=False,
            third_party_agent=False,
        )
    )
    assert named.personal_information is True
    plaintext = plan_breach(
        BreachIntake(
            determined_on=date(2024, 2, 29),
            florida_residents=1,
            individuals=1,
            fields=frozenset({"name", "passport"}),
            encryption_key_exposed=False,
            extension_requested=False,
            harm_unlikely_documented=True,
            third_party_agent=False,
        )
    )
    assert plaintext.personal_information is True
    assert plaintext.determination_retain_until == date(2029, 2, 28)
    sealed = plan_breach(
        BreachIntake(
            determined_on=date(2026, 12, 1),
            florida_residents=1,
            individuals=1,
            fields=frozenset({"email", "password"}),
            encryption_key_exposed=False,
            extension_requested=False,
            harm_unlikely_documented=False,
            third_party_agent=True,
            encrypted=True,
        )
    )
    assert sealed.personal_information is False
    assert sealed.steps == ()
    pending = record_sms_consent(
        affirmative=True,
        prechecked=False,
        bundled_with_account=False,
    )
    assert pending == "pending"
    with pytest.raises(ValidationError):
        record_sms_consent(affirmative=True, prechecked=True, bundled_with_account=False)

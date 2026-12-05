"""Consent, the Florida text window, and providers that do not send."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from platform.alerts.flags import Flags, production_flags
from platform.brand import site_name
from platform.notify.deliver import deliver_email, deliver_push, deliver_sms, preference_center
from platform.notify.email import (
    PostalAddressRequired,
    Unsubscribe,
    compose_email,
    honor_unsubscribe,
    new_unsubscribe_token,
)
from platform.notify.providers import (
    ConsoleEmailProvider,
    ConsolePushProvider,
    ConsoleSmsProvider,
    PushMessage,
    SmsMessage,
)
from platform.notify.share import share_kit
from platform.notify.sms import (
    ConsentNotChecked,
    export_consent,
    handle_inbound,
    record_consent,
    under_daily_cap,
    within_sms_hours,
)
from platform.notify.subscribers import AgeNotConfirmed, create_subscriber

AT = datetime(2026, 12, 5, 16, 0, tzinfo=UTC)
PHONE = "+12025550123"
WORDING = "I agree to receive up to 3 texts a day between 8am and 8pm."


def _consent(**kwargs):
    values = {
        "checked": True,
        "wording": WORDING,
        "phone": PHONE,
        "ip": "203.0.113.4",
        "at": AT,
    }
    values.update(kwargs)
    return record_consent(**values)


def test_signup_requires_18_plus() -> None:
    with pytest.raises(AgeNotConfirmed):
        create_subscriber(
            subscriber_id="subscriber-1",
            age_18_confirmed=False,
            age_confirmed_at=AT,
            timezone="America/New_York",
        )
    subscriber = create_subscriber(
        subscriber_id="subscriber-1",
        age_18_confirmed=True,
        age_confirmed_at=AT,
        timezone="America/Los_Angeles",
    )
    assert subscriber.age_18_confirmed is True


def test_unchecked_consent_is_not_stored() -> None:
    with pytest.raises(ConsentNotChecked):
        _consent(checked=False)


def test_stop_and_help_and_yes() -> None:
    pending = _consent()
    assert pending.status == "pending"
    confirmed, _reply = handle_inbound(pending, "yes", at=AT)
    assert confirmed.status == "confirmed"
    helped, help_text = handle_inbound(confirmed, "HELP", at=AT)
    assert helped.status == "confirmed"
    assert "STOP" in help_text
    stopped, stop_text = handle_inbound(helped, "STOP", at=AT)
    assert stopped.status == "stopped"
    assert "no longer" in stop_text
    still, _ignored = handle_inbound(stopped, "YES", at=AT)
    assert still.status == "stopped"
    exported = export_consent(stopped)
    assert exported["wording"] == WORDING
    assert exported["ip"] == "203.0.113.4"
    assert exported["checked"] is True


def test_window_requires_both_eastern_and_local_time() -> None:
    open_both = datetime(2026, 12, 5, 16, 0, tzinfo=UTC)
    before_eastern = datetime(2026, 12, 5, 12, 59, tzinfo=UTC)
    at_eight_pm_eastern = datetime(2026, 12, 6, 1, 0, tzinfo=UTC)
    early_pacific = datetime(2026, 12, 5, 13, 0, tzinfo=UTC)
    assert within_sms_hours(open_both, "America/Los_Angeles") is True
    assert within_sms_hours(before_eastern, "America/New_York") is False
    assert within_sms_hours(at_eight_pm_eastern, "America/New_York") is False
    assert within_sms_hours(early_pacific, "America/Los_Angeles") is False
    assert within_sms_hours(early_pacific, "America/New_York") is True


def test_daily_cap_is_three() -> None:
    first = AT - timedelta(hours=2)
    assert under_daily_cap([first, first, first], AT) is False
    assert under_daily_cap([first, first], AT) is True
    old = AT - timedelta(hours=25)
    assert under_daily_cap([old, old, old], AT) is True


def test_production_send_is_held() -> None:
    assert production_flags().sms_send is False
    assert production_flags().email_send is False
    assert production_flags().push_send is False
    sms = ConsoleSmsProvider()
    email = ConsoleEmailProvider()
    push = ConsolePushProvider()
    held_sms = deliver_sms(
        SmsMessage(PHONE, "A bill changed."),
        sms,
        consent=_consent(),
        purpose="alert",
        sent_at=[],
        at=AT,
        recipient_zone="America/New_York",
    )
    message = compose_email(
        to="reader@example.com",
        subject="What changed",
        body="H.R. 2347 became public law.",
        postal_address="TEST POSTAL ADDRESS",
        unsubscribe_url="https://example.com/unsubscribe?token=abc",
    )
    held_email = deliver_email(message, email)
    held_push = deliver_push(
        PushMessage("sub", "What changed", "A bill changed.", "https://example.com/federal"),
        push,
    )
    assert held_sms.status == "held"
    assert held_email.status == "held"
    assert held_push.status == "held"
    assert sms.outbox == []
    assert email.outbox == []
    assert push.outbox == []
    assert preference_center() is None


def test_console_sms_obeys_confirmation_window_and_cap() -> None:
    flags = Flags(sms_send=True)
    provider = ConsoleSmsProvider()
    pending = _consent()
    blocked = deliver_sms(
        SmsMessage(PHONE, "A bill changed."),
        provider,
        consent=pending,
        purpose="alert",
        sent_at=[],
        at=AT,
        recipient_zone="America/New_York",
        flags=flags,
    )
    assert blocked.status == "suppressed"
    confirmed, _reply = handle_inbound(pending, "YES", at=AT)
    sent = deliver_sms(
        SmsMessage(PHONE, "A bill changed."),
        provider,
        consent=confirmed,
        purpose="alert",
        sent_at=[],
        at=AT,
        recipient_zone="America/New_York",
        flags=flags,
    )
    assert sent.status == "sent"
    assert provider.outbox[0].body == "A bill changed."
    deferred = deliver_sms(
        SmsMessage(PHONE, "Too late."),
        provider,
        consent=confirmed,
        purpose="alert",
        sent_at=[],
        at=datetime(2026, 12, 6, 1, 0, tzinfo=UTC),
        recipient_zone="America/New_York",
        flags=flags,
    )
    assert deferred.status == "deferred"
    capped = deliver_sms(
        SmsMessage(PHONE, "Fourth."),
        provider,
        consent=confirmed,
        purpose="alert",
        sent_at=[AT, AT, AT],
        at=AT,
        recipient_zone="America/New_York",
        flags=flags,
    )
    assert capped.status == "suppressed"
    other_number = deliver_sms(
        SmsMessage("+12025550199", "Wrong number."),
        provider,
        consent=confirmed,
        purpose="alert",
        sent_at=[],
        at=AT,
        recipient_zone="America/New_York",
        flags=flags,
    )
    assert other_number.status == "suppressed"
    stopped, _text = handle_inbound(confirmed, "STOP", at=AT)
    opted_out = deliver_sms(
        SmsMessage(PHONE, "After stop."),
        provider,
        consent=stopped,
        purpose="alert",
        sent_at=[],
        at=AT,
        recipient_zone="America/New_York",
        flags=flags,
    )
    assert opted_out.status == "suppressed"


def test_email_footer_unsubscribe_and_brand_come_from_config() -> None:
    with pytest.raises(PostalAddressRequired):
        compose_email(
            to="reader@example.com",
            subject="What changed",
            body="A bill changed.",
            postal_address="  ",
            unsubscribe_url="https://example.com/unsubscribe?token=abc",
        )
    message = compose_email(
        to="reader@example.com",
        subject="What changed",
        body="A bill changed.",
        postal_address="TEST POSTAL ADDRESS",
        unsubscribe_url="https://example.com/unsubscribe?token=abc",
    )
    assert site_name() in message.body
    assert "TEST POSTAL ADDRESS" in message.body
    assert "Not legal or financial advice." in message.body
    assert "arbitration" not in message.body.casefold()
    token, digest = new_unsubscribe_token()
    record = honor_unsubscribe(
        Unsubscribe("subscriber-1", digest),
        token,
        at="2026-12-05T16:00:00Z",
    )
    assert record.used_at == "2026-12-05T16:00:00Z"
    provider = ConsoleEmailProvider()
    flags = Flags(email_send=True)
    result = deliver_email(message, provider, flags=flags, unsubscribed=True)
    assert result.status == "suppressed"
    assert provider.outbox == []


def test_share_kit_is_copy_and_a_link() -> None:
    kit = share_kit(
        what_changed='H.R. 2347: the official action changed.',
        source="Congress.gov",
        as_of="2026-12-04T16:36:24-05:00",
        url="https://www.congress.gov/bill/119th-congress/house-bill/2347",
    )
    assert kit.deep_link.startswith("https://www.congress.gov/")
    assert kit.text.startswith("H.R. 2347")
    assert kit.site_name == site_name()


def test_brand_is_not_hardcoded_in_new_modules() -> None:
    for path in Path("platform").rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "GovWatcher" not in text
        assert "Civic Tracker" not in text

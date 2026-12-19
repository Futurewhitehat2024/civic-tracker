import json
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from platform.api.archive import ArchiveRecord, LocalArchive
from platform.api.bulk import export_dataset
from platform.api.keys import LocalApiKeys
from platform.api.saved import LocalSaved
from platform.auth.local import LocalAuthProvider
from platform.billing.stub import Consent, StubBilling
from platform.entitlements.catalog import DISCLAIMER
from platform.entitlements.local import LocalEntitlements
from platform.errors import (
    BillingNotConfigured,
    EntitlementError,
    ExportForbidden,
    ValidationError,
)
from platform.privacy.service import PrivacyService

NOW = datetime(2026, 12, 5, 18, 0, tzinfo=UTC)
TODAY = date(2026, 12, 5)
PASSWORD = "correct horse battery"


def _record(**overrides) -> ArchiveRecord:
    values = {
        "id": "bill-1",
        "dataset": "federal",
        "county": None,
        "record_date": TODAY,
        "title": "Bridge appropriation",
        "body": "A committee approved the bridge appropriation.",
        "source": "Congress.gov",
        "source_url": "https://www.congress.gov/bill/1",
        "as_of": NOW.isoformat(),
        "kind": "record",
        "subject_kind": "institution",
    }
    values.update(overrides)
    return ArchiveRecord(**values)


def test_archive_rejects_private_people_and_donor_names(tmp_path: Path) -> None:
    access = LocalEntitlements(tmp_path / "entitlements")
    access.grant("ada", "legal")
    archive = LocalArchive(tmp_path / "archive", access)
    with pytest.raises(ValidationError):
        archive.index([_record(dataset="fec_donors", subject_kind="aggregate", level="aggregate")])
    with pytest.raises(ValidationError):
        archive.index(
            [
                _record(
                    dataset="fec_aggregates",
                    subject_kind="aggregate",
                    level="aggregate",
                    person_name="Ada Lovelace",
                )
            ]
        )
    with pytest.raises(ValidationError):
        archive.index([_record(subject_kind="institution", person_name="Ada Lovelace")])
    archive.index(
        [
            _record(
                id="fec-1",
                dataset="fec_aggregates",
                subject_kind="aggregate",
                level="aggregate",
                title="Cycle total",
                body="Aggregate receipts were 10.",
            ),
            _record(
                id="official-1",
                dataset="archive",
                subject_kind="official",
                person_name="A. Official",
                title="Official statement",
                body="The official published a statement.",
            ),
        ]
    )
    hits = archive.search("ada", "official statement", today=TODAY)
    assert [hit.id for hit in hits] == ["official-1"]
    assert hits[0].source_url.startswith("https://")
    assert archive.search("ada", "ada lovelace", today=TODAY) == []
    archive.index(
        [_record(id="civic", title="United States budget", body="The notice was published.")]
    )
    archive.index(
        [_record(id="la", title="Los Angeles budget", body="The notice was published.")]
    )
    archive.index([_record(id="bill-1")])
    found = archive.search("ada", "bridge appropriation", today=TODAY)
    assert any(hit.id == "bill-1" for hit in found)
    with pytest.raises(ValidationError):
        archive.index(
            [
                _record(
                    id="private-title",
                    title="ada lovelace filing",
                    body="ADA LOVELACE submitted papers.",
                )
            ]
        )
    with pytest.raises(ValidationError):
        archive.index(
            [
                _record(
                    id="donor-name",
                    dataset="fec_aggregates",
                    subject_kind="aggregate",
                    level="aggregate",
                    title="Ada Lovelace receipts total",
                    body="Ada Lovelace gave 500 this cycle.",
                )
            ]
        )
    archive.index(
        [
            _record(
                id="official-name",
                dataset="archive",
                subject_kind="official",
                person_name="Pat Official",
                title="Statement",
                body="The statement was published.",
            )
        ]
    )
    named = archive.search("ada", "Pat Official", today=TODAY)
    assert [hit.id for hit in named] == ["official-name"]
    assert named[0].person_name == "Pat Official"


def test_advice_line_and_stated_plan_stay_distinct(tmp_path: Path) -> None:
    access = LocalEntitlements(tmp_path / "entitlements")
    access.grant("ada", "investing")
    archive = LocalArchive(tmp_path / "archive", access)
    with pytest.raises(ValidationError):
        archive.index([_record(dataset="investing", title="Yield note", body="A rate changed.")])
    archive.index(
        [
            _record(
                id="plan-1",
                dataset="investing",
                kind="stated_plan",
                title="Agency notice",
                body="The notice was published.",
                disclaimer=DISCLAIMER,
                ai_written=True,
            )
        ]
    )
    hit = archive.search("ada", "notice", today=TODAY)[0]
    assert hit.kind == "stated_plan"
    assert hit.ai_written is True
    assert hit.disclaimer == DISCLAIMER


def test_keys_limits_and_saved_items_round_trip(tmp_path: Path, master_key: bytes) -> None:
    auth = LocalAuthProvider(tmp_path / "auth", master_key=master_key)
    account = auth.register(
        email="ada@example.com",
        password=PASSWORD,
        phone="+13055550123",
        birth_date=date(1990, 1, 1),
        now=NOW,
    ).account
    access = LocalEntitlements(tmp_path / "entitlements")
    access.grant(account.id, "public")
    keys = LocalApiKeys(tmp_path / "keys", access)
    with pytest.raises(EntitlementError):
        keys.issue(account.id, label="main", tier="public", now=NOW)
    access.grant(account.id, "x_creator")
    issued = keys.issue(account.id, label="main", tier="x_creator", now=NOW)
    raw = (tmp_path / "keys" / "api-keys.json").read_text(encoding="utf-8")
    assert issued.secret not in raw
    decision = keys.consume(issued.secret, now=NOW)
    assert decision.allowed is True
    saved = LocalSaved(tmp_path / "saved", access)
    item = saved.save_search(account.id, name="Bridges", query="bridge")
    assert saved.list_searches(account.id)[0].id == item.id
    with pytest.raises(EntitlementError):
        saved.add_watch(account.id, name="Donor", query="names", dataset="fec_donors")
    service = PrivacyService(
        [("account", auth), ("access", access), ("keys", keys), ("saved", saved)]
    )
    exported = service.export_account(account.id)
    assert exported["sections"]["account"]["email"] == "ada@example.com"
    assert issued.secret not in json.dumps(exported)
    service.delete_account(account.id)
    assert service.export_account(account.id)["sections"]["account"] is None
    assert "ada@example.com" not in (tmp_path / "auth" / "store.json").read_text(encoding="utf-8")


def test_bulk_export_blocks_donor_rows(tmp_path: Path) -> None:
    access = LocalEntitlements(tmp_path / "entitlements")
    access.grant("ada", "legal")
    archive = LocalArchive(tmp_path / "archive", access)
    archive.index(
        [
            _record(
                id="fec-1",
                dataset="fec_aggregates",
                subject_kind="aggregate",
                level="aggregate",
                title="Cycle total",
                body="Aggregate receipts were 10.",
            )
        ]
    )
    body = export_dataset(archive, access, "ada", "fec_aggregates", today=TODAY, fmt="json")
    assert "Cycle total" in body
    with pytest.raises(ExportForbidden):
        export_dataset(archive, access, "ada", "fec_donors", today=TODAY, fmt="json")


def test_billing_stub_requires_consent_and_hides_price() -> None:
    billing = StubBilling()
    with pytest.raises(BillingNotConfigured):
        billing.accept(
            "ada",
            initial_months=12,
            renewal_months=12,
            cancel_by=date(2027, 12, 1),
            consent=Consent(True, True, False, True, NOW),
            price_cents=1000,
        )
    item = billing.accept(
        "ada",
        initial_months=12,
        renewal_months=12,
        cancel_by=date(2027, 12, 1),
        consent=Consent(True, True, False, True, NOW),
    )
    assert item.status == "not_activated"
    shown = billing.disclosure(
        initial_months=12,
        renewal_months=12,
        cancel_by=date(2027, 12, 1),
    )
    bare = billing.disclosure(
        initial_months=12,
        renewal_months=12,
        cancel_by=date(2027, 12, 1),
    )
    assert "Cancel by 2027-12-01" in bare
    assert "initial term is 12 months" in shown
    assert "2027-12-01" in shown
    assert "arbitration" not in shown
    reminder = billing.reminder(item.id, date(2027, 10, 15))
    assert reminder is not None and reminder.due is True
    assert billing.reminder(item.id, date(2027, 8, 1)).due is False
    with pytest.raises(ValidationError):
        billing.cancel(item.id, channel="phone", now=NOW)
    assert billing.cancel(item.id, channel="online", now=NOW).status == "canceled"


def test_new_code_has_no_brand_or_arbitration_copy() -> None:
    roots = [Path("platform"), Path("supabase"), Path("docs/js/flags.js")]
    for root in roots:
        paths = [root] if root.is_file() else list(root.rglob("*"))
        for path in paths:
            suffixes = {".py", ".js", ".sql", ".ts", ".toml", ".md"}
            if not path.is_file() or path.suffix not in suffixes:
                continue
            text = path.read_text(encoding="utf-8").casefold()
            assert "govwatcher" not in text
            assert "civic tracker" not in text

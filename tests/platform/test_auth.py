import json
import secrets
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from platform.auth.gate import register_account
from platform.auth.local import LocalAuthProvider
from platform.auth.provider import AuthProvider
from platform.errors import (
    AccountExistsError,
    AgeGateError,
    AuthenticationError,
    FeatureDisabledError,
    GatedDataError,
    ValidationError,
)

REPO = Path(__file__).resolve().parents[2]
NOW = datetime(2026, 12, 5, 15, 0, tzinfo=UTC)
PASSWORD = "correct horse battery"


def _provider(root: Path, master_key: bytes) -> LocalAuthProvider:
    return LocalAuthProvider(root, master_key=master_key)


def _register(
    auth: LocalAuthProvider,
    *,
    email: str = "ada@example.com",
    password: str = PASSWORD,
    phone: str | None = "+13055550123",
    birth_date: date = date(2000, 1, 15),
    now: datetime = NOW,
):
    return auth.register(
        email=email,
        password=password,
        phone=phone,
        birth_date=birth_date,
        now=now,
    )


def test_local_provider_implements_auth_contract(tmp_path: Path, master_key: bytes) -> None:
    auth = _provider(tmp_path / "accounts", master_key)
    assert isinstance(auth, AuthProvider)


def test_under_eighteen_cannot_register(tmp_path: Path, master_key: bytes) -> None:
    auth = _provider(tmp_path / "accounts", master_key)
    with pytest.raises(AgeGateError):
        _register(auth, birth_date=date(2008, 12, 6), phone=None)
    with pytest.raises(AgeGateError):
        _register(auth, birth_date=date(2013, 12, 5))


def test_eighteenth_birthday_is_adult(tmp_path: Path, master_key: bytes) -> None:
    auth = _provider(tmp_path / "accounts", master_key)
    registered = _register(auth, birth_date=date(2008, 12, 5))
    assert registered.account.age_band == "adult"


def test_future_and_implausible_birth_dates_are_rejected(
    tmp_path: Path, master_key: bytes
) -> None:
    auth = _provider(tmp_path / "accounts", master_key)
    with pytest.raises(AgeGateError):
        _register(auth, birth_date=date(2026, 12, 6))
    with pytest.raises(AgeGateError):
        _register(auth, birth_date=date(1800, 1, 1))


def test_duplicate_email_is_rejected_without_echoing_it(
    tmp_path: Path, master_key: bytes
) -> None:
    auth = _provider(tmp_path / "accounts", master_key)
    _register(auth, email="Ada@Example.com")
    with pytest.raises(AccountExistsError) as caught:
        _register(auth, email="ada@example.com")
    assert "example.com" not in str(caught.value)


def test_login_uses_normalized_email_and_resumes_session(
    tmp_path: Path, master_key: bytes
) -> None:
    auth = _provider(tmp_path / "accounts", master_key)
    registered = _register(auth, email="Ada@Example.com")
    session = auth.authenticate(email="ada@example.com", password=PASSWORD, now=NOW)
    principal = auth.resume(session.token, now=NOW)
    assert session.account_id == registered.account.id
    assert principal.account_id == registered.account.id
    assert principal.age_band == "adult"
    assert session.token not in (tmp_path / "accounts" / "store.json").read_text(encoding="utf-8")


def test_unknown_email_and_wrong_password_use_the_same_error(
    tmp_path: Path, master_key: bytes
) -> None:
    auth = _provider(tmp_path / "accounts", master_key)
    _register(auth)
    with pytest.raises(AuthenticationError) as wrong:
        auth.authenticate(email="ada@example.com", password="not-the-password", now=NOW)
    with pytest.raises(AuthenticationError) as missing:
        auth.authenticate(email="other@example.com", password=PASSWORD, now=NOW)
    assert str(wrong.value) == str(missing.value)
    assert "ada@example.com" not in str(wrong.value)


def test_expired_and_revoked_sessions_are_rejected(tmp_path: Path, master_key: bytes) -> None:
    auth = _provider(tmp_path / "accounts", master_key)
    registered = _register(auth)
    with pytest.raises(AuthenticationError):
        auth.resume(registered.session.token, now=NOW + timedelta(hours=12))
    auth.revoke(registered.session.token)
    with pytest.raises(AuthenticationError):
        auth.resume(registered.session.token, now=NOW)


def test_change_password_revokes_open_sessions(tmp_path: Path, master_key: bytes) -> None:
    auth = _provider(tmp_path / "accounts", master_key)
    registered = _register(auth)
    auth.change_password(
        registered.account.id,
        current_password=PASSWORD,
        new_password="a different passphrase",
        now=NOW,
    )
    with pytest.raises(AuthenticationError):
        auth.resume(registered.session.token, now=NOW)
    with pytest.raises(AuthenticationError):
        auth.authenticate(email="ada@example.com", password=PASSWORD, now=NOW)
    session = auth.authenticate(
        email="ada@example.com",
        password="a different passphrase",
        now=NOW,
    )
    assert auth.resume(session.token, now=NOW).account_id == registered.account.id


def test_relative_store_cannot_follow_a_later_chdir(
    tmp_path: Path, master_key: bytes, monkeypatch
) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    monkeypatch.chdir(outside)
    auth = _provider(Path("accounts"), master_key)
    monkeypatch.chdir(REPO)
    _register(auth)
    assert (outside / "accounts" / "store.json").is_file()
    assert not (REPO / "accounts").exists()


def test_store_keeps_contacts_encrypted_and_outside_the_repo(
    tmp_path: Path, master_key: bytes
) -> None:
    root = tmp_path / "accounts"
    auth = _provider(root, master_key)
    _register(auth, email="ada@example.com", phone="+13055550123")
    raw = (root / "store.json").read_text(encoding="utf-8")
    assert "ada@example.com" not in raw
    assert "3055550123" not in raw
    assert PASSWORD not in raw
    assert master_key.hex() not in raw
    mode = (root / "store.json").stat().st_mode & 0o777
    assert mode == 0o600
    inside = REPO / "docs" / "accounts"
    with pytest.raises(GatedDataError):
        _provider(inside, master_key)
    assert not inside.exists()


def test_export_then_delete_round_trip(tmp_path: Path, master_key: bytes) -> None:
    auth = _provider(tmp_path / "accounts", master_key)
    registered = _register(auth, email="ada@example.com", phone="+13055550123")
    exported = auth.export_personal_data(registered.account.id)
    assert exported == {
        "account_id": registered.account.id,
        "email": "ada@example.com",
        "phone": "+13055550123",
        "birth_date": "2000-01-15",
        "age_band": "adult",
        "created_at": NOW.isoformat(),
        "sessions": [
            {
                "created_at": NOW.isoformat(),
                "expires_at": (NOW + timedelta(hours=12)).isoformat(),
            }
        ],
    }
    blob = json.dumps(exported)
    assert PASSWORD not in blob
    assert "password_hash" not in exported
    auth.delete_personal_data(registered.account.id)
    assert auth.export_personal_data(registered.account.id) is None
    auth.delete_personal_data(registered.account.id)
    with pytest.raises(AuthenticationError):
        auth.authenticate(email="ada@example.com", password=PASSWORD, now=NOW)
    raw = (tmp_path / "accounts" / "store.json").read_text(encoding="utf-8")
    assert "ada@example.com" not in raw
    assert "3055550123" not in raw


def test_wrong_master_key_cannot_read_the_export(tmp_path: Path, master_key: bytes) -> None:
    root = tmp_path / "accounts"
    registered = _register(_provider(root, master_key))
    other = _provider(root, secrets.token_bytes(32))
    with pytest.raises(ValidationError):
        other.export_personal_data(registered.account.id)


def test_rejects_weak_contact_and_naive_clock(tmp_path: Path, master_key: bytes) -> None:
    auth = _provider(tmp_path / "accounts", master_key)
    with pytest.raises(ValidationError):
        _register(auth, email="not-an-email")
    with pytest.raises(ValidationError):
        _register(auth, password="short")
    with pytest.raises(ValidationError):
        _register(auth, password="ada@example.com-password")
    with pytest.raises(ValidationError):
        _register(auth, phone="3055550123")
    naive = datetime(2026, 12, 5, 15, 0)
    with pytest.raises(ValidationError):
        _register(auth, now=naive)


def test_production_gate_is_off_and_writes_nothing(tmp_path: Path, master_key: bytes) -> None:
    root = tmp_path / "accounts"
    kwargs = {
        "root": root,
        "master_key": master_key,
        "email": "ada@example.com",
        "password": PASSWORD,
        "phone": None,
        "birth_date": date(2000, 1, 15),
        "now": NOW,
    }
    with pytest.raises(FeatureDisabledError):
        register_account(**kwargs)
    assert not root.exists()
    registered = register_account(**kwargs, surface="test")
    assert registered.account.age_band == "adult"
    assert auth_store_has_no_plaintext(root)


def auth_store_has_no_plaintext(root: Path) -> bool:
    raw = (root / "store.json").read_text(encoding="utf-8")
    return "ada@example.com" not in raw and PASSWORD not in raw


def test_password_equal_to_email_is_rejected(tmp_path: Path, master_key: bytes) -> None:
    auth = _provider(tmp_path / "accounts", master_key)
    with pytest.raises(ValidationError):
        _register(auth, email="ada@example.com", password="ada@example.com")

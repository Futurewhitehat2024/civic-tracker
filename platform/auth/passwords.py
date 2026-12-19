"""Password hashing with scrypt. The plaintext is never stored."""

from __future__ import annotations

import hashlib
import hmac
import secrets

from platform.errors import ValidationError

_MIN_LENGTH = 10
_MAX_LENGTH = 128
_MAX_N = 2**15


def validate_password(password: str, email: str) -> None:
    if not isinstance(password, str) or not _MIN_LENGTH <= len(password) <= _MAX_LENGTH:
        raise ValidationError("password must be 10 to 128 characters")
    if email.casefold() in password.casefold():
        raise ValidationError("password must not contain the email address")


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1, dklen=32)
    return f"scrypt$16384$8$1${salt.hex()}${digest.hex()}"


def _params_allowed(n_value: int, r_value: int, p_value: int) -> bool:
    return 2 <= n_value <= _MAX_N and 1 <= r_value <= 16 and 1 <= p_value <= 2


def verify_password(password: str, stored: str) -> bool:
    try:
        algorithm, n_text, r_text, p_text, salt_hex, digest_hex = stored.split("$")
        if algorithm != "scrypt":
            return False
        n_value = int(n_text)
        r_value = int(r_text)
        p_value = int(p_text)
        if not _params_allowed(n_value, r_value, p_value):
            return False
        expected = bytes.fromhex(digest_hex)
        actual = hashlib.scrypt(
            password.encode("utf-8"),
            salt=bytes.fromhex(salt_hex),
            n=n_value,
            r=r_value,
            p=p_value,
            dklen=len(expected),
        )
    except (TypeError, ValueError):
        return False
    return hmac.compare_digest(actual, expected)

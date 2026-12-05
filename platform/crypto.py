"""Encrypt contact fields and build a keyed lookup that is not the address itself."""

from __future__ import annotations

import base64
import hashlib
import hmac

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from platform.errors import ValidationError


class FieldCipher:
    """Holds no key on disk. The caller passes 32 random bytes at startup."""

    def __init__(self, master_key: bytes) -> None:
        if not isinstance(master_key, bytes) or len(master_key) != 32:
            raise ValidationError("master key must be 32 bytes")
        field_key = _derive(master_key, b"field-encryption-v1")
        self._fernet = Fernet(base64.urlsafe_b64encode(field_key))
        self._index_key = _derive(master_key, b"blind-index-v1")

    def encrypt(self, plaintext: str) -> str:
        return self._fernet.encrypt(plaintext.encode("utf-8")).decode("ascii")

    def decrypt(self, token: str) -> str:
        try:
            return self._fernet.decrypt(token.encode("ascii")).decode("utf-8")
        except (InvalidToken, ValueError, UnicodeError) as exc:
            raise ValidationError("stored field could not be read") from exc

    def blind_index(self, plaintext: str) -> str:
        return hmac.new(self._index_key, plaintext.encode("utf-8"), hashlib.sha256).hexdigest()


def _derive(master_key: bytes, info: bytes) -> bytes:
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=info).derive(master_key)

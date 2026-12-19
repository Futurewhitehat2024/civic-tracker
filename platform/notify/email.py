"""Email composition. A message is not sendable without a postal address."""

from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass

from platform.brand import site_name
from platform.notify.providers import EmailMessage


class PostalAddressRequired(ValueError):
    """The configured postal address is missing."""


@dataclass(frozen=True, slots=True)
class Unsubscribe:
    subscriber_id: str
    token_hash: str
    used_at: str | None = None


def new_unsubscribe_token() -> tuple[str, str]:
    token = secrets.token_urlsafe(32)
    digest = hashlib.sha256(token.encode()).hexdigest()
    return token, digest


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def compose_email(
    *,
    to: str,
    subject: str,
    body: str,
    postal_address: str,
    unsubscribe_url: str,
) -> EmailMessage:
    address = postal_address.strip()
    if not address:
        raise PostalAddressRequired("A postal address is required before email can be composed.")
    if not unsubscribe_url.startswith("https://"):
        raise ValueError("the unsubscribe link must be an https URL")
    name = site_name()
    footer = "\n".join(
        (
            f"You are receiving this because you saved a follow on {name}.",
            "Not legal or financial advice.",
            address,
            f"Unsubscribe: {unsubscribe_url}",
        )
    )
    headers = (
        ("List-Unsubscribe", f"<{unsubscribe_url}>"),
        ("List-Unsubscribe-Post", "List-Unsubscribe=One-Click"),
    )
    return EmailMessage(
        to=to,
        subject=subject,
        body=f"{body.rstrip()}\n\n{footer}\n",
        headers=headers,
        postal_address=address,
    )


def honor_unsubscribe(record: Unsubscribe, token: str, *, at: str) -> Unsubscribe:
    if token_hash(token) != record.token_hash:
        raise ValueError("unsubscribe token does not match")
    if record.used_at is not None:
        return record
    return Unsubscribe(record.subscriber_id, record.token_hash, used_at=at)

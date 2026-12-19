"""Errors for the account platform. Messages stay free of contact data and secrets."""

from __future__ import annotations

from typing import Never, NoReturn


class PlatformError(Exception):
    """Base error. Subclasses must not put emails, phones, or secrets in the message."""


class AgeGateError(PlatformError):
    """The person does not meet the age requirement."""


class AuthenticationError(PlatformError):
    """The credentials or session are not valid."""


class AccountExistsError(PlatformError):
    """An account for that email is already stored."""


class FeatureDisabledError(PlatformError):
    """The feature flag is off, so the product entry does nothing."""

    def __init__(self, flag: str) -> None:
        self.flag = flag
        super().__init__(f"{flag} is off")


class GatedDataError(PlatformError):
    """Refused to write account or entitled data inside the public checkout."""


class ValidationError(PlatformError):
    """The request was rejected before anything was stored."""


class EntitlementError(PlatformError):
    """The account is not allowed to use that data or that limit."""


class ExportForbidden(PlatformError):
    """The dataset can be viewed under its rules but cannot be exported."""


class TermsError(PlatformError):
    """A terms acceptance did not match the published version."""


class BillingNotConfigured(PlatformError):
    """Billing is a stub. No charge is made and no price is stored."""


def assert_never(value: Never) -> NoReturn:
    """Close a match on a closed set of values."""
    raise AssertionError(value)

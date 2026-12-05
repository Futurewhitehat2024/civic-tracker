"""Production switches for alerts.

Anything that does not work end to end stays off. The public site does not
render a control for an off switch.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Flags:
    email_send: bool = False
    sms_send: bool = False
    push_send: bool = False
    preference_center_ui: bool = False
    forecast_alerts: bool = False
    ledger_page: bool = False


def production_flags() -> Flags:
    return Flags()

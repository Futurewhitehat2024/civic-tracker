"""Production switches for alerts.

The shared file is platform/flags/production.json. A value that is not exactly
true is off, and the public site does not render a control for an off switch.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

_FLAGS = Path(__file__).resolve().parents[2] / "platform" / "flags" / "production.json"


@dataclass(frozen=True, slots=True)
class Flags:
    email_send: bool = False
    sms_send: bool = False
    push_send: bool = False
    preference_center_ui: bool = False
    forecast_alerts: bool = False
    ledger_page: bool = False


def _enabled(name: str) -> bool:
    try:
        payload = json.loads(_FLAGS.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    if not isinstance(payload, dict):
        return False
    return payload.get(name) is True


def production_flags() -> Flags:
    return Flags(
        # Public preference screens may be on while mailbox sends stay held.
        # Pages Functions own the free-tier email hook.
        email_send=False,
        sms_send=_enabled("alerts.sms"),
        push_send=_enabled("alerts.push"),
        preference_center_ui=_enabled("alerts.preference_center"),
        forecast_alerts=_enabled("alerts.forecasts"),
        ledger_page=_enabled("alerts.ledger"),
    )

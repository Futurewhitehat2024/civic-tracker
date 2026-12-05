"""Tariffs, sanctions, and international trade orders.

Congressional stock trades are out of scope and are not matched here.
"""

from __future__ import annotations

import re

from intel_import import SCHEMA_VERSION

_INCLUDE = re.compile(
    r"tariff|sanction|entity list|export control|section 301|general license|"
    r"de minimis|customs charges|customs requirements|import restrictions|"
    r"end-user controls|listed entit|remote access to advanced semiconductors|"
    r"cuba-related|iran-related|russian harmful",
    re.IGNORECASE,
)
_EXCLUDE = re.compile(
    r"cannabis|fishing industry|onion|aircraft|airworthiness|polar bear|"
    r"robocall|leather waste|mining of pillars|dietary supplement|"
    r"pipeline safety|pleasure vessel|nutrition assistance|cadmium|"
    r"world trade center|drug trade|stock act|periodic transaction|lobbyist",
    re.IGNORECASE,
)


def is_trade_policy(text: str) -> bool:
    if not text or _EXCLUDE.search(text):
        return False
    return _INCLUDE.search(text) is not None


def trade_watch(ledger: dict, federal: dict) -> dict:
    items = []
    for item in federal.get("items") or []:
        blob = " ".join(
            str(item.get(key) or "") for key in ("title", "summary", "identifier", "documentType")
        )
        if item.get("kind") not in {"bill", "federal_register", "executive_order"}:
            continue
        if not is_trade_policy(blob):
            continue
        items.append(
            {
                "date": item.get("date"),
                "kind": item.get("kind"),
                "identifier": item.get("identifier"),
                "title": item.get("title"),
                "url": item.get("url"),
                "source": item.get("source"),
                "label": "fact",
            }
        )
    items.sort(key=lambda row: str(row.get("date") or ""), reverse=True)
    forecasts = []
    for item in ledger.get("items") or []:
        if is_trade_policy(str(item.get("claim") or "")):
            forecasts.append(
                {
                    "audit_id": item["audit_id"],
                    "claim": item["claim"],
                    "probability": item["probability"],
                    "verdict": item["verdict"],
                    "resolve_by": item["resolve_by"],
                    "label": "forecast",
                }
            )
    return {
        "schema_version": SCHEMA_VERSION,
        "as_of": federal.get("updated"),
        "scope": (
            "International trade policy only: tariffs, sanctions, export controls, "
            "and trade orders. Not congressional stock trades."
        ),
        "items": items,
        "forecasts": forecasts,
    }

"""Bill identifiers shared by the ledger and the named-bill pages."""

from __future__ import annotations

import re

_BILL = re.compile(
    r"\b("
    r"H\.?\s*Con\.?\s*Res"
    r"|S\.?\s*Con\.?\s*Res"
    r"|H\.?\s*J\.?\s*Res"
    r"|S\.?\s*J\.?\s*Res"
    r"|S\.?\s*Res"
    r"|H\.?\s*R"
    r"|S"
    r")\.?\s*(\d+)\b",
    re.IGNORECASE,
)

_CANON = {
    "HCONRES": "H.Con.Res.",
    "SCONRES": "S.Con.Res.",
    "HJRES": "H.J.Res.",
    "SJRES": "S.J.Res.",
    "SRES": "S.Res.",
    "HR": "H.R.",
    "S": "S.",
}


def canonicalize_bill(prefix: str, number: str) -> str:
    key = re.sub(r"[^A-Za-z]", "", prefix).upper()
    try:
        label = _CANON[key]
    except KeyError as exc:
        raise ValueError(f"unknown bill prefix {prefix}") from exc
    return f"{label} {int(number)}"


def bill_numbers(text: str) -> list[str]:
    found: list[str] = []
    for match in _BILL.finditer(text or ""):
        bill = canonicalize_bill(match.group(1), match.group(2))
        if bill not in found:
            found.append(bill)
    return found

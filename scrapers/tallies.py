"""Party totals taken from the official vote file.

House totals are the clerk's party rows. Senate totals are a count of
members' published party and vote cast. Names are not copied. A vote file
with no party breakdown does not get an estimated one.
"""

from __future__ import annotations

import re

from lxml import etree

_PARTY_ALIASES = {
    "democratic": "democratic",
    "democrat": "democratic",
    "d": "democratic",
    "republican": "republican",
    "r": "republican",
    "independent": "independent",
    "i": "independent",
}
_CASTS = {
    "yea": "yea",
    "yes": "yea",
    "nay": "nay",
    "no": "nay",
    "present": "present",
    "not voting": "notVoting",
    "absent": "notVoting",
    "guilty": "guilty",
    "not guilty": "notGuilty",
}


def party_key(name: str) -> str:
    text = " ".join(name.strip().lower().split())
    if text in _PARTY_ALIASES:
        return _PARTY_ALIASES[text]
    slug = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    if not slug:
        raise ValueError("party name is empty")
    return slug


def cast_bucket(cast: str) -> str:
    text = " ".join(cast.strip().lower().split())
    if text in _CASTS:
        return _CASTS[text]
    token = re.sub(r"[^a-z0-9]+", "", text)
    if not token:
        raise ValueError("vote cast is empty")
    return token


def house_party_tallies(meta: etree._Element) -> dict[str, dict[str, int]] | None:
    totals = meta.find("vote-totals")
    if totals is None:
        return None
    rows = totals.findall("totals-by-party")
    if not rows:
        return None
    tallies: dict[str, dict[str, int]] = {}
    for row in rows:
        name = (row.findtext("party") or "").strip()
        if not name:
            continue
        tallies[party_key(name)] = {
            "yea": _count(row.findtext("yea-total")),
            "nay": _count(row.findtext("nay-total")),
            "present": _count(row.findtext("present-total")),
            "notVoting": _count(row.findtext("not-voting-total")),
        }
    return tallies or None


def senate_party_tallies(root: etree._Element) -> dict[str, dict[str, int]] | None:
    members = root.findall("./members/member")
    if not members:
        return None
    tallies: dict[str, dict[str, int]] = {}
    for member in members:
        party_name = (member.findtext("party") or "").strip()
        cast = (member.findtext("vote_cast") or "").strip()
        if not party_name or not cast:
            continue
        row = tallies.setdefault(
            party_key(party_name),
            {"yea": 0, "nay": 0, "present": 0, "notVoting": 0},
        )
        bucket = cast_bucket(cast)
        row[bucket] = row.get(bucket, 0) + 1
    return tallies or None


def _count(value: str | None) -> int:
    text = (value or "").strip().replace(",", "")
    if not text:
        return 0
    if not text.isdigit():
        raise ValueError(f"vote count {text!r} is not an integer")
    return int(text)

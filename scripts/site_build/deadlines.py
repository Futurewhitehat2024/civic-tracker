"""Pull comment deadlines that a Federal Register summary states outright."""

import re
from datetime import date

_MONTHS = {
    "january": 1,
    "february": 2,
    "march": 3,
    "april": 4,
    "may": 5,
    "june": 6,
    "july": 7,
    "august": 8,
    "september": 9,
    "october": 10,
    "november": 11,
    "december": 12,
}
_DATE = (
    r"(January|February|March|April|May|June|July|August|"
    r"September|October|November|December)"
    r"\s+(\d{1,2}),\s+(\d{4})"
)
_WHEN = r"(?:on or before|by|no later than|until|through)"
_PATTERNS = (
    re.compile(rf"comment period from {_DATE},?\s+to {_DATE}", re.I),
    re.compile(rf"comments?(?:\s+are)?\s+due(?:\s+{_WHEN})?\s+{_DATE}", re.I),
    re.compile(rf"comments must be received(?:\s+{_WHEN})?\s+{_DATE}", re.I),
    re.compile(rf"submit comments(?:\s+{_WHEN})?\s+{_DATE}", re.I),
    re.compile(rf"comment period(?:\s+is)?(?:\s+extended)?(?:\s+{_WHEN})\s+{_DATE}", re.I),
    re.compile(rf"comment period will now (?:close|end) on {_DATE}", re.I),
    re.compile(
        rf"comment period(?:(?!\bstay\b).){{0,160}}will now end on {_DATE}",
        re.I,
    ),
    re.compile(rf"extending the comment period until {_DATE}", re.I),
    re.compile(rf"extending the comment period to {_DATE}", re.I),
    re.compile(rf"extending the comment period.{{0,80}}to {_DATE}", re.I),
    re.compile(rf"comment period to close on {_DATE}", re.I),
    re.compile(rf"comment period from {_DATE},?\s+to {_DATE}", re.I),
)


def parse_comment_deadline(summary: str | None) -> date | None:
    """Return the latest comment deadline the summary states outright."""
    if not summary:
        return None
    found: list[date] = []
    for pattern in _PATTERNS:
        for match in pattern.finditer(summary):
            groups = match.groups()
            # A range captures both dates. Keep the later one.
            parsed = _to_date(*groups[-3:])
            if parsed is not None:
                found.append(parsed)
    if not found:
        return None
    return max(found)


def _to_date(month: str, day: str, year: str) -> date | None:
    try:
        return date(int(year), _MONTHS[month.lower()], int(day))
    except (KeyError, ValueError):
        return None

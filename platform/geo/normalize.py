"""Turn a typed street address into a house number, street tokens, and ZIP."""

from __future__ import annotations

from dataclasses import dataclass

_DIRECTIONS = {
    "NORTH": "N",
    "SOUTH": "S",
    "EAST": "E",
    "WEST": "W",
    "NORTHEAST": "NE",
    "NORTHWEST": "NW",
    "SOUTHEAST": "SE",
    "SOUTHWEST": "SW",
}
_SUFFIXES = {
    "STREET": "ST",
    "AVENUE": "AVE",
    "BOULEVARD": "BLVD",
    "DRIVE": "DR",
    "ROAD": "RD",
    "LANE": "LN",
    "COURT": "CT",
    "CIRCLE": "CIR",
    "PARKWAY": "PKWY",
    "PLACE": "PL",
    "TERRACE": "TER",
    "TRAIL": "TRL",
    "HIGHWAY": "HWY",
    "SQUARE": "SQ",
    "ALLEY": "ALY",
    "CROSSING": "XING",
    "POINT": "PT",
    "COVE": "CV",
    "EXPRESSWAY": "EXPY",
    "FREEWAY": "FWY",
}
_ORDINAL_WORDS = {
    "FIRST": "1ST",
    "SECOND": "2ND",
    "THIRD": "3RD",
    "FOURTH": "4TH",
    "FIFTH": "5TH",
    "SIXTH": "6TH",
    "SEVENTH": "7TH",
    "EIGHTH": "8TH",
    "NINTH": "9TH",
    "TENTH": "10TH",
    "ELEVENTH": "11TH",
    "TWELFTH": "12TH",
}
_ORDINAL_NUMBERS = {number: word for word, number in _ORDINAL_WORDS.items()}


@dataclass(frozen=True)
class ParsedAddress:
    house_number: int | None
    street: str
    zip_code: str


def normalize_street_name(name: str) -> str:
    """Normalize a Census FULLNAME or the street portion of a typed address."""
    return " ".join(_words(name))


def street_variants(street: str) -> list[str]:
    """Return the street as typed and, when needed, with ordinals swapped.

    TIGER uses both ``2ND ST`` and ``SECOND ST``. A lookup tries each form.
    """
    parts = street.split()
    swapped: list[str] = []
    changed = False
    for part in parts:
        if part in _ORDINAL_WORDS:
            swapped.append(_ORDINAL_WORDS[part])
            changed = True
        elif part in _ORDINAL_NUMBERS:
            swapped.append(_ORDINAL_NUMBERS[part])
            changed = True
        else:
            swapped.append(part)
    variants = [street]
    if changed:
        variants.append(" ".join(swapped))
    return variants


def normalize_address(raw: str) -> ParsedAddress:
    words = _words(raw)
    zip_code = ""
    if words and words[-1].isdigit() and len(words[-1]) == 5:
        zip_code = words[-1]
        words = words[:-1]
    house_number: int | None = None
    street = " ".join(words)
    for index, token in enumerate(words):
        number = _house_number(token)
        if number is None:
            continue
        house_number = number
        street = " ".join(words[index + 1 :])
        break
    return ParsedAddress(house_number=house_number, street=street, zip_code=zip_code)


def _words(raw: str) -> list[str]:
    words: list[str] = []
    for chunk in raw.upper().replace(",", " ").replace(".", " ").replace("#", " ").split():
        if "-" in chunk:
            head, _, tail = chunk.partition("-")
            if head.isdigit() and len(head) == 5 and tail.isdigit():
                words.append(head)
                continue
        token = "".join(char for char in chunk if char.isalnum())
        if not token:
            continue
        words.append(_DIRECTIONS.get(token, _SUFFIXES.get(token, token)))
    return words


def _house_number(token: str) -> int | None:
    """Return a house number, leaving ordinals such as ``8TH`` alone."""
    index = 0
    while index < len(token) and token[index].isdigit():
        index += 1
    if index == 0:
        return None
    rest = token[index:]
    if rest == "" or (len(rest) == 1 and rest.isalpha()):
        return int(token[:index])
    return None

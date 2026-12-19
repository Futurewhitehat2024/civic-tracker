"""Street-centerline index for Collier and Lee address ranges.

Records are packed little-endian so the same file can be read from Python
and from the static page. Layout:

- 4 bytes magic ``GWST``
- 1 byte version (1)
- 1 byte reserved
- 2 byte name count
- 4 byte reserved
- names: repeated uint8 length + UTF-8
- uint32 range count
- ranges, 31 bytes each:
  name index uint16, county FIPS uint16, ZIP uint16,
  from-address int32, to-address int32, parity uint8,
  start lon/lat and end lon/lat as int32 microdegrees
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path

from platform.geo.normalize import normalize_address, street_variants

_HEADER = struct.Struct("<4sBBHI")
_RANGE = struct.Struct("<HHHiiBiiii")
_MAGIC = b"GWST"
_VERSION = 1
_PARITY_CODE = {"": 0, "O": 1, "E": 2}
_PARITY_FROM = {0: "", 1: "O", 2: "E"}


@dataclass(frozen=True)
class StreetRange:
    name: str
    county_fips: str
    zip_code: str
    start: int
    end: int
    parity: str
    lon1: float
    lat1: float
    lon2: float
    lat2: float


@dataclass(frozen=True)
class StreetHit:
    county_fips: str
    latitude: float
    longitude: float
    house_number: int
    street: str
    zip_code: str


class StreetIndex:
    def __init__(self, ranges: list[StreetRange]) -> None:
        self.ranges = ranges
        self.by_name: dict[str, list[StreetRange]] = {}
        for item in ranges:
            self.by_name.setdefault(item.name, []).append(item)

    @classmethod
    def load(cls, path: Path) -> StreetIndex:
        return unpack_index(Path(path).read_bytes())


# Longer phrases first so "Fort Myers Beach" is not read as "Fort Myers".
_CITY_COUNTY = (
    ("FORT MYERS BEACH", "12071"),
    ("NORTH FORT MYERS", "12071"),
    ("CAPE CORAL", "12071"),
    ("BONITA SPRINGS", "12071"),
    ("LEHIGH ACRES", "12071"),
    ("MARCO ISLAND", "12021"),
    ("EVERGLADES CITY", "12021"),
    ("AVE MARIA", "12021"),
    ("GOLDEN GATE", "12021"),
    ("FORT MYERS", "12071"),
    ("NAPLES", "12021"),
    ("IMMOKALEE", "12021"),
    ("SANIBEL", "12071"),
    ("ESTERO", "12071"),
    ("BOKEELIA", "12071"),
)


def geocode(index: StreetIndex, address: str) -> StreetHit | None:
    parsed = normalize_address(address)
    if parsed.house_number is None or not parsed.street:
        return None
    for street in street_variants(parsed.street):
        hit = _lookup(index, street, parsed.house_number, parsed.zip_code)
        if hit is not None:
            return hit
    return None


def pack_index(index: StreetIndex) -> bytes:
    names = sorted({item.name for item in index.ranges})
    name_index = {name: position for position, name in enumerate(names)}
    out = bytearray(_HEADER.pack(_MAGIC, _VERSION, 0, len(names), 0))
    for name in names:
        raw = name.encode("utf-8")
        if len(raw) > 255:
            raise ValueError(f"street name is too long: {name}")
        out.append(len(raw))
        out.extend(raw)
    ordered = sorted(
        index.ranges,
        key=lambda item: (item.name, item.county_fips, item.zip_code, item.start, item.end),
    )
    out.extend(struct.pack("<I", len(ordered)))
    for item in ordered:
        out.extend(
            _RANGE.pack(
                name_index[item.name],
                int(item.county_fips),
                int(item.zip_code or "0"),
                item.start,
                item.end,
                _PARITY_CODE.get(item.parity, 0),
                _micro(item.lon1),
                _micro(item.lat1),
                _micro(item.lon2),
                _micro(item.lat2),
            )
        )
    return bytes(out)


def unpack_index(blob: bytes) -> StreetIndex:
    if len(blob) < _HEADER.size:
        raise ValueError("street index is too short")
    magic, version, _reserved, name_count, _padding = _HEADER.unpack_from(blob, 0)
    if magic != _MAGIC or version != _VERSION:
        raise ValueError("street index header is not GWST version 1")
    offset = _HEADER.size
    names: list[str] = []
    for _ in range(name_count):
        if offset >= len(blob):
            raise ValueError("street index names are truncated")
        length = blob[offset]
        offset += 1
        raw = blob[offset : offset + length]
        if len(raw) != length:
            raise ValueError("street index name is truncated")
        names.append(raw.decode("utf-8"))
        offset += length
    if offset + 4 > len(blob):
        raise ValueError("street index is missing a range count")
    (range_count,) = struct.unpack_from("<I", blob, offset)
    offset += 4
    ranges: list[StreetRange] = []
    for _ in range(range_count):
        if offset + _RANGE.size > len(blob):
            raise ValueError("street index ranges are truncated")
        name_idx, fips, zip_code, start, end, parity, lon1, lat1, lon2, lat2 = _RANGE.unpack_from(
            blob, offset
        )
        offset += _RANGE.size
        ranges.append(
            StreetRange(
                name=names[name_idx],
                county_fips=f"{fips:05d}",
                zip_code=f"{zip_code:05d}" if zip_code else "",
                start=start,
                end=end,
                parity=_PARITY_FROM.get(parity, ""),
                lon1=lon1 / 1_000_000,
                lat1=lat1 / 1_000_000,
                lon2=lon2 / 1_000_000,
                lat2=lat2 / 1_000_000,
            )
        )
    if offset != len(blob):
        raise ValueError("street index has trailing bytes")
    return StreetIndex(ranges)


def _lookup(
    index: StreetIndex, street: str, house: int, zip_code: str
) -> StreetHit | None:
    tokens = street.split()
    if tokens and tokens[-1] == "FL":
        tokens = tokens[:-1]
    for length in range(len(tokens), 0, -1):
        prefix = " ".join(tokens[:length])
        ranges = [
            item
            for name in _street_names(index, prefix)
            for item in index.by_name[name]
            if _contains(item, house)
        ]
        if not ranges:
            continue
        chosen = _choose(ranges, zip_code, _city_fips(tokens[length:]))
        if chosen is None:
            return None
        latitude, longitude = _interpolate(chosen, house)
        return StreetHit(
            county_fips=chosen.county_fips,
            latitude=latitude,
            longitude=longitude,
            house_number=house,
            street=chosen.name,
            zip_code=chosen.zip_code,
        )
    return None


_DIRECTION_TOKENS = frozenset({"N", "S", "E", "W", "NE", "NW", "SE", "SW"})


def _street_names(index: StreetIndex, prefix: str) -> list[str]:
    """Exact street name, plus the same name with one direction suffix."""
    names: list[str] = []
    if prefix in index.by_name:
        names.append(prefix)
    extension = prefix + " "
    for name in index.by_name:
        suffix = name[len(extension) :]
        if name.startswith(extension) and suffix in _DIRECTION_TOKENS:
            names.append(name)
    return names


def _contains(item: StreetRange, house: int) -> bool:
    low = min(item.start, item.end)
    high = max(item.start, item.end)
    return low <= house <= high and _parity_ok(item.parity, house)


def _city_fips(tokens: list[str]) -> str | None:
    for phrase, fips in _CITY_COUNTY:
        parts = phrase.split()
        width = len(parts)
        for start in range(0, len(tokens) - width + 1):
            if tokens[start : start + width] == parts:
                return fips
    return None


def _choose(ranges: list[StreetRange], zip_code: str, city_fips: str | None) -> StreetRange | None:
    viable = list(ranges)
    if city_fips:
        in_city = [item for item in viable if item.county_fips == city_fips]
        if not in_city:
            return None
        viable = in_city
    if zip_code:
        in_zip = [item for item in viable if item.zip_code == zip_code]
        if in_zip:
            viable = in_zip
    zips = {item.zip_code for item in viable if item.zip_code}
    if len(zips) > 1:
        return None
    counties = {item.county_fips for item in viable}
    if len(counties) != 1:
        return None
    return min(viable, key=lambda item: (abs(item.end - item.start), item.start, item.end))


def _parity_ok(parity: str, house: int) -> bool:
    if parity == "O":
        return house % 2 == 1
    if parity == "E":
        return house % 2 == 0
    return True


def _interpolate(item: StreetRange, house: int) -> tuple[float, float]:
    if item.start == item.end:
        fraction = 0.5
    else:
        fraction = (house - item.start) / (item.end - item.start)
    fraction = min(1.0, max(0.0, fraction))
    latitude = item.lat1 + (item.lat2 - item.lat1) * fraction
    longitude = item.lon1 + (item.lon2 - item.lon1) * fraction
    return latitude, longitude


def _micro(degrees: float) -> int:
    return int(round(degrees * 1_000_000))

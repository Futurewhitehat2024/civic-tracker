"""Build the Collier and Lee street index from Census TIGER/Line ADDRFEAT.

The shapefile and dBASE readers cover only the pieces ADDRFEAT uses: one
polyline per record, and the address fields on each side of the street.
"""

from __future__ import annotations

import argparse
import struct
import zipfile
from pathlib import Path

from platform.geo.index import StreetIndex, StreetRange, pack_index
from platform.geo.normalize import normalize_street_name


def build_index(sources: list[tuple[Path, str]]) -> StreetIndex:
    ranges: list[StreetRange] = []
    for path, fips in sources:
        ranges.extend(_ranges_from_zip(Path(path), fips))
    return StreetIndex(ranges)


def write_index(index: StreetIndex, path: Path) -> None:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(pack_index(index))


def _ranges_from_zip(path: Path, fips: str) -> list[StreetRange]:
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        dbf_name = next(name for name in names if name.endswith(".dbf"))
        shp_name = next(name for name in names if name.endswith(".shp"))
        rows = _read_dbf(archive.read(dbf_name))
        lines = _read_endpoints(archive.read(shp_name))
    if len(rows) != len(lines):
        raise ValueError(f"{path.name} has {len(rows)} attributes and {len(lines)} shapes")
    ranges: list[StreetRange] = []
    for row, ends in zip(rows, lines, strict=True):
        if row is None or ends is None or not row.get("FULLNAME"):
            continue
        street = normalize_street_name(row["FULLNAME"])
        if not street:
            continue
        lon1, lat1, lon2, lat2 = ends
        for start_key, end_key, zip_key, parity_key in (
            ("LFROMHN", "LTOHN", "ZIPL", "PARITYL"),
            ("RFROMHN", "RTOHN", "ZIPR", "PARITYR"),
        ):
            start = _house(row.get(start_key, ""))
            end = _house(row.get(end_key, ""))
            if start is None or end is None:
                continue
            ranges.append(
                StreetRange(
                    name=street,
                    county_fips=fips,
                    zip_code=_zip(row.get(zip_key, "")),
                    start=start,
                    end=end,
                    parity=_parity(row.get(parity_key, "")),
                    lon1=lon1,
                    lat1=lat1,
                    lon2=lon2,
                    lat2=lat2,
                )
            )
    return ranges


def _house(value: str) -> int | None:
    text = value.strip()
    if not text.isdigit():
        return None
    number = int(text)
    if number <= 0:
        return None
    return number


def _zip(value: str) -> str:
    text = value.strip()
    if len(text) == 5 and text.isdigit():
        return text
    return ""


def _parity(value: str) -> str:
    text = value.strip().upper()
    if text in {"O", "E"}:
        return text
    return ""


def _read_dbf(data: bytes) -> list[dict[str, str] | None]:
    record_count = struct.unpack_from("<I", data, 4)[0]
    header_length = struct.unpack_from("<H", data, 8)[0]
    record_length = struct.unpack_from("<H", data, 10)[0]
    fields: list[tuple[str, int]] = []
    cursor = 32
    while data[cursor] != 0x0D:
        name = data[cursor : cursor + 11].split(b"\x00", 1)[0].decode("ascii")
        length = data[cursor + 16]
        fields.append((name, length))
        cursor += 32
    rows: list[dict[str, str] | None] = []
    for index in range(record_count):
        start = header_length + index * record_length
        record = data[start : start + record_length]
        if record[:1] == b"*":
            rows.append(None)
            continue
        offset = 1
        row: dict[str, str] = {}
        for name, length in fields:
            row[name] = record[offset : offset + length].decode("latin1").strip()
            offset += length
        rows.append(row)
    return rows


def _read_endpoints(data: bytes) -> list[tuple[float, float, float, float] | None]:
    endpoints: list[tuple[float, float, float, float] | None] = []
    cursor = 100
    total = len(data)
    while cursor + 8 <= total:
        _record_number, word_count = struct.unpack_from(">II", data, cursor)
        cursor += 8
        body = data[cursor : cursor + word_count * 2]
        cursor += word_count * 2
        endpoints.append(_line_ends(body))
    return endpoints


def _line_ends(body: bytes) -> tuple[float, float, float, float] | None:
    if len(body) < 44:
        return None
    num_parts, num_points = struct.unpack_from("<ii", body, 36)
    if num_points <= 0 or num_parts < 0:
        return None
    points_at = 44 + 4 * num_parts
    needed = points_at + 16 * num_points
    if needed > len(body):
        return None
    lon1, lat1 = struct.unpack_from("<dd", body, points_at)
    lon2, lat2 = struct.unpack_from("<dd", body, points_at + 16 * (num_points - 1))
    return lon1, lat1, lon2, lat2


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the Collier and Lee street index.")
    parser.add_argument(
        "sources",
        nargs="+",
        help="Repeating pairs: ADDRFEAT zip path, then county FIPS.",
    )
    parser.add_argument("-o", "--output", required=True, type=Path)
    args = parser.parse_args(argv)
    if len(args.sources) % 2 != 0:
        parser.error("sources must be pairs of zip path and county FIPS")
    pairs: list[tuple[Path, str]] = []
    for index in range(0, len(args.sources), 2):
        pairs.append((Path(args.sources[index]), args.sources[index + 1]))
    write_index(build_index(pairs), args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

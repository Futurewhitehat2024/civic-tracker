"""The ADDRFEAT reader keeps both sides of a street and skips deleted rows."""

import struct
import zipfile
from pathlib import Path

from platform.geo.tiger import build_index


def _dbf(rows: list[dict[str, str] | None]) -> bytes:
    fields = [
        ("FULLNAME", 20),
        ("LFROMHN", 6),
        ("LTOHN", 6),
        ("RFROMHN", 6),
        ("RTOHN", 6),
        ("ZIPL", 5),
        ("ZIPR", 5),
        ("PARITYL", 1),
        ("PARITYR", 1),
    ]
    header = bytearray(32)
    header[0] = 3
    descriptors = bytearray()
    for name, length in fields:
        slot = bytearray(32)
        slot[: len(name)] = name.encode("ascii")
        slot[11] = ord("C")
        slot[16] = length
        descriptors.extend(slot)
    descriptors.append(0x0D)
    record_length = 1 + sum(length for _name, length in fields)
    records = bytearray()
    for row in rows:
        record = bytearray(record_length)
        record[0] = ord("*") if row is None else 32
        if row is not None:
            offset = 1
            for name, length in fields:
                value = row.get(name, "").encode("ascii")[:length].ljust(length)
                record[offset : offset + length] = value
                offset += length
        records.extend(record)
    header_length = 32 + len(descriptors)
    struct.pack_into("<I", header, 4, len(rows))
    struct.pack_into("<H", header, 8, header_length)
    struct.pack_into("<H", header, 10, record_length)
    return bytes(header) + bytes(descriptors) + bytes(records)


def _shp(lines: list[list[tuple[float, float]]]) -> bytes:
    records = bytearray()
    for number, points in enumerate(lines, start=1):
        body = bytearray()
        body.extend(struct.pack("<i", 3))
        xs = [point[0] for point in points]
        ys = [point[1] for point in points]
        body.extend(struct.pack("<dddd", min(xs), min(ys), max(xs), max(ys)))
        body.extend(struct.pack("<ii", 1, len(points)))
        body.extend(struct.pack("<i", 0))
        for lon, lat in points:
            body.extend(struct.pack("<dd", lon, lat))
        records.extend(struct.pack(">II", number, len(body) // 2))
        records.extend(body)
    header = bytearray(100)
    struct.pack_into(">I", header, 24, (100 + len(records)) // 2)
    return bytes(header) + bytes(records)


def test_addrfeat_keeps_side_ranges_and_line_ends(tmp_path: Path) -> None:
    path = tmp_path / "sample.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(
            "sample.dbf",
            _dbf(
                [
                    {
                        "FULLNAME": "Main St",
                        "LFROMHN": "100",
                        "LTOHN": "198",
                        "RFROMHN": "101",
                        "RTOHN": "199",
                        "ZIPL": "34102",
                        "ZIPR": "34102",
                        "PARITYL": "E",
                        "PARITYR": "O",
                    },
                    None,
                    {
                        "FULLNAME": "Oak Ave",
                        "LFROMHN": "10",
                        "LTOHN": "20",
                        "RFROMHN": "",
                        "RTOHN": "",
                        "ZIPL": "33901",
                        "ZIPR": "",
                        "PARITYL": "E",
                        "PARITYR": "",
                    },
                ]
            ),
        )
        line = [(-81.80, 26.10), (-81.81, 26.11), (-81.82, 26.12)]
        archive.writestr("sample.shp", _shp([line, [(-81.0, 26.0), (-81.1, 26.1)], line]))
    index = build_index([(path, "12021")])
    by_name = index.by_name
    assert set(by_name) == {"MAIN ST", "OAK AVE"}
    main = sorted(by_name["MAIN ST"], key=lambda item: item.start)
    assert [(item.start, item.end, item.parity, item.zip_code) for item in main] == [
        (100, 198, "E", "34102"),
        (101, 199, "O", "34102"),
    ]
    assert main[0].lon1 == -81.80
    assert main[0].lat1 == 26.10
    assert main[0].lon2 == -81.82
    assert main[0].lat2 == 26.12
    assert by_name["OAK AVE"][0].county_fips == "12021"

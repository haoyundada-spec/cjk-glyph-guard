"""Build minimal synthetic sfnt/TTC font bytes for tests.

Only a 'name' table is included — enough for the parser under test,
with no dependency on system fonts.
"""

from __future__ import annotations

import struct


def build_face(names: dict[int, str], base_offset: int = 0) -> bytes:
    """One sfnt face (OTTO scaler) with a single name table."""
    records = []
    strings = b""
    for name_id, text in sorted(names.items()):
        encoded = text.encode("utf-16-be")
        records.append(
            struct.pack(
                ">HHHHHH", 3, 1, 0x0409, name_id, len(encoded), len(strings)
            )
        )
        strings += encoded
    name_table = (
        struct.pack(">HHH", 0, len(records), 6 + 12 * len(records))
        + b"".join(records)
        + strings
    )
    header = struct.pack(">4sHHHH", b"OTTO", 1, 16, 0, 0)
    table_record = struct.pack(
        ">4sIII", b"name", 0, base_offset + len(header) + 16, len(name_table)
    )
    return header + table_record + name_table


def build_ttc(face_names: list[dict[int, str]]) -> bytes:
    """A TTC wrapping one synthetic face per entry in *face_names*."""
    header_len = 12 + 4 * len(face_names)
    lengths = [len(build_face(names)) for names in face_names]
    offsets = []
    cursor = header_len
    for length in lengths:
        offsets.append(cursor)
        cursor += length
    header = struct.pack(">4sII", b"ttcf", 0x00010000, len(face_names))
    header += b"".join(struct.pack(">I", off) for off in offsets)
    faces = b"".join(
        build_face(names, base_offset=off)
        for names, off in zip(face_names, offsets)
    )
    return header + faces


def noto_names(region: str, weight: str = "Regular") -> dict[int, str]:
    """Name IDs mimicking a Noto Sans CJK face, e.g. region='JP'."""
    return {
        1: f"Noto Sans CJK {region}",
        2: weight,
        4: f"Noto Sans CJK {region} {weight}",
        6: f"NotoSansCJK{region.lower()}-{weight}",
    }

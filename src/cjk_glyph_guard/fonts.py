"""Inspect font files and classify their CJK variant.

This module is a small, dependency-free reader for the parts of the
OpenType/TrueType (sfnt) format needed to answer one question: *which
regional CJK glyph forms does this font file actually contain, and in
what order?*

The trap it exists to catch: a ``.ttc`` (TrueType Collection) bundles
several faces, and most renderers silently use face index 0 when no
index is given. In ``NotoSansCJK-Regular.ttc`` index 0 is the Japanese
(JP) face and Simplified Chinese (SC) is index 2, so code that loads
the collection without an explicit index renders Japanese kanji forms
in Simplified Chinese text — with no error anywhere.
"""

from __future__ import annotations

import re
import struct
from dataclasses import dataclass, field
from pathlib import Path

__all__ = [
    "FaceInfo",
    "FontFileReport",
    "FontParseError",
    "analyze_font_file",
    "analyze_font_bytes",
    "classify_variant",
    "font_warnings",
    "VARIANTS",
]

VARIANTS = ("SC", "TC", "HK", "JP", "KR", "unknown")

# name-table name IDs we care about.
_NAME_IDS = {
    1: "family",
    2: "subfamily",
    4: "full_name",
    6: "postscript_name",
    16: "typographic_family",
    17: "typographic_subfamily",
}

_SFNT_SCALERS = {b"\x00\x01\x00\x00", b"OTTO", b"true", b"typ1"}


class FontParseError(ValueError):
    """Raised when a file cannot be parsed as sfnt/TTC."""


@dataclass
class FaceInfo:
    """One face inside a font file (a .ttc holds several)."""

    index: int
    family: str = ""
    subfamily: str = ""
    full_name: str = ""
    postscript_name: str = ""
    variant: str = "unknown"

    @property
    def display_name(self) -> str:
        return self.full_name or self.family or self.postscript_name or "(unnamed)"


@dataclass
class FontFileReport:
    path: str
    format: str  # "TTC", "OTF", "TTF" or "sfnt"
    faces: list[FaceInfo] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def is_collection(self) -> bool:
        return self.format == "TTC"

    @property
    def sc_index(self) -> int | None:
        """Index of the first Simplified Chinese face, if any."""
        for face in self.faces:
            if face.variant == "SC":
                return face.index
        return None

    @property
    def default_variant(self) -> str:
        """Variant a renderer gets when it asks for no explicit index."""
        return self.faces[0].variant if self.faces else "unknown"

    def to_dict(self) -> dict:
        return {
            "path": self.path,
            "format": self.format,
            "is_collection": self.is_collection,
            "default_index": 0,
            "default_variant": self.default_variant,
            "sc_index": self.sc_index,
            "faces": [
                {
                    "index": f.index,
                    "family": f.family,
                    "subfamily": f.subfamily,
                    "full_name": f.full_name,
                    "postscript_name": f.postscript_name,
                    "variant": f.variant,
                }
                for f in self.faces
            ],
            "warnings": list(self.warnings),
        }


# ---------------------------------------------------------------------------
# Variant classification
# ---------------------------------------------------------------------------

# e.g. NotoSansCJKsc-Regular, "Noto Sans CJK JP", SourceHanSerifTC
_CJK_MARKER = re.compile(r"CJK\s*(SC|TC|HK|JP|KR)\b", re.IGNORECASE)

# Well-known family names whose region is fixed even without a marker.
_KNOWN_FAMILIES: dict[str, str] = {
    # Simplified Chinese
    "pingfang sc": "SC",
    "microsoft yahei": "SC",
    "microsoft yahei ui": "SC",
    "simhei": "SC",
    "simsun": "SC",
    "nsimsun": "SC",
    "fangsong": "SC",
    "kaiti": "SC",
    "dengxian": "SC",
    "source han sans sc": "SC",
    "source han serif sc": "SC",
    # Traditional Chinese (Taiwan)
    "pingfang tc": "TC",
    "microsoft jhenghei": "TC",
    "microsoft jhenghei ui": "TC",
    "pmingliu": "TC",
    "mingliu": "TC",
    "dfkai-sb": "TC",
    "source han sans tc": "TC",
    "source han serif tc": "TC",
    # Hong Kong
    "pingfang hk": "HK",
    "source han sans hk": "HK",
    "source han serif hk": "HK",
    # Japanese
    "hiragino sans": "JP",
    "hiragino kaku gothic pron": "JP",
    "hiragino kaku gothic pro": "JP",
    "hiragino mincho pron": "JP",
    "yu gothic": "JP",
    "yugothic": "JP",
    "yu mincho": "JP",
    "meiryo": "JP",
    "ms gothic": "JP",
    "ms mincho": "JP",
    "ms pgothic": "JP",
    "ms pmincho": "JP",
    "noto sans jp": "JP",
    "noto serif jp": "JP",
    "ipagothic": "JP",
    "ipamincho": "JP",
    # Korean
    "malgun gothic": "KR",
    "apple sd gothic neo": "KR",
    "nanum gothic": "KR",
    "nanum myeongjo": "KR",
    "noto sans kr": "KR",
    "noto serif kr": "KR",
    "gulim": "KR",
    "batang": "KR",
}

# Explicit region words that may appear in full names.
_REGION_WORDS = [
    ("SC", ("simplified chinese", "简体中文", "简体")),
    ("TC", ("traditional chinese", "繁體中文", "繁体中文", "繁體")),
    ("HK", ("hong kong", "香港")),
    ("JP", ("japanese", "日本語")),
    ("KR", ("korean", "한국어")),
]

# Standalone region token, e.g. "Source Han Sans SC", "NotoSansSC".
_TOKEN = re.compile(r"(?<![A-Za-z])(SC|TC|HK|JP|KR)(?![a-z])")


def classify_variant(*names: str) -> str:
    """Classify a face as SC/TC/HK/JP/KR/unknown from its name strings.

    Accepts any mix of family, full and PostScript names; empty strings
    are ignored. Returns ``"unknown"`` when nothing identifies a region
    (e.g. a Latin-only font, or a CJK font with no region marker).
    """
    cleaned = [n.strip() for n in names if n and n.strip()]
    if not cleaned:
        return "unknown"

    # 1. Explicit CJK<region> marker — the most reliable signal.
    for name in cleaned:
        match = _CJK_MARKER.search(name)
        if match:
            return match.group(1).upper()

    # 2. Well-known family names (exact, then prefix for style suffixes
    #    such as "Microsoft YaHei Bold" in a full name).
    for name in cleaned:
        lowered = name.lower()
        if lowered in _KNOWN_FAMILIES:
            return _KNOWN_FAMILIES[lowered]
    for name in cleaned:
        lowered = name.lower()
        for family, variant in _KNOWN_FAMILIES.items():
            if lowered.startswith(family + " ") or lowered.startswith(family + "-"):
                return variant

    # 3. Region words spelled out in the name.
    joined = " ".join(cleaned).lower()
    for variant, words in _REGION_WORDS:
        if any(word in joined for word in words):
            return variant

    # 4. Standalone region token, e.g. trailing " SC".
    for name in cleaned:
        match = _TOKEN.search(name)
        if match:
            return match.group(1)

    return "unknown"


# ---------------------------------------------------------------------------
# Warnings
# ---------------------------------------------------------------------------


def font_warnings(faces: list[FaceInfo], is_collection: bool) -> list[str]:
    """Warnings for a parsed face list.

    The headline case: a collection whose default face (index 0, what
    renderers pick when no index is given) is not Simplified Chinese.
    """
    warnings: list[str] = []
    if not faces:
        return ["no faces found in font file"]

    sc_index = next((f.index for f in faces if f.variant == "SC"), None)
    default = faces[0]

    if is_collection:
        if default.variant != "SC":
            if sc_index is not None:
                warnings.append(
                    f"silent-fallback trap: default index 0 is "
                    f"{default.variant} ({default.display_name}), not SC; "
                    f"renderers that load this .ttc without an explicit "
                    f"index will use {default.variant} glyphs — pass "
                    f"index={sc_index} for Simplified Chinese"
                )
            else:
                warnings.append(
                    f"default index 0 is {default.variant} "
                    f"({default.display_name}) and this collection "
                    f"contains no SC face at all"
                )
    else:
        if default.variant == "unknown":
            warnings.append(
                f"could not classify the CJK variant of "
                f"{default.display_name!r} from its names; verify "
                f"manually before using it for Simplified Chinese"
            )
        elif default.variant != "SC":
            warnings.append(
                f"this font is {default.variant} ({default.display_name}), "
                f"not SC; using it for Simplified Chinese text will "
                f"render {default.variant} glyph forms"
            )
    return warnings


# ---------------------------------------------------------------------------
# sfnt / TTC parsing (stdlib only)
# ---------------------------------------------------------------------------


def _u16(data: bytes, offset: int) -> int:
    return struct.unpack_from(">H", data, offset)[0]


def _u32(data: bytes, offset: int) -> int:
    return struct.unpack_from(">I", data, offset)[0]


def _decode_name(platform_id: int, raw: bytes) -> str:
    if platform_id in (0, 3):  # Unicode / Windows: UTF-16BE
        return raw.decode("utf-16-be", errors="replace")
    if platform_id == 1:  # Macintosh: MacRoman
        return raw.decode("mac_roman", errors="replace")
    return raw.decode("utf-8", errors="replace")


def _parse_name_table(data: bytes, table_offset: int, table_length: int) -> dict[str, str]:
    """Extract the name strings we care about from a 'name' table."""
    if table_offset + 6 > len(data):
        return {}
    count = _u16(data, table_offset + 2)
    string_offset = _u16(data, table_offset + 4)
    storage = table_offset + string_offset

    # Prefer Windows en-US, then any Unicode, then Macintosh.
    def preference(platform_id: int, language_id: int) -> int:
        if platform_id == 3 and language_id == 0x0409:
            return 0
        if platform_id == 3:
            return 1
        if platform_id == 0:
            return 2
        if platform_id == 1:
            return 3
        return 4

    best: dict[str, tuple[int, str]] = {}
    for i in range(count):
        record = table_offset + 6 + i * 12
        if record + 12 > len(data):
            break
        platform_id, _encoding, language_id, name_id, length, offset = struct.unpack_from(
            ">HHHHHH", data, record
        )
        key = _NAME_IDS.get(name_id)
        if key is None:
            continue
        start = storage + offset
        raw = data[start : start + length]
        if len(raw) != length:
            continue
        text = _decode_name(platform_id, raw).strip("\x00").strip()
        if not text:
            continue
        rank = preference(platform_id, language_id)
        if key not in best or rank < best[key][0]:
            best[key] = (rank, text)
    return {key: text for key, (_rank, text) in best.items()}


def _parse_face(data: bytes, offset: int, index: int) -> FaceInfo:
    if offset + 12 > len(data):
        raise FontParseError(f"face {index}: truncated sfnt header")
    scaler = data[offset : offset + 4]
    if scaler not in _SFNT_SCALERS:
        raise FontParseError(
            f"face {index}: unrecognised sfnt scaler type {scaler!r} "
            f"(not a TTF/OTF/TTC font?)"
        )
    num_tables = _u16(data, offset + 4)
    names: dict[str, str] = {}
    for i in range(num_tables):
        record = offset + 12 + i * 16
        if record + 16 > len(data):
            break
        tag = data[record : record + 4]
        table_offset = _u32(data, record + 8)
        table_length = _u32(data, record + 12)
        if tag == b"name":
            names = _parse_name_table(data, table_offset, table_length)
            break

    family = names.get("typographic_family") or names.get("family", "")
    subfamily = names.get("typographic_subfamily") or names.get("subfamily", "")
    full_name = names.get("full_name", "")
    postscript = names.get("postscript_name", "")
    variant = classify_variant(family, full_name, postscript)
    return FaceInfo(
        index=index,
        family=family,
        subfamily=subfamily,
        full_name=full_name,
        postscript_name=postscript,
        variant=variant,
    )


def analyze_font_bytes(data: bytes, path: str = "<bytes>") -> FontFileReport:
    """Parse font bytes and report faces, variants and warnings."""
    if len(data) < 12:
        raise FontParseError("file too small to be a font")

    if data[:4] == b"ttcf":
        num_fonts = _u32(data, 8)
        if num_fonts == 0 or 12 + 4 * num_fonts > len(data):
            raise FontParseError("malformed TTC header")
        offsets = [_u32(data, 12 + 4 * i) for i in range(num_fonts)]
        faces = [_parse_face(data, off, i) for i, off in enumerate(offsets)]
        fmt = "TTC"
    else:
        faces = [_parse_face(data, 0, 0)]
        fmt = "OTF" if data[:4] == b"OTTO" else "TTF"

    report = FontFileReport(path=path, format=fmt, faces=faces)
    report.warnings = font_warnings(faces, report.is_collection)
    return report


def analyze_font_file(path: str | Path) -> FontFileReport:
    """Read *path* and report its faces, variants and warnings.

    Raises ``OSError`` for unreadable files and ``FontParseError`` for
    files that are not sfnt/TTC fonts.
    """
    p = Path(path)
    data = p.read_bytes()
    return analyze_font_bytes(data, path=str(p))

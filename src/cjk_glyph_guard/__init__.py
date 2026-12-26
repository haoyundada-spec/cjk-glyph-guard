"""cjk-glyph-guard: catch silent Japanese-glyph fallback in SC rendering.

Public API:

- :func:`analyze_font_file` — list faces in a .ttf/.otf/.ttc, classify
  each face's CJK variant (SC/TC/HK/JP/KR), warn about the TTC
  default-index trap.
- :func:`classify_variant` — classify a variant from font name strings.
- :func:`check_html_text` / :func:`check_html_file` /
  :func:`check_css_text` — flag missing ``lang="zh-CN"``, wrong
  font-stack order and the bogus ``"Noto Sans SC"`` family name.
- :func:`compare_canary` — render 直真避过这画复 in two faces and diff
  the pixels (requires the optional Pillow extra).
"""

from .canary import CANARY_NOTES, CANARY_TEXT, CanaryResult, CanaryUnavailable, compare_canary
from .fonts import (
    FaceInfo,
    FontFileReport,
    FontParseError,
    analyze_font_bytes,
    analyze_font_file,
    classify_variant,
)
from .html_check import (
    Finding,
    check_css_text,
    check_font_stack,
    check_html_file,
    check_html_text,
    parse_font_stack,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "CANARY_NOTES",
    "CANARY_TEXT",
    "CanaryResult",
    "CanaryUnavailable",
    "FaceInfo",
    "Finding",
    "FontFileReport",
    "FontParseError",
    "analyze_font_bytes",
    "analyze_font_file",
    "check_css_text",
    "check_font_stack",
    "check_html_file",
    "check_html_text",
    "classify_variant",
    "compare_canary",
    "parse_font_stack",
]

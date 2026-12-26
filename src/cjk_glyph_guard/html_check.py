"""Check HTML/CSS for Simplified Chinese glyph-fallback mistakes.

Three mistakes account for most "my Chinese text renders with Japanese
glyph forms" bugs on the web:

1. Missing or wrong ``lang`` on ``<html>`` — without ``lang="zh-CN"``
   browsers have no signal to prefer Simplified Chinese forms when they
   fall back through a font stack.
2. A ``font-family`` stack whose first CJK family is not an SC family
   (e.g. a Japanese family listed before any SC family, or no SC
   family at all).
3. The family name ``"Noto Sans SC"`` — that is not the family name of
   a locally installed Noto CJK font (that is ``"Noto Sans CJK SC"``),
   so the stack entry silently matches nothing unless the page loads a
   webfont under exactly that name.

This is a deliberately small checker built on ``html.parser`` and
regexes, not a full CSS parser. It reads inline ``style`` attributes
and ``<style>`` blocks, skips ``@font-face`` definitions (where a
family name is being *defined*, not referenced) and skips stacks built
on CSS variables it cannot resolve.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path

__all__ = [
    "Finding",
    "SC_FAMILIES",
    "RECOMMENDED_STACK",
    "parse_font_stack",
    "check_font_stack",
    "check_css_text",
    "check_html_text",
    "check_html_file",
]

RECOMMENDED_STACK = '"Noto Sans CJK SC", "Source Han Sans SC", "PingFang SC", "Microsoft YaHei", sans-serif'

# Lower-cased family name -> region. Only families whose region is fixed.
_CJK_FAMILIES: dict[str, str] = {
    # Simplified Chinese
    "noto sans cjk sc": "SC",
    "noto serif cjk sc": "SC",
    "source han sans sc": "SC",
    "source han serif sc": "SC",
    "pingfang sc": "SC",
    "microsoft yahei": "SC",
    "microsoft yahei ui": "SC",
    "simhei": "SC",
    "simsun": "SC",
    "nsimsun": "SC",
    "fangsong": "SC",
    "kaiti": "SC",
    "dengxian": "SC",
    "stheiti": "SC",
    "stsong": "SC",
    "hiragino sans gb": "SC",
    # Traditional Chinese (Taiwan)
    "noto sans cjk tc": "TC",
    "noto serif cjk tc": "TC",
    "source han sans tc": "TC",
    "source han serif tc": "TC",
    "pingfang tc": "TC",
    "microsoft jhenghei": "TC",
    "microsoft jhenghei ui": "TC",
    "pmingliu": "TC",
    "mingliu": "TC",
    "dfkai-sb": "TC",
    # Hong Kong
    "noto sans cjk hk": "HK",
    "noto serif cjk hk": "HK",
    "source han sans hk": "HK",
    "source han serif hk": "HK",
    "pingfang hk": "HK",
    # Japanese
    "noto sans cjk jp": "JP",
    "noto serif cjk jp": "JP",
    "source han sans jp": "JP",
    "source han serif jp": "JP",
    "noto sans jp": "JP",
    "noto serif jp": "JP",
    "hiragino sans": "JP",
    "hiragino kaku gothic pron": "JP",
    "hiragino kaku gothic pro": "JP",
    "hiragino mincho pron": "JP",
    "yu gothic": "JP",
    "yugothic": "JP",
    "yu mincho": "JP",
    "yumincho": "JP",
    "meiryo": "JP",
    "ms gothic": "JP",
    "ms mincho": "JP",
    "ms pgothic": "JP",
    "ms pmincho": "JP",
    "ipagothic": "JP",
    "ipamincho": "JP",
    # Korean
    "noto sans cjk kr": "KR",
    "noto serif cjk kr": "KR",
    "source han sans kr": "KR",
    "source han serif kr": "KR",
    "noto sans kr": "KR",
    "noto serif kr": "KR",
    "malgun gothic": "KR",
    "apple sd gothic neo": "KR",
    "nanum gothic": "KR",
    "nanum myeongjo": "KR",
    "gulim": "KR",
    "batang": "KR",
}

SC_FAMILIES = sorted(name for name, region in _CJK_FAMILIES.items() if region == "SC")

# Names that look right but match no locally installed Noto CJK font.
_BOGUS_FAMILIES: dict[str, str] = {
    "noto sans sc": "Noto Sans CJK SC",
    "noto serif sc": "Noto Serif CJK SC",
    "noto sans tc": "Noto Sans CJK TC",
    "noto sans jp": "Noto Sans CJK JP",  # handled as JP above; see note
    "source han sans cn": "Source Han Sans SC",
}
# "Noto Sans JP"/"Noto Sans KR" are real Google Fonts family names and
# are classified as JP/KR above, so do not also flag them as bogus.
del _BOGUS_FAMILIES["noto sans jp"]


@dataclass
class Finding:
    severity: str  # "error" or "warning"
    code: str
    message: str
    source: str = ""
    line: int | None = None

    def to_dict(self) -> dict:
        return {
            "severity": self.severity,
            "code": self.code,
            "message": self.message,
            "source": self.source,
            "line": self.line,
        }

    def __str__(self) -> str:
        where = self.source or "<input>"
        if self.line is not None:
            where = f"{where}:{self.line}"
        return f"{where}: {self.severity} [{self.code}] {self.message}"


# ---------------------------------------------------------------------------
# font-family stacks
# ---------------------------------------------------------------------------


def parse_font_stack(value: str) -> list[str]:
    """Split a CSS ``font-family`` value into family names.

    Quotes are stripped and whitespace collapsed; order is preserved.
    """
    families: list[str] = []
    current: list[str] = []
    quote: str | None = None
    for char in value:
        if quote:
            if char == quote:
                quote = None
            else:
                current.append(char)
        elif char in ("'", '"'):
            quote = char
        elif char == ",":
            families.append("".join(current))
            current = []
        else:
            current.append(char)
    families.append("".join(current))
    return [" ".join(f.split()) for f in families if f.strip()]


def check_font_stack(
    families: list[str], source: str = "", line: int | None = None
) -> list[Finding]:
    """Check one parsed font-family stack for SC fallback mistakes."""
    findings: list[Finding] = []
    if not families:
        return findings
    # Stacks built on CSS variables cannot be resolved statically.
    if any("var(" in f.lower() for f in families):
        return findings

    lowered = [f.lower() for f in families]

    for family, low in zip(families, lowered):
        suggestion = _BOGUS_FAMILIES.get(low)
        if suggestion:
            findings.append(
                Finding(
                    severity="warning",
                    code="bogus-family",
                    message=(
                        f'"{family}" matches no locally installed Noto CJK '
                        f'font (the local family is "{suggestion}"); this '
                        f"stack entry silently matches nothing unless the "
                        f"page loads a webfont under exactly that name"
                    ),
                    source=source,
                    line=line,
                )
            )

    cjk = [(fam, _CJK_FAMILIES[low]) for fam, low in zip(families, lowered) if low in _CJK_FAMILIES]
    if not cjk:
        findings.append(
            Finding(
                severity="warning",
                code="no-sc-family",
                message=(
                    "font stack names no CJK family, so Simplified Chinese "
                    "glyph selection is left entirely to browser fallback; "
                    f"name an SC family first, e.g. {RECOMMENDED_STACK}"
                ),
                source=source,
                line=line,
            )
        )
        return findings

    first_family, first_region = cjk[0]
    if first_region != "SC":
        if any(region == "SC" for _fam, region in cjk):
            message = (
                f'first CJK family in the stack is "{first_family}" '
                f"({first_region}), listed before any SC family; browsers "
                f"will use {first_region} glyph forms for Simplified "
                f"Chinese text — move an SC family first"
            )
        else:
            message = (
                f'font stack has no SC family; first CJK family is '
                f'"{first_family}" ({first_region}), so Simplified Chinese '
                f"text will render with {first_region} glyph forms — add "
                f"an SC family first, e.g. {RECOMMENDED_STACK}"
            )
        findings.append(
            Finding(
                severity="error",
                code="stack-order",
                message=message,
                source=source,
                line=line,
            )
        )
    return findings


# ---------------------------------------------------------------------------
# CSS text
# ---------------------------------------------------------------------------

_FONT_FACE_RE = re.compile(r"@font-face\s*\{[^}]*\}", re.IGNORECASE | re.DOTALL)
_COMMENT_RE = re.compile(r"/\*.*?\*/", re.DOTALL)
_DECL_RE = re.compile(
    r"(?<![-\w])(font-family|font)\s*:\s*([^;{}]+)", re.IGNORECASE
)
# In the `font` shorthand, families follow the font-size token,
# e.g. `font: italic bold 16px/1.5 "PingFang SC", sans-serif`.
_FONT_SIZE_RE = re.compile(
    r"\d+(?:\.\d+)?(?:px|pt|em|rem|%|vw|vh|vmin|vmax|ex|ch|cm|mm|in|pc)"
    r"(?:\s*/\s*[\d.]+(?:px|pt|em|rem|%)?)?\s+",
    re.IGNORECASE,
)


def _blank(match: re.Match) -> str:
    """Replace a match with spaces, preserving line numbers."""
    return "".join("\n" if c == "\n" else " " for c in match.group(0))


def check_css_text(css: str, source: str = "", line_offset: int = 0) -> list[Finding]:
    """Check CSS text (a stylesheet or a ``<style>`` block)."""
    cleaned = _COMMENT_RE.sub(_blank, css)
    cleaned = _FONT_FACE_RE.sub(_blank, cleaned)
    findings: list[Finding] = []
    for match in _DECL_RE.finditer(cleaned):
        prop, value = match.group(1).lower(), match.group(2).strip()
        value = value.removesuffix("!important").strip()
        if prop == "font":
            size = _FONT_SIZE_RE.search(value)
            if not size:
                continue  # e.g. `font: inherit` — nothing to check
            value = value[size.end() :]
        line = line_offset + cleaned.count("\n", 0, match.start()) + 1
        findings.extend(check_font_stack(parse_font_stack(value), source, line))
    return findings


# ---------------------------------------------------------------------------
# HTML documents
# ---------------------------------------------------------------------------


def _check_lang(lang: str | None, source: str, line: int | None) -> list[Finding]:
    if lang is None or not lang.strip():
        return [
            Finding(
                severity="error",
                code="missing-lang",
                message=(
                    '<html> has no lang attribute; without lang="zh-CN" '
                    "browsers may fall back to Japanese glyph forms for "
                    "Simplified Chinese text"
                ),
                source=source,
                line=line,
            )
        ]
    normalized = lang.strip().lower().replace("_", "-")
    if normalized in ("zh-cn", "zh-hans", "zh-hans-cn", "zh-sg", "zh-my"):
        return []
    if normalized == "zh":
        return [
            Finding(
                severity="warning",
                code="ambiguous-lang",
                message=(
                    'lang="zh" does not say Simplified or Traditional; '
                    'use lang="zh-CN" so browsers pick SC glyph forms'
                ),
                source=source,
                line=line,
            )
        ]
    if normalized.startswith(("zh-tw", "zh-hk", "zh-mo", "zh-hant")):
        return [
            Finding(
                severity="error",
                code="wrong-lang",
                message=(
                    f'lang="{lang}" declares Traditional Chinese; for '
                    f'Simplified Chinese content use lang="zh-CN" or '
                    f"browsers will prefer TC/HK glyph forms"
                ),
                source=source,
                line=line,
            )
        ]
    return [
        Finding(
            severity="error",
            code="wrong-lang",
            message=(
                f'lang="{lang}" is not zh-CN; for Simplified Chinese '
                f'content use lang="zh-CN" so font fallback prefers SC '
                f"glyph forms over JP/TC/KR ones"
            ),
            source=source,
            line=line,
        )
    ]


class _HTMLChecker(HTMLParser):
    def __init__(self, source: str) -> None:
        super().__init__(convert_charrefs=True)
        self.source = source
        self.findings: list[Finding] = []
        self.saw_html = False
        self._in_style = False
        self._style_line = 1

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr = {k.lower(): v for k, v in attrs}
        line = self.getpos()[0]
        if tag == "html":
            self.saw_html = True
            self.findings.extend(_check_lang(attr.get("lang"), self.source, line))
        if tag == "style":
            self._in_style = True
            self._style_line = line
        style = attr.get("style")
        if style:
            self.findings.extend(
                check_css_text(style, source=self.source, line_offset=line - 1)
            )

    def handle_endtag(self, tag: str) -> None:
        if tag == "style":
            self._in_style = False

    def handle_data(self, data: str) -> None:
        if self._in_style and data.strip():
            self.findings.extend(
                check_css_text(data, source=self.source, line_offset=self._style_line - 1)
            )


def check_html_text(html: str, source: str = "") -> list[Finding]:
    """Check an HTML document string; returns a list of findings."""
    parser = _HTMLChecker(source)
    parser.feed(html)
    parser.close()
    findings = parser.findings
    if not parser.saw_html:
        findings.insert(
            0,
            Finding(
                severity="error",
                code="missing-lang",
                message=(
                    'no <html> element found, so no lang="zh-CN" can be '
                    "declared; browsers may fall back to Japanese glyph "
                    "forms for Simplified Chinese text"
                ),
                source=source,
                line=None,
            ),
        )
    return findings


def check_html_file(path: str | Path) -> list[Finding]:
    """Check an HTML (or CSS) file on disk.

    ``.css`` files are checked as stylesheets; everything else as HTML.
    Raises ``OSError`` for unreadable files.
    """
    p = Path(path)
    text = p.read_text(encoding="utf-8", errors="replace")
    if p.suffix.lower() == ".css":
        return check_css_text(text, source=str(p))
    return check_html_text(text, source=str(p))

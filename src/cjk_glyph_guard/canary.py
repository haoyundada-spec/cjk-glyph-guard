"""Canary rendering: prove two font choices draw different glyphs.

Static checks (family names, stack order, TTC indexes) catch most
mistakes, but the ground truth is pixels. This module renders a short
canary string whose characters are drawn differently in Simplified
Chinese (SC) and Japanese (JP) forms, then diffs two renderings.

Canary characters: 直真避过这画复

- 直 / 真 — in SC the bottom stroke is a clean flat horizontal with no
  left enclosure; JP forms box the lower-left corner.
- 避 / 过 / 这 — in SC the 辶 radical has a single dot; JP forms use
  the two-dot ⻌ shape.
- 画 / 复 — further stroke-shape differences between SC and JP forms.

Pillow is an optional dependency (``pip install cjk-glyph-guard[pillow]``);
everything else in this package is standard-library only.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

__all__ = [
    "CANARY_TEXT",
    "CANARY_NOTES",
    "CanaryResult",
    "CanaryUnavailable",
    "pillow_available",
    "render_canary",
    "compare_canary",
]

CANARY_TEXT = "直真避过这画复"

CANARY_NOTES: dict[str, str] = {
    "直": "SC: bottom is a clean flat horizontal, no left enclosure; JP boxes the lower-left",
    "真": "SC: bottom is a clean flat horizontal, no left enclosure; JP boxes the lower-left",
    "避": "SC: 辶 radical is single-dot; JP uses the two-dot ⻌ shape",
    "过": "SC: 辶 radical is single-dot; JP uses the two-dot ⻌ shape",
    "这": "SC: 辶 radical is single-dot; JP uses the two-dot ⻌ shape",
    "画": "stroke shapes differ between SC and JP forms",
    "复": "stroke shapes differ between SC and JP forms",
}


class CanaryUnavailable(RuntimeError):
    """Raised when Pillow is not installed."""


def pillow_available() -> bool:
    try:
        import PIL  # noqa: F401
    except ImportError:
        return False
    return True


def _load_font(font_path: str | Path, size: int, index: int | None):
    try:
        from PIL import ImageFont
    except ImportError as exc:
        raise CanaryUnavailable(
            "Pillow is not installed; install the optional extra with "
            "`pip install cjk-glyph-guard[pillow]` to use canary rendering"
        ) from exc
    kwargs = {"index": index} if index is not None else {}
    return ImageFont.truetype(str(font_path), size, **kwargs)


def render_canary(
    font_path: str | Path,
    index: int | None = None,
    size: int = 120,
    text: str = CANARY_TEXT,
    canvas: tuple[int, int] | None = None,
):
    """Render *text* in one font face; returns a Pillow ``Image``.

    Pass an explicit *index* for faces inside a ``.ttc`` collection —
    omitting it is exactly the silent-fallback trap this project warns
    about (index 0 of NotoSansCJK-Regular.ttc is JP, SC is index 2).
    """
    from PIL import Image, ImageDraw

    font = _load_font(font_path, size, index)
    if canvas is None:
        width = int(size * 1.25 * len(text)) + 40
        height = int(size * 1.8)
        canvas = (width, height)
    img = Image.new("RGB", canvas, "white")
    ImageDraw.Draw(img).text((20, int(size * 0.25)), text, font=font, fill="black")
    return img


@dataclass
class CanaryResult:
    text: str
    size: int
    font_a: str
    index_a: int | None
    name_a: str
    font_b: str
    index_b: int | None
    name_b: str
    differing_pixels: int
    total_pixels: int

    @property
    def ratio(self) -> float:
        return self.differing_pixels / self.total_pixels if self.total_pixels else 0.0

    @property
    def identical(self) -> bool:
        return self.differing_pixels == 0

    def to_dict(self) -> dict:
        return {
            "text": self.text,
            "size": self.size,
            "font_a": self.font_a,
            "index_a": self.index_a,
            "name_a": self.name_a,
            "font_b": self.font_b,
            "index_b": self.index_b,
            "name_b": self.name_b,
            "differing_pixels": self.differing_pixels,
            "total_pixels": self.total_pixels,
            "ratio": self.ratio,
            "identical": self.identical,
        }


def compare_canary(
    font_a: str | Path,
    font_b: str | Path,
    index_a: int | None = None,
    index_b: int | None = None,
    size: int = 120,
    text: str = CANARY_TEXT,
) -> CanaryResult:
    """Render the canary string in two font faces and diff the pixels.

    A differing-pixel count of zero means the two choices draw identical
    glyphs for the canary string — if you expected SC vs JP, one of the
    choices is not what you think it is.
    """
    from PIL import ImageChops

    font_obj_a = _load_font(font_a, size, index_a)
    font_obj_b = _load_font(font_b, size, index_b)

    width = int(size * 1.25 * len(text)) + 40
    canvas = (width, int(size * 1.8))
    img_a = render_canary(font_a, index_a, size, text, canvas)
    img_b = render_canary(font_b, index_b, size, text, canvas)

    diff = ImageChops.difference(img_a.convert("L"), img_b.convert("L"))
    histogram = diff.histogram()
    total = canvas[0] * canvas[1]
    differing = total - histogram[0]

    return CanaryResult(
        text=text,
        size=size,
        font_a=str(font_a),
        index_a=index_a,
        name_a=" ".join(font_obj_a.getname()),
        font_b=str(font_b),
        index_b=index_b,
        name_b=" ".join(font_obj_b.getname()),
        differing_pixels=differing,
        total_pixels=total,
    )

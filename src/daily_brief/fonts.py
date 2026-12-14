"""Cross-platform CJK font resolution.

The production script hard-coded a macOS font path. Here we probe a set of
common CJK fonts across macOS / Linux / Windows and expose a single FontBook
object to the renderer. If no CJK font is present we fail loudly with an
actionable message instead of rendering tofu boxes.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from PIL import ImageFont

# (path, regular_index, bold_index). TTC collections use indices; OTF/TTF use 0.
CANDIDATES: list[tuple[str, int, int]] = [
    ("/System/Library/Fonts/Hiragino Sans GB.ttc", 0, 2),
    ("/System/Library/Fonts/STHeiti Light.ttc", 0, 1),
    ("/System/Library/Fonts/PingFang.ttc", 0, 1),
    ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", 0, 0),
    ("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc", 0, 0),
    ("/usr/share/fonts/truetype/arphic/uming.ttc", 0, 0),
    ("C:/Windows/Fonts/msyh.ttc", 0, 1),
    ("C:/Windows/Fonts/simhei.ttf", 0, 0),
]

ENV_FONT = "DIB_FONT_PATH"


@dataclass(frozen=True)
class FontSpec:
    path: str
    regular_index: int = 0
    bold_index: int = 0

    def regular(self, size: int) -> ImageFont.FreeTypeFont:
        return ImageFont.truetype(self.path, size, index=self.regular_index)

    def bold(self, size: int) -> ImageFont.FreeTypeFont:
        return ImageFont.truetype(self.path, size, index=self.bold_index)


def resolve_font(*, override: str | None = None) -> FontSpec:
    """Pick a usable CJK font. ``override`` or env var takes precedence.

    An override path may be given as ``/path.ttc:0:2`` to set indices.
    """
    candidate = override or os.environ.get(ENV_FONT)
    if candidate:
        parts = candidate.rsplit(":", 2)
        if len(parts) == 3 and parts[1].isdigit() and parts[2].isdigit():
            return FontSpec(parts[0], int(parts[1]), int(parts[2]))
        return FontSpec(candidate)

    for path, ri, bi in CANDIDATES:
        if Path(path).is_file():
            return FontSpec(path, ri, bi)

    raise RuntimeError(
        "No CJK font found. Set the environment variable "
        f"{ENV_FONT}=/path/to/font.ttc[:regular_index:bold_index] "
        "or pass --font to the CLI."
    )


def assert_cjk(spec: FontSpec) -> None:
    """Smoke-test that the resolved font can actually render a CJK glyph."""
    font = spec.regular(32)
    try:
        mask = font.getmask("中")
        if not mask.getbbox():
            raise RuntimeError("font produced an empty glyph for '中'")
    except Exception as exc:  # pragma: no cover - depends on local font files
        raise RuntimeError(f"Font {spec.path!r} cannot render CJK text: {exc}") from exc

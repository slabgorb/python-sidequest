"""Shared iTerm2 imgcat utilities — terminal detection, image validation, encoding.

Consolidated from image_panel.py and renderer/display.py to avoid duplication.
"""

from __future__ import annotations

import base64
import os


# PNG magic bytes: \x89PNG\r\n\x1a\n
_PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
# JPEG magic bytes: \xff\xd8\xff
_JPEG_MAGIC = b"\xff\xd8\xff"


def is_iterm2() -> bool:
    """Detect whether the terminal is iTerm2."""
    term_program = os.environ.get("TERM_PROGRAM", "")
    if term_program == "iTerm.app":
        return True
    lc_terminal = os.environ.get("LC_TERMINAL", "")
    if lc_terminal == "iTerm2":
        return True
    return False


def validate_image(data: bytes) -> bool:
    """Check if data looks like a valid image (PNG or JPEG header)."""
    if not data:
        return False
    return data[:8] == _PNG_MAGIC or data[:3] == _JPEG_MAGIC


def imgcat_encode(
    data: bytes,
    width: int | None = None,
    height: int | None = None,
) -> str:
    """Encode image bytes as an iTerm2 OSC 1337 inline image escape sequence."""
    b64 = base64.b64encode(data).decode("ascii")
    width_param = f"width={width}" if width is not None else "width=auto"
    height_param = f"height={height}" if height is not None else "height=auto"
    return (
        f"\033]1337;File="
        f"inline=1;size={len(data)};{width_param};{height_param}"
        f":{b64}\a"
    )

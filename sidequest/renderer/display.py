"""Inline terminal image display — iTerm2 imgcat protocol with fallback.

Uses the iTerm2 imgcat escape sequence (OSC 1337) to render images inline
in the terminal. Falls back to a text description for non-iTerm2 terminals.
"""

from __future__ import annotations

import base64
import os
from pathlib import Path

from rich.console import Console

from sidequest.renderer.models import RenderResult

# PNG magic bytes: \x89PNG\r\n\x1a\n
_PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
# JPEG magic bytes: \xff\xd8\xff
_JPEG_MAGIC = b"\xff\xd8\xff"


def _is_iterm2() -> bool:
    """Check if the current terminal is iTerm2."""
    term_program = os.environ.get("TERM_PROGRAM", "")
    lc_terminal = os.environ.get("LC_TERMINAL", "")
    return term_program == "iTerm.app" or lc_terminal == "iTerm2"


def _validate_image(data: bytes) -> bool:
    """Validate image data by checking PNG/JPEG magic bytes."""
    if not data:
        return False
    return data[:8] == _PNG_MAGIC or data[:3] == _JPEG_MAGIC


def _imgcat_encode(
    data: bytes,
    width: int | None = None,
    height: int | None = None,
) -> str:
    """Encode image data as an iTerm2 imgcat escape sequence.

    Returns the full OSC 1337 escape string ready to write to stdout.
    """
    b64 = base64.b64encode(data).decode("ascii")
    width_param = f"width={width}" if width is not None else "width=auto"
    height_param = f"height={height}" if height is not None else "height=auto"
    return (
        f"\033]1337;File="
        f"inline=1;size={len(data)};{width_param};{height_param}"
        f":{b64}\a"
    )


class ImageDisplay:
    """Display render results inline in the terminal.

    Uses iTerm2 imgcat protocol when available, falls back to text otherwise.
    """

    def __init__(self, console: Console) -> None:
        self._console = console
        self._iterm2 = _is_iterm2()

    @classmethod
    def supported(cls) -> bool:
        """Return True if the terminal supports inline image display."""
        return _is_iterm2()

    def show(self, result: RenderResult) -> None:
        """Display a render result in the terminal."""
        if result.worker == "null":
            return

        image_path = result.image_path
        subject = result.cue.subject

        # Try to read and validate the image
        try:
            data = Path(image_path).read_bytes()
        except (OSError, IOError):
            self._fallback(subject, image_path)
            return

        if not _validate_image(data):
            self._fallback(subject, image_path)
            return

        if self._iterm2:
            escape = _imgcat_encode(data)
            file = getattr(self._console, "file", None)
            if file is not None:
                file.write(escape + "\n")
                file.flush()
            else:
                self._console.out(escape)
        else:
            self._fallback(subject, image_path)

    def _fallback(self, subject: str, image_path: Path) -> None:
        """Print text description when imgcat is unavailable or image is bad."""
        self._console.print(f"[dim]🎨 {subject} — {image_path}[/dim]")

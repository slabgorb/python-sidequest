"""Inline terminal image display — iTerm2 imgcat protocol with fallback.

Uses the iTerm2 imgcat escape sequence (OSC 1337) to render images inline
in the terminal. Falls back to a text description for non-iTerm2 terminals.
"""

from __future__ import annotations

from pathlib import Path

from rich.console import Console

from sidequest.renderer.models import RenderResult
from sidequest.ui.imgcat import imgcat_encode as _imgcat_encode
from sidequest.ui.imgcat import is_iterm2 as _is_iterm2
from sidequest.ui.imgcat import validate_image as _validate_image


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

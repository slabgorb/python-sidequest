"""Image Panel — iTerm2 imgcat display in a Textual widget.

Displays scene images using iTerm2's inline image protocol (OSC 1337).
Falls back to text descriptions on non-iTerm2 terminals.
"""

from __future__ import annotations

import base64
import os
from pathlib import Path

from textual.widget import Widget
from textual.reactive import reactive

from sidequest.renderer.models import RenderResult


def is_iterm2() -> bool:
    """Detect whether the terminal is iTerm2."""
    term_program = os.environ.get("TERM_PROGRAM", "")
    if term_program == "iTerm.app":
        return True
    lc_terminal = os.environ.get("LC_TERMINAL", "")
    if lc_terminal == "iTerm2":
        return True
    return False


def imgcat_encode(data: bytes) -> str:
    """Encode image bytes as an iTerm2 OSC 1337 inline image escape sequence."""
    encoded = base64.b64encode(data).decode("ascii")
    return f"\033]1337;File=inline=1;size={len(data)}:{encoded}\a"


def _validate_image(data: bytes) -> bool:
    """Check if data looks like a valid image (PNG or JPEG header)."""
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return True
    if data[:2] == b"\xff\xd8":
        return True
    return False


class ImagePanel(Widget):
    """Textual widget for displaying scene images via imgcat or text fallback."""

    DEFAULT_CSS = """
    ImagePanel {
        height: auto;
        min-height: 3;
    }
    """

    has_image: reactive[bool] = reactive(False)
    placeholder_text: str = "No scene image loaded"
    current_description: str = ""
    fallback_mode: bool = False

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._image_data: bytes | None = None
        self.fallback_mode = not is_iterm2()

    def render(self) -> str:
        if self.has_image and self._image_data and not self.fallback_mode:
            return imgcat_encode(self._image_data)
        if self.has_image and self.current_description:
            return self.current_description
        return self.placeholder_text

    def display_image(self, path: Path, *, description: str = "") -> None:
        """Load and display an image from a file path."""
        self.current_description = description
        try:
            data = path.read_bytes()
        except (OSError, FileNotFoundError):
            self.has_image = False
            return
        if not _validate_image(data):
            self.has_image = False
            return
        self._image_data = data
        self.has_image = True

    def display_render_result(self, result: RenderResult) -> None:
        """Display an image from a RenderResult."""
        description = result.cue.subject
        self.display_image(result.image_path, description=description)

    def clear_image(self) -> None:
        """Clear the current image and return to placeholder state."""
        self._image_data = None
        self.current_description = ""
        self.has_image = False

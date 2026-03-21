"""Image Panel — multi-protocol image display in a Textual widget.

Displays scene images using the best available terminal graphics protocol:
- Kitty/Ghostty: TGP (Kitty graphics protocol) via textual_image.widget.TGPImage
- Sixel terminals (WezTerm, foot, mlterm): SixelImage
- Other terminals: HalfcellImage fallback
- No graphics support: text description fallback

Legacy iTerm2 imgcat support is preserved for backward compatibility.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

from textual.binding import Binding
from textual.screen import Screen
from textual.widget import Widget
from textual.reactive import reactive
from textual.widgets import Static

from sidequest.renderer.models import RenderResult
from sidequest.ui.imgcat import imgcat_encode, is_iterm2, validate_image

log = logging.getLogger(__name__)


def detect_image_protocol() -> str | None:
    """Detect the best image display protocol for the current terminal.

    Returns one of: "kitty", "sixel", "halfcell", or None.
    """
    term = os.environ.get("TERM", "")
    term_program = os.environ.get("TERM_PROGRAM", "")

    # Kitty native or Ghostty (uses Kitty graphics protocol)
    if "kitty" in term or os.environ.get("KITTY_WINDOW_ID"):
        return "kitty"
    if "ghostty" in term or term_program.lower() == "ghostty":
        return "kitty"
    # Ghostty inside tmux: TERM_PROGRAM becomes "tmux" but Ghostty env vars survive
    if os.environ.get("GHOSTTY_RESOURCES_DIR"):
        return "kitty"

    # iTerm2 also supports inline images (handled via imgcat, but TGP works too)
    if is_iterm2():
        return "kitty"

    # Sixel-capable terminals
    if term_program.lower() in ("wezterm", "foot", "mlterm"):
        return "sixel"

    # Halfcell fallback — check if terminal cell size is detectable
    try:
        from textual_image._terminal import get_cell_size
        cell_size = get_cell_size()
        if cell_size and cell_size.width > 0:
            return "halfcell"
    except Exception:
        log.exception("Halfcell image protocol detection failed")

    return None


def _make_image_widget(protocol: str, image_path: str | None = None):
    """Create the appropriate textual_image widget for the given protocol."""
    if protocol == "kitty":
        from textual_image.widget import TGPImage as ImageWidget
    elif protocol == "sixel":
        from textual_image.widget import SixelImage as ImageWidget
    else:
        from textual_image.widget import HalfcellImage as ImageWidget

    return ImageWidget(image_path, id="scene-image")


class ImagePanel(Widget):
    """Textual widget for displaying scene images via terminal graphics or text fallback."""

    DEFAULT_CSS = """
    ImagePanel {
        height: auto;
        min-height: 3;
    }

    ImagePanel #scene-image {
        width: 100%;
        height: 1fr;
    }
    """

    has_image: reactive[bool] = reactive(False)
    loading: reactive[bool] = reactive(False)
    placeholder_text: str = "No scene image loaded"
    current_description: str = ""
    fallback_mode: bool = False
    degraded: bool = False
    degraded_reason: str = ""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._image_data: bytes | None = None
        self._image_path: Path | None = None
        self._protocol = detect_image_protocol()
        # fallback_mode preserves original semantics for backward compatibility:
        # True when is_iterm2() returns False (tests mock this).
        # The _protocol field independently controls which textual_image widget
        # to use for actual display.
        self.fallback_mode = not is_iterm2()
        self._image_widget = None

    def compose(self):
        """Mount the appropriate image widget if a graphics protocol is available."""
        if self._protocol:
            self._image_widget = _make_image_widget(self._protocol)
            yield self._image_widget

    def watch_has_image(self, value: bool) -> None:
        """Show the panel when an image arrives."""
        if value:
            self.display = True

    def set_degraded(self, *, reason: str = "") -> None:
        """Mark image service as unavailable with an optional reason."""
        self.degraded = True
        self.degraded_reason = reason
        self.refresh()

    def render(self) -> str:
        """Text render — used when no graphics protocol or for status messages."""
        if self.degraded:
            msg = "Image generation unavailable"
            if self.degraded_reason:
                msg += f" — {self.degraded_reason}"
            return msg
        if self.loading:
            return "Rendering scene image..."
        # If the graphics widget is mounted and has an image, it handles rendering;
        # show description as supplementary text
        if self._image_widget is not None and self.has_image and self._image_path:
            if self.current_description:
                return self.current_description
            return ""
        # Legacy imgcat path (iTerm2 without textual_image, or standalone panel)
        if self.has_image and self._image_data and not self.fallback_mode:
            return imgcat_encode(self._image_data)
        if self.current_description:
            return self.current_description
        return self.placeholder_text

    def display_image(self, path: Path, *, description: str = "") -> None:
        """Load and display an image from a file path."""
        self.current_description = description
        try:
            data = path.read_bytes()
        except (OSError, FileNotFoundError):
            self.loading = False
            self.has_image = False
            self.current_description = ""
            return
        if not validate_image(data):
            self.loading = False
            self.has_image = False
            self.current_description = ""
            return
        self._image_data = data
        self._image_path = path
        self.loading = False
        self.has_image = True

        # Update the textual_image widget if mounted
        if self._image_widget is not None:
            try:
                # Pre-validate with PIL to avoid crashes in the Textual render cycle
                from PIL import Image as PILImage
                import io
                img = PILImage.open(io.BytesIO(data))
                img.load()  # force full decode
                img.close()
                self._image_widget.image = str(path)
            except Exception:
                log.exception("Image widget update failed, falling back to text")
                self._image_widget = None

    def display_render_result(self, result: RenderResult) -> None:
        """Display an image from a RenderResult."""
        # Build a rich text description from the cue
        parts = []
        if result.cue.subject:
            parts.append(result.cue.subject)
        if result.cue.mood:
            parts.append(f"Mood: {result.cue.mood}")
        if result.cue.location:
            parts.append(f"Location: {result.cue.location}")
        description = " — ".join(parts) if parts else result.cue.subject

        self.current_description = description
        self.display_image(result.image_path, description=description)

    def clear_image(self) -> None:
        """Clear the current image and return to placeholder state."""
        self._image_data = None
        self._image_path = None
        self.current_description = ""
        self.has_image = False
        if self._image_widget is not None:
            try:
                self._image_widget.image = None
            except Exception:
                log.exception("Failed to clear image widget")


class ImageOverlayScreen(Screen):
    """Full-screen overlay for viewing the current scene image."""

    BINDINGS = [Binding("escape", "dismiss", "Close")]

    DEFAULT_CSS = """
    ImageOverlayScreen {
        align: center middle;
        background: $surface 90%;
    }

    ImageOverlayScreen #overlay-content {
        width: 90%;
        height: auto;
        max-height: 80%;
        border: solid $accent;
        padding: 1 2;
        background: $surface;
    }
    """

    def __init__(self, panel: ImagePanel, **kwargs) -> None:
        super().__init__(**kwargs)
        self._panel = panel

    def compose(self):
        yield Static(id="overlay-content")

    def on_mount(self) -> None:
        self.query_one("#overlay-content", Static).update(self.get_display_text())

    def get_display_text(self) -> str:
        """Return the text content the overlay should display."""
        panel = self._panel
        if panel.degraded:
            msg = "Image generation unavailable"
            if panel.degraded_reason:
                msg += f" — {panel.degraded_reason}"
            return msg
        if panel.loading:
            return "Rendering scene image..."
        if panel.has_image and panel._image_data and not panel.fallback_mode:
            return imgcat_encode(panel._image_data)
        if panel.current_description:
            return panel.current_description
        return panel.placeholder_text

    def action_dismiss(self) -> None:
        self.app.pop_screen()

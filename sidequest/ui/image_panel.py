"""Image Panel — iTerm2 imgcat display in a Textual widget.

Displays scene images using iTerm2's inline image protocol (OSC 1337).
Falls back to text descriptions on non-iTerm2 terminals.
"""

from __future__ import annotations

from pathlib import Path

from textual.binding import Binding
from textual.screen import Screen
from textual.widget import Widget
from textual.reactive import reactive
from textual.widgets import Static

from sidequest.renderer.models import RenderResult
from sidequest.ui.imgcat import imgcat_encode, is_iterm2, validate_image


class ImagePanel(Widget):
    """Textual widget for displaying scene images via imgcat or text fallback."""

    DEFAULT_CSS = """
    ImagePanel {
        height: auto;
        min-height: 3;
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
        self.fallback_mode = not is_iterm2()
        self.display = False  # hidden until an image is loaded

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
        if self.degraded:
            msg = "Image generation unavailable"
            if self.degraded_reason:
                msg += f" — {self.degraded_reason}"
            return msg
        if self.loading:
            return "Rendering scene image..."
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
        self.loading = False
        self.has_image = True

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
        self.current_description = ""
        self.has_image = False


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

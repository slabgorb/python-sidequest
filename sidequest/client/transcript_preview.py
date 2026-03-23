"""Transcript flash-confirm widget — 2s preview with cancel before auto-send.

Shows the Whisper transcript briefly after PTT release. Auto-submits after
a countdown unless the player re-presses PTT to cancel. Prevents misheard
transcripts from becoming game actions.
"""

from __future__ import annotations

import enum
import logging
from collections.abc import Callable

log = logging.getLogger(__name__)

# Default preview duration in milliseconds
DEFAULT_PREVIEW_MS = 2000
# QTimer tick interval in milliseconds
TICK_INTERVAL_MS = 100


class PreviewState(str, enum.Enum):
    """Internal state machine for the transcript preview widget."""

    IDLE = "idle"
    PREVIEWING = "previewing"
    SUBMITTED = "submitted"
    CANCELLED = "cancelled"


class TranscriptPreviewWidget:
    """Flash-confirm widget for voice transcript preview.

    Displays the transcript text with a visual countdown. Auto-submits
    after the countdown expires. Cancel via PTT re-press.

    This is a headless state machine that can be wrapped in a QWidget.
    The UI layer (QWidget, QTimer, QLabel) is injected or overridden
    by the PySide6 subclass in the client app.

    Args:
        on_submit: Called with transcript text when countdown expires.
        on_cancel: Called when the player cancels the preview.
        preview_ms: Countdown duration in milliseconds (default 2000).
    """

    def __init__(
        self,
        on_submit: Callable[[str], None] | None = None,
        on_cancel: Callable[[], None] | None = None,
        preview_ms: int = DEFAULT_PREVIEW_MS,
    ) -> None:
        self._on_submit = on_submit
        self._on_cancel = on_cancel
        self._preview_ms = preview_ms
        self._state = PreviewState.IDLE
        self._text: str = ""
        self._elapsed_ms: int = 0
        self._visible: bool = False
        self._timer_running: bool = False

    @property
    def state(self) -> PreviewState:
        """Current state of the preview widget."""
        return self._state

    @property
    def text(self) -> str:
        """The transcript text being previewed."""
        return self._text

    @property
    def progress(self) -> float:
        """Countdown progress from 1.0 (full) to 0.0 (expired)."""
        if self._preview_ms <= 0:
            return 0.0
        return max(0.0, 1.0 - (self._elapsed_ms / self._preview_ms))

    def is_visible(self) -> bool:
        """Whether the widget should be displayed."""
        return self._visible

    def show_preview(self, text: str) -> None:
        """Show the transcript preview and start the countdown.

        No-op if not in IDLE state (prevents double-preview).
        """
        if self._state != PreviewState.IDLE:
            return
        if not text or not text.strip():
            return

        self._text = text
        self._elapsed_ms = 0
        self._state = PreviewState.PREVIEWING
        self._visible = True
        self._timer_running = True
        self._on_show()

    def cancel(self) -> None:
        """Cancel the preview (PTT re-press during countdown).

        No-op if not in PREVIEWING state.
        """
        if self._state != PreviewState.PREVIEWING:
            return

        self._state = PreviewState.CANCELLED
        self._timer_running = False
        self._visible = False
        self._text = ""
        self._on_hide()

        if self._on_cancel:
            self._on_cancel()

        self._state = PreviewState.IDLE

    def tick(self) -> None:
        """Advance the countdown by one tick interval (TICK_INTERVAL_MS).

        Called by the UI timer (e.g., QTimer). When elapsed time reaches
        preview_ms, auto-submits the transcript.
        """
        if self._state != PreviewState.PREVIEWING:
            return

        self._elapsed_ms += TICK_INTERVAL_MS

        if self._elapsed_ms >= self._preview_ms:
            self._auto_submit()

    def _auto_submit(self) -> None:
        """Submit the transcript after countdown expires."""
        text = self._text
        self._state = PreviewState.SUBMITTED
        self._timer_running = False
        self._visible = False
        self._on_hide()

        if self._on_submit:
            self._on_submit(text)

        self._text = ""
        self._state = PreviewState.IDLE

    def _on_show(self) -> None:
        """Hook for subclasses to update UI when preview appears."""

    def _on_hide(self) -> None:
        """Hook for subclasses to update UI when preview disappears."""

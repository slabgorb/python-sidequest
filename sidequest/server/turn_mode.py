"""Turn mode state machine — free play vs structured combat vs cinematic.

Governs how the server handles player input based on the current game mode.
The narrator and intent router drive transitions between modes.
"""

from __future__ import annotations

import enum
import logging
import re
from collections.abc import Callable

log = logging.getLogger(__name__)


class TurnMode(str, enum.Enum):
    """Game turn modes with distinct server semantics."""

    FREE_PLAY = "free_play"
    STRUCTURED = "structured"
    CINEMATIC = "cinematic"


# Type alias for transition callbacks: (old_mode, new_mode, reason)
TransitionCallback = Callable[[TurnMode, TurnMode, str], None]

# Regex to match narrator turn-mode markers in narration output
_TURN_MODE_MARKER = re.compile(
    r"\[TURN_MODE:\s*(free_play|structured|cinematic)\]",
    re.IGNORECASE,
)


class TurnModeStateMachine:
    """Manages the current turn mode and notifies listeners on transitions.

    Synchronous — no async dependencies. Can be tested without an event loop.
    """

    def __init__(self, initial: TurnMode = TurnMode.FREE_PLAY) -> None:
        self._current = initial
        self._callbacks: list[TransitionCallback] = []

    @property
    def current(self) -> TurnMode:
        """The current turn mode."""
        return self._current

    def on_transition(self, callback: TransitionCallback) -> None:
        """Register a callback for mode transitions."""
        self._callbacks.append(callback)

    def transition(self, new_mode: TurnMode, reason: str) -> None:
        """Transition to a new mode, firing callbacks.

        No-op if already in the requested mode (prevents redundant broadcasts).
        """
        if new_mode == self._current:
            return

        old_mode = self._current
        self._current = new_mode
        log.info("Turn mode: %s → %s (reason: %s)", old_mode.value, new_mode.value, reason)

        for callback in self._callbacks:
            try:
                callback(old_mode, new_mode, reason)
            except Exception:
                log.exception("Turn mode transition callback failed")


def extract_turn_mode_marker(text: str) -> TurnMode | None:
    """Extract a [TURN_MODE: ...] marker from narration text.

    Returns the TurnMode if found, None otherwise.
    """
    match = _TURN_MODE_MARKER.search(text)
    if match:
        return TurnMode(match.group(1).lower())
    return None


def strip_turn_mode_markers(text: str) -> str:
    """Remove [TURN_MODE: ...] markers from narration text before client delivery."""
    return _TURN_MODE_MARKER.sub("", text).strip()

"""AudioStatus — audio state indicator widget for the info bar area.

Story 4-12: Displays current audio state (playing, paused, stopped)
with track information. Provides a simple interface for voice synthesis
integration.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from textual.widget import Widget


class AudioState(Enum):
    """Possible states for the audio system."""

    STOPPED = "stopped"
    PLAYING = "playing"
    PAUSED = "paused"


@dataclass
class TrackInfo:
    """Information about the currently loaded audio track."""

    title: str
    duration_seconds: int
    elapsed_seconds: int


def format_time(seconds: int) -> str:
    """Format seconds as m:ss string."""
    minutes = seconds // 60
    secs = seconds % 60
    return f"{minutes}:{secs:02d}"


class AudioStatus(Widget):
    """Displays current audio playback state and track information."""

    DEFAULT_CSS = """
    AudioStatus {
        height: auto;
        width: 100%;
    }
    """

    def __init__(self, *, id: str | None = None) -> None:
        super().__init__(id=id)
        self._state: AudioState = AudioState.STOPPED
        self._track_info: TrackInfo | None = None

    @property
    def state(self) -> AudioState:
        """Current audio state."""
        return self._state

    @state.setter
    def state(self, value: AudioState) -> None:
        self._state = value
        self.refresh()

    @property
    def track_info(self) -> TrackInfo | None:
        """Current track information."""
        return self._track_info

    def update_track(self, info: TrackInfo | None) -> None:
        """Update the current track information."""
        self._track_info = info
        self.refresh()

    def render(self) -> str:
        """Render the audio status indicator."""
        if self._state == AudioState.STOPPED:
            return "■ Stopped"

        if self._state == AudioState.PLAYING:
            icon = "▶"
            label = "Playing"
        else:
            icon = "⏸"
            label = "Paused"

        if self._track_info is not None:
            elapsed = format_time(self._track_info.elapsed_seconds)
            duration = format_time(self._track_info.duration_seconds)
            return f"{icon} {label}: {self._track_info.title} [{elapsed}/{duration}]"

        return f"{icon} {label}"

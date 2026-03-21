"""AudioStatus — audio state indicator widget for the info bar area.

Story 4-12: Displays current audio state (playing, paused, stopped)
with track information. Provides a simple interface for voice synthesis
integration.

Story 5-12: Enhanced with MixerSnapshot support for mood + track display,
per-channel volume levels, ducking and mute indicators.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import TYPE_CHECKING

from textual.widget import Widget

if TYPE_CHECKING:
    from sidequest.audio.models import MoodCategory


class AudioState(Enum):
    """Possible states for the audio system."""

    STOPPED = "stopped"
    PLAYING = "playing"
    PAUSED = "paused"


class TTSState(Enum):
    """Possible states for the TTS subsystem."""

    IDLE = "idle"
    BUFFERING = "buffering"
    STREAMING = "streaming"


@dataclass
class TrackInfo:
    """Information about the currently loaded audio track."""

    title: str
    duration_seconds: int
    elapsed_seconds: int


@dataclass
class MixerSnapshot:
    """Frozen snapshot of AudioMixer state for widget rendering."""

    channel_volumes: dict[str, float]
    channel_tracks: dict[str, Path | None]
    channel_playing: dict[str, bool]
    channel_muted: dict[str, bool]
    master_volume: float
    ducked: bool
    mood: MoodCategory | None
    tts_state: str | None = None


@dataclass
class CacheSnapshot:
    """Frozen snapshot of PlaybackScheduler speculative cache metrics."""

    cache_hits: int = 0
    cache_misses: int = 0
    tasks_spawned: int = 0
    tasks_completed: int = 0
    voice_duration_ms: int = 0
    tasks_completed_before_voice_end: int = 0

    @property
    def hit_rate(self) -> float:
        """Cache hit rate as a percentage (0.0-100.0)."""
        total = self.cache_hits + self.cache_misses
        if total == 0:
            return 0.0
        return (self.cache_hits / total) * 100.0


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
        self._mixer_snapshot: MixerSnapshot | None = None
        self._degraded: bool = False
        self._degraded_reason: str = ""
        self._tts_state: TTSState = TTSState.IDLE
        self._cache_snapshot: CacheSnapshot | None = None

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

    @property
    def tts_state(self) -> TTSState:
        """Current TTS state."""
        return self._tts_state

    @tts_state.setter
    def tts_state(self, value: TTSState) -> None:
        self._tts_state = value
        self.refresh()

    def update_tts_state(self, state: TTSState) -> None:
        """Update the TTS state."""
        self.tts_state = state

    @property
    def mixer_snapshot(self) -> MixerSnapshot | None:
        """Current mixer snapshot."""
        return self._mixer_snapshot

    def update_track(self, info: TrackInfo | None) -> None:
        """Update the current track information."""
        self._track_info = info
        self.refresh()

    def update_state(self, snapshot: MixerSnapshot | None) -> None:
        """Update widget from a mixer snapshot."""
        self._mixer_snapshot = snapshot
        self.refresh()

    def update_cache_state(self, snapshot: CacheSnapshot | None) -> None:
        """Update widget with speculative cache metrics."""
        self._cache_snapshot = snapshot
        self.refresh()

    def set_degraded(self, *, reason: str = "") -> None:
        """Mark audio service as unavailable with an optional reason."""
        self._degraded = True
        self._degraded_reason = reason
        self.refresh()

    def _render_tts_suffix(self) -> str:
        """Return TTS state suffix for appending to status output."""
        if self._tts_state == TTSState.BUFFERING:
            return " | Voice: Buffering"
        if self._tts_state == TTSState.STREAMING:
            return " | Voice: Streaming"
        return ""

    def render(self) -> str:
        """Render the audio status indicator."""
        if self._degraded:
            msg = "Audio unavailable"
            if self._degraded_reason:
                msg += f" — {self._degraded_reason}"
            return msg

        # If we have a mixer snapshot, use the enhanced rendering
        if self._mixer_snapshot is not None:
            return self._render_mixer()

        # Legacy 4-12 rendering path
        tts = self._render_tts_suffix()

        if self._state == AudioState.STOPPED:
            return f"■ Stopped{tts}"

        if self._state == AudioState.PLAYING:
            icon = "▶"
            label = "Playing"
        else:
            icon = "⏸"
            label = "Paused"

        if self._track_info is not None:
            elapsed = format_time(self._track_info.elapsed_seconds)
            duration = format_time(self._track_info.duration_seconds)
            return f"{icon} {label}: {self._track_info.title} [{elapsed}/{duration}]{tts}"

        return f"{icon} {label}{tts}"

    def _render_mixer(self) -> str:
        """Render from MixerSnapshot data."""
        snap = self._mixer_snapshot
        assert snap is not None
        parts: list[str] = []

        # Mood display
        if snap.mood is not None:
            parts.append(f"Mood: {snap.mood.value}")

        # Per-channel info
        any_playing = False
        for ch_name in sorted(snap.channel_volumes):
            playing = snap.channel_playing.get(ch_name, False)
            track = snap.channel_tracks.get(ch_name)
            vol = snap.channel_volumes[ch_name]
            muted = snap.channel_muted.get(ch_name, False)

            if playing and track is not None:
                any_playing = True
                track_stem = track.stem
                vol_pct = int(vol * 100)
                line = f"{ch_name}: {track_stem} [{vol_pct}%]"
                if muted:
                    line += " [MUTE]"
                parts.append(line)
            elif muted:
                vol_pct = int(vol * 100)
                parts.append(f"{ch_name}: — [{vol_pct}%] [MUTE]")

        # Master volume
        master_pct = int(snap.master_volume * 100)
        parts.append(f"Master: {master_pct}%")

        # Ducking indicator
        if snap.ducked:
            parts.append("DUCKED")

        # Speculative cache feedback
        if self._cache_snapshot is not None:
            cs = self._cache_snapshot
            total = cs.cache_hits + cs.cache_misses
            if total > 0:
                parts.append(f"Cache: {cs.hit_rate:.0f}% ({cs.cache_hits}/{total})")

        if not any_playing and snap.mood is None:
            return "— Stopped | " + " | ".join(parts)

        return " | ".join(parts)

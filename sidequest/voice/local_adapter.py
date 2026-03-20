"""LocalVoiceAdapter — TUI-side voice adapter for local audio playback.

Streams TTS audio segments to the local audio device (e.g. sounddevice).
Implements the same interface as the Discord voice adapter so the Orchestrator
can use either one interchangeably.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable


class LocalVoiceAdapter:
    """Plays synthesized voice audio through the local audio output device."""

    def __init__(self, *, on_segment: Callable[[int], None] | None = None) -> None:
        self._connected = False
        self._degraded = False
        self._tts_state = "idle"
        self._on_segment = on_segment
        self._ducking_active = False

    # -- Identity -------------------------------------------------------------

    @property
    def name(self) -> str:
        return "local"

    # -- Connection lifecycle -------------------------------------------------

    @property
    def is_connected(self) -> bool:
        return self._connected

    @property
    def is_degraded(self) -> bool:
        return self._degraded

    async def warm_up(self) -> None:
        """Prepare the local audio output device."""
        try:
            self._open_audio_device()
            self._connected = True
            self._degraded = False
        except OSError:
            self._connected = False
            self._degraded = True

    async def shutdown(self) -> None:
        """Release audio resources. Safe to call multiple times."""
        self._connected = False
        self._tts_state = "idle"

    # -- TTS state ------------------------------------------------------------

    @property
    def tts_state(self) -> str:
        return self._tts_state

    # -- Ducking --------------------------------------------------------------

    @property
    def ducking_active(self) -> bool:
        return self._ducking_active

    def set_ducking(self, active: bool) -> None:
        self._ducking_active = active

    # -- Streaming ------------------------------------------------------------

    def supports_lane(self, lane: str) -> bool:
        """Check whether this adapter supports the given audio lane."""
        return lane.lower() == "voice"

    async def stream_voice(self, segments: AsyncIterator) -> None:
        """Stream audio segments to the local output device.

        Raises RuntimeError if not connected via warm_up().
        """
        if not self._connected:
            raise RuntimeError("Not connected — call warm_up() first")

        self._tts_state = "buffering"
        index = 0
        try:
            async for segment in segments:
                if not self._connected:
                    break
                if not segment.data:
                    continue
                self._tts_state = "streaming"
                # Play segment (no-op in headless/test; real device write goes here)
                if self._on_segment is not None:
                    self._on_segment(index)
                index += 1
        finally:
            self._tts_state = "idle"

    # -- Internal -------------------------------------------------------------

    def _open_audio_device(self) -> None:
        """Open the local audio output device. Overridden in tests via patch."""

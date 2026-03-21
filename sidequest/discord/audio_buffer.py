"""Per-user audio accumulation with VAD (silence detection) and group debounce.

Story 33-3: Detects when a player finishes speaking using RMS energy,
accumulates their audio, and batches complete utterances after a
group debounce window.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Callable

import numpy as np

logger = logging.getLogger(__name__)


class _UserBuffer:
    """Internal per-user audio accumulator with state tracking."""

    __slots__ = ("audio", "state", "silence_start", "had_speech")

    def __init__(self) -> None:
        self.audio: bytearray = bytearray()
        self.state: str = "idle"  # idle | speaking | silence_detected
        self.silence_start: float | None = None
        self.had_speech: bool = False


class AudioBuffer:
    """Per-user audio buffer with energy-based VAD and group debounce.

    Args:
        silence_threshold: RMS energy threshold for silence detection
            (int16 scale, default 500).
        silence_duration_ms: How long silence must persist to end an
            utterance (default 1500ms).
        debounce_window_ms: After all users are silent, wait this long
            before emitting a batch (default 3000ms).
        on_utterance: Callback fired when a single user's utterance is
            complete. Signature: ``(user_id: int, pcm_bytes: bytes) -> None``.
        on_batch: Callback fired when the group debounce window expires.
            Signature: ``(utterances: list[tuple[int, bytes]]) -> None``.
    """

    def __init__(
        self,
        silence_threshold: int = 500,
        silence_duration_ms: int = 1500,
        debounce_window_ms: int = 3000,
        on_utterance: Callable[[int, bytes], Any] | None = None,
        on_batch: Callable[[list[tuple[int, bytes]]], Any] | None = None,
    ) -> None:
        self._silence_threshold = silence_threshold
        self._silence_duration_ms = silence_duration_ms
        self._debounce_window_ms = debounce_window_ms
        self._on_utterance = on_utterance
        self._on_batch = on_batch

        self._users: dict[int, _UserBuffer] = {}
        self._pending: list[tuple[int, bytes]] = []
        self._debounce_start: float | None = None

    # -- Public API -----------------------------------------------------------

    def add_audio(self, user_id: int, pcm_bytes: bytes) -> None:
        """Add a chunk of PCM audio for a specific user.

        Triggers state transitions and silence detection.

        Args:
            user_id: Discord user ID.
            pcm_bytes: Raw int16 PCM audio bytes.
        """
        ub = self._users.get(user_id)
        if ub is None:
            ub = _UserBuffer()
            self._users[user_id] = ub

        # Compute RMS energy
        audio_i16 = np.frombuffer(pcm_bytes, dtype=np.int16)
        rms = float(np.sqrt(np.mean(audio_i16.astype(np.float64) ** 2)))

        is_loud = rms >= self._silence_threshold

        if is_loud:
            # Speech detected
            ub.audio += pcm_bytes
            ub.state = "speaking"
            ub.had_speech = True
            ub.silence_start = None
            # Reset group debounce if someone starts speaking
            self._debounce_start = None
        else:
            # Silence
            ub.audio += pcm_bytes

            if ub.state == "speaking":
                # Transition to silence detection
                ub.state = "silence_detected"
                ub.silence_start = time.monotonic()
            elif ub.state == "silence_detected" and ub.silence_start is not None:
                elapsed_ms = (time.monotonic() - ub.silence_start) * 1000
                if elapsed_ms >= self._silence_duration_ms:
                    self._emit_utterance(user_id, ub)
            # If idle, just accumulate (but don't transition)

        # Check if we need to evaluate silence duration for the chunk itself
        # For large chunks that represent significant time, evaluate inline
        if ub.state == "silence_detected" and ub.silence_start is not None:
            chunk_duration_ms = len(audio_i16) / 48000.0 * 1000.0
            # If the chunk itself is long enough, use chunk duration as elapsed
            if ub.silence_start is not None:
                elapsed_ms = (time.monotonic() - ub.silence_start) * 1000
                # Also account for chunk duration if we just set silence_start
                total_silence_ms = max(elapsed_ms, chunk_duration_ms)
                if total_silence_ms >= self._silence_duration_ms:
                    self._emit_utterance(user_id, ub)

    @property
    def pending_utterances(self) -> list[tuple[int, bytes]]:
        """Pending utterances waiting for debounce."""
        return list(self._pending)

    @property
    def any_user_speaking(self) -> bool:
        """Whether any user is currently in the 'speaking' state."""
        return any(ub.state == "speaking" for ub in self._users.values())

    def has_audio(self, user_id: int) -> bool:
        """Whether audio exists for a user."""
        ub = self._users.get(user_id)
        return ub is not None and len(ub.audio) > 0

    def get_buffer_size(self, user_id: int) -> int:
        """Get the size of a user's buffer in bytes."""
        ub = self._users.get(user_id)
        return len(ub.audio) if ub is not None else 0

    def get_user_state(self, user_id: int) -> str:
        """Get the state of a user's buffer."""
        ub = self._users.get(user_id)
        return ub.state if ub is not None else "idle"

    def check_debounce(self) -> None:
        """Check if the group debounce window has expired and emit batch.

        Call this periodically (e.g. from a timer task).
        """
        if not self._pending:
            return
        if self.any_user_speaking:
            self._debounce_start = None
            return
        if self._debounce_start is None:
            return

        elapsed_ms = (time.monotonic() - self._debounce_start) * 1000
        if elapsed_ms >= self._debounce_window_ms:
            self._emit_batch()

    # -- Internal -------------------------------------------------------------

    def _emit_utterance(self, user_id: int, ub: _UserBuffer) -> None:
        """Emit a completed utterance for a user."""
        if not ub.had_speech:
            # Discard silence-only utterances (AC6)
            ub.audio.clear()
            ub.state = "idle"
            ub.silence_start = None
            ub.had_speech = False
            return

        audio_data = bytes(ub.audio)
        ub.audio.clear()
        ub.state = "idle"
        ub.silence_start = None
        ub.had_speech = False

        logger.debug("Utterance complete for user %d (%d bytes)", user_id, len(audio_data))

        self._pending.append((user_id, audio_data))

        if self._on_utterance is not None:
            self._on_utterance(user_id, audio_data)

        # Start/reset group debounce timer
        self._debounce_start = time.monotonic()

    def _emit_batch(self) -> None:
        """Emit all pending utterances as a batch."""
        if not self._pending:
            return

        batch = list(self._pending)
        self._pending.clear()
        self._debounce_start = None

        logger.debug("Debounce batch: %d utterances", len(batch))

        if self._on_batch is not None:
            self._on_batch(batch)

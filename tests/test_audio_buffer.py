"""Tests for AudioBuffer — per-user audio accumulation with VAD + group debounce.

Story 33-3: VAD and debounce
Detects when a player finishes speaking and batches utterances
after all players are silent.

Acceptance criteria covered:
  - AC1: AudioBuffer accumulates audio chunks per user
  - AC2: Silence detection emits complete utterance
  - AC3: Group debounce batches pending utterances
  - AC4: Speaking during debounce resets the timer
  - AC5: Configurable thresholds
  - AC6: Empty/silence-only utterances discarded
  - AC7: State machine transitions
"""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock

import numpy as np
import pytest


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def make_loud_pcm(duration_ms: int = 100, amplitude: int = 5000) -> bytes:
    """Generate loud PCM audio (above default silence threshold)."""
    num_samples = int(48000 * duration_ms / 1000)
    t = np.linspace(0, duration_ms / 1000, num_samples)
    signal = (np.sin(2 * np.pi * 440 * t) * amplitude).astype(np.int16)
    return signal.tobytes()


def make_silent_pcm(duration_ms: int = 100) -> bytes:
    """Generate silent PCM audio (below silence threshold)."""
    num_samples = int(48000 * duration_ms / 1000)
    return np.zeros(num_samples, dtype=np.int16).tobytes()


USER_A = 111
USER_B = 222


# ---------------------------------------------------------------------------
# AC1: Accumulates audio chunks per user
# ---------------------------------------------------------------------------


class TestAccumulation:
    """AC1: AudioBuffer accumulates audio chunks for a given user ID."""

    def test_can_instantiate(self):
        from sidequest.discord.audio_buffer import AudioBuffer

        buf = AudioBuffer()
        assert buf is not None

    def test_add_audio_stores_for_user(self):
        from sidequest.discord.audio_buffer import AudioBuffer

        buf = AudioBuffer()
        chunk = make_loud_pcm(100)
        buf.add_audio(USER_A, chunk)
        assert buf.has_audio(USER_A)

    def test_separate_users_separate_buffers(self):
        from sidequest.discord.audio_buffer import AudioBuffer

        buf = AudioBuffer()
        buf.add_audio(USER_A, make_loud_pcm(100))
        buf.add_audio(USER_B, make_loud_pcm(100))
        assert buf.has_audio(USER_A)
        assert buf.has_audio(USER_B)

    def test_multiple_chunks_accumulate(self):
        from sidequest.discord.audio_buffer import AudioBuffer

        buf = AudioBuffer()
        chunk = make_loud_pcm(100)
        buf.add_audio(USER_A, chunk)
        buf.add_audio(USER_A, chunk)
        # Internal buffer should have grown
        assert buf.get_buffer_size(USER_A) == len(chunk) * 2


# ---------------------------------------------------------------------------
# AC2: Silence detection emits complete utterance
# ---------------------------------------------------------------------------


class TestSilenceDetection:
    """AC2: When a user stops speaking, buffer emits complete utterance."""

    def test_speaking_then_silence_triggers_utterance(self):
        from sidequest.discord.audio_buffer import AudioBuffer

        emitted = []
        buf = AudioBuffer(
            silence_duration_ms=200,
            on_utterance=lambda uid, data: emitted.append((uid, data)),
        )
        # Speak for 300ms
        buf.add_audio(USER_A, make_loud_pcm(300))
        # Then silence for 250ms (> silence_duration_ms)
        buf.add_audio(USER_A, make_silent_pcm(250))

        assert len(emitted) == 1
        assert emitted[0][0] == USER_A
        assert len(emitted[0][1]) > 0

    def test_brief_pause_does_not_trigger(self):
        from sidequest.discord.audio_buffer import AudioBuffer

        emitted = []
        buf = AudioBuffer(
            silence_duration_ms=500,
            on_utterance=lambda uid, data: emitted.append((uid, data)),
        )
        # Speak, brief silence, speak again
        buf.add_audio(USER_A, make_loud_pcm(200))
        buf.add_audio(USER_A, make_silent_pcm(100))  # < 500ms
        buf.add_audio(USER_A, make_loud_pcm(200))

        assert len(emitted) == 0


# ---------------------------------------------------------------------------
# AC3: Group debounce
# ---------------------------------------------------------------------------


class TestGroupDebounce:
    """AC3: Group debounce batches pending utterances."""

    @pytest.mark.asyncio
    async def test_debounce_emits_batch(self):
        from sidequest.discord.audio_buffer import AudioBuffer

        batches = []
        buf = AudioBuffer(
            silence_duration_ms=100,
            debounce_window_ms=200,
            on_utterance=lambda uid, data: None,  # individual utterances
            on_batch=lambda batch: batches.append(batch),
        )
        # Both users speak then go silent
        buf.add_audio(USER_A, make_loud_pcm(200))
        buf.add_audio(USER_A, make_silent_pcm(150))
        buf.add_audio(USER_B, make_loud_pcm(200))
        buf.add_audio(USER_B, make_silent_pcm(150))

        # Wait for debounce
        await asyncio.sleep(0.3)
        buf.check_debounce()

        assert len(batches) >= 1

    def test_pending_utterances_tracked(self):
        from sidequest.discord.audio_buffer import AudioBuffer

        buf = AudioBuffer(
            silence_duration_ms=100,
            debounce_window_ms=5000,  # long debounce so it doesn't fire
        )
        buf.add_audio(USER_A, make_loud_pcm(200))
        buf.add_audio(USER_A, make_silent_pcm(150))

        assert len(buf.pending_utterances) >= 1


# ---------------------------------------------------------------------------
# AC4: Speaking during debounce resets timer
# ---------------------------------------------------------------------------


class TestDebounceReset:
    """AC4: If a user resumes speaking during debounce, timer resets."""

    def test_speaking_resets_debounce(self):
        from sidequest.discord.audio_buffer import AudioBuffer

        batches = []
        buf = AudioBuffer(
            silence_duration_ms=100,
            debounce_window_ms=200,
            on_batch=lambda batch: batches.append(batch),
        )
        # User A speaks and goes silent
        buf.add_audio(USER_A, make_loud_pcm(200))
        buf.add_audio(USER_A, make_silent_pcm(150))

        # User B starts speaking (should reset debounce)
        buf.add_audio(USER_B, make_loud_pcm(200))

        # Debounce should not have fired yet because someone is speaking
        assert buf.any_user_speaking is True


# ---------------------------------------------------------------------------
# AC5: Configurable thresholds
# ---------------------------------------------------------------------------


class TestConfigurableThresholds:
    """AC5: Silence threshold, duration, and debounce are configurable."""

    def test_custom_silence_threshold(self):
        from sidequest.discord.audio_buffer import AudioBuffer

        buf = AudioBuffer(silence_threshold=100)
        assert buf._silence_threshold == 100

    def test_custom_silence_duration(self):
        from sidequest.discord.audio_buffer import AudioBuffer

        buf = AudioBuffer(silence_duration_ms=2000)
        assert buf._silence_duration_ms == 2000

    def test_custom_debounce_window(self):
        from sidequest.discord.audio_buffer import AudioBuffer

        buf = AudioBuffer(debounce_window_ms=5000)
        assert buf._debounce_window_ms == 5000

    def test_default_values(self):
        from sidequest.discord.audio_buffer import AudioBuffer

        buf = AudioBuffer()
        assert buf._silence_threshold == 500
        assert buf._silence_duration_ms == 1500
        assert buf._debounce_window_ms == 3000


# ---------------------------------------------------------------------------
# AC6: Empty utterances discarded
# ---------------------------------------------------------------------------


class TestEmptyUtteranceDiscarded:
    """AC6: Silence-only audio does not emit an utterance."""

    def test_silence_only_no_utterance(self):
        from sidequest.discord.audio_buffer import AudioBuffer

        emitted = []
        buf = AudioBuffer(
            silence_duration_ms=100,
            on_utterance=lambda uid, data: emitted.append((uid, data)),
        )
        # Only silence — no speech
        buf.add_audio(USER_A, make_silent_pcm(500))

        assert len(emitted) == 0


# ---------------------------------------------------------------------------
# AC7: State machine transitions
# ---------------------------------------------------------------------------


class TestStateMachine:
    """AC7: Per-user state: idle -> speaking -> silence -> complete."""

    def test_initial_state_idle(self):
        from sidequest.discord.audio_buffer import AudioBuffer

        buf = AudioBuffer()
        assert buf.get_user_state(USER_A) == "idle"

    def test_loud_audio_transitions_to_speaking(self):
        from sidequest.discord.audio_buffer import AudioBuffer

        buf = AudioBuffer()
        buf.add_audio(USER_A, make_loud_pcm(100))
        assert buf.get_user_state(USER_A) == "speaking"

    def test_silence_after_speaking_transitions_to_complete(self):
        from sidequest.discord.audio_buffer import AudioBuffer

        buf = AudioBuffer(silence_duration_ms=100)
        buf.add_audio(USER_A, make_loud_pcm(200))
        buf.add_audio(USER_A, make_silent_pcm(150))
        assert buf.get_user_state(USER_A) == "idle"  # Reset after emit

    def test_any_user_speaking_property(self):
        from sidequest.discord.audio_buffer import AudioBuffer

        buf = AudioBuffer()
        assert buf.any_user_speaking is False
        buf.add_audio(USER_A, make_loud_pcm(100))
        assert buf.any_user_speaking is True

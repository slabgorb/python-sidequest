"""Tests for ThinkingSounds — audio filler during LLM processing.

Story 33-8: Thinking sounds

Acceptance criteria covered:
  - AC1: warm_up() pre-synthesizes at least 5 phrases
  - AC2: play_random() plays via voice adapter
  - AC3: No consecutive repeats
  - AC4: Uses narrator's voice preset
  - AC5: play_random() is non-blocking (fire-and-forget)
  - AC6: Pool generation, random selection, no-repeat logic
"""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest

from sidequest.discord.thinking_sounds import DEFAULT_PHRASES, ThinkingSounds
from sidequest.voice.protocol import AudioSegment, VoicePreset


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_segment(text: str = "hmm") -> AudioSegment:
    """Create a minimal AudioSegment for testing."""
    return AudioSegment(
        data=b"\x00" * 100,
        sample_rate=22050,
        channels=1,
    )


@pytest.fixture
def mock_engine():
    engine = MagicMock()
    engine.synthesize = AsyncMock(side_effect=lambda text, preset: _make_segment(text))
    return engine


@pytest.fixture
def mock_adapter():
    adapter = MagicMock()
    adapter.stream_voice = AsyncMock()
    return adapter


@pytest.fixture
def narrator_preset():
    return VoicePreset(name="narrator", pitch=1.0, rate=1.0)


@pytest.fixture
def thinking(mock_engine, mock_adapter, narrator_preset):
    return ThinkingSounds(
        synthesis_engine=mock_engine,
        voice_adapter=mock_adapter,
        voice_preset=narrator_preset,
    )


# ---------------------------------------------------------------------------
# AC1: warm_up() pre-synthesizes at least 5 phrases
# ---------------------------------------------------------------------------


class TestWarmUp:
    """AC1: Pre-synthesis of thinking phrases."""

    @pytest.mark.asyncio
    async def test_warm_up_creates_pool(self, thinking, mock_engine):
        await thinking.warm_up()
        assert thinking.pool_size >= 5
        assert thinking.is_warmed_up

    @pytest.mark.asyncio
    async def test_warm_up_calls_synthesize_for_each_phrase(self, thinking, mock_engine):
        await thinking.warm_up()
        assert mock_engine.synthesize.await_count == len(DEFAULT_PHRASES)

    @pytest.mark.asyncio
    async def test_warm_up_tolerates_synthesis_failure(self, mock_adapter, narrator_preset):
        engine = MagicMock()
        call_count = 0

        async def _synth(text, preset):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise RuntimeError("synthesis error")
            return _make_segment(text)

        engine.synthesize = _synth
        ts = ThinkingSounds(
            synthesis_engine=engine,
            voice_adapter=mock_adapter,
            voice_preset=narrator_preset,
        )
        await ts.warm_up()
        # One failed, rest succeeded
        assert ts.pool_size == len(DEFAULT_PHRASES) - 1


# ---------------------------------------------------------------------------
# AC2: play_random() plays via voice adapter
# ---------------------------------------------------------------------------


class TestPlayRandom:
    """AC2: Plays a randomly selected sound via the adapter."""

    @pytest.mark.asyncio
    async def test_play_random_calls_adapter(self, thinking, mock_adapter):
        await thinking.warm_up()
        await thinking.play_random()
        # Give the fire-and-forget task time to run
        await asyncio.sleep(0.05)
        mock_adapter.stream_voice.assert_awaited()


# ---------------------------------------------------------------------------
# AC3: No consecutive repeats
# ---------------------------------------------------------------------------


class TestNoConsecutiveRepeat:
    """AC3: Consecutive calls don't repeat the same sound."""

    @pytest.mark.asyncio
    async def test_no_back_to_back_repeat(self, thinking):
        await thinking.warm_up()
        indices = []
        original_pick = thinking._pick_index

        for _ in range(20):
            idx = thinking._pick_index()
            thinking._last_index = idx
            indices.append(idx)

        # Check no consecutive duplicates
        for i in range(1, len(indices)):
            assert indices[i] != indices[i - 1], (
                f"Consecutive repeat at position {i}: {indices[i]}"
            )

    def test_single_item_pool_returns_zero(self):
        ts = ThinkingSounds(
            synthesis_engine=MagicMock(),
            voice_adapter=MagicMock(),
            phrases=["Hmm..."],
        )
        ts._pool = [_make_segment()]
        assert ts._pick_index() == 0


# ---------------------------------------------------------------------------
# AC4: Uses narrator's voice preset
# ---------------------------------------------------------------------------


class TestNarratorVoice:
    """AC4: Synthesis uses the narrator's preset."""

    @pytest.mark.asyncio
    async def test_synthesize_called_with_narrator_preset(
        self, thinking, mock_engine, narrator_preset
    ):
        await thinking.warm_up()
        for call in mock_engine.synthesize.call_args_list:
            _, kwargs = call
            # positional args: (text, preset)
            assert call[0][1] == narrator_preset


# ---------------------------------------------------------------------------
# AC5: play_random() is non-blocking
# ---------------------------------------------------------------------------


class TestNonBlocking:
    """AC5: play_random() fires and returns immediately."""

    @pytest.mark.asyncio
    async def test_play_random_returns_immediately(self, thinking):
        await thinking.warm_up()
        # Should return without waiting for playback
        await thinking.play_random()
        # If we get here without hanging, it's non-blocking


# ---------------------------------------------------------------------------
# Additional: shutdown and edge cases
# ---------------------------------------------------------------------------


class TestLifecycle:
    """Lifecycle management."""

    @pytest.mark.asyncio
    async def test_shutdown_clears_pool(self, thinking):
        await thinking.warm_up()
        assert thinking.pool_size > 0
        await thinking.shutdown()
        assert thinking.pool_size == 0
        assert not thinking.is_warmed_up

    @pytest.mark.asyncio
    async def test_play_empty_pool_is_noop(self, thinking):
        # Not warmed up - should not raise
        await thinking.play_random()

    @pytest.mark.asyncio
    async def test_custom_phrases(self, mock_engine, mock_adapter, narrator_preset):
        phrases = ["Hmm...", "Well..."]
        ts = ThinkingSounds(
            synthesis_engine=mock_engine,
            voice_adapter=mock_adapter,
            voice_preset=narrator_preset,
            phrases=phrases,
        )
        await ts.warm_up()
        assert ts.pool_size == 2

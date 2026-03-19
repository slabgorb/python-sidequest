"""Tests for DiscordVoiceAdapter — AudioBackend impl for Discord voice channel.

Story 13-1: DiscordVoiceAdapter — AudioBackend impl that streams to voice channel
RED phase — all tests should FAIL until implementation exists.

Acceptance criteria covered:
  - AudioBackend protocol compliance (name, play, warm_up, shutdown, supports_lane)
  - Voice channel connect/disconnect lifecycle
  - AudioSegment streaming via stream_voice
  - Ducking control (set_ducking)
  - FFmpeg Opus encoding pipeline (PCM → 48kHz stereo → Opus)
  - Resource cleanup on shutdown

Python lang-review rules enforced:
  #1: No silent exception swallowing
  #3: Type annotations at boundaries
  #7: Resource leaks (FFmpeg subprocess, voice client)
  #9: Async/await correctness (no blocking in async)
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import AsyncIterator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.audio.models import AudioCue, AudioLane, AudioResult, MoodCategory
from sidequest.audio.protocol import AudioBackend
from sidequest.voice.protocol import AudioSegment


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def mock_voice_channel():
    """A mock nextcord VoiceChannel."""
    channel = MagicMock()
    channel.name = "General"
    channel.id = 123456
    channel.guild = MagicMock()
    channel.guild.id = 789012
    return channel


@pytest.fixture
def mock_voice_client():
    """A mock nextcord VoiceClient."""
    vc = AsyncMock()
    vc.is_connected.return_value = True
    vc.disconnect = AsyncMock()
    vc.play = MagicMock()
    vc.stop = MagicMock()
    vc.is_playing.return_value = False
    return vc


@pytest.fixture
def adapter():
    """Create a DiscordVoiceAdapter instance."""
    from sidequest.discord.voice_adapter import DiscordVoiceAdapter

    return DiscordVoiceAdapter()


@pytest.fixture
def music_cue():
    """A music AudioCue for testing."""
    return AudioCue(
        lane=AudioLane.MUSIC,
        mood=MoodCategory.EXPLORATION,
        intensity=0.5,
    )


@pytest.fixture
def sfx_cue():
    """An SFX AudioCue for testing."""
    return AudioCue(
        lane=AudioLane.SFX,
        sfx_id="sword_clash",
    )


@pytest.fixture
def sample_segment():
    """A minimal PCM audio segment for testing."""
    # 0.1 seconds of silence at 22050Hz, mono, 16-bit
    num_samples = 2205
    data = b"\x00\x00" * num_samples
    return AudioSegment(
        data=data,
        sample_rate=22050,
        channels=1,
        format="pcm_s16le",
    )


@pytest.fixture
def stereo_segment():
    """A stereo PCM audio segment at 48kHz."""
    # 0.1 seconds of silence at 48000Hz, stereo, 16-bit
    num_samples = 4800
    data = b"\x00\x00" * num_samples * 2  # stereo = 2 channels
    return AudioSegment(
        data=data,
        sample_rate=48000,
        channels=2,
        format="pcm_s16le",
    )


async def _segment_iterator(
    segments: list[AudioSegment],
) -> AsyncIterator[AudioSegment]:
    """Helper to create an async iterator from a list of segments."""
    for seg in segments:
        yield seg


# ---------------------------------------------------------------------------
# AudioBackend ABC compliance
# ---------------------------------------------------------------------------


class TestAudioBackendCompliance:
    """DiscordVoiceAdapter must implement AudioBackend."""

    def test_is_subclass_of_audio_backend(self, adapter):
        assert isinstance(adapter, AudioBackend)

    def test_name_property_returns_discord_voice(self, adapter):
        assert adapter.name == "discord_voice"

    def test_supports_music_lane(self, adapter):
        assert adapter.supports_lane(AudioLane.MUSIC) is True

    def test_supports_sfx_lane(self, adapter):
        assert adapter.supports_lane(AudioLane.SFX) is True

    @pytest.mark.asyncio
    async def test_play_returns_audio_result(self, adapter, music_cue):
        """play() must return an AudioResult even without a voice connection."""
        result = await adapter.play(music_cue)
        assert isinstance(result, AudioResult)
        assert result.lane == AudioLane.MUSIC
        assert result.cue == music_cue
        assert result.source == "discord_voice"

    @pytest.mark.asyncio
    async def test_warm_up_is_callable(self, adapter):
        """warm_up() must be awaitable and not raise."""
        await adapter.warm_up()

    @pytest.mark.asyncio
    async def test_shutdown_is_callable(self, adapter):
        """shutdown() must be awaitable and not raise."""
        await adapter.shutdown()


# ---------------------------------------------------------------------------
# Connection lifecycle
# ---------------------------------------------------------------------------


class TestConnectionLifecycle:
    """Voice channel connect/disconnect behavior."""

    @pytest.mark.asyncio
    async def test_connect_joins_voice_channel(
        self, adapter, mock_voice_channel, mock_voice_client
    ):
        """connect() must join the given voice channel."""
        with patch.object(
            mock_voice_channel, "connect", new_callable=AsyncMock, return_value=mock_voice_client
        ):
            await adapter.connect(mock_voice_channel)
            mock_voice_channel.connect.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_is_connected_after_connect(
        self, adapter, mock_voice_channel, mock_voice_client
    ):
        """Adapter reports connected after successful connect()."""
        with patch.object(
            mock_voice_channel, "connect", new_callable=AsyncMock, return_value=mock_voice_client
        ):
            await adapter.connect(mock_voice_channel)
            assert adapter.is_connected is True

    @pytest.mark.asyncio
    async def test_not_connected_initially(self, adapter):
        """Adapter is not connected before connect() is called."""
        assert adapter.is_connected is False

    @pytest.mark.asyncio
    async def test_disconnect_leaves_voice_channel(
        self, adapter, mock_voice_channel, mock_voice_client
    ):
        """disconnect() must leave the voice channel."""
        with patch.object(
            mock_voice_channel, "connect", new_callable=AsyncMock, return_value=mock_voice_client
        ):
            await adapter.connect(mock_voice_channel)
            await adapter.disconnect()
            mock_voice_client.disconnect.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_not_connected_after_disconnect(
        self, adapter, mock_voice_channel, mock_voice_client
    ):
        """Adapter reports not connected after disconnect()."""
        with patch.object(
            mock_voice_channel, "connect", new_callable=AsyncMock, return_value=mock_voice_client
        ):
            await adapter.connect(mock_voice_channel)
            await adapter.disconnect()
            assert adapter.is_connected is False

    @pytest.mark.asyncio
    async def test_disconnect_when_not_connected_is_safe(self, adapter):
        """disconnect() on an unconnected adapter must not raise."""
        await adapter.disconnect()

    @pytest.mark.asyncio
    async def test_connect_failure_propagates(self, adapter, mock_voice_channel):
        """If voice channel connect fails, the error propagates."""
        with patch.object(
            mock_voice_channel,
            "connect",
            new_callable=AsyncMock,
            side_effect=ConnectionError("Cannot join voice channel"),
        ):
            with pytest.raises(ConnectionError, match="Cannot join voice channel"):
                await adapter.connect(mock_voice_channel)


# ---------------------------------------------------------------------------
# Audio playback via play()
# ---------------------------------------------------------------------------


class TestPlayMethod:
    """play() routes AudioCues through the voice adapter pipeline."""

    @pytest.mark.asyncio
    async def test_play_music_cue_returns_result(self, adapter, music_cue):
        result = await adapter.play(music_cue)
        assert result.lane == AudioLane.MUSIC
        assert result.source == "discord_voice"

    @pytest.mark.asyncio
    async def test_play_sfx_cue_returns_result(self, adapter, sfx_cue):
        result = await adapter.play(sfx_cue)
        assert result.lane == AudioLane.SFX
        assert result.source == "discord_voice"

    @pytest.mark.asyncio
    async def test_play_result_has_duration(self, adapter, music_cue):
        """AudioResult must include a non-negative duration."""
        result = await adapter.play(music_cue)
        assert result.duration_ms >= 0

    @pytest.mark.asyncio
    async def test_play_result_has_audio_path(self, adapter, music_cue):
        """AudioResult must have an audio_path (even if virtual)."""
        result = await adapter.play(music_cue)
        assert isinstance(result.audio_path, Path)


# ---------------------------------------------------------------------------
# Voice streaming
# ---------------------------------------------------------------------------


class TestStreamVoice:
    """stream_voice() streams synthesized AudioSegments to the voice channel."""

    @pytest.mark.asyncio
    async def test_stream_voice_accepts_async_iterator(
        self, adapter, mock_voice_channel, mock_voice_client, sample_segment
    ):
        """stream_voice() must accept an AsyncIterator[AudioSegment]."""
        with patch.object(
            mock_voice_channel, "connect", new_callable=AsyncMock, return_value=mock_voice_client
        ):
            await adapter.connect(mock_voice_channel)
            segments = _segment_iterator([sample_segment])
            await adapter.stream_voice(segments)

    @pytest.mark.asyncio
    async def test_stream_voice_processes_all_segments(
        self, adapter, mock_voice_channel, mock_voice_client, sample_segment
    ):
        """stream_voice() must process every segment from the iterator."""
        with patch.object(
            mock_voice_channel, "connect", new_callable=AsyncMock, return_value=mock_voice_client
        ):
            await adapter.connect(mock_voice_channel)
            segments = [sample_segment, sample_segment, sample_segment]
            await adapter.stream_voice(_segment_iterator(segments))
            # After streaming, the adapter should have processed 3 segments
            # Exact verification depends on implementation, but no error = processed

    @pytest.mark.asyncio
    async def test_stream_voice_without_connection_raises(
        self, adapter, sample_segment
    ):
        """stream_voice() must raise if not connected to a voice channel."""
        with pytest.raises(RuntimeError, match="[Nn]ot connected"):
            await adapter.stream_voice(_segment_iterator([sample_segment]))

    @pytest.mark.asyncio
    async def test_stream_voice_empty_iterator(
        self, adapter, mock_voice_channel, mock_voice_client
    ):
        """stream_voice() with empty iterator completes without error."""
        with patch.object(
            mock_voice_channel, "connect", new_callable=AsyncMock, return_value=mock_voice_client
        ):
            await adapter.connect(mock_voice_channel)

            async def empty_iter() -> AsyncIterator[AudioSegment]:
                return
                yield  # noqa: unreachable — makes this an async generator

            await adapter.stream_voice(empty_iter())


# ---------------------------------------------------------------------------
# Ducking
# ---------------------------------------------------------------------------


class TestDucking:
    """set_ducking() controls music volume ducking."""

    def test_ducking_defaults_to_inactive(self, adapter):
        """Ducking is not active by default."""
        assert adapter.ducking_active is False

    def test_set_ducking_true(self, adapter):
        """set_ducking(True) activates ducking."""
        adapter.set_ducking(True)
        assert adapter.ducking_active is True

    def test_set_ducking_false(self, adapter):
        """set_ducking(False) deactivates ducking."""
        adapter.set_ducking(True)
        adapter.set_ducking(False)
        assert adapter.ducking_active is False

    def test_duck_level_configurable(self):
        """Duck level can be configured at construction."""
        from sidequest.discord.voice_adapter import DiscordVoiceAdapter

        adapter = DiscordVoiceAdapter(duck_level=0.2)
        assert adapter.duck_level == pytest.approx(0.2)

    def test_default_duck_level(self, adapter):
        """Default duck level is 0.3 per genre pack convention."""
        assert adapter.duck_level == pytest.approx(0.3)


# ---------------------------------------------------------------------------
# FFmpeg encoding pipeline
# ---------------------------------------------------------------------------


class TestFFmpegEncoding:
    """The adapter must encode PCM audio to Opus via FFmpeg."""

    @pytest.mark.asyncio
    async def test_encode_segment_returns_bytes(self, adapter, sample_segment):
        """Encoding a PCM segment must produce Opus bytes."""
        result = await adapter._encode_opus(sample_segment)
        assert isinstance(result, bytes)
        assert len(result) > 0

    @pytest.mark.asyncio
    async def test_encode_resamples_to_48khz(self, adapter, sample_segment):
        """Input at 22050Hz must be resampled to 48000Hz for Discord."""
        # The encode method should handle resampling internally.
        # We verify it doesn't raise for non-48kHz input.
        result = await adapter._encode_opus(sample_segment)
        assert isinstance(result, bytes)

    @pytest.mark.asyncio
    async def test_encode_handles_stereo_input(self, adapter, stereo_segment):
        """Stereo 48kHz input should encode without resampling."""
        result = await adapter._encode_opus(stereo_segment)
        assert isinstance(result, bytes)

    @pytest.mark.asyncio
    async def test_encode_empty_segment_raises(self, adapter):
        """Encoding an empty segment should raise ValueError."""
        empty = AudioSegment(data=b"", sample_rate=22050, channels=1)
        with pytest.raises(ValueError, match="[Ee]mpty"):
            await adapter._encode_opus(empty)


# ---------------------------------------------------------------------------
# Resource cleanup (lang-review #7)
# ---------------------------------------------------------------------------


class TestResourceCleanup:
    """Adapter must properly clean up FFmpeg processes and voice connections."""

    @pytest.mark.asyncio
    async def test_shutdown_disconnects_voice(
        self, adapter, mock_voice_channel, mock_voice_client
    ):
        """shutdown() must disconnect from voice if connected."""
        with patch.object(
            mock_voice_channel, "connect", new_callable=AsyncMock, return_value=mock_voice_client
        ):
            await adapter.connect(mock_voice_channel)
            await adapter.shutdown()
            assert adapter.is_connected is False

    @pytest.mark.asyncio
    async def test_shutdown_terminates_ffmpeg(self, adapter):
        """shutdown() must terminate any running FFmpeg subprocess."""
        await adapter.warm_up()
        await adapter.shutdown()
        # After shutdown, no FFmpeg processes should be lingering.
        # Implementation detail: adapter should track and kill subprocesses.

    @pytest.mark.asyncio
    async def test_double_shutdown_is_safe(self, adapter):
        """Calling shutdown() twice must not raise."""
        await adapter.shutdown()
        await adapter.shutdown()

    @pytest.mark.asyncio
    async def test_shutdown_while_streaming(
        self, adapter, mock_voice_channel, mock_voice_client, sample_segment
    ):
        """shutdown() during active streaming must clean up gracefully."""
        with patch.object(
            mock_voice_channel, "connect", new_callable=AsyncMock, return_value=mock_voice_client
        ):
            await adapter.connect(mock_voice_channel)
            # Start streaming in background
            stream_task = asyncio.create_task(
                adapter.stream_voice(_segment_iterator([sample_segment] * 100))
            )
            # Immediately shutdown
            await adapter.shutdown()
            # Stream task should complete (possibly with cancellation)
            try:
                await asyncio.wait_for(stream_task, timeout=2.0)
            except (asyncio.CancelledError, RuntimeError):
                pass  # Expected — streaming was interrupted by shutdown
            assert adapter.is_connected is False


# ---------------------------------------------------------------------------
# Async correctness (lang-review #9)
# ---------------------------------------------------------------------------


class TestAsyncCorrectness:
    """Verify no blocking calls in async methods."""

    def test_connect_is_coroutine(self, adapter):
        """connect() must be a coroutine function."""
        assert asyncio.iscoroutinefunction(adapter.connect)

    def test_disconnect_is_coroutine(self, adapter):
        """disconnect() must be a coroutine function."""
        assert asyncio.iscoroutinefunction(adapter.disconnect)

    def test_stream_voice_is_coroutine(self, adapter):
        """stream_voice() must be a coroutine function."""
        assert asyncio.iscoroutinefunction(adapter.stream_voice)

    def test_play_is_coroutine(self, adapter):
        """play() must be a coroutine function."""
        assert asyncio.iscoroutinefunction(adapter.play)

    def test_warm_up_is_coroutine(self, adapter):
        """warm_up() must be a coroutine function."""
        assert asyncio.iscoroutinefunction(adapter.warm_up)

    def test_shutdown_is_coroutine(self, adapter):
        """shutdown() must be a coroutine function."""
        assert asyncio.iscoroutinefunction(adapter.shutdown)

    def test_encode_opus_is_coroutine(self, adapter):
        """_encode_opus() must be a coroutine (uses subprocess)."""
        assert asyncio.iscoroutinefunction(adapter._encode_opus)


# ---------------------------------------------------------------------------
# Type annotation enforcement (lang-review #3)
# ---------------------------------------------------------------------------


class TestTypeAnnotations:
    """Public methods must have proper type annotations."""

    def test_play_has_return_annotation(self):
        from sidequest.discord.voice_adapter import DiscordVoiceAdapter

        hints = DiscordVoiceAdapter.play.__annotations__
        assert "return" in hints

    def test_connect_has_parameter_annotations(self):
        from sidequest.discord.voice_adapter import DiscordVoiceAdapter

        hints = DiscordVoiceAdapter.connect.__annotations__
        # Should have at least the voice_channel parameter annotated
        assert len(hints) >= 1

    def test_stream_voice_has_parameter_annotations(self):
        from sidequest.discord.voice_adapter import DiscordVoiceAdapter

        hints = DiscordVoiceAdapter.stream_voice.__annotations__
        assert len(hints) >= 1


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


class TestEdgeCases:
    """Edge cases and boundary conditions."""

    @pytest.mark.asyncio
    async def test_play_without_connection_does_not_crash(self, adapter, music_cue):
        """play() without a voice connection should still return a result."""
        result = await adapter.play(music_cue)
        assert isinstance(result, AudioResult)

    @pytest.mark.asyncio
    async def test_connect_then_connect_again(
        self, adapter, mock_voice_channel, mock_voice_client
    ):
        """Connecting when already connected should disconnect first or raise."""
        with patch.object(
            mock_voice_channel, "connect", new_callable=AsyncMock, return_value=mock_voice_client
        ):
            await adapter.connect(mock_voice_channel)
            # Second connect should either work cleanly or raise
            second_channel = MagicMock()
            second_vc = AsyncMock()
            second_vc.is_connected.return_value = True
            with patch.object(
                second_channel, "connect", new_callable=AsyncMock, return_value=second_vc
            ):
                await adapter.connect(second_channel)
                # Should have disconnected from first
                mock_voice_client.disconnect.assert_awaited()

    @pytest.mark.asyncio
    async def test_stream_large_segment(
        self, adapter, mock_voice_channel, mock_voice_client
    ):
        """Streaming a large segment (10 seconds) should not raise."""
        with patch.object(
            mock_voice_channel, "connect", new_callable=AsyncMock, return_value=mock_voice_client
        ):
            await adapter.connect(mock_voice_channel)
            # 10 seconds of audio at 48kHz stereo 16-bit = ~1.92MB
            large_data = b"\x00\x00" * 48000 * 2 * 10
            large_segment = AudioSegment(
                data=large_data, sample_rate=48000, channels=2
            )
            await adapter.stream_voice(_segment_iterator([large_segment]))

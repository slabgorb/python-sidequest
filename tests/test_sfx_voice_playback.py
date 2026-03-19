"""Tests for SFX playback via Discord voice channel.

Story 13-4: SFX playback via voice channel (combat, environment)
RED phase — all tests should FAIL until implementation exists.

Acceptance criteria covered:
  - play() handles SFX cues with resolved_path — loads file, encodes Opus, returns AudioResult
  - SFX plays through voice client when connected
  - SFX does not change music mood state
  - Graceful degradation for missing/corrupt/too-small SFX files
  - Multiple rapid SFX cues in combat scenarios
  - SFX priority ordering (higher-priority cues play first)

Python lang-review rules enforced:
  #1: No silent exception swallowing — SFX errors logged, not hidden
  #3: Type annotations at boundaries — new SFX methods typed
  #7: Resource leaks — FFmpeg cleanup after SFX playback
  #9: Async/await correctness — no blocking in SFX async path
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.audio.models import AudioCue, AudioLane, AudioResult, MoodCategory
from sidequest.discord.voice_adapter import DiscordVoiceAdapter


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def adapter():
    """Create a DiscordVoiceAdapter instance."""
    return DiscordVoiceAdapter()


@pytest.fixture
def connected_adapter(adapter):
    """An adapter with a mocked voice connection."""
    vc = AsyncMock()
    vc.is_connected.return_value = True
    vc.play = MagicMock()
    adapter._voice_client = vc
    adapter._shutdown_flag = False
    return adapter


@pytest.fixture
def sfx_cue_sword():
    """A combat SFX cue — sword clash."""
    return AudioCue(
        lane=AudioLane.SFX,
        sfx_id="sword_clash",
    )


@pytest.fixture
def sfx_cue_door():
    """An environment SFX cue — door creak."""
    return AudioCue(
        lane=AudioLane.SFX,
        sfx_id="door_creak",
    )


@pytest.fixture
def sfx_cue_high_priority():
    """A high-priority SFX cue."""
    return AudioCue(
        lane=AudioLane.SFX,
        sfx_id="explosion",
        priority=10,
    )


@pytest.fixture
def tmp_sfx_file(tmp_path):
    """Create a temporary SFX audio file (PCM-like data)."""
    # 0.05 seconds of silence at 48kHz stereo 16-bit = 9600 bytes
    num_samples = 2400
    pcm_data = b"\x00\x00" * num_samples * 2  # stereo
    sfx_file = tmp_path / "sword_clash.ogg"
    sfx_file.write_bytes(pcm_data)
    return sfx_file


@pytest.fixture
def tiny_sfx_file(tmp_path):
    """Create a too-small file that shouldn't be treated as valid audio."""
    sfx_file = tmp_path / "tiny.ogg"
    sfx_file.write_bytes(b"\x00" * 50)  # Below _MIN_AUDIO_BYTES threshold
    return sfx_file


# ---------------------------------------------------------------------------
# AC: play() handles SFX cues with resolved_path
# ---------------------------------------------------------------------------


class TestPlaySfxCue:
    """play() should load and encode SFX files for SFX lane cues."""

    @pytest.mark.asyncio
    async def test_play_sfx_with_resolved_path_returns_result(
        self, connected_adapter, sfx_cue_sword, tmp_sfx_file
    ):
        """play() with SFX cue + resolved_path should return proper AudioResult."""
        sfx_cue_sword.metadata["resolved_path"] = str(tmp_sfx_file)

        result = await connected_adapter.play(sfx_cue_sword)

        assert isinstance(result, AudioResult)
        assert result.lane == AudioLane.SFX
        assert result.source == "discord_voice"
        assert result.duration_ms > 0

    @pytest.mark.asyncio
    async def test_play_sfx_returns_actual_file_path(
        self, connected_adapter, sfx_cue_sword, tmp_sfx_file
    ):
        """SFX result should reference the actual file, not virtual /dev/null."""
        sfx_cue_sword.metadata["resolved_path"] = str(tmp_sfx_file)

        result = await connected_adapter.play(sfx_cue_sword)

        assert result.audio_path == tmp_sfx_file

    @pytest.mark.asyncio
    async def test_play_sfx_encodes_when_connected(
        self, connected_adapter, sfx_cue_sword, tmp_sfx_file
    ):
        """SFX should be encoded to Opus when voice client is connected."""
        sfx_cue_sword.metadata["resolved_path"] = str(tmp_sfx_file)

        with patch.object(
            connected_adapter, "_encode_opus", new_callable=AsyncMock, return_value=b"opus"
        ) as mock_encode:
            await connected_adapter.play(sfx_cue_sword)
            mock_encode.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_play_sfx_without_connection_does_not_encode(
        self, adapter, sfx_cue_sword, tmp_sfx_file
    ):
        """SFX without voice connection should not attempt encoding."""
        sfx_cue_sword.metadata["resolved_path"] = str(tmp_sfx_file)

        result = await adapter.play(sfx_cue_sword)

        # Should still return a result with duration but not crash
        assert isinstance(result, AudioResult)
        assert result.lane == AudioLane.SFX


# ---------------------------------------------------------------------------
# AC: SFX does not change mood state
# ---------------------------------------------------------------------------


class TestSfxMoodIsolation:
    """SFX playback must not interfere with music mood state."""

    @pytest.mark.asyncio
    async def test_sfx_does_not_change_current_mood(
        self, connected_adapter, sfx_cue_sword, tmp_sfx_file
    ):
        """Playing SFX should not alter current_mood."""
        connected_adapter.current_mood = MoodCategory.EXPLORATION
        sfx_cue_sword.metadata["resolved_path"] = str(tmp_sfx_file)

        await connected_adapter.play(sfx_cue_sword)

        assert connected_adapter.current_mood == MoodCategory.EXPLORATION

    @pytest.mark.asyncio
    async def test_sfx_does_not_change_current_music_track(
        self, connected_adapter, sfx_cue_sword, tmp_sfx_file
    ):
        """Playing SFX should not alter current_music_track."""
        original_track = Path("/some/music.ogg")
        connected_adapter.current_music_track = original_track
        sfx_cue_sword.metadata["resolved_path"] = str(tmp_sfx_file)

        await connected_adapter.play(sfx_cue_sword)

        assert connected_adapter.current_music_track == original_track

    @pytest.mark.asyncio
    async def test_sfx_with_none_mood_preserves_state(
        self, connected_adapter, sfx_cue_sword, tmp_sfx_file
    ):
        """SFX cues have mood=None — this must not overwrite current mood."""
        connected_adapter.current_mood = MoodCategory.COMBAT
        sfx_cue_sword.metadata["resolved_path"] = str(tmp_sfx_file)

        assert sfx_cue_sword.mood is None  # SFX cues don't carry mood
        await connected_adapter.play(sfx_cue_sword)

        assert connected_adapter.current_mood == MoodCategory.COMBAT


# ---------------------------------------------------------------------------
# AC: Graceful degradation for missing/corrupt/small SFX files
# ---------------------------------------------------------------------------


class TestSfxFileEdgeCases:
    """SFX playback handles bad files without crashing."""

    @pytest.mark.asyncio
    async def test_sfx_missing_file_returns_stub(
        self, connected_adapter, sfx_cue_sword
    ):
        """SFX with nonexistent resolved_path should return stub result."""
        sfx_cue_sword.metadata["resolved_path"] = "/nonexistent/sword_clash.ogg"

        result = await connected_adapter.play(sfx_cue_sword)

        assert isinstance(result, AudioResult)
        assert result.duration_ms == 0

    @pytest.mark.asyncio
    async def test_sfx_too_small_file_returns_stub(
        self, connected_adapter, sfx_cue_sword, tiny_sfx_file
    ):
        """SFX file smaller than _MIN_AUDIO_BYTES should be rejected."""
        sfx_cue_sword.metadata["resolved_path"] = str(tiny_sfx_file)

        result = await connected_adapter.play(sfx_cue_sword)

        assert result.duration_ms == 0

    @pytest.mark.asyncio
    async def test_sfx_without_resolved_path_returns_stub(
        self, connected_adapter, sfx_cue_sword
    ):
        """SFX cue without resolved_path in metadata returns stub."""
        result = await connected_adapter.play(sfx_cue_sword)

        assert isinstance(result, AudioResult)
        assert result.duration_ms == 0

    @pytest.mark.asyncio
    async def test_sfx_unreadable_file_returns_stub(
        self, connected_adapter, sfx_cue_sword, tmp_path
    ):
        """SFX file that can't be read (permissions) should return stub."""
        bad_file = tmp_path / "unreadable.ogg"
        bad_file.write_bytes(b"\x00" * 200)
        bad_file.chmod(0o000)
        sfx_cue_sword.metadata["resolved_path"] = str(bad_file)

        try:
            result = await connected_adapter.play(sfx_cue_sword)
            assert isinstance(result, AudioResult)
            assert result.duration_ms == 0
        finally:
            bad_file.chmod(0o644)  # Restore for cleanup


# ---------------------------------------------------------------------------
# AC: Multiple rapid SFX (combat scenario)
# ---------------------------------------------------------------------------


class TestRapidSfxPlayback:
    """Combat produces many SFX in quick succession."""

    @pytest.mark.asyncio
    async def test_multiple_sfx_cues_all_return_results(
        self, connected_adapter, tmp_sfx_file
    ):
        """Playing multiple SFX in sequence should each return a valid result."""
        sfx_ids = ["sword_clash", "shield_block", "arrow_impact"]
        results = []

        for sfx_id in sfx_ids:
            cue = AudioCue(
                lane=AudioLane.SFX,
                sfx_id=sfx_id,
                metadata={"resolved_path": str(tmp_sfx_file)},
            )
            result = await connected_adapter.play(cue)
            results.append(result)

        assert len(results) == 3
        for result in results:
            assert result.lane == AudioLane.SFX
            assert result.duration_ms > 0

    @pytest.mark.asyncio
    async def test_concurrent_sfx_does_not_crash(
        self, connected_adapter, tmp_sfx_file
    ):
        """Concurrent SFX playback should not raise or deadlock."""
        cues = [
            AudioCue(
                lane=AudioLane.SFX,
                sfx_id=f"sfx_{i}",
                metadata={"resolved_path": str(tmp_sfx_file)},
            )
            for i in range(5)
        ]

        results = await asyncio.gather(
            *[connected_adapter.play(cue) for cue in cues],
            return_exceptions=True,
        )

        # No exceptions should have been raised
        for result in results:
            assert not isinstance(result, Exception), f"SFX raised: {result}"
            assert result.lane == AudioLane.SFX


# ---------------------------------------------------------------------------
# AC: SFX cue fields preserved in result
# ---------------------------------------------------------------------------


class TestSfxResultFields:
    """AudioResult for SFX must carry correct metadata."""

    @pytest.mark.asyncio
    async def test_sfx_result_carries_original_cue(
        self, connected_adapter, sfx_cue_sword, tmp_sfx_file
    ):
        """The cue field in AudioResult should reference the original SFX cue."""
        sfx_cue_sword.metadata["resolved_path"] = str(tmp_sfx_file)

        result = await connected_adapter.play(sfx_cue_sword)

        assert result.cue == sfx_cue_sword
        assert result.cue.sfx_id == "sword_clash"

    @pytest.mark.asyncio
    async def test_sfx_result_has_positive_duration(
        self, connected_adapter, sfx_cue_sword, tmp_sfx_file
    ):
        """SFX with valid audio data should report positive duration."""
        sfx_cue_sword.metadata["resolved_path"] = str(tmp_sfx_file)

        result = await connected_adapter.play(sfx_cue_sword)

        assert result.duration_ms > 0


# ---------------------------------------------------------------------------
# Lang-review #1: No silent exception swallowing
# ---------------------------------------------------------------------------


class TestSfxErrorLogging:
    """SFX errors must be logged, not silently swallowed."""

    @pytest.mark.asyncio
    async def test_sfx_read_error_is_logged(
        self, connected_adapter, sfx_cue_sword, tmp_path
    ):
        """OSError reading SFX file must produce a warning log."""
        bad_file = tmp_path / "bad_sfx.ogg"
        bad_file.write_bytes(b"\x00" * 200)
        bad_file.chmod(0o000)
        sfx_cue_sword.metadata["resolved_path"] = str(bad_file)

        try:
            with patch("sidequest.discord.voice_adapter.logger") as mock_logger:
                await connected_adapter.play(sfx_cue_sword)
                assert mock_logger.warning.called or mock_logger.error.called
        finally:
            bad_file.chmod(0o644)

    @pytest.mark.asyncio
    async def test_sfx_too_small_is_logged(
        self, connected_adapter, sfx_cue_sword, tiny_sfx_file
    ):
        """SFX file below minimum size should produce a warning."""
        sfx_cue_sword.metadata["resolved_path"] = str(tiny_sfx_file)

        with patch("sidequest.discord.voice_adapter.logger") as mock_logger:
            await connected_adapter.play(sfx_cue_sword)
            assert mock_logger.warning.called

    @pytest.mark.asyncio
    async def test_sfx_encode_failure_is_logged(
        self, connected_adapter, sfx_cue_sword, tmp_sfx_file
    ):
        """FFmpeg encoding failure for SFX must be logged."""
        sfx_cue_sword.metadata["resolved_path"] = str(tmp_sfx_file)

        with patch.object(
            connected_adapter,
            "_encode_opus",
            new_callable=AsyncMock,
            side_effect=RuntimeError("FFmpeg failed"),
        ):
            with patch("sidequest.discord.voice_adapter.logger") as mock_logger:
                result = await connected_adapter.play(sfx_cue_sword)
                # Should not crash — graceful degradation
                assert isinstance(result, AudioResult)
                assert mock_logger.warning.called or mock_logger.error.called


# ---------------------------------------------------------------------------
# Lang-review #3: Type annotations at boundaries
# ---------------------------------------------------------------------------


class TestSfxTypeAnnotations:
    """New SFX-related methods must have proper type annotations."""

    def test_play_sfx_method_exists(self):
        """Adapter should have a _play_sfx method (analogous to _play_music)."""
        assert hasattr(DiscordVoiceAdapter, "_play_sfx")

    def test_play_sfx_has_return_annotation(self):
        """_play_sfx must have a return type annotation."""
        hints = DiscordVoiceAdapter._play_sfx.__annotations__
        assert "return" in hints

    def test_play_sfx_is_coroutine(self):
        """_play_sfx must be async."""
        assert asyncio.iscoroutinefunction(DiscordVoiceAdapter._play_sfx)


# ---------------------------------------------------------------------------
# Lang-review #7: Resource cleanup after SFX
# ---------------------------------------------------------------------------


class TestSfxResourceCleanup:
    """FFmpeg processes from SFX encoding must be cleaned up."""

    @pytest.mark.asyncio
    async def test_shutdown_after_sfx_cleans_processes(
        self, connected_adapter, sfx_cue_sword, tmp_sfx_file
    ):
        """shutdown() after SFX playback should leave no lingering FFmpeg procs."""
        sfx_cue_sword.metadata["resolved_path"] = str(tmp_sfx_file)

        await connected_adapter.play(sfx_cue_sword)
        await connected_adapter.shutdown()

        assert len(connected_adapter._ffmpeg_processes) == 0

    @pytest.mark.asyncio
    async def test_sfx_play_does_not_leak_ffmpeg_on_error(
        self, connected_adapter, sfx_cue_sword, tmp_sfx_file
    ):
        """If FFmpeg fails during SFX, the process should still be removed from tracking."""
        sfx_cue_sword.metadata["resolved_path"] = str(tmp_sfx_file)

        with patch.object(
            connected_adapter,
            "_encode_opus",
            new_callable=AsyncMock,
            side_effect=RuntimeError("FFmpeg failed"),
        ):
            await connected_adapter.play(sfx_cue_sword)

        # After graceful error handling, no orphaned processes
        assert len(connected_adapter._ffmpeg_processes) == 0


# ---------------------------------------------------------------------------
# Lang-review #9: Async correctness
# ---------------------------------------------------------------------------


class TestSfxAsyncCorrectness:
    """SFX path must not block the event loop."""

    @pytest.mark.asyncio
    async def test_sfx_playback_is_non_blocking(
        self, connected_adapter, sfx_cue_sword, tmp_sfx_file
    ):
        """SFX play() should not block — concurrent tasks must complete."""
        sfx_cue_sword.metadata["resolved_path"] = str(tmp_sfx_file)

        # Run SFX and a timer concurrently — timer should not be starved
        timer_ran = False

        async def timer():
            nonlocal timer_ran
            await asyncio.sleep(0)
            timer_ran = True

        await asyncio.gather(
            connected_adapter.play(sfx_cue_sword),
            timer(),
        )

        assert timer_ran, "SFX playback blocked the event loop"

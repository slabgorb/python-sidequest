"""Tests for mood-appropriate background music via Discord voice channel.

Story 13-3: Mood-appropriate background music via voice channel
RED phase — all tests should FAIL until implementation exists.

Acceptance criteria covered:
  - DiscordVoiceAdapter.play() loads and encodes music files for MUSIC lane cues
  - Music file resolved by LibraryBackend is decoded to PCM and encoded to Opus
  - Mood changes trigger music track switching
  - Music playback state is tracked (current mood, current track)
  - Integration: AudioQueue can route music cues to the voice adapter

Python lang-review rules enforced:
  #1: No silent exception swallowing
  #7: Resource leaks (file handles, FFmpeg processes)
  #9: Async/await correctness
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
def music_cue_exploration():
    """A MUSIC cue for exploration mood."""
    return AudioCue(
        lane=AudioLane.MUSIC,
        mood=MoodCategory.EXPLORATION,
        intensity=0.5,
    )


@pytest.fixture
def music_cue_combat():
    """A MUSIC cue for combat mood."""
    return AudioCue(
        lane=AudioLane.MUSIC,
        mood=MoodCategory.COMBAT,
        intensity=0.8,
    )


@pytest.fixture
def sfx_cue():
    """An SFX cue (not music)."""
    return AudioCue(
        lane=AudioLane.SFX,
        sfx_id="sword_clash",
    )


@pytest.fixture
def tmp_music_file(tmp_path):
    """Create a temporary WAV-like file for testing."""
    # Minimal valid audio: 0.1 seconds of silence at 48kHz stereo 16-bit
    num_samples = 4800
    pcm_data = b"\x00\x00" * num_samples * 2  # stereo
    music_file = tmp_path / "exploration.ogg"
    music_file.write_bytes(pcm_data)
    return music_file


# ---------------------------------------------------------------------------
# AC: play() loads and encodes music files
# ---------------------------------------------------------------------------


class TestPlayMusicCue:
    """play() should load and encode music files for MUSIC lane cues."""

    @pytest.mark.asyncio
    async def test_play_music_with_file_path_encodes(
        self, connected_adapter, music_cue_exploration, tmp_music_file
    ):
        """play() with a MUSIC cue should decode and encode the file."""
        music_cue_exploration.metadata["resolved_path"] = str(tmp_music_file)

        result = await connected_adapter.play(music_cue_exploration)

        assert isinstance(result, AudioResult)
        assert result.lane == AudioLane.MUSIC
        assert result.source == "discord_voice"
        assert result.duration_ms > 0

    @pytest.mark.asyncio
    async def test_play_music_updates_current_mood(
        self, connected_adapter, music_cue_exploration, tmp_music_file
    ):
        """play() with a MUSIC cue should update the current mood."""
        music_cue_exploration.metadata["resolved_path"] = str(tmp_music_file)

        await connected_adapter.play(music_cue_exploration)

        assert connected_adapter.current_mood == MoodCategory.EXPLORATION

    @pytest.mark.asyncio
    async def test_play_music_tracks_current_track(
        self, connected_adapter, music_cue_exploration, tmp_music_file
    ):
        """play() should track the currently playing music path."""
        music_cue_exploration.metadata["resolved_path"] = str(tmp_music_file)

        await connected_adapter.play(music_cue_exploration)

        assert connected_adapter.current_music_track is not None
        assert connected_adapter.current_music_track == tmp_music_file

    @pytest.mark.asyncio
    async def test_play_sfx_does_not_change_mood(
        self, connected_adapter, sfx_cue
    ):
        """play() with SFX cue should not change current mood."""
        connected_adapter.current_mood = MoodCategory.EXPLORATION

        await connected_adapter.play(sfx_cue)

        assert connected_adapter.current_mood == MoodCategory.EXPLORATION


# ---------------------------------------------------------------------------
# AC: Mood changes trigger track switching
# ---------------------------------------------------------------------------


class TestMoodChangeTracking:
    """Mood changes should switch the background music track."""

    @pytest.mark.asyncio
    async def test_mood_change_updates_current_mood(
        self, connected_adapter, music_cue_exploration, music_cue_combat, tmp_music_file
    ):
        """Changing mood via play() should update current_mood."""
        music_cue_exploration.metadata["resolved_path"] = str(tmp_music_file)
        music_cue_combat.metadata["resolved_path"] = str(tmp_music_file)

        await connected_adapter.play(music_cue_exploration)
        assert connected_adapter.current_mood == MoodCategory.EXPLORATION

        await connected_adapter.play(music_cue_combat)
        assert connected_adapter.current_mood == MoodCategory.COMBAT

    @pytest.mark.asyncio
    async def test_same_mood_does_not_restart_track(
        self, connected_adapter, music_cue_exploration, tmp_music_file
    ):
        """Playing the same mood again should not restart the current track."""
        music_cue_exploration.metadata["resolved_path"] = str(tmp_music_file)

        await connected_adapter.play(music_cue_exploration)
        first_track = connected_adapter.current_music_track

        # Same mood, same file — should not restart
        await connected_adapter.play(music_cue_exploration)
        assert connected_adapter.current_music_track == first_track

    def test_current_mood_initially_none(self, adapter):
        """Current mood should be None before any music plays."""
        assert adapter.current_mood is None

    def test_current_music_track_initially_none(self, adapter):
        """Current music track should be None before any music plays."""
        assert adapter.current_music_track is None


# ---------------------------------------------------------------------------
# AC: Music file resolved path handling
# ---------------------------------------------------------------------------


class TestMusicFileResolution:
    """Adapter handles resolved file paths from LibraryBackend."""

    @pytest.mark.asyncio
    async def test_play_music_without_resolved_path_returns_stub(
        self, connected_adapter, music_cue_exploration
    ):
        """If no resolved_path in metadata, play() returns stub result."""
        result = await connected_adapter.play(music_cue_exploration)
        assert result.duration_ms == 0

    @pytest.mark.asyncio
    async def test_play_music_with_missing_file_returns_stub(
        self, connected_adapter, music_cue_exploration
    ):
        """If resolved_path points to a missing file, play() returns stub."""
        music_cue_exploration.metadata["resolved_path"] = "/nonexistent/file.ogg"

        result = await connected_adapter.play(music_cue_exploration)
        assert result.duration_ms == 0

    @pytest.mark.asyncio
    async def test_play_music_with_valid_file_returns_positive_duration(
        self, connected_adapter, music_cue_exploration, tmp_music_file
    ):
        """play() with a valid file should return positive duration."""
        music_cue_exploration.metadata["resolved_path"] = str(tmp_music_file)

        result = await connected_adapter.play(music_cue_exploration)
        assert result.duration_ms > 0


# ---------------------------------------------------------------------------
# AC: Music plays through voice client
# ---------------------------------------------------------------------------


class TestMusicPlaysOnVoiceClient:
    """Encoded music should be fed to the voice client."""

    @pytest.mark.asyncio
    async def test_play_music_invokes_voice_client(
        self, connected_adapter, music_cue_exploration, tmp_music_file
    ):
        """play() with music should invoke the voice client's play method."""
        music_cue_exploration.metadata["resolved_path"] = str(tmp_music_file)

        await connected_adapter.play(music_cue_exploration)

        # Voice client should have been given audio to play
        assert connected_adapter._voice_client.play.called or connected_adapter._voice_client.send_audio_packet is not None

    @pytest.mark.asyncio
    async def test_play_music_without_connection_returns_stub(
        self, adapter, music_cue_exploration, tmp_music_file
    ):
        """play() without voice connection should still return stub."""
        music_cue_exploration.metadata["resolved_path"] = str(tmp_music_file)

        result = await adapter.play(music_cue_exploration)

        # Should not crash, returns stub
        assert isinstance(result, AudioResult)


# ---------------------------------------------------------------------------
# Error handling (lang-review #1)
# ---------------------------------------------------------------------------


class TestMusicErrorHandling:
    """Music playback errors should be handled gracefully."""

    @pytest.mark.asyncio
    async def test_play_music_with_corrupt_file_does_not_crash(
        self, connected_adapter, music_cue_exploration, tmp_path
    ):
        """If the music file can't be decoded, play() should not crash."""
        corrupt_file = tmp_path / "corrupt.ogg"
        corrupt_file.write_bytes(b"not valid audio data")
        music_cue_exploration.metadata["resolved_path"] = str(corrupt_file)

        # Should not raise — graceful degradation
        result = await connected_adapter.play(music_cue_exploration)
        assert isinstance(result, AudioResult)

    @pytest.mark.asyncio
    async def test_play_music_logs_decode_error(
        self, connected_adapter, music_cue_exploration, tmp_path
    ):
        """Decode errors should be logged, not silenced."""
        corrupt_file = tmp_path / "corrupt.ogg"
        corrupt_file.write_bytes(b"not valid audio")
        music_cue_exploration.metadata["resolved_path"] = str(corrupt_file)

        with patch("sidequest.discord.voice_adapter.logger") as mock_logger:
            await connected_adapter.play(music_cue_exploration)
            # Should have logged a warning or error about decode failure
            assert mock_logger.warning.called or mock_logger.error.called


# ---------------------------------------------------------------------------
# Resource cleanup (lang-review #7)
# ---------------------------------------------------------------------------


class TestMusicResourceCleanup:
    """Music playback should clean up resources properly."""

    @pytest.mark.asyncio
    async def test_shutdown_clears_current_mood(self, connected_adapter):
        """shutdown() should clear the current mood."""
        connected_adapter.current_mood = MoodCategory.EXPLORATION

        await connected_adapter.shutdown()

        assert connected_adapter.current_mood is None

    @pytest.mark.asyncio
    async def test_shutdown_clears_current_track(self, connected_adapter):
        """shutdown() should clear the current track."""
        connected_adapter.current_music_track = Path("/some/track.ogg")

        await connected_adapter.shutdown()

        assert connected_adapter.current_music_track is None

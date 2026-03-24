"""Tests for story 45-3: Wire AudioMixer to client for local music and SFX playback.

Client receives AUDIO_CUE messages and routes mood/SFX to AudioMixer.
"""

import logging
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_mixer():
    """Mock AudioMixer."""
    mixer = MagicMock()
    mixer.crossfade = MagicMock()
    mixer.play = MagicMock()
    return mixer


@pytest.fixture
def genre_audio_dir(tmp_path):
    """Temp directory with fake audio files."""
    audio_dir = tmp_path / "audio"
    audio_dir.mkdir()
    # Create fake audio files
    (audio_dir / "battle_drums.ogg").write_bytes(b"\x00" * 100)
    (audio_dir / "explore_theme.ogg").write_bytes(b"\x00" * 100)
    (audio_dir / "sword_clash.wav").write_bytes(b"\x00" * 100)
    return audio_dir


# ---------------------------------------------------------------------------
# AC-1: Music crossfade on mood change
# ---------------------------------------------------------------------------

class TestMusicCrossfade:
    """AUDIO_CUE with mood triggers AudioMixer.crossfade."""

    def test_crossfade_called_on_mood_change(self, mock_mixer, genre_audio_dir):
        """Mood change triggers crossfade with correct channel and duration."""
        from sidequest.client.local_audio import LocalAudioClient

        client = LocalAudioClient.__new__(LocalAudioClient)
        client._mixer = mock_mixer
        client._audio_dir = genre_audio_dir
        client._current_mood = None

        payload = {
            "mood": "combat",
            "music_track": "battle_drums.ogg",
            "sfx_triggers": [],
        }

        client.handle_audio_cue(payload)

        mock_mixer.crossfade.assert_called_once()
        call_kwargs = mock_mixer.crossfade.call_args[1]
        assert call_kwargs["channel"] == "music"
        assert call_kwargs["duration_ms"] == 3000

    def test_crossfade_path_resolves_to_local_file(self, mock_mixer, genre_audio_dir):
        """Crossfade path resolves against the local genre audio directory."""
        from sidequest.client.local_audio import LocalAudioClient

        client = LocalAudioClient.__new__(LocalAudioClient)
        client._mixer = mock_mixer
        client._audio_dir = genre_audio_dir
        client._current_mood = None

        payload = {
            "mood": "combat",
            "music_track": "battle_drums.ogg",
            "sfx_triggers": [],
        }

        client.handle_audio_cue(payload)

        call_kwargs = mock_mixer.crossfade.call_args[1]
        assert call_kwargs["path"] == genre_audio_dir / "battle_drums.ogg"


# ---------------------------------------------------------------------------
# AC-2: SFX plays on SFX trigger
# ---------------------------------------------------------------------------

class TestSfxPlayback:
    """SFX triggers call AudioMixer.play with loop=False."""

    def test_sfx_trigger_calls_play(self, mock_mixer, genre_audio_dir):
        """SFX trigger calls mixer.play with channel=sfx."""
        from sidequest.client.local_audio import LocalAudioClient

        client = LocalAudioClient.__new__(LocalAudioClient)
        client._mixer = mock_mixer
        client._audio_dir = genre_audio_dir
        client._current_mood = None

        # _resolve_audio_path does exact filename match — include extension
        payload = {
            "mood": None,
            "music_track": None,
            "sfx_triggers": ["sword_clash.wav"],
        }

        client.handle_audio_cue(payload)

        mock_mixer.play.assert_called_once()
        call_kwargs = mock_mixer.play.call_args[1]
        assert call_kwargs["channel"] == "sfx"
        assert call_kwargs["loop"] is False

    def test_sfx_path_resolves_correctly(self, mock_mixer, genre_audio_dir):
        """SFX path resolves against audio dir with exact filename."""
        from sidequest.client.local_audio import LocalAudioClient

        client = LocalAudioClient.__new__(LocalAudioClient)
        client._mixer = mock_mixer
        client._audio_dir = genre_audio_dir
        client._current_mood = None

        payload = {
            "mood": None,
            "music_track": None,
            "sfx_triggers": ["sword_clash.wav"],
        }

        client.handle_audio_cue(payload)

        call_kwargs = mock_mixer.play.call_args[1]
        assert call_kwargs["path"] == genre_audio_dir / "sword_clash.wav"


# ---------------------------------------------------------------------------
# AC-3: Null mood does not interrupt music
# ---------------------------------------------------------------------------

class TestNullMood:
    """Null mood leaves current music playing."""

    def test_null_mood_does_not_crossfade(self, mock_mixer, genre_audio_dir):
        """When mood is null, crossfade is not called."""
        from sidequest.client.local_audio import LocalAudioClient

        client = LocalAudioClient.__new__(LocalAudioClient)
        client._mixer = mock_mixer
        client._audio_dir = genre_audio_dir
        client._current_mood = "exploration"

        payload = {
            "mood": None,
            "music_track": None,
            "sfx_triggers": [],
        }

        client.handle_audio_cue(payload)

        mock_mixer.crossfade.assert_not_called()

    def test_same_mood_does_not_crossfade(self, mock_mixer, genre_audio_dir):
        """When mood is same as current, crossfade is not called."""
        from sidequest.client.local_audio import LocalAudioClient

        client = LocalAudioClient.__new__(LocalAudioClient)
        client._mixer = mock_mixer
        client._audio_dir = genre_audio_dir
        client._current_mood = "combat"

        payload = {
            "mood": "combat",
            "music_track": "battle_drums.ogg",
            "sfx_triggers": [],
        }

        client.handle_audio_cue(payload)

        mock_mixer.crossfade.assert_not_called()


# ---------------------------------------------------------------------------
# AC-4: Missing audio file skipped gracefully
# ---------------------------------------------------------------------------

class TestMissingFile:
    """Missing audio files log warning and skip."""

    def test_missing_music_file_logs_warning(self, mock_mixer, genre_audio_dir, caplog):
        """Missing music track logs warning, does not raise."""
        from sidequest.client.local_audio import LocalAudioClient

        client = LocalAudioClient.__new__(LocalAudioClient)
        client._mixer = mock_mixer
        client._audio_dir = genre_audio_dir
        client._current_mood = None

        payload = {
            "mood": "combat",
            "music_track": "nonexistent.ogg",
            "sfx_triggers": [],
        }

        with caplog.at_level(logging.WARNING):
            client.handle_audio_cue(payload)

        assert "not found" in caplog.text.lower() or "missing" in caplog.text.lower()
        mock_mixer.crossfade.assert_not_called()

    def test_missing_sfx_file_skips_gracefully(self, mock_mixer, genre_audio_dir):
        """Missing SFX file does not raise, play is not called."""
        from sidequest.client.local_audio import LocalAudioClient

        client = LocalAudioClient.__new__(LocalAudioClient)
        client._mixer = mock_mixer
        client._audio_dir = genre_audio_dir
        client._current_mood = None

        payload = {
            "mood": None,
            "music_track": None,
            "sfx_triggers": ["nonexistent_sfx"],
        }

        # Should not raise
        client.handle_audio_cue(payload)

        mock_mixer.play.assert_not_called()


# ---------------------------------------------------------------------------
# AC-5: Startup music begins on first cue
# ---------------------------------------------------------------------------

class TestStartupMusic:
    """First AUDIO_CUE with mood triggers crossfade even with nothing playing."""

    def test_first_cue_triggers_crossfade(self, mock_mixer, genre_audio_dir):
        """When _current_mood is None, first mood cue triggers crossfade."""
        from sidequest.client.local_audio import LocalAudioClient

        client = LocalAudioClient.__new__(LocalAudioClient)
        client._mixer = mock_mixer
        client._audio_dir = genre_audio_dir
        client._current_mood = None

        payload = {
            "mood": "exploration",
            "music_track": "explore_theme.ogg",
            "sfx_triggers": [],
        }

        client.handle_audio_cue(payload)

        mock_mixer.crossfade.assert_called_once()
        assert client._current_mood == "exploration"


# ---------------------------------------------------------------------------
# Integration: Client dispatch wires AUDIO_CUE
# ---------------------------------------------------------------------------

class TestClientDispatch:
    """Client app dispatches AUDIO_CUE to handle_audio_cue."""

    def test_client_dispatch_includes_audio_cue(self):
        """SidequestClientApp has _on_audio_cue handler method."""
        from sidequest.client.app import SidequestClientApp

        assert hasattr(SidequestClientApp, "_on_audio_cue"), \
            "SidequestClientApp must have _on_audio_cue handler"

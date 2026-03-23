"""Tests for story 45-5: Audio ducking design for three-stream mixing.

AudioCoordinator ducks music during TTS, pauses TTS during PTT.
"""

import asyncio
from unittest.mock import MagicMock, AsyncMock, PropertyMock

import pytest


# ---------------------------------------------------------------------------
# AC-1: TTS start ducks music
# ---------------------------------------------------------------------------

class TestTtsDucksMusic:
    """When TTS starts streaming, music volume ducks."""

    def test_audio_coordinator_importable(self):
        """AudioCoordinator is importable."""
        from sidequest.client.audio_coordinator import AudioCoordinator
        assert AudioCoordinator is not None

    def test_tts_start_sets_ducking(self):
        """TTS state → streaming triggers ducking on mixer."""
        from sidequest.client.audio_coordinator import AudioCoordinator

        mixer = MagicMock()
        adapter = MagicMock()
        adapter.tts_state = "idle"

        coord = AudioCoordinator(mixer=mixer, adapter=adapter)
        coord.on_tts_state_changed("streaming")

        assert mixer._ducked is True

    def test_ducking_applied_via_apply_volumes(self):
        """After ducking, _apply_volumes is called to take effect."""
        from sidequest.client.audio_coordinator import AudioCoordinator

        mixer = MagicMock()
        adapter = MagicMock()

        coord = AudioCoordinator(mixer=mixer, adapter=adapter)
        coord.on_tts_state_changed("streaming")

        mixer._apply_volumes.assert_called()


# ---------------------------------------------------------------------------
# AC-2: TTS end unducks music with release delay
# ---------------------------------------------------------------------------

class TestTtsEndUnducks:
    """When TTS stops, music unducks after 500ms delay."""

    @pytest.mark.asyncio
    async def test_tts_end_schedules_unduck(self):
        """TTS state → idle schedules unduck after delay."""
        from sidequest.client.audio_coordinator import AudioCoordinator

        mixer = MagicMock()
        mixer._ducked = True
        adapter = MagicMock()

        coord = AudioCoordinator(mixer=mixer, adapter=adapter)
        coord._release_delay_ms = 500

        # Simulate TTS ending
        coord.on_tts_state_changed("idle")

        # Unduck should happen after the delay
        await asyncio.sleep(0.6)
        assert mixer._ducked is False


# ---------------------------------------------------------------------------
# AC-3: PTT pauses active TTS
# ---------------------------------------------------------------------------

class TestPttPausesTts:
    """Push-to-talk key pauses TTS playback."""

    def test_ptt_down_pauses_tts_when_streaming(self):
        """PTT key down pauses adapter when TTS is streaming."""
        from sidequest.client.audio_coordinator import AudioCoordinator

        mixer = MagicMock()
        adapter = MagicMock()
        adapter.tts_state = "streaming"

        coord = AudioCoordinator(mixer=mixer, adapter=adapter)
        coord.on_ptt_down()

        adapter.pause.assert_called_once()

    def test_ptt_down_does_not_duck_music(self):
        """PTT does not additionally duck music."""
        from sidequest.client.audio_coordinator import AudioCoordinator

        mixer = MagicMock()
        mixer._ducked = False
        adapter = MagicMock()
        adapter.tts_state = "idle"

        coord = AudioCoordinator(mixer=mixer, adapter=adapter)
        coord.on_ptt_down()

        # _ducked should remain unchanged
        assert mixer._ducked is False


# ---------------------------------------------------------------------------
# AC-4: PTT release resumes TTS
# ---------------------------------------------------------------------------

class TestPttResumesTts:
    """Push-to-talk release resumes paused TTS."""

    def test_ptt_up_resumes_tts_if_paused(self):
        """PTT release resumes adapter if TTS was paused."""
        from sidequest.client.audio_coordinator import AudioCoordinator

        mixer = MagicMock()
        adapter = MagicMock()
        adapter.tts_state = "streaming"

        coord = AudioCoordinator(mixer=mixer, adapter=adapter)
        coord.on_ptt_down()  # Pause
        coord.on_ptt_up()    # Resume

        adapter.resume.assert_called_once()


# ---------------------------------------------------------------------------
# AC-5: WebRTC voice does not duck music
# ---------------------------------------------------------------------------

class TestWebrtcNoDuck:
    """WebRTC voice activity does not trigger ducking."""

    def test_coordinator_has_no_webrtc_duck_subscription(self):
        """AudioCoordinator does not duck music on voice activity events."""
        from sidequest.client.audio_coordinator import AudioCoordinator

        mixer = MagicMock()
        mixer._ducked = False
        adapter = MagicMock()

        coord = AudioCoordinator(mixer=mixer, adapter=adapter)

        # If the coordinator has a voice activity handler, it should be a no-op
        if hasattr(coord, "on_voice_activity"):
            coord.on_voice_activity(True)
            assert mixer._ducked is False


# ---------------------------------------------------------------------------
# AC-6: Design document exists
# ---------------------------------------------------------------------------

class TestDesignDocument:
    """Design document for audio ducking policy."""

    def test_design_doc_exists(self):
        """docs/audio-ducking-policy.md exists."""
        from pathlib import Path

        doc_path = Path("docs/audio-ducking-policy.md")
        assert doc_path.exists(), "Design document docs/audio-ducking-policy.md must exist"

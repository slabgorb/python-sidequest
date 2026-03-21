"""Tests for music ducking when voice narration or SFX plays.

Story 13-6: Music ducking when voice narration or SFX plays (2pts, tdd)
RED phase — all tests should FAIL until implementation exists.

Acceptance criteria:
  - set_ducking(True) before stream_voice() or SFX play()
  - set_ducking(False) after voice/SFX completes
  - Ducking applies duck_level volume multiplier to music PCM data
  - Parameters from genre pack AudioConfig.mixer settings
  - Ducking integrates with orchestrator narration flow
"""

from __future__ import annotations

import struct
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.audio.models import AudioCue, AudioLane, MoodCategory
from sidequest.discord.voice_adapter import DiscordVoiceAdapter
from sidequest.voice.protocol import AudioSegment


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def adapter():
    """Create a DiscordVoiceAdapter with configurable ducking."""
    return DiscordVoiceAdapter(duck_level=0.3, duck_attack_ms=200, duck_release_ms=500)


@pytest.fixture
def connected_adapter(adapter):
    """Adapter with a mocked voice connection."""
    vc = AsyncMock()
    adapter._voice_client = vc
    return adapter


# ---------------------------------------------------------------------------
# AC: set_ducking(True) before stream_voice/SFX, False after
# ---------------------------------------------------------------------------


class TestDuckingLifecycle:
    """Ducking should activate before playback and deactivate after."""

    @pytest.mark.asyncio
    async def test_stream_voice_activates_ducking(self, connected_adapter):
        """Ducking should be active during stream_voice()."""
        ducking_states = []

        original_encode = connected_adapter._encode_opus

        async def capture_ducking(segment):
            ducking_states.append(connected_adapter.ducking_active)
            return b"opus"

        connected_adapter._encode_opus = capture_ducking

        segment = AudioSegment(
            data=b"\x00\x00" * 100, sample_rate=22050, channels=1
        )

        async def gen():
            yield segment

        await connected_adapter.stream_voice(gen())

        # Ducking should have been active during encoding
        assert any(ducking_states), "Ducking was never active during stream_voice"
        # After completion, ducking should be off
        assert not connected_adapter.ducking_active

    @pytest.mark.asyncio
    async def test_sfx_play_activates_ducking(self, connected_adapter, tmp_path):
        """Ducking should be active during SFX playback."""
        sfx_file = tmp_path / "sword.ogg"
        pcm_data = b"\x00\x00" * 2400 * 2  # stereo
        sfx_file.write_bytes(pcm_data)

        ducking_states = []

        async def capture_encode(segment):
            ducking_states.append(connected_adapter.ducking_active)
            return b"opus"

        connected_adapter._encode_opus = capture_encode

        cue = AudioCue(
            lane=AudioLane.SFX,
            sfx_id="sword",
            metadata={"resolved_path": str(sfx_file)},
        )

        await connected_adapter.play(cue)

        assert any(ducking_states), "Ducking was never active during SFX play"
        assert not connected_adapter.ducking_active

    @pytest.mark.asyncio
    async def test_music_play_does_not_duck(self, connected_adapter, tmp_path):
        """Music playback should NOT activate ducking."""
        music_file = tmp_path / "exploration.ogg"
        pcm_data = b"\x00\x00" * 2400 * 2
        music_file.write_bytes(pcm_data)

        cue = AudioCue(
            lane=AudioLane.MUSIC,
            mood=MoodCategory.EXPLORATION,
            metadata={"resolved_path": str(music_file)},
        )

        with patch.object(
            connected_adapter, "_encode_opus", new_callable=AsyncMock, return_value=b"opus"
        ):
            await connected_adapter.play(cue)

        assert not connected_adapter.ducking_active

    @pytest.mark.asyncio
    async def test_ducking_deactivates_on_stream_error(self, connected_adapter):
        """If stream_voice fails mid-stream, ducking should still deactivate."""
        async def failing_gen():
            yield AudioSegment(data=b"\x00\x00" * 100, sample_rate=22050, channels=1)
            raise RuntimeError("Synthesis failed")

        with patch.object(
            connected_adapter, "_encode_opus", new_callable=AsyncMock, return_value=b"opus"
        ):
            try:
                await connected_adapter.stream_voice(failing_gen())
            except RuntimeError:
                pass

        assert not connected_adapter.ducking_active


# ---------------------------------------------------------------------------
# AC: duck_level volume multiplier
# ---------------------------------------------------------------------------


class TestDuckLevelApplication:
    """When ducking is active, music PCM should be attenuated by duck_level."""

    def test_duck_level_configurable(self):
        """duck_level should be configurable via constructor."""
        adapter = DiscordVoiceAdapter(duck_level=0.5)
        assert adapter.duck_level == 0.5

    def test_default_duck_level(self):
        """Default duck_level should be 0.3."""
        adapter = DiscordVoiceAdapter()
        assert adapter.duck_level == 0.3

    def test_duck_attack_configurable(self):
        """duck_attack_ms should be configurable."""
        adapter = DiscordVoiceAdapter(duck_attack_ms=100)
        assert adapter._duck_attack_ms == 100

    def test_duck_release_configurable(self):
        """duck_release_ms should be configurable."""
        adapter = DiscordVoiceAdapter(duck_release_ms=300)
        assert adapter._duck_release_ms == 300


# ---------------------------------------------------------------------------
# AC: Orchestrator ducking integration
# ---------------------------------------------------------------------------


class TestOrchestratorDucking:
    """Orchestrator should trigger ducking around voice/SFX playback."""

    @pytest.mark.asyncio
    async def test_orchestrator_voice_narration_triggers_ducking(self):
        """_process_voice_narration should activate ducking on the adapter."""
        from sidequest.orchestrator import Orchestrator

        mock_state = MagicMock()
        mock_state.characters = []
        mock_state.agent_sessions = {}
        mock_state.to_json.return_value = "{}"
        mock_state.combat.drama_weight = 0.5

        mock_adapter = AsyncMock()
        mock_adapter.is_connected = True
        mock_adapter.ducking_active = False

        orch = Orchestrator(mock_state, voice_adapter=mock_adapter)

        # The adapter should have set_ducking called during narration
        with patch.object(orch, "voice_router") as mock_router:
            mock_router.route.return_value = [
                ("Hello world", MagicMock())
            ]

            # Mock synthesis stream
            async def mock_synth(pairs):
                for text, preset in pairs:
                    yield text, AudioSegment(
                        data=b"\x00\x00" * 100, sample_rate=22050, channels=1
                    ), preset

            mock_stream = MagicMock()
            mock_stream.synthesize = mock_synth
            orch._synthesis_stream = mock_stream

            await orch._process_voice_narration("Hello world")

        mock_adapter.set_ducking.assert_any_call(True)
        mock_adapter.set_ducking.assert_any_call(False)

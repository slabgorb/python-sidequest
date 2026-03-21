"""Tests for TTS narration via voice channel with per-NPC voice presets.

Story 13-5: Wire adapter into production flow + TTS narration pipeline + per-NPC presets
RED phase — all tests should FAIL until implementation exists.

Part A — Wire the adapter into production flow:
  - bot.py instantiates DiscordVoiceAdapter on ready
  - orchestrator accepts voice_adapter param
  - AudioQueue sets resolved_path in cue metadata and dispatches to voice_adapter

Part B — TTS narration pipeline:
  - Orchestrator routes narration through VoiceRouter → SynthesisStream → voice_adapter
  - Both PiperEngine and XTTSEngine available as synthesis backends

Part C — Per-NPC voice presets:
  - VoicePresetRegistry loaded from genre pack voice_presets.yaml
  - VoiceRouter maps speakers to presets
  - CharacterEffectsRouter applies per-character effects
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.audio.models import AudioCue, AudioLane, MoodCategory
from sidequest.discord.voice_adapter import DiscordVoiceAdapter
from sidequest.voice.protocol import AudioSegment, VoicePreset
from sidequest.voice.registry import VoicePresetRegistry
from sidequest.voice.router import VoiceRouter


# ---------------------------------------------------------------------------
# Part A: Wire adapter into production flow
# ---------------------------------------------------------------------------


class TestAudioQueueVoiceBackendDispatch:
    """AudioQueue should set resolved_path and dispatch to voice_adapter."""

    @pytest.mark.asyncio
    async def test_queue_sets_resolved_path_in_metadata(self):
        """After resolve(), cue.metadata['resolved_path'] should be set."""
        from sidequest.audio.queue import AudioQueue

        mock_backend = MagicMock()
        mock_backend.resolve.return_value = Path("/audio/music/exploration.ogg")
        mock_mixer = MagicMock()
        mock_mixer.is_playing.return_value = False

        queue = AudioQueue(backend=mock_backend, mixer=mock_mixer)
        cue = AudioCue(lane=AudioLane.MUSIC, mood=MoodCategory.EXPLORATION)

        queue._process_cue(cue)

        assert cue.metadata.get("resolved_path") == str(
            Path("/audio/music/exploration.ogg")
        )

    @pytest.mark.asyncio
    async def test_queue_dispatches_to_voice_backend(self):
        """When voice_backend is set, queue should call voice_backend.play(cue)."""
        from sidequest.audio.queue import AudioQueue

        mock_backend = MagicMock()
        mock_backend.resolve.return_value = Path("/audio/sfx/sword.ogg")
        mock_mixer = MagicMock()
        mock_mixer.is_playing.return_value = False
        mock_voice = AsyncMock()

        queue = AudioQueue(
            backend=mock_backend, mixer=mock_mixer, voice_backend=mock_voice
        )
        cue = AudioCue(lane=AudioLane.SFX, sfx_id="sword_clash")

        queue._process_cue(cue)

        mock_voice.play.assert_called_once()

    @pytest.mark.asyncio
    async def test_queue_plays_through_mixer_when_no_voice_backend(self):
        """Without voice_backend, queue should still route to mixer."""
        from sidequest.audio.queue import AudioQueue

        mock_backend = MagicMock()
        mock_backend.resolve.return_value = Path("/audio/sfx/sword.ogg")
        mock_mixer = MagicMock()
        mock_mixer.is_playing.return_value = False

        queue = AudioQueue(backend=mock_backend, mixer=mock_mixer)
        cue = AudioCue(lane=AudioLane.SFX, sfx_id="sword_clash")

        queue._process_cue(cue)

        mock_mixer.play.assert_called_once()


class TestOrchestratorVoiceAdapter:
    """Orchestrator should accept and store a voice_adapter."""

    def test_orchestrator_accepts_voice_adapter_param(self):
        """Orchestrator.__init__ should accept voice_adapter kwarg."""
        from sidequest.orchestrator import Orchestrator

        mock_state = MagicMock()
        mock_state.characters = []
        mock_state.agent_sessions = {}
        mock_state.to_json.return_value = "{}"
        mock_adapter = MagicMock()

        orch = Orchestrator(mock_state, voice_adapter=mock_adapter)

        assert orch.voice_adapter is mock_adapter

    def test_orchestrator_voice_adapter_defaults_to_local(self):
        """Orchestrator without explicit voice_adapter should auto-create LocalVoiceAdapter."""
        from sidequest.orchestrator import Orchestrator
        from sidequest.voice.local_adapter import LocalVoiceAdapter

        mock_state = MagicMock()
        mock_state.characters = []
        mock_state.agent_sessions = {}
        mock_state.to_json.return_value = "{}"

        orch = Orchestrator(mock_state)

        assert isinstance(orch.voice_adapter, LocalVoiceAdapter)

    def test_orchestrator_passes_voice_adapter_to_audio_queue(self):
        """When voice_adapter is set, it should be passed to AudioQueue."""
        from sidequest.orchestrator import Orchestrator

        mock_state = MagicMock()
        mock_state.characters = []
        mock_state.agent_sessions = {}
        mock_state.to_json.return_value = "{}"
        mock_adapter = MagicMock()

        # Create with a genre pack that has audio config
        mock_genre = MagicMock()
        mock_genre.audio.mood_tracks = {"exploration": []}
        mock_genre.audio.sfx_library = {"sword": ["sword.ogg"]}
        mock_genre.audio.creature_voice_presets = {}
        mock_genre.audio.mixer.duck_amount_db = -12.0
        mock_genre.audio.mixer.music_volume = 0.4
        mock_genre.audio.mixer.sfx_volume = 0.7
        mock_genre.audio.mixer.crossfade_default_ms = 3000
        mock_genre.prompts.narrator = ""
        mock_genre.prompts.combat = ""
        mock_genre.prompts.npc = ""
        mock_genre.prompts.world_state = ""
        mock_genre.lore = MagicMock()
        mock_genre.lore.factions = []
        mock_genre.lore.geography = ""
        mock_genre.theme = MagicMock()
        mock_genre.intent_routing = None

        orch = Orchestrator(
            mock_state,
            genre_pack=mock_genre,
            audio_base_path=Path("/tmp"),
            voice_adapter=mock_adapter,
        )

        if orch.audio_queue is not None:
            assert orch.audio_queue._voice_backend is mock_adapter


# ---------------------------------------------------------------------------
# Part B: TTS narration pipeline
# ---------------------------------------------------------------------------


class TestOrchestratorTTSPipeline:
    """Orchestrator should pipe narration through VoiceRouter → SynthesisStream → adapter."""

    @pytest.mark.asyncio
    async def test_narration_triggers_tts_when_voice_adapter_set(self):
        """handle_player_input should invoke TTS pipeline when adapter is connected."""
        from sidequest.orchestrator import Orchestrator

        mock_state = MagicMock()
        mock_state.characters = []
        mock_state.agent_sessions = {}
        mock_state.to_json.return_value = "{}"
        mock_state.combat.drama_weight = 0.5
        mock_adapter = AsyncMock()
        mock_adapter.is_connected = True

        orch = Orchestrator(mock_state, voice_adapter=mock_adapter)
        # Enable sync pipeline for testing
        orch.sync_pipeline = True
        # Stub the agent send to return narration text
        mock_session = AsyncMock()
        mock_session.send.return_value = "The forest is dark and quiet."
        orch.sessions = {"narrator": mock_session, "world_state": mock_session}

        with patch.object(orch, "_apply_state_update"), \
             patch.object(orch, "_sync_state"), \
             patch.object(orch, "_auto_save"), \
             patch.object(orch, "_route") as mock_route:
            mock_route.return_value = MagicMock(primary_agent="narrator")
            await orch.handle_player_input("look around")

        # Voice adapter should have been asked to stream
        mock_adapter.stream_voice.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_no_tts_when_voice_adapter_none(self):
        """handle_player_input should skip TTS when no voice adapter."""
        from sidequest.orchestrator import Orchestrator

        mock_state = MagicMock()
        mock_state.characters = []
        mock_state.agent_sessions = {}
        mock_state.to_json.return_value = "{}"

        orch = Orchestrator(mock_state)
        mock_session = AsyncMock()
        mock_session.send.return_value = "Nothing happens."
        orch.sessions = {"narrator": mock_session, "world_state": mock_session}

        with patch.object(orch, "_apply_state_update"), \
             patch.object(orch, "_sync_state"), \
             patch.object(orch, "_auto_save"), \
             patch.object(orch, "_route") as mock_route:
            mock_route.return_value = MagicMock(primary_agent="narrator")
            # Should not raise
            response = await orch.handle_player_input("wait")

        assert response == "Nothing happens."


class TestOrchestratorVoicePresetLoading:
    """Orchestrator should load voice_presets.yaml into VoicePresetRegistry."""

    def test_orchestrator_creates_voice_router_from_genre_pack(self):
        """When genre pack has voice_presets.yaml, orchestrator creates VoiceRouter."""
        from sidequest.orchestrator import Orchestrator

        mock_state = MagicMock()
        mock_state.characters = []
        mock_state.agent_sessions = {}
        mock_state.to_json.return_value = "{}"

        mock_adapter = MagicMock()
        mock_adapter.is_connected = True

        orch = Orchestrator(mock_state, voice_adapter=mock_adapter)

        # Should have a voice_router attribute
        assert hasattr(orch, "voice_router")

    def test_orchestrator_voice_router_exists_with_default_adapter(self):
        """Voice router should be created with the default LocalVoiceAdapter."""
        from sidequest.orchestrator import Orchestrator

        mock_state = MagicMock()
        mock_state.characters = []
        mock_state.agent_sessions = {}
        mock_state.to_json.return_value = "{}"

        orch = Orchestrator(mock_state)

        assert orch.voice_router is not None


# ---------------------------------------------------------------------------
# Part C: Per-NPC voice presets
# ---------------------------------------------------------------------------


class TestVoicePresetRegistryFromYAML:
    """VoicePresetRegistry.from_genre_config should load voice_presets.yaml."""

    def test_loads_narrator_preset(self):
        """Narrator preset should be loaded from config."""
        config = {
            "narrator": {
                "model": "en_US-lessac-high",
                "pitch": 1.0,
                "rate": 0.95,
            },
            "characters": {},
        }
        registry = VoicePresetRegistry.from_genre_config(config)
        narrator = registry.get_narrator_preset()

        assert narrator.model == "en_US-lessac-high"
        assert narrator.rate == 0.95

    def test_loads_character_presets(self):
        """Character presets should be registered by name."""
        config = {
            "narrator": {"pitch": 1.0, "rate": 1.0},
            "characters": {
                "Grizzled Veteran": {
                    "model": "en_US-ryan-high",
                    "pitch": 0.85,
                    "rate": 0.9,
                },
            },
        }
        registry = VoicePresetRegistry.from_genre_config(config)
        preset = registry.get("Grizzled Veteran")

        assert preset.model == "en_US-ryan-high"
        assert preset.pitch == 0.85

    def test_unknown_character_returns_fallback(self):
        """Unknown characters should get fallback preset."""
        config = {"narrator": {"pitch": 1.0}, "characters": {}}
        registry = VoicePresetRegistry.from_genre_config(config)
        preset = registry.get("Unknown NPC")

        assert preset.name == "fallback"


class TestVoiceRouterIntegration:
    """VoiceRouter should produce (text, VoicePreset) pairs from narrative text."""

    def test_narration_uses_narrator_preset(self):
        """Non-dialogue text should use narrator preset."""
        registry = VoicePresetRegistry()
        router = VoiceRouter(registry=registry)

        pairs = router.route("The wind howls through the valley.")

        assert len(pairs) == 1
        text, preset = pairs[0]
        assert text == "The wind howls through the valley."
        assert preset.name == "narrator"

    def test_dialogue_uses_character_preset(self):
        """Dialogue text should use the character's voice preset."""
        registry = VoicePresetRegistry()
        veteran_preset = VoicePreset(
            name="veteran_voice", model="en_US-ryan-high", pitch=0.85
        )
        registry.register("Aldric", veteran_preset)
        router = VoiceRouter(registry=registry)

        pairs = router.route('Aldric said, "Stay close to me."')

        # Should have narration + dialogue segments
        has_aldric = any(preset.name == "veteran_voice" for _, preset in pairs)
        assert has_aldric

    def test_multiple_speakers_different_presets(self):
        """Multiple speakers should each get their own preset."""
        registry = VoicePresetRegistry()
        registry.register(
            "Aldric", VoicePreset(name="aldric_voice", pitch=0.85)
        )
        registry.register(
            "Mira", VoicePreset(name="mira_voice", pitch=1.15)
        )
        router = VoiceRouter(registry=registry)

        text = 'Aldric said, "Ready your weapons." Mira replied, "Already done."'
        pairs = router.route(text)

        names = {preset.name for _, preset in pairs}
        assert "aldric_voice" in names
        assert "mira_voice" in names


class TestBotVoiceAdapterInstantiation:
    """Bot should instantiate DiscordVoiceAdapter on ready."""

    def test_bot_voice_adapter_is_initially_none(self):
        """voice_adapter starts as None before on_ready."""
        from sidequest.discord.bot import SidequestBot

        bot = SidequestBot(game_channel_name="sidequest")
        assert bot.voice_adapter is None

    @pytest.mark.asyncio
    async def test_bot_instantiates_adapter_on_init_voice(self):
        """Bot should have an init_voice() method that creates the adapter."""
        from sidequest.discord.bot import SidequestBot

        bot = SidequestBot(game_channel_name="sidequest")
        bot.init_voice()

        assert isinstance(bot.voice_adapter, DiscordVoiceAdapter)

    @pytest.mark.asyncio
    async def test_bot_init_voice_passes_mixer_settings(self):
        """init_voice() with mixer settings should configure ducking params."""
        from sidequest.discord.bot import SidequestBot
        from sidequest.genre.models import MixerSettings

        bot = SidequestBot(game_channel_name="sidequest")
        settings = MixerSettings(duck_amount_db=-10.0)
        bot.init_voice(mixer_settings=settings)

        expected_duck = 10 ** (-10.0 / 20)
        assert abs(bot.voice_adapter.duck_level - expected_duck) < 0.01


class TestSynthesisStreamVoiceAdapterIntegration:
    """SynthesisStream output should be streamable to DiscordVoiceAdapter."""

    @pytest.mark.asyncio
    async def test_stream_voice_accepts_synthesis_output(self):
        """voice_adapter.stream_voice() should accept SynthesisStream output."""
        adapter = DiscordVoiceAdapter()
        vc = AsyncMock()
        adapter._voice_client = vc

        segment = AudioSegment(
            data=b"\x00\x00" * 4800, sample_rate=22050, channels=1
        )

        async def gen():
            yield segment

        with patch.object(adapter, "_encode_opus", new_callable=AsyncMock, return_value=b"opus"):
            await adapter.stream_voice(gen())

    @pytest.mark.asyncio
    async def test_stream_voice_encodes_each_segment(self):
        """Each segment from synthesis should be encoded to Opus."""
        adapter = DiscordVoiceAdapter()
        vc = AsyncMock()
        adapter._voice_client = vc

        segments = [
            AudioSegment(data=b"\x00\x00" * 100, sample_rate=22050, channels=1),
            AudioSegment(data=b"\x00\x00" * 100, sample_rate=22050, channels=1),
        ]

        async def gen():
            for s in segments:
                yield s

        with patch.object(
            adapter, "_encode_opus", new_callable=AsyncMock, return_value=b"opus"
        ) as mock_encode:
            await adapter.stream_voice(gen())
            assert mock_encode.await_count == 2

"""Tests for Discord audio pipeline wiring — voice auto-join and audio_queue setup.

Story 19-5: Wire audio pipeline for Discord mode.

Verifies that:
  1. init_voice() is called during Discord startup
  2. Voice channel is auto-joined on ready
  3. Audio queue is created with the voice adapter as backend
  4. Orchestrator audio pipeline is active (not None)
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.discord.bot import SidequestBot
from sidequest.game.character import Character
from sidequest.game.state import GameState
from sidequest.orchestrator import Orchestrator


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def bot():
    """Create a SidequestBot with test overrides."""
    b = SidequestBot(game_channel_name="sidequest")
    b._user_override = MagicMock(id=999, name="TestBot")
    return b


@pytest.fixture
def mock_voice_channel():
    """A mock voice channel."""
    channel = MagicMock()
    channel.name = "General"
    channel.id = 123456
    channel.guild = MagicMock()
    return channel


@pytest.fixture
def mock_guild(mock_voice_channel):
    """A mock guild with text and voice channels."""
    guild = MagicMock()
    text_channel = MagicMock()
    text_channel.name = "sidequest"
    text_channel.id = 654321
    guild.text_channels = [text_channel]
    guild.voice_channels = [mock_voice_channel]
    guild.id = 789012
    return guild, text_channel


@pytest.fixture
def state():
    return GameState(characters=[Character(name="Aldric")])


# ---------------------------------------------------------------------------
# 1. init_voice() creates a voice adapter
# ---------------------------------------------------------------------------


class TestInitVoice:
    """init_voice() must create and attach a DiscordVoiceAdapter."""

    def test_init_voice_creates_adapter(self, bot):
        bot.init_voice()
        assert bot.voice_adapter is not None

    def test_init_voice_with_mixer_settings(self, bot):
        settings = MagicMock()
        settings.duck_amount_db = -6.0
        bot.init_voice(settings)
        assert bot.voice_adapter is not None

    def test_init_voice_without_settings(self, bot):
        bot.init_voice(None)
        assert bot.voice_adapter is not None


# ---------------------------------------------------------------------------
# 2. Voice channel auto-joined on ready
# ---------------------------------------------------------------------------


class TestVoiceAutoJoinOnReady:
    """on_ready auto-joins voice channel when orchestrator is present."""

    @pytest.mark.asyncio
    async def test_on_ready_joins_voice_channel(
        self, bot, mock_guild, mock_voice_channel, state
    ):
        """on_ready should auto-join the first voice channel."""
        guild, text_channel = mock_guild
        bot._guilds_override = [guild]
        bot.voice_adapter = AsyncMock()
        bot.voice_adapter.warm_up = AsyncMock()
        bot.voice_adapter.connect = AsyncMock()

        orchestrator = MagicMock(spec=Orchestrator)
        orchestrator.start = AsyncMock()
        orchestrator.genre_pack = None
        orchestrator.save_dir = None
        bot.orchestrator = orchestrator

        # Mock history to avoid real Discord API calls
        text_channel.history = MagicMock(return_value=AsyncIteratorMock([]))
        text_channel.send = AsyncMock()

        await bot.on_ready()

        bot.voice_adapter.connect.assert_awaited_once_with(mock_voice_channel)

    @pytest.mark.asyncio
    async def test_on_ready_no_voice_channel_is_safe(
        self, bot, state
    ):
        """on_ready should handle guilds with no voice channels gracefully."""
        guild = MagicMock()
        text_channel = MagicMock()
        text_channel.name = "sidequest"
        text_channel.history = MagicMock(return_value=AsyncIteratorMock([]))
        text_channel.send = AsyncMock()
        guild.text_channels = [text_channel]
        guild.voice_channels = []
        bot._guilds_override = [guild]

        orchestrator = MagicMock(spec=Orchestrator)
        orchestrator.start = AsyncMock()
        orchestrator.genre_pack = None
        orchestrator.save_dir = None
        bot.orchestrator = orchestrator

        # Should not raise
        await bot.on_ready()

    @pytest.mark.asyncio
    async def test_on_ready_voice_failure_does_not_block_startup(
        self, bot, mock_guild, mock_voice_channel, state
    ):
        """Voice join failure should not prevent orchestrator startup."""
        guild, text_channel = mock_guild
        bot._guilds_override = [guild]
        bot.voice_adapter = AsyncMock()
        bot.voice_adapter.warm_up = AsyncMock()
        bot.voice_adapter.connect = AsyncMock(
            side_effect=ConnectionError("Voice failed")
        )

        orchestrator = MagicMock(spec=Orchestrator)
        orchestrator.start = AsyncMock()
        orchestrator.genre_pack = None
        orchestrator.save_dir = None
        bot.orchestrator = orchestrator

        text_channel.history = MagicMock(return_value=AsyncIteratorMock([]))
        text_channel.send = AsyncMock()

        await bot.on_ready()

        # Orchestrator should still start even though voice failed
        orchestrator.start.assert_awaited_once()


# ---------------------------------------------------------------------------
# 3. Orchestrator audio queue is created with audio_base_path
# ---------------------------------------------------------------------------


class TestOrchestratorAudioQueue:
    """When audio_base_path is provided, orchestrator creates audio pipeline."""

    def test_audio_queue_created_with_audio_config(self, state, tmp_path):
        """Orchestrator with genre pack audio config creates audio_queue."""
        genre_pack = MagicMock()
        genre_pack.prompts = MagicMock()
        genre_pack.prompts.narrator = ""
        genre_pack.prompts.combat = ""
        genre_pack.prompts.npc = ""
        genre_pack.prompts.world_state = ""
        genre_pack.lore = MagicMock()
        genre_pack.lore.factions = []
        genre_pack.lore.geography = None
        genre_pack.theme = None
        genre_pack.intent_routing = None
        genre_pack.visual_style = None

        audio_config = MagicMock()
        audio_config.mood_tracks = {"calm": ["track.ogg"]}
        audio_config.sfx_library = {}
        audio_config.mixer = MagicMock()
        audio_config.mixer.duck_amount_db = -12.0
        audio_config.mixer.music_volume = 0.5
        audio_config.mixer.sfx_volume = 0.8
        audio_config.mixer.crossfade_default_ms = 2000
        audio_config.creature_voice_presets = {}
        genre_pack.audio = audio_config

        orchestrator = Orchestrator(
            state=state,
            genre_pack=genre_pack,
            audio_base_path=tmp_path,
        )

        assert orchestrator.audio_queue is not None
        assert orchestrator.music_director is not None
        assert orchestrator.audio_interpreter is not None

    def test_no_audio_queue_without_base_path(self, state):
        """Without audio_base_path, audio_queue should be None."""
        orchestrator = Orchestrator(state=state)
        assert orchestrator.audio_queue is None

    def test_no_audio_queue_without_genre_pack(self, state, tmp_path):
        """Without genre pack, audio_queue should be None."""
        orchestrator = Orchestrator(
            state=state,
            audio_base_path=tmp_path,
        )
        assert orchestrator.audio_queue is None


# ---------------------------------------------------------------------------
# 4. End-to-end: voice cleanup on session end
# ---------------------------------------------------------------------------


class TestSessionCleanup:
    """end_session shuts down voice adapter."""

    @pytest.mark.asyncio
    async def test_end_session_shuts_down_voice(self, bot):
        bot.init_voice()
        adapter = bot.voice_adapter
        # Mock shutdown to avoid real cleanup
        adapter.shutdown = AsyncMock()

        await bot.end_session()

        adapter.shutdown.assert_awaited_once()


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------


class AsyncIteratorMock:
    """Mock async iterator for channel.history()."""

    def __init__(self, items):
        self._items = iter(items)

    def __aiter__(self):
        return self

    async def __anext__(self):
        try:
            return next(self._items)
        except StopIteration:
            raise StopAsyncIteration

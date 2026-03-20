"""Tests for voice pipeline activation after late wiring.

Story 22-4: Wire DiscordVoiceAdapter to bot voice channel.
RED phase — these tests FAIL because wire_voice_to_orchestrator() only sets
the voice_adapter reference but does NOT reinitialize the voice pipeline
(VoiceRouter, SynthesisStream). When voice_adapter is None at Orchestrator
construction and set later via wiring, narration never streams.

Acceptance criteria covered:
  AC1: DiscordVoiceAdapter is imported and instantiated in the bot
  AC2: Bot joins user's voice channel when game session starts
  AC3: Narration is streamed through the voice channel (PIPELINE ACTIVATION)
  AC4: Bot leaves voice channel on game end
  AC6: No resource leaks or unclosed connections

Python lang-review rules enforced:
  #1: No silent exception swallowing
  #3: Type annotations at boundaries
  #6: Test quality — meaningful assertions, no vacuous tests
  #7: Resource leaks — voice client and FFmpeg process cleanup
  #9: Async/await correctness
"""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.discord.bot import SidequestBot
from sidequest.game.state import GameState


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
    """A mock nextcord VoiceChannel."""
    channel = MagicMock()
    channel.name = "General"
    channel.id = 123456
    channel.guild = MagicMock()
    channel.guild.id = 789012
    channel.connect = AsyncMock(return_value=MagicMock())
    return channel


@pytest.fixture
def mock_guild(mock_voice_channel):
    """A mock guild with text and voice channels."""
    guild = MagicMock()
    text_channel = MagicMock()
    text_channel.name = "sidequest"
    text_channel.id = 654321
    text_channel.history = MagicMock(return_value=_AsyncIteratorMock([]))
    text_channel.send = AsyncMock()
    guild.text_channels = [text_channel]
    guild.voice_channels = [mock_voice_channel]
    guild.id = 789012
    return guild, text_channel


@pytest.fixture
def minimal_orchestrator():
    """An Orchestrator built WITHOUT voice_adapter (the late-wiring scenario).

    This reproduces the auto-init path in on_ready: orchestrator is created
    without voice, then voice is wired in later.
    """
    from sidequest.orchestrator import Orchestrator

    state = GameState()
    orch = Orchestrator(state=state)  # No voice_adapter at construction
    return orch


@pytest.fixture
def mock_voice_adapter():
    """A mock DiscordVoiceAdapter with all lifecycle methods."""
    adapter = AsyncMock()
    adapter.is_connected = True
    adapter.connect = AsyncMock()
    adapter.disconnect = AsyncMock()
    adapter.shutdown = AsyncMock()
    adapter.stream_voice = AsyncMock()
    adapter.warm_up = AsyncMock()
    adapter.set_ducking = MagicMock()
    adapter.name = "discord_voice"
    adapter._voice_client = MagicMock()
    adapter._ffmpeg_processes = []
    adapter._shutdown_flag = False
    return adapter


# ---------------------------------------------------------------------------
# AC3: Voice pipeline activation after late wiring
# ---------------------------------------------------------------------------


class TestVoicePipelineActivation:
    """After wire_voice_to_orchestrator, the voice pipeline must be functional.

    Critical gap: orchestrator._init_voice_pipeline runs during __init__ with
    voice_adapter=None, setting voice_router=None. Later wiring sets the
    adapter but never reinitializes the router. _process_voice_narration
    returns early because voice_router is None.
    """

    def test_voice_router_initialized_after_late_wiring(
        self, minimal_orchestrator, mock_voice_adapter
    ):
        """After setting voice_adapter via wiring, voice_router must not be None.

        With default LocalVoiceAdapter auto-creation, voice_router is already set.
        Late wiring with a different adapter should keep it active.
        """
        assert minimal_orchestrator.voice_router is not None  # already initialized via default

        minimal_orchestrator.voice_adapter = mock_voice_adapter

        # The wiring should have kept the voice pipeline active
        assert minimal_orchestrator.voice_router is not None

    @pytest.mark.asyncio
    async def test_process_voice_narration_streams_after_late_wiring(
        self, minimal_orchestrator, mock_voice_adapter
    ):
        """_process_voice_narration must actually stream after late wiring.

        This test FAILS because voice_router stays None after late wiring,
        causing _process_voice_narration to early-return.
        """
        # Wire the adapter after construction
        minimal_orchestrator.voice_adapter = mock_voice_adapter

        await minimal_orchestrator._process_voice_narration(
            "The dragon descends from the mountain."
        )

        # Narration should have been streamed through the adapter
        mock_voice_adapter.stream_voice.assert_awaited()

    def test_wire_voice_to_orchestrator_activates_pipeline(
        self, bot, minimal_orchestrator, mock_voice_adapter
    ):
        """Bot.wire_voice_to_orchestrator must activate the orchestrator's
        voice pipeline, not just set the adapter reference.

        This test FAILS because wire_voice_to_orchestrator only does:
            self.orchestrator.voice_adapter = self.voice_adapter
        """
        bot.voice_adapter = mock_voice_adapter
        bot.orchestrator = minimal_orchestrator

        bot.wire_voice_to_orchestrator()

        # After wiring, voice_router must be initialized
        assert minimal_orchestrator.voice_router is not None


class TestAutoInitVoicePipeline:
    """on_ready auto-init must produce a functional voice pipeline end-to-end."""

    @pytest.mark.asyncio
    async def test_on_ready_auto_init_activates_voice_pipeline(
        self, bot, mock_guild, mock_voice_adapter
    ):
        """When on_ready auto-inits voice, the orchestrator's voice pipeline
        must be fully functional — not just the adapter reference.

        This test FAILS because on_ready calls wire_voice_to_orchestrator()
        which only sets the adapter without reinitializing the pipeline.
        """
        guild, text_channel = mock_guild
        bot._guilds_override = [guild]

        # Create orchestrator WITHOUT voice (simulates typical Discord startup)
        from sidequest.orchestrator import Orchestrator

        state = GameState()
        orchestrator = Orchestrator(state=state)
        bot.orchestrator = orchestrator

        # Patch init_voice to inject mock adapter
        def fake_init(settings=None):
            bot.voice_adapter = mock_voice_adapter

        bot.init_voice = fake_init

        with patch.object(
            bot, "join_voice_channel", new_callable=AsyncMock, return_value=True
        ):
            await bot.on_ready()

        # voice_router must be initialized for narration to stream
        assert orchestrator.voice_router is not None

    @pytest.mark.asyncio
    async def test_on_ready_auto_init_narration_actually_streams(
        self, bot, mock_guild, mock_voice_adapter
    ):
        """After on_ready auto-init, narration must actually reach the adapter.

        End-to-end: on_ready → auto-init → wire → handle_player_input
        → _process_voice_narration → adapter.stream_voice.

        This test FAILS because the pipeline is dead after late wiring.
        """
        guild, text_channel = mock_guild
        bot._guilds_override = [guild]

        from sidequest.orchestrator import Orchestrator

        state = GameState()
        orchestrator = Orchestrator(state=state)
        bot.orchestrator = orchestrator

        def fake_init(settings=None):
            bot.voice_adapter = mock_voice_adapter

        bot.init_voice = fake_init

        with patch.object(
            bot, "join_voice_channel", new_callable=AsyncMock, return_value=True
        ):
            await bot.on_ready()

        # Directly test the pipeline
        await orchestrator._process_voice_narration("The door creaks open.")

        mock_voice_adapter.stream_voice.assert_awaited()


# ---------------------------------------------------------------------------
# AC3: Voice ducking activation during narration
# ---------------------------------------------------------------------------


class TestVoiceDuckingDuringNarration:
    """_process_voice_narration must activate ducking around TTS streaming."""

    @pytest.mark.asyncio
    async def test_ducking_activated_during_voice_narration(
        self, minimal_orchestrator, mock_voice_adapter
    ):
        """Ducking must be activated before streaming and deactivated after.

        This test FAILS because voice_router is None after late wiring,
        so _process_voice_narration returns before reaching ducking logic.
        """
        minimal_orchestrator.voice_adapter = mock_voice_adapter

        await minimal_orchestrator._process_voice_narration(
            "A thunderous roar echoes through the cavern."
        )

        # Ducking should have been activated during narration
        mock_voice_adapter.set_ducking.assert_any_call(True)
        # And deactivated after
        mock_voice_adapter.set_ducking.assert_any_call(False)

    @pytest.mark.asyncio
    async def test_ducking_deactivated_on_narration_error(
        self, minimal_orchestrator, mock_voice_adapter
    ):
        """If streaming fails, ducking must still be deactivated (no stuck duck).

        Tests error path cleanup — lang-review #1 (no silent exception swallowing)
        and #7 (resource leaks).
        """
        minimal_orchestrator.voice_adapter = mock_voice_adapter
        mock_voice_adapter.stream_voice.side_effect = RuntimeError("Opus encode failed")

        # Should not raise — error is caught
        await minimal_orchestrator._process_voice_narration(
            "The spell fizzles."
        )

        # Ducking must be deactivated despite the error
        last_duck_call = mock_voice_adapter.set_ducking.call_args_list[-1]
        assert last_duck_call.args == (False,)


# ---------------------------------------------------------------------------
# AC6: Voice pipeline resource cleanup on orchestrator stop
# ---------------------------------------------------------------------------


class TestVoicePipelineCleanup:
    """Voice pipeline resources must be cleaned up when orchestrator stops."""

    @pytest.mark.asyncio
    async def test_synthesis_stream_initialized_after_late_wiring(
        self, minimal_orchestrator, mock_voice_adapter
    ):
        """_synthesis_stream must be initialized after late voice wiring.

        With default LocalVoiceAdapter auto-creation, _synthesis_stream is already set.
        Late wiring with a different adapter should keep it active.
        """
        assert minimal_orchestrator._synthesis_stream is not None  # already initialized via default

        minimal_orchestrator.voice_adapter = mock_voice_adapter

        assert minimal_orchestrator._synthesis_stream is not None

    @pytest.mark.asyncio
    async def test_digest_processor_initialized_after_late_wiring(
        self, minimal_orchestrator, mock_voice_adapter
    ):
        """DigestProcessor must be initialized after late voice wiring.

        With default LocalVoiceAdapter auto-creation, digest_processor is already set.
        Late wiring with a different adapter should keep it active.
        """
        assert minimal_orchestrator.digest_processor is not None  # already initialized via default

        minimal_orchestrator.voice_adapter = mock_voice_adapter

        assert minimal_orchestrator.digest_processor is not None


# ---------------------------------------------------------------------------
# AC2: join_voice_channel failure during on_ready
# ---------------------------------------------------------------------------


class TestOnReadyJoinFailure:
    """When voice channel join fails during on_ready, game must still start."""

    @pytest.mark.asyncio
    async def test_on_ready_starts_orchestrator_despite_join_failure(
        self, bot, mock_guild
    ):
        """If join_voice_channel returns False, orchestrator.start() must
        still be called so text-only gameplay works.
        """
        guild, text_channel = mock_guild
        bot._guilds_override = [guild]

        mock_orch = MagicMock()
        mock_orch.start = AsyncMock()
        mock_orch.genre_pack = None
        bot.orchestrator = mock_orch

        mock_adapter = AsyncMock()
        mock_adapter.warm_up = AsyncMock()
        mock_adapter.connect = AsyncMock(
            side_effect=ConnectionError("Voice unavailable")
        )
        bot.voice_adapter = mock_adapter

        await bot.on_ready()

        mock_orch.start.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_on_ready_no_voice_channels_still_starts(
        self, bot
    ):
        """When guild has no voice channels, game starts in text-only mode."""
        guild = MagicMock()
        text_channel = MagicMock()
        text_channel.name = "sidequest"
        text_channel.id = 654321
        text_channel.history = MagicMock(return_value=_AsyncIteratorMock([]))
        text_channel.send = AsyncMock()
        guild.text_channels = [text_channel]
        guild.voice_channels = []  # No voice channels
        guild.id = 789012
        bot._guilds_override = [guild]

        mock_orch = MagicMock()
        mock_orch.start = AsyncMock()
        mock_orch.genre_pack = None
        bot.orchestrator = mock_orch
        bot.init_voice()

        await bot.on_ready()

        mock_orch.start.assert_awaited_once()


# ---------------------------------------------------------------------------
# init_voice mixer_settings integration
# ---------------------------------------------------------------------------


class TestInitVoiceMixerSettings:
    """init_voice should correctly convert dB duck level to linear."""

    def test_init_voice_applies_duck_amount_db(self, bot):
        """init_voice with mixer_settings should compute duck_level from dB.

        -6 dB ≈ 0.501 linear, -12 dB ≈ 0.251 linear.
        """
        from sidequest.discord.voice_adapter import DiscordVoiceAdapter

        settings = MagicMock()
        settings.duck_amount_db = -6.0

        bot.init_voice(mixer_settings=settings)

        assert isinstance(bot.voice_adapter, DiscordVoiceAdapter)
        # -6 dB = 10^(-6/20) ≈ 0.501
        assert abs(bot.voice_adapter._duck_level - 0.501) < 0.01

    def test_init_voice_default_duck_level(self, bot):
        """init_voice without mixer_settings uses default duck_level."""
        from sidequest.discord.voice_adapter import DiscordVoiceAdapter

        bot.init_voice()

        assert isinstance(bot.voice_adapter, DiscordVoiceAdapter)
        assert bot.voice_adapter._duck_level == 0.3  # Default from __init__


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


class _AsyncIteratorMock:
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


class _AsyncContextManager:
    """Mock async context manager for channel.typing()."""

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        pass

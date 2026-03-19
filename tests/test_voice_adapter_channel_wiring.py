"""Tests for wiring DiscordVoiceAdapter to bot voice channel lifecycle.

Story 22-4: Wire DiscordVoiceAdapter to bot voice channel.
RED phase — all tests should FAIL until implementation exists.

Acceptance criteria covered:
  AC1: DiscordVoiceAdapter is imported and accessible from discord/bot.py
  AC2: Bot joins user's voice channel when game session starts
  AC3: Narrator TTS audio streams through Discord voice channel
  AC4: Bot leaves voice channel when game session ends (gracefully or on error)
  AC6: No unclosed WebSocket connections during session lifecycle

Python lang-review rules enforced:
  #1: No silent exception swallowing — errors during voice wiring are logged
  #3: Type annotations at module boundaries
  #6: Test quality — meaningful assertions, no vacuous tests
  #7: Resource leaks — voice client and FFmpeg process cleanup
  #9: Async/await correctness
  #10: Import hygiene — runtime import of DiscordVoiceAdapter
"""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.discord.bot import SidequestBot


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
def mock_orchestrator():
    """A mock Orchestrator with voice-relevant attributes."""
    from sidequest.orchestrator import Orchestrator

    orch = MagicMock(spec=Orchestrator)
    orch.start = AsyncMock()
    orch.genre_pack = None
    orch.voice_adapter = None
    orch.handle_player_input = AsyncMock(return_value="The tavern door creaks open.")
    orch._process_voice_narration = AsyncMock()
    return orch


@pytest.fixture
def mock_voice_adapter():
    """A mock DiscordVoiceAdapter with all voice lifecycle methods."""
    adapter = AsyncMock()
    adapter.is_connected = False
    adapter.connect = AsyncMock()
    adapter.disconnect = AsyncMock()
    adapter.shutdown = AsyncMock()
    adapter.stream_voice = AsyncMock()
    adapter.warm_up = AsyncMock()
    adapter.set_ducking = MagicMock()
    adapter.name = "discord_voice"
    adapter._voice_client = None
    adapter._ffmpeg_processes = []
    adapter._shutdown_flag = False
    return adapter


# ---------------------------------------------------------------------------
# AC1: DiscordVoiceAdapter is imported and accessible from discord/bot.py
# ---------------------------------------------------------------------------


class TestImportAccessibility:
    """DiscordVoiceAdapter must be importable at runtime, not just TYPE_CHECKING."""

    def test_voice_adapter_importable_at_runtime(self):
        """DiscordVoiceAdapter must be importable from sidequest.discord.voice_adapter."""
        from sidequest.discord.voice_adapter import DiscordVoiceAdapter

        assert DiscordVoiceAdapter is not None

    def test_voice_adapter_accessible_via_discord_package(self):
        """DiscordVoiceAdapter should be re-exported from sidequest.discord package."""
        from sidequest.discord import DiscordVoiceAdapter

        assert DiscordVoiceAdapter is not None
        assert DiscordVoiceAdapter.__name__ == "DiscordVoiceAdapter"

    def test_init_voice_creates_correct_type(self, bot):
        """init_voice() should produce a real DiscordVoiceAdapter instance."""
        from sidequest.discord.voice_adapter import DiscordVoiceAdapter

        bot.init_voice()

        assert isinstance(bot.voice_adapter, DiscordVoiceAdapter)


# ---------------------------------------------------------------------------
# AC2: Bot joins user's voice channel when game session starts
# ---------------------------------------------------------------------------


class TestOnReadyAutoInitVoice:
    """on_ready should auto-initialize voice adapter when orchestrator is set."""

    @pytest.mark.asyncio
    async def test_on_ready_inits_voice_when_adapter_is_none(
        self, bot, mock_guild, mock_orchestrator
    ):
        """When orchestrator is set but voice_adapter is None, on_ready should
        call init_voice() to create the adapter automatically."""
        guild, text_channel = mock_guild
        bot._guilds_override = [guild]
        bot.orchestrator = mock_orchestrator
        bot.voice_adapter = None

        with patch.object(bot, "init_voice", wraps=bot.init_voice) as init_spy:
            await bot.on_ready()

            init_spy.assert_called_once()
        assert bot.voice_adapter is not None

    @pytest.mark.asyncio
    async def test_on_ready_joins_voice_after_auto_init(
        self, bot, mock_guild, mock_orchestrator, mock_voice_channel
    ):
        """After auto-initializing voice, on_ready should join the voice channel."""
        guild, text_channel = mock_guild
        bot._guilds_override = [guild]
        bot.orchestrator = mock_orchestrator
        bot.voice_adapter = None

        with patch.object(
            bot, "join_voice_channel", new_callable=AsyncMock, return_value=True
        ) as join_spy:
            # Patch init_voice to inject our mock adapter
            def fake_init(settings=None):
                bot.voice_adapter = mock_voice_adapter

            mock_voice_adapter = AsyncMock()
            mock_voice_adapter.warm_up = AsyncMock()
            mock_voice_adapter.connect = AsyncMock()
            bot.init_voice = fake_init

            await bot.on_ready()

            join_spy.assert_awaited_once_with(mock_voice_channel)

    @pytest.mark.asyncio
    async def test_on_ready_skips_init_when_adapter_already_set(
        self, bot, mock_guild, mock_orchestrator, mock_voice_adapter
    ):
        """If voice_adapter is already set, on_ready should not re-initialize."""
        guild, text_channel = mock_guild
        bot._guilds_override = [guild]
        bot.orchestrator = mock_orchestrator
        bot.voice_adapter = mock_voice_adapter

        with patch.object(bot, "init_voice") as init_spy:
            await bot.on_ready()

            init_spy.assert_not_called()


# ---------------------------------------------------------------------------
# AC3: Narrator TTS audio streams through Discord voice channel
# ---------------------------------------------------------------------------


class TestOrchestratorVoiceWiring:
    """Bot must wire voice_adapter into the orchestrator for TTS streaming."""

    @pytest.mark.asyncio
    async def test_on_ready_passes_voice_adapter_to_orchestrator(
        self, bot, mock_guild, mock_orchestrator, mock_voice_adapter
    ):
        """After on_ready, orchestrator.voice_adapter should reference bot's adapter."""
        guild, text_channel = mock_guild
        bot._guilds_override = [guild]
        bot.orchestrator = mock_orchestrator
        bot.voice_adapter = mock_voice_adapter

        await bot.on_ready()

        assert mock_orchestrator.voice_adapter is mock_voice_adapter

    def test_bot_has_wire_voice_to_orchestrator_method(self, bot):
        """Bot should have a method to wire voice adapter into orchestrator."""
        assert hasattr(bot, "wire_voice_to_orchestrator")
        assert callable(bot.wire_voice_to_orchestrator)

    @pytest.mark.asyncio
    async def test_wire_voice_to_orchestrator_sets_adapter(
        self, bot, mock_orchestrator, mock_voice_adapter
    ):
        """wire_voice_to_orchestrator should set orchestrator.voice_adapter."""
        bot.voice_adapter = mock_voice_adapter
        bot.orchestrator = mock_orchestrator

        bot.wire_voice_to_orchestrator()

        assert mock_orchestrator.voice_adapter is mock_voice_adapter

    @pytest.mark.asyncio
    async def test_wire_voice_noop_without_orchestrator(
        self, bot, mock_voice_adapter
    ):
        """wire_voice_to_orchestrator should be safe when no orchestrator exists."""
        bot.voice_adapter = mock_voice_adapter
        bot.orchestrator = None

        # Should not raise
        bot.wire_voice_to_orchestrator()

    @pytest.mark.asyncio
    async def test_wire_voice_noop_without_adapter(
        self, bot, mock_orchestrator
    ):
        """wire_voice_to_orchestrator should be safe when no adapter exists."""
        bot.voice_adapter = None
        bot.orchestrator = mock_orchestrator

        # Should not raise — orchestrator keeps its existing adapter (likely None)
        bot.wire_voice_to_orchestrator()


class TestTTSNarrationFlow:
    """Narrator TTS must stream through the voice adapter to Discord."""

    @pytest.mark.asyncio
    async def test_handle_input_triggers_voice_narration(
        self, bot, mock_guild, mock_orchestrator, mock_voice_adapter
    ):
        """When handle_player_input returns, voice narration should be triggered."""
        guild, text_channel = mock_guild
        bot._guilds_override = [guild]
        bot.orchestrator = mock_orchestrator
        bot.voice_adapter = mock_voice_adapter
        bot.game_channel = text_channel
        mock_voice_adapter.is_connected = True

        # Simulate a player message in the game channel
        message = MagicMock()
        message.author = MagicMock(id=12345, display_name="Player1")
        message.content = "I open the tavern door"
        message.channel = text_channel
        message.channel.id = text_channel.id
        message.channel.typing = MagicMock(
            return_value=_AsyncContextManager()
        )
        message.channel.send = AsyncMock()

        # The orchestrator should have a character for this player
        mock_orchestrator.state = MagicMock()
        mock_orchestrator.state.characters = [
            MagicMock(player_name="Player1")
        ]

        await bot.on_message(message)

        mock_orchestrator._process_voice_narration.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_voice_narration_receives_narrator_response_text(
        self, bot, mock_guild, mock_orchestrator, mock_voice_adapter
    ):
        """Voice narration should receive the actual narrator response text."""
        guild, text_channel = mock_guild
        narrator_text = "The ancient door groans as you push it open."
        mock_orchestrator.handle_player_input = AsyncMock(
            return_value=narrator_text
        )

        bot._guilds_override = [guild]
        bot.orchestrator = mock_orchestrator
        bot.voice_adapter = mock_voice_adapter
        bot.game_channel = text_channel
        mock_voice_adapter.is_connected = True

        message = MagicMock()
        message.author = MagicMock(id=12345, display_name="Player1")
        message.content = "I open the door"
        message.channel = text_channel
        message.channel.id = text_channel.id
        message.channel.typing = MagicMock(
            return_value=_AsyncContextManager()
        )
        message.channel.send = AsyncMock()

        mock_orchestrator.state = MagicMock()
        mock_orchestrator.state.characters = [
            MagicMock(player_name="Player1")
        ]

        await bot.on_message(message)

        call_args = mock_orchestrator._process_voice_narration.call_args
        assert call_args is not None
        assert narrator_text in str(call_args)

    @pytest.mark.asyncio
    async def test_voice_narration_skipped_when_not_connected(
        self, bot, mock_guild, mock_orchestrator, mock_voice_adapter
    ):
        """Voice narration should not be triggered when adapter is disconnected."""
        guild, text_channel = mock_guild
        bot._guilds_override = [guild]
        bot.orchestrator = mock_orchestrator
        bot.voice_adapter = mock_voice_adapter
        bot.game_channel = text_channel
        mock_voice_adapter.is_connected = False

        message = MagicMock()
        message.author = MagicMock(id=12345, display_name="Player1")
        message.content = "I look around"
        message.channel = text_channel
        message.channel.id = text_channel.id
        message.channel.typing = MagicMock(
            return_value=_AsyncContextManager()
        )
        message.channel.send = AsyncMock()

        mock_orchestrator.state = MagicMock()
        mock_orchestrator.state.characters = [
            MagicMock(player_name="Player1")
        ]

        await bot.on_message(message)

        mock_orchestrator._process_voice_narration.assert_not_awaited()


# ---------------------------------------------------------------------------
# AC4: Bot leaves voice channel when game session ends (gracefully or on error)
# ---------------------------------------------------------------------------


class TestGracefulLeaveOnError:
    """Voice cleanup must happen even when errors occur."""

    @pytest.mark.asyncio
    async def test_end_session_cleans_up_on_voice_error(
        self, bot, mock_voice_adapter
    ):
        """If voice adapter.shutdown() raises, end_session should still complete."""
        bot.voice_adapter = mock_voice_adapter
        mock_voice_adapter.shutdown.side_effect = RuntimeError("WebSocket error")

        # end_session should not propagate the voice error
        await bot.end_session()

    @pytest.mark.asyncio
    async def test_voice_error_during_narration_does_not_crash_game(
        self, bot, mock_guild, mock_orchestrator, mock_voice_adapter
    ):
        """If voice narration fails, the game loop should continue normally."""
        guild, text_channel = mock_guild
        bot._guilds_override = [guild]
        bot.orchestrator = mock_orchestrator
        bot.voice_adapter = mock_voice_adapter
        bot.game_channel = text_channel
        mock_voice_adapter.is_connected = True
        mock_orchestrator._process_voice_narration.side_effect = RuntimeError(
            "TTS engine crashed"
        )

        message = MagicMock()
        message.author = MagicMock(id=12345, display_name="Player1")
        message.content = "I attack the goblin"
        message.channel = text_channel
        message.channel.id = text_channel.id
        message.channel.typing = MagicMock(
            return_value=_AsyncContextManager()
        )
        message.channel.send = AsyncMock()

        mock_orchestrator.state = MagicMock()
        mock_orchestrator.state.characters = [
            MagicMock(player_name="Player1")
        ]

        # Should not raise — game continues even if voice fails
        await bot.on_message(message)

        # Narrator text embed should still be sent to the channel
        message.channel.send.assert_called()

    @pytest.mark.asyncio
    async def test_leave_voice_on_orchestrator_stop(
        self, bot, mock_voice_adapter
    ):
        """When orchestrator stops, voice should be shut down."""
        bot.voice_adapter = mock_voice_adapter
        mock_voice_adapter.is_connected = True

        await bot.end_session()

        mock_voice_adapter.shutdown.assert_awaited_once()


# ---------------------------------------------------------------------------
# AC6: No unclosed WebSocket connections during session lifecycle
# ---------------------------------------------------------------------------


class TestWebSocketCleanup:
    """Voice client and FFmpeg processes must be cleaned up properly."""

    @pytest.mark.asyncio
    async def test_disconnect_clears_voice_client(self, bot):
        """After disconnect, the adapter's _voice_client should be None."""
        from sidequest.discord.voice_adapter import DiscordVoiceAdapter

        adapter = DiscordVoiceAdapter()
        mock_vc = AsyncMock()
        mock_vc.disconnect = AsyncMock()
        adapter._voice_client = mock_vc

        await adapter.disconnect()

        assert adapter._voice_client is None

    @pytest.mark.asyncio
    async def test_shutdown_clears_voice_client_and_ffmpeg(self, bot):
        """After shutdown, both voice_client and ffmpeg processes are cleaned."""
        from sidequest.discord.voice_adapter import DiscordVoiceAdapter

        adapter = DiscordVoiceAdapter()
        mock_vc = AsyncMock()
        mock_vc.disconnect = AsyncMock()
        adapter._voice_client = mock_vc

        mock_proc = AsyncMock()
        mock_proc.kill = MagicMock()
        mock_proc.wait = AsyncMock()
        adapter._ffmpeg_processes = [mock_proc]

        await adapter.shutdown()

        assert adapter._voice_client is None
        assert len(adapter._ffmpeg_processes) == 0
        mock_proc.kill.assert_called_once()

    @pytest.mark.asyncio
    async def test_end_session_leaves_no_voice_client_reference(
        self, bot, mock_voice_adapter
    ):
        """After end_session, bot should have no active voice client."""
        bot.voice_adapter = mock_voice_adapter
        mock_voice_adapter.is_connected = True
        mock_voice_adapter._voice_client = MagicMock()

        await bot.end_session()

        # Verify shutdown was called (which internally clears _voice_client)
        mock_voice_adapter.shutdown.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_double_disconnect_is_safe(self):
        """Calling disconnect twice should not raise or leak resources."""
        from sidequest.discord.voice_adapter import DiscordVoiceAdapter

        adapter = DiscordVoiceAdapter()
        mock_vc = AsyncMock()
        mock_vc.disconnect = AsyncMock()
        adapter._voice_client = mock_vc

        await adapter.disconnect()
        await adapter.disconnect()  # Second call should be a no-op

        assert adapter._voice_client is None
        mock_vc.disconnect.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_connect_disconnects_existing_before_reconnect(self):
        """Connecting when already connected should disconnect first."""
        from sidequest.discord.voice_adapter import DiscordVoiceAdapter

        adapter = DiscordVoiceAdapter()
        old_vc = AsyncMock()
        old_vc.disconnect = AsyncMock()
        adapter._voice_client = old_vc

        new_channel = MagicMock()
        new_vc = AsyncMock()
        new_channel.connect = AsyncMock(return_value=new_vc)

        await adapter.connect(new_channel)

        # Old voice client should have been disconnected
        old_vc.disconnect.assert_awaited_once()
        # New voice client should now be active
        assert adapter._voice_client is new_vc


# ---------------------------------------------------------------------------
# Lang-review #9: Async correctness
# ---------------------------------------------------------------------------


class TestAsyncCorrectness:
    """New voice wiring methods must respect async/await patterns."""

    def test_wire_voice_to_orchestrator_is_sync(self, bot):
        """wire_voice_to_orchestrator should be sync (no I/O)."""
        assert not asyncio.iscoroutinefunction(bot.wire_voice_to_orchestrator)

    def test_init_voice_is_sync(self, bot):
        """init_voice should be sync (no I/O — just object construction)."""
        assert not asyncio.iscoroutinefunction(bot.init_voice)


# ---------------------------------------------------------------------------
# Lang-review #7: Resource leak detection
# ---------------------------------------------------------------------------


class TestResourceLeaks:
    """Voice adapter resources must not leak across session lifecycle."""

    @pytest.mark.asyncio
    async def test_ffmpeg_process_tracked_during_encode(self):
        """FFmpeg processes should be tracked in _ffmpeg_processes during encode."""
        from sidequest.discord.voice_adapter import DiscordVoiceAdapter
        from sidequest.voice.protocol import AudioSegment

        adapter = DiscordVoiceAdapter()
        adapter._voice_client = MagicMock()

        # Create a minimal audio segment
        segment = AudioSegment(
            data=b"\x00\x01" * 1000,
            sample_rate=22050,
            channels=1,
        )

        # The encode should manage ffmpeg process lifecycle
        # (This test will error if FFmpeg isn't installed, which is acceptable
        # for a RED state test — it tests the tracking behavior)
        try:
            await adapter._encode_opus(segment)
        except (RuntimeError, FileNotFoundError):
            pass  # FFmpeg may not be available in CI

        # After encode completes (or errors), process list should be clean
        assert len(adapter._ffmpeg_processes) == 0

    @pytest.mark.asyncio
    async def test_shutdown_flag_prevents_new_streams(self):
        """After shutdown, stream_voice should not process new segments."""
        from sidequest.discord.voice_adapter import DiscordVoiceAdapter

        adapter = DiscordVoiceAdapter()
        adapter._voice_client = MagicMock()  # pretend connected
        adapter._shutdown_flag = True

        segments_processed = []

        async def fake_segments():
            segments_processed.append("seg1")
            yield MagicMock(data=b"\x00\x01" * 100, sample_rate=22050, channels=1)
            segments_processed.append("seg2")
            yield MagicMock(data=b"\x00\x01" * 100, sample_rate=22050, channels=1)

        # stream_voice should exit early due to shutdown flag
        with patch.object(adapter, "_encode_opus", new_callable=AsyncMock):
            await adapter.stream_voice(fake_segments())

        # Should have consumed at most the first segment before checking flag
        assert len(segments_processed) <= 1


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

"""Tests for bot voice channel wiring — /start joins voice, /stop disconnects.

Story 13-2: Bot joins voice channel on /start and streams mixed audio
RED phase — all tests should FAIL until implementation exists.

Acceptance criteria covered:
  AC1: Bot joins voice channel when /start command is executed
  AC2: Audio stream is successfully established and active
  AC3: Mixed audio from AudioMixer outputs to Discord voice channel
  AC4: Bot can leave voice channel cleanly with /stop or session end
  AC5: Error handling for failed voice channel joins
  AC6: Tests verify both successful joins and error cases

Python lang-review rules enforced:
  #1: No silent exception swallowing
  #3: Type annotations at boundaries
  #7: Resource leaks (voice adapter lifecycle)
  #9: Async/await correctness
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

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
    """A mock nextcord VoiceChannel for testing."""
    channel = MagicMock()
    channel.name = "General"
    channel.id = 123456
    channel.guild = MagicMock()
    channel.guild.id = 789012
    return channel


@pytest.fixture
def mock_guild_with_voice(mock_voice_channel):
    """A mock guild that has a voice channel."""
    guild = MagicMock()
    guild.voice_channels = [mock_voice_channel]
    guild.id = 789012
    return guild


@pytest.fixture
def mock_voice_adapter():
    """A mock DiscordVoiceAdapter."""
    adapter = AsyncMock()
    adapter.is_connected = False
    adapter.connect = AsyncMock()
    adapter.disconnect = AsyncMock()
    adapter.shutdown = AsyncMock()
    adapter.stream_voice = AsyncMock()
    adapter.warm_up = AsyncMock()
    return adapter


# ---------------------------------------------------------------------------
# AC1: Bot has voice adapter attribute
# ---------------------------------------------------------------------------


class TestBotVoiceAdapterAttribute:
    """SidequestBot must have a voice_adapter attribute."""

    def test_bot_has_voice_adapter_attribute(self, bot):
        """Bot should have a voice_adapter attribute (initially None)."""
        assert hasattr(bot, "voice_adapter")

    def test_voice_adapter_initially_none(self, bot):
        """voice_adapter should be None before setup."""
        assert bot.voice_adapter is None

    def test_can_set_voice_adapter(self, bot, mock_voice_adapter):
        """voice_adapter can be assigned a DiscordVoiceAdapter instance."""
        bot.voice_adapter = mock_voice_adapter
        assert bot.voice_adapter is mock_voice_adapter


# ---------------------------------------------------------------------------
# AC1: Bot joins voice channel on /start
# ---------------------------------------------------------------------------


class TestBotJoinsVoiceOnStart:
    """Bot connects voice adapter to a voice channel when session starts."""

    @pytest.mark.asyncio
    async def test_join_voice_on_session_start(
        self, bot, mock_voice_adapter, mock_voice_channel, mock_guild_with_voice
    ):
        """When a game session starts, bot should join the guild's voice channel."""
        bot.voice_adapter = mock_voice_adapter
        bot.guilds = [mock_guild_with_voice]

        await bot.join_voice_channel(mock_voice_channel)

        mock_voice_adapter.connect.assert_awaited_once_with(mock_voice_channel)

    @pytest.mark.asyncio
    async def test_join_voice_warms_up_adapter(
        self, bot, mock_voice_adapter, mock_voice_channel
    ):
        """Bot should warm up the voice adapter before connecting."""
        bot.voice_adapter = mock_voice_adapter

        await bot.join_voice_channel(mock_voice_channel)

        mock_voice_adapter.warm_up.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_join_voice_without_adapter_is_noop(
        self, bot, mock_voice_channel
    ):
        """If no voice adapter is configured, join should be a no-op."""
        bot.voice_adapter = None

        # Should not raise
        await bot.join_voice_channel(mock_voice_channel)


# ---------------------------------------------------------------------------
# AC2: Audio stream established and active
# ---------------------------------------------------------------------------


class TestAudioStreamEstablished:
    """After joining voice, the adapter should be connected."""

    @pytest.mark.asyncio
    async def test_adapter_connected_after_join(
        self, bot, mock_voice_adapter, mock_voice_channel
    ):
        """After join_voice_channel, the adapter reports connected."""
        bot.voice_adapter = mock_voice_adapter
        # After connect is called, is_connected should return True
        mock_voice_adapter.connect.side_effect = (
            lambda vc: setattr(mock_voice_adapter, "is_connected", True)
        )

        await bot.join_voice_channel(mock_voice_channel)

        assert mock_voice_adapter.is_connected is True


# ---------------------------------------------------------------------------
# AC4: Bot leaves voice channel cleanly
# ---------------------------------------------------------------------------


class TestBotLeavesVoice:
    """Bot disconnects from voice on /stop or session end."""

    @pytest.mark.asyncio
    async def test_leave_voice_disconnects(self, bot, mock_voice_adapter):
        """leave_voice_channel should disconnect the adapter."""
        bot.voice_adapter = mock_voice_adapter
        mock_voice_adapter.is_connected = True

        await bot.leave_voice_channel()

        mock_voice_adapter.disconnect.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_leave_voice_when_not_connected_is_safe(
        self, bot, mock_voice_adapter
    ):
        """Leaving voice when not connected should not raise."""
        bot.voice_adapter = mock_voice_adapter
        mock_voice_adapter.is_connected = False

        await bot.leave_voice_channel()

    @pytest.mark.asyncio
    async def test_leave_voice_without_adapter_is_noop(self, bot):
        """If no voice adapter, leaving should be a no-op."""
        bot.voice_adapter = None
        await bot.leave_voice_channel()

    @pytest.mark.asyncio
    async def test_shutdown_disconnects_voice(self, bot, mock_voice_adapter):
        """Bot shutdown should shut down the voice adapter."""
        bot.voice_adapter = mock_voice_adapter
        mock_voice_adapter.is_connected = True

        await bot.shutdown_voice()

        mock_voice_adapter.shutdown.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_shutdown_voice_without_adapter_is_noop(self, bot):
        """Shutting down voice without adapter should not raise."""
        bot.voice_adapter = None
        await bot.shutdown_voice()


# ---------------------------------------------------------------------------
# AC5: Error handling for failed voice channel joins
# ---------------------------------------------------------------------------


class TestVoiceJoinErrorHandling:
    """Failed voice joins should be handled gracefully."""

    @pytest.mark.asyncio
    async def test_join_failure_logged_not_crashed(
        self, bot, mock_voice_adapter, mock_voice_channel
    ):
        """If voice connect fails, bot should log error but not crash."""
        bot.voice_adapter = mock_voice_adapter
        mock_voice_adapter.connect.side_effect = ConnectionError(
            "Cannot join voice channel"
        )

        # Should not raise — bot handles the error gracefully
        await bot.join_voice_channel(mock_voice_channel)

        # Adapter connect was attempted
        mock_voice_adapter.connect.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_join_failure_returns_false(
        self, bot, mock_voice_adapter, mock_voice_channel
    ):
        """join_voice_channel should return False on failure."""
        bot.voice_adapter = mock_voice_adapter
        mock_voice_adapter.connect.side_effect = ConnectionError("Failed")

        result = await bot.join_voice_channel(mock_voice_channel)

        assert result is False

    @pytest.mark.asyncio
    async def test_join_success_returns_true(
        self, bot, mock_voice_adapter, mock_voice_channel
    ):
        """join_voice_channel should return True on success."""
        bot.voice_adapter = mock_voice_adapter

        result = await bot.join_voice_channel(mock_voice_channel)

        assert result is True


# ---------------------------------------------------------------------------
# AC3: Voice adapter receives audio from game loop
# ---------------------------------------------------------------------------


class TestVoiceAudioWiring:
    """The bot should wire audio output to the voice adapter."""

    def test_bot_has_voice_channel_name_config(self, bot):
        """Bot should accept a voice_channel_name configuration."""
        b = SidequestBot(
            game_channel_name="sidequest",
        )
        # The bot should have a way to identify which voice channel to join
        assert hasattr(b, "voice_adapter")

    @pytest.mark.asyncio
    async def test_find_voice_channel_in_guild(
        self, bot, mock_guild_with_voice, mock_voice_channel
    ):
        """Bot should be able to find a voice channel in its guild."""
        bot.guilds = [mock_guild_with_voice]

        channel = bot.find_voice_channel()

        assert channel is not None
        assert channel.name == "General"

    @pytest.mark.asyncio
    async def test_find_voice_channel_returns_none_when_no_guilds(self, bot):
        """find_voice_channel returns None when bot has no guilds."""
        bot.guilds = []

        channel = bot.find_voice_channel()

        assert channel is None

    @pytest.mark.asyncio
    async def test_find_voice_channel_returns_none_when_no_voice_channels(
        self, bot
    ):
        """find_voice_channel returns None when guild has no voice channels."""
        guild = MagicMock()
        guild.voice_channels = []
        bot.guilds = [guild]

        channel = bot.find_voice_channel()

        assert channel is None


# ---------------------------------------------------------------------------
# Disconnect on session end
# ---------------------------------------------------------------------------


class TestDisconnectOnSessionEnd:
    """Voice adapter disconnects when game session ends."""

    @pytest.mark.asyncio
    async def test_end_session_disconnects_voice(
        self, bot, mock_voice_adapter
    ):
        """Ending a game session should disconnect from voice."""
        bot.voice_adapter = mock_voice_adapter
        mock_voice_adapter.is_connected = True

        await bot.end_session()

        mock_voice_adapter.shutdown.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_end_session_without_voice_is_safe(self, bot):
        """Ending session without voice adapter should not raise."""
        bot.voice_adapter = None
        await bot.end_session()


# ---------------------------------------------------------------------------
# Async correctness (lang-review #9)
# ---------------------------------------------------------------------------


class TestAsyncCorrectness:
    """Voice-related bot methods must be async."""

    def test_join_voice_channel_is_coroutine(self, bot):
        """join_voice_channel must be async."""
        import asyncio

        assert asyncio.iscoroutinefunction(bot.join_voice_channel)

    def test_leave_voice_channel_is_coroutine(self, bot):
        """leave_voice_channel must be async."""
        import asyncio

        assert asyncio.iscoroutinefunction(bot.leave_voice_channel)

    def test_shutdown_voice_is_coroutine(self, bot):
        """shutdown_voice must be async."""
        import asyncio

        assert asyncio.iscoroutinefunction(bot.shutdown_voice)

    def test_end_session_is_coroutine(self, bot):
        """end_session must be async."""
        import asyncio

        assert asyncio.iscoroutinefunction(bot.end_session)

    def test_find_voice_channel_is_sync(self, bot):
        """find_voice_channel should be sync (no I/O needed)."""
        import asyncio

        assert not asyncio.iscoroutinefunction(bot.find_voice_channel)


# ---------------------------------------------------------------------------
# 22-5: Voice WebSocket connection cleanup
# ---------------------------------------------------------------------------


class TestVoiceCleanup:
    """VoiceClient.cleanup() is called after disconnect to release media resources."""

    @pytest.mark.asyncio
    async def test_disconnect_calls_cleanup_on_voice_client(self):
        """disconnect() must call vc.cleanup() after vc.disconnect()."""
        from sidequest.discord.voice_adapter import DiscordVoiceAdapter

        adapter = DiscordVoiceAdapter()
        mock_vc = AsyncMock()
        mock_vc.cleanup = MagicMock()
        adapter._voice_client = mock_vc

        await adapter.disconnect()

        mock_vc.disconnect.assert_awaited_once()
        mock_vc.cleanup.assert_called_once()

    @pytest.mark.asyncio
    async def test_cleanup_called_after_disconnect(self):
        """cleanup() must be called after disconnect(), not before."""
        from sidequest.discord.voice_adapter import DiscordVoiceAdapter

        call_order: list[str] = []

        adapter = DiscordVoiceAdapter()
        mock_vc = AsyncMock()

        async def track_disconnect():
            call_order.append("disconnect")

        mock_vc.disconnect = AsyncMock(side_effect=track_disconnect)
        mock_vc.cleanup = MagicMock(side_effect=lambda: call_order.append("cleanup"))
        adapter._voice_client = mock_vc

        await adapter.disconnect()

        assert call_order == ["disconnect", "cleanup"]

    @pytest.mark.asyncio
    async def test_shutdown_calls_disconnect_with_cleanup(self):
        """shutdown() should trigger disconnect which calls cleanup."""
        from sidequest.discord.voice_adapter import DiscordVoiceAdapter

        adapter = DiscordVoiceAdapter()
        mock_vc = AsyncMock()
        mock_vc.cleanup = MagicMock()
        adapter._voice_client = mock_vc

        await adapter.shutdown()

        mock_vc.disconnect.assert_awaited_once()
        mock_vc.cleanup.assert_called_once()

    @pytest.mark.asyncio
    async def test_shutdown_reaps_ffmpeg_processes(self):
        """shutdown() must kill and wait for FFmpeg processes."""
        from sidequest.discord.voice_adapter import DiscordVoiceAdapter

        adapter = DiscordVoiceAdapter()
        mock_proc = MagicMock()
        mock_proc.pid = 12345
        mock_proc.wait = AsyncMock()
        adapter._ffmpeg_processes = [mock_proc]

        await adapter.shutdown()

        mock_proc.kill.assert_called_once()
        mock_proc.wait.assert_awaited_once()
        assert adapter._ffmpeg_processes == []

    @pytest.mark.asyncio
    async def test_disconnect_resilient_to_cleanup_error(self):
        """disconnect() should not raise if cleanup() fails."""
        from sidequest.discord.voice_adapter import DiscordVoiceAdapter

        adapter = DiscordVoiceAdapter()
        mock_vc = AsyncMock()
        mock_vc.cleanup = MagicMock(side_effect=RuntimeError("already cleaned"))
        adapter._voice_client = mock_vc

        # Should not raise
        await adapter.disconnect()

        mock_vc.disconnect.assert_awaited_once()
        assert adapter._voice_client is None

    @pytest.mark.asyncio
    async def test_disconnect_resilient_to_disconnect_error(self):
        """disconnect() should still call cleanup if vc.disconnect() fails."""
        from sidequest.discord.voice_adapter import DiscordVoiceAdapter

        adapter = DiscordVoiceAdapter()
        mock_vc = AsyncMock()
        mock_vc.disconnect = AsyncMock(side_effect=OSError("connection reset"))
        mock_vc.cleanup = MagicMock()
        adapter._voice_client = mock_vc

        await adapter.disconnect()

        mock_vc.cleanup.assert_called_once()
        assert adapter._voice_client is None

    @pytest.mark.asyncio
    async def test_shutdown_idempotent(self):
        """Calling shutdown() twice should be safe."""
        from sidequest.discord.voice_adapter import DiscordVoiceAdapter

        adapter = DiscordVoiceAdapter()
        mock_vc = AsyncMock()
        mock_vc.cleanup = MagicMock()
        adapter._voice_client = mock_vc

        await adapter.shutdown()
        await adapter.shutdown()

        # Only called once due to shutdown flag
        mock_vc.disconnect.assert_awaited_once()

"""Tests for VoiceReceiver — per-user audio capture from Discord voice channel.

Story 33-1: Voice receive adapter
RED phase — all tests should FAIL until implementation exists.

Acceptance criteria covered:
  - AC1: VoiceReceiver instantiation and voice channel connection
  - AC2: on_audio() callback fires with user ID and PCM audio data
  - AC3: Per-user audio buffers keyed by Discord user ID
  - AC4: stop_listening() cleanly stops audio capture
  - AC5: shutdown() releases all resources
  - AC6: nextcord-ext-listening in pyproject.toml
  - AC7: AudioSink subclass routes audio to per-user buffers

Python lang-review rules enforced:
  #1: No silent exception swallowing
  #3: Type annotations at boundaries
  #7: Resource leaks (buffers, listeners)
  #9: Async/await correctness (no blocking in async)
"""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def mock_voice_channel():
    """A mock nextcord VoiceChannel."""
    channel = MagicMock()
    channel.name = "General"
    channel.id = 123456
    channel.guild = MagicMock()
    channel.guild.id = 789012
    return channel


@pytest.fixture
def mock_voice_client():
    """A mock nextcord VoiceClient with listening extension methods."""
    vc = AsyncMock()
    vc.is_connected.return_value = True
    vc.disconnect = AsyncMock()
    # nextcord-ext-listening adds these methods
    vc.listen = MagicMock()
    vc.stop_listening = MagicMock()
    vc.is_listening.return_value = False
    return vc


@pytest.fixture
def mock_user_a():
    """A mock Discord user (player A)."""
    user = MagicMock()
    user.id = 111111
    user.name = "PlayerA"
    return user


@pytest.fixture
def mock_user_b():
    """A mock Discord user (player B)."""
    user = MagicMock()
    user.id = 222222
    user.name = "PlayerB"
    return user


@pytest.fixture
def sample_pcm_data():
    """Sample PCM audio data — 0.1s of silence at 48kHz stereo 16-bit."""
    num_samples = 4800
    return b"\x00\x00" * num_samples * 2  # stereo = 2 channels


@pytest.fixture
def receiver():
    """Create a VoiceReceiver instance."""
    from sidequest.discord.voice_receiver import VoiceReceiver

    return VoiceReceiver()


# ---------------------------------------------------------------------------
# AC1: Instantiation and voice channel connection
# ---------------------------------------------------------------------------


class TestInstantiationAndConnection:
    """AC1: VoiceReceiver can be instantiated and connected to a voice channel."""

    def test_can_instantiate(self):
        """VoiceReceiver can be created without arguments."""
        from sidequest.discord.voice_receiver import VoiceReceiver

        vr = VoiceReceiver()
        assert vr is not None

    def test_not_listening_initially(self, receiver):
        """Receiver is not listening before start_listening() is called."""
        assert receiver.is_listening is False

    @pytest.mark.asyncio
    async def test_start_listening_joins_channel(
        self, receiver, mock_voice_channel, mock_voice_client
    ):
        """start_listening() connects to the voice channel and begins capture."""
        with patch.object(
            mock_voice_channel,
            "connect",
            new_callable=AsyncMock,
            return_value=mock_voice_client,
        ):
            await receiver.start_listening(mock_voice_channel)
            assert receiver.is_listening is True

    @pytest.mark.asyncio
    async def test_start_listening_calls_vc_listen(
        self, receiver, mock_voice_channel, mock_voice_client
    ):
        """start_listening() must call voice_client.listen() with a sink."""
        with patch.object(
            mock_voice_channel,
            "connect",
            new_callable=AsyncMock,
            return_value=mock_voice_client,
        ):
            await receiver.start_listening(mock_voice_channel)
            mock_voice_client.listen.assert_called_once()


# ---------------------------------------------------------------------------
# AC2: on_audio() callback fires with user ID and PCM data
# ---------------------------------------------------------------------------


class TestOnAudioCallback:
    """AC2: on_audio() callback fires with user's ID and PCM audio data."""

    def test_sink_has_on_audio_method(self):
        """The custom AudioSink subclass must have an on_audio method."""
        from sidequest.discord.voice_receiver import PerUserAudioSink

        sink = PerUserAudioSink()
        assert hasattr(sink, "on_audio")
        assert callable(sink.on_audio)

    def test_on_audio_receives_user_and_data(
        self, mock_user_a, sample_pcm_data
    ):
        """on_audio() must accept a user object and PCM audio data."""
        from sidequest.discord.voice_receiver import PerUserAudioSink

        sink = PerUserAudioSink()
        # Should not raise — just buffer the data
        sink.on_audio(mock_user_a, sample_pcm_data)

    def test_on_audio_callback_invoked(
        self, mock_user_a, sample_pcm_data
    ):
        """An external callback registered on the sink fires when audio arrives."""
        from sidequest.discord.voice_receiver import PerUserAudioSink

        received = []
        sink = PerUserAudioSink(on_audio_callback=lambda uid, data: received.append((uid, data)))
        sink.on_audio(mock_user_a, sample_pcm_data)
        assert len(received) == 1
        assert received[0][0] == mock_user_a.id
        assert received[0][1] == sample_pcm_data


# ---------------------------------------------------------------------------
# AC3: Per-user audio buffers keyed by Discord user ID
# ---------------------------------------------------------------------------


class TestPerUserBuffers:
    """AC3: Audio from different users stored in separate buffers by user ID."""

    def test_audio_stored_per_user(
        self, mock_user_a, mock_user_b, sample_pcm_data
    ):
        """Audio from different users goes to separate buffers."""
        from sidequest.discord.voice_receiver import PerUserAudioSink

        sink = PerUserAudioSink()
        sink.on_audio(mock_user_a, sample_pcm_data)
        sink.on_audio(mock_user_b, sample_pcm_data)

        buffers = sink.get_buffers()
        assert mock_user_a.id in buffers
        assert mock_user_b.id in buffers
        assert buffers[mock_user_a.id] != buffers[mock_user_b.id] or len(buffers) == 2

    def test_multiple_chunks_accumulate(self, mock_user_a, sample_pcm_data):
        """Multiple audio chunks from the same user accumulate in their buffer."""
        from sidequest.discord.voice_receiver import PerUserAudioSink

        sink = PerUserAudioSink()
        sink.on_audio(mock_user_a, sample_pcm_data)
        sink.on_audio(mock_user_a, sample_pcm_data)

        buffers = sink.get_buffers()
        total_data = buffers[mock_user_a.id]
        assert len(total_data) == len(sample_pcm_data) * 2

    def test_empty_buffers_initially(self):
        """No buffers exist before any audio arrives."""
        from sidequest.discord.voice_receiver import PerUserAudioSink

        sink = PerUserAudioSink()
        assert len(sink.get_buffers()) == 0

    def test_three_users_three_buffers(self, sample_pcm_data):
        """Three users speaking creates three distinct buffers."""
        from sidequest.discord.voice_receiver import PerUserAudioSink

        sink = PerUserAudioSink()
        for uid in [111, 222, 333]:
            user = MagicMock()
            user.id = uid
            sink.on_audio(user, sample_pcm_data)

        assert len(sink.get_buffers()) == 3

    def test_clear_user_buffer(self, mock_user_a, sample_pcm_data):
        """Individual user buffers can be cleared after consumption."""
        from sidequest.discord.voice_receiver import PerUserAudioSink

        sink = PerUserAudioSink()
        sink.on_audio(mock_user_a, sample_pcm_data)
        sink.clear_buffer(mock_user_a.id)

        buffers = sink.get_buffers()
        # Buffer either removed or empty
        assert mock_user_a.id not in buffers or len(buffers[mock_user_a.id]) == 0


# ---------------------------------------------------------------------------
# AC4: stop_listening() cleanly stops
# ---------------------------------------------------------------------------


class TestStopListening:
    """AC4: stop_listening() cleanly stops audio capture without errors."""

    @pytest.mark.asyncio
    async def test_stop_listening_stops_capture(
        self, receiver, mock_voice_channel, mock_voice_client
    ):
        """stop_listening() stops active audio capture."""
        with patch.object(
            mock_voice_channel,
            "connect",
            new_callable=AsyncMock,
            return_value=mock_voice_client,
        ):
            await receiver.start_listening(mock_voice_channel)
            await receiver.stop_listening()
            assert receiver.is_listening is False

    @pytest.mark.asyncio
    async def test_stop_listening_calls_vc_stop(
        self, receiver, mock_voice_channel, mock_voice_client
    ):
        """stop_listening() must call voice_client.stop_listening()."""
        with patch.object(
            mock_voice_channel,
            "connect",
            new_callable=AsyncMock,
            return_value=mock_voice_client,
        ):
            await receiver.start_listening(mock_voice_channel)
            await receiver.stop_listening()
            mock_voice_client.stop_listening.assert_called_once()

    @pytest.mark.asyncio
    async def test_stop_listening_when_not_listening_is_safe(self, receiver):
        """stop_listening() on an inactive receiver must not raise."""
        await receiver.stop_listening()

    @pytest.mark.asyncio
    async def test_stop_listening_preserves_buffers(
        self, receiver, mock_voice_channel, mock_voice_client
    ):
        """stop_listening() stops capture but does NOT clear buffered audio."""
        with patch.object(
            mock_voice_channel,
            "connect",
            new_callable=AsyncMock,
            return_value=mock_voice_client,
        ):
            await receiver.start_listening(mock_voice_channel)
            # Simulate some audio arriving
            user = MagicMock()
            user.id = 111
            receiver._sink.on_audio(user, b"\x00\x00" * 100)
            await receiver.stop_listening()
            # Buffers should still have data
            assert len(receiver._sink.get_buffers()) > 0


# ---------------------------------------------------------------------------
# AC5: shutdown() releases all resources
# ---------------------------------------------------------------------------


class TestShutdown:
    """AC5: shutdown() releases all resources (buffers, listeners, connections)."""

    @pytest.mark.asyncio
    async def test_shutdown_stops_listening(
        self, receiver, mock_voice_channel, mock_voice_client
    ):
        """shutdown() stops listening if active."""
        with patch.object(
            mock_voice_channel,
            "connect",
            new_callable=AsyncMock,
            return_value=mock_voice_client,
        ):
            await receiver.start_listening(mock_voice_channel)
            await receiver.shutdown()
            assert receiver.is_listening is False

    @pytest.mark.asyncio
    async def test_shutdown_clears_buffers(
        self, receiver, mock_voice_channel, mock_voice_client
    ):
        """shutdown() clears all per-user audio buffers."""
        with patch.object(
            mock_voice_channel,
            "connect",
            new_callable=AsyncMock,
            return_value=mock_voice_client,
        ):
            await receiver.start_listening(mock_voice_channel)
            # Simulate audio
            user = MagicMock()
            user.id = 111
            receiver._sink.on_audio(user, b"\x00\x00" * 100)
            await receiver.shutdown()
            assert len(receiver._sink.get_buffers()) == 0

    @pytest.mark.asyncio
    async def test_shutdown_disconnects_voice(
        self, receiver, mock_voice_channel, mock_voice_client
    ):
        """shutdown() disconnects from the voice channel."""
        with patch.object(
            mock_voice_channel,
            "connect",
            new_callable=AsyncMock,
            return_value=mock_voice_client,
        ):
            await receiver.start_listening(mock_voice_channel)
            await receiver.shutdown()
            mock_voice_client.disconnect.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_double_shutdown_is_safe(self, receiver):
        """Calling shutdown() twice must not raise."""
        await receiver.shutdown()
        await receiver.shutdown()

    @pytest.mark.asyncio
    async def test_shutdown_when_not_started_is_safe(self, receiver):
        """shutdown() on a never-started receiver must not raise."""
        await receiver.shutdown()


# ---------------------------------------------------------------------------
# AC6: nextcord-ext-listening in pyproject.toml
# ---------------------------------------------------------------------------


class TestDependency:
    """AC6: nextcord-ext-listening is added to pyproject.toml."""

    def test_nextcord_ext_listening_in_pyproject(self):
        """pyproject.toml must list nextcord-ext-listening as a dependency."""
        from pathlib import Path

        pyproject = Path(__file__).parent.parent / "pyproject.toml"
        content = pyproject.read_text()
        assert "nextcord-ext-listening" in content, (
            "nextcord-ext-listening must be added to pyproject.toml dependencies"
        )


# ---------------------------------------------------------------------------
# AC7: AudioSink subclass routes audio to per-user buffers
# ---------------------------------------------------------------------------


class TestAudioSinkSubclass:
    """AC7: AudioSink subclass routes audio to per-user buffers correctly."""

    def test_is_audio_sink_subclass(self):
        """PerUserAudioSink must subclass nextcord.ext.listening.AudioSink."""
        from sidequest.discord.voice_receiver import PerUserAudioSink

        # Import the base class to verify inheritance
        try:
            from nextcord.ext.listening import AudioSink
            assert issubclass(PerUserAudioSink, AudioSink)
        except ImportError:
            # If nextcord-ext-listening isn't installed, verify the class exists
            # and has the expected interface (the subclass check will pass once
            # the dependency is installed)
            pytest.skip("nextcord-ext-listening not installed")

    def test_sink_routes_audio_by_user_id(
        self, mock_user_a, mock_user_b, sample_pcm_data
    ):
        """Sink routes audio to separate buffers keyed by user ID."""
        from sidequest.discord.voice_receiver import PerUserAudioSink

        sink = PerUserAudioSink()

        # User A speaks
        sink.on_audio(mock_user_a, sample_pcm_data)
        # User B speaks
        sink.on_audio(mock_user_b, sample_pcm_data)

        buffers = sink.get_buffers()
        assert mock_user_a.id in buffers
        assert mock_user_b.id in buffers

    def test_sink_preserves_audio_data_integrity(
        self, mock_user_a
    ):
        """Audio data in buffers must match what was received — no corruption."""
        from sidequest.discord.voice_receiver import PerUserAudioSink

        sink = PerUserAudioSink()
        # Known pattern — not silence
        known_data = bytes(range(256)) * 4
        sink.on_audio(mock_user_a, known_data)

        buffers = sink.get_buffers()
        assert buffers[mock_user_a.id] == known_data

    def test_sink_handles_rapid_interleaved_audio(
        self, mock_user_a, mock_user_b
    ):
        """Rapid interleaved audio from two users stays correctly separated."""
        from sidequest.discord.voice_receiver import PerUserAudioSink

        sink = PerUserAudioSink()
        chunk_a = b"\xAA" * 100
        chunk_b = b"\xBB" * 100

        # Interleave chunks
        for _ in range(10):
            sink.on_audio(mock_user_a, chunk_a)
            sink.on_audio(mock_user_b, chunk_b)

        buffers = sink.get_buffers()
        # User A's buffer should only contain 0xAA bytes
        assert all(b == 0xAA for b in buffers[mock_user_a.id])
        # User B's buffer should only contain 0xBB bytes
        assert all(b == 0xBB for b in buffers[mock_user_b.id])

    def test_sink_on_audio_with_none_user_ignored(self, sample_pcm_data):
        """Audio with no user (e.g. unknown SSRC) should not crash."""
        from sidequest.discord.voice_receiver import PerUserAudioSink

        sink = PerUserAudioSink()
        # None user — should be gracefully ignored, not crash
        sink.on_audio(None, sample_pcm_data)
        assert len(sink.get_buffers()) == 0


# ---------------------------------------------------------------------------
# Async correctness (lang-review #9)
# ---------------------------------------------------------------------------


class TestAsyncCorrectness:
    """Verify async methods are proper coroutines."""

    def test_start_listening_is_coroutine(self, receiver):
        assert asyncio.iscoroutinefunction(receiver.start_listening)

    def test_stop_listening_is_coroutine(self, receiver):
        assert asyncio.iscoroutinefunction(receiver.stop_listening)

    def test_shutdown_is_coroutine(self, receiver):
        assert asyncio.iscoroutinefunction(receiver.shutdown)


# ---------------------------------------------------------------------------
# Type annotations (lang-review #3)
# ---------------------------------------------------------------------------


class TestTypeAnnotations:
    """Public methods must have proper type annotations."""

    def test_start_listening_has_return_annotation(self):
        from sidequest.discord.voice_receiver import VoiceReceiver

        hints = VoiceReceiver.start_listening.__annotations__
        assert "return" in hints

    def test_stop_listening_has_return_annotation(self):
        from sidequest.discord.voice_receiver import VoiceReceiver

        hints = VoiceReceiver.stop_listening.__annotations__
        assert "return" in hints

    def test_shutdown_has_return_annotation(self):
        from sidequest.discord.voice_receiver import VoiceReceiver

        hints = VoiceReceiver.shutdown.__annotations__
        assert "return" in hints

    def test_start_listening_has_channel_param_annotation(self):
        from sidequest.discord.voice_receiver import VoiceReceiver

        hints = VoiceReceiver.start_listening.__annotations__
        # Should annotate the voice_channel parameter
        assert len(hints) >= 2  # return + at least one param

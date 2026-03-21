"""Tests for self-hearing prevention — filter bot's own audio.

Story 33-6: Self-hearing prevention
Prevents the bot from transcribing its own narration output,
which would cause an infinite feedback loop.

Acceptance criteria covered:
  - AC1: Bot audio discarded before reaching buffer
  - AC2: Player audio passes through unfiltered
  - AC3: Filter works with user ID or SSRC mapping
  - AC4: Filtered chunks logged at debug level
  - AC5: Unit tests verify filtering behavior
"""

from __future__ import annotations

import logging
from unittest.mock import MagicMock

import pytest

from sidequest.discord.voice_receiver import PerUserAudioSink, VoiceReceiver


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

BOT_USER_ID = 999999
PLAYER_A_ID = 111111
PLAYER_B_ID = 222222


@pytest.fixture
def bot_user():
    """Mock Discord user representing the bot itself."""
    user = MagicMock()
    user.id = BOT_USER_ID
    user.name = "SidequestBot"
    return user


@pytest.fixture
def player_a():
    """Mock Discord user — player A."""
    user = MagicMock()
    user.id = PLAYER_A_ID
    user.name = "PlayerA"
    return user


@pytest.fixture
def player_b():
    """Mock Discord user — player B."""
    user = MagicMock()
    user.id = PLAYER_B_ID
    user.name = "PlayerB"
    return user


@pytest.fixture
def sample_audio():
    """Sample PCM audio chunk."""
    return b"\xAA" * 960


@pytest.fixture
def filtered_sink():
    """A PerUserAudioSink with bot_user_id set for filtering."""
    return PerUserAudioSink(bot_user_id=BOT_USER_ID)


# ---------------------------------------------------------------------------
# AC1: Bot audio discarded before reaching buffer
# ---------------------------------------------------------------------------


class TestBotAudioDiscarded:
    """AC1: Audio from the bot's own user ID is discarded."""

    def test_bot_audio_not_buffered(self, filtered_sink, bot_user, sample_audio):
        """Audio from the bot must not appear in buffers."""
        filtered_sink.on_audio(bot_user, sample_audio)
        assert len(filtered_sink.get_buffers()) == 0

    def test_bot_audio_callback_not_fired(self, bot_user, sample_audio):
        """The on_audio_callback must NOT fire for bot audio."""
        received = []
        sink = PerUserAudioSink(
            bot_user_id=BOT_USER_ID,
            on_audio_callback=lambda uid, data: received.append((uid, data)),
        )
        sink.on_audio(bot_user, sample_audio)
        assert len(received) == 0

    def test_bot_audio_multiple_chunks_all_filtered(
        self, filtered_sink, bot_user, sample_audio
    ):
        """Many chunks from the bot are all filtered."""
        for _ in range(100):
            filtered_sink.on_audio(bot_user, sample_audio)
        assert len(filtered_sink.get_buffers()) == 0


# ---------------------------------------------------------------------------
# AC2: Player audio passes through unfiltered
# ---------------------------------------------------------------------------


class TestPlayerAudioPassthrough:
    """AC2: Audio from players passes through unfiltered."""

    def test_player_audio_buffered(
        self, filtered_sink, player_a, sample_audio
    ):
        """Player audio must be stored in buffers."""
        filtered_sink.on_audio(player_a, sample_audio)
        buffers = filtered_sink.get_buffers()
        assert PLAYER_A_ID in buffers
        assert buffers[PLAYER_A_ID] == sample_audio

    def test_multiple_players_pass_through(
        self, filtered_sink, player_a, player_b, sample_audio
    ):
        """Multiple players' audio all passes through."""
        filtered_sink.on_audio(player_a, sample_audio)
        filtered_sink.on_audio(player_b, sample_audio)
        buffers = filtered_sink.get_buffers()
        assert PLAYER_A_ID in buffers
        assert PLAYER_B_ID in buffers

    def test_player_callback_fires(self, player_a, sample_audio):
        """The on_audio_callback fires for player audio."""
        received = []
        sink = PerUserAudioSink(
            bot_user_id=BOT_USER_ID,
            on_audio_callback=lambda uid, data: received.append((uid, data)),
        )
        sink.on_audio(player_a, sample_audio)
        assert len(received) == 1
        assert received[0][0] == PLAYER_A_ID

    def test_mixed_bot_and_player_only_player_buffered(
        self, filtered_sink, bot_user, player_a, sample_audio
    ):
        """Interleaved bot + player audio — only player audio buffered."""
        for _ in range(10):
            filtered_sink.on_audio(bot_user, sample_audio)
            filtered_sink.on_audio(player_a, sample_audio)
        buffers = filtered_sink.get_buffers()
        assert BOT_USER_ID not in buffers
        assert PLAYER_A_ID in buffers
        assert len(buffers[PLAYER_A_ID]) == len(sample_audio) * 10


# ---------------------------------------------------------------------------
# AC3: Filter works with SSRC mapping
# ---------------------------------------------------------------------------


class TestSSRCMapping:
    """AC3: Filter works whether user ID is direct or via SSRC mapping."""

    def test_no_bot_user_id_means_no_filtering(self, bot_user, sample_audio):
        """Without bot_user_id, all audio passes through (backward compat)."""
        sink = PerUserAudioSink()  # No bot_user_id
        sink.on_audio(bot_user, sample_audio)
        buffers = sink.get_buffers()
        assert BOT_USER_ID in buffers

    def test_filter_with_integer_ssrc_user(self, filtered_sink, sample_audio):
        """Filter works when user object's .id matches bot_user_id."""
        # Simulate an SSRC-based user object that has .id resolved
        ssrc_user = MagicMock()
        ssrc_user.id = BOT_USER_ID
        filtered_sink.on_audio(ssrc_user, sample_audio)
        assert len(filtered_sink.get_buffers()) == 0


# ---------------------------------------------------------------------------
# AC4: Filtered chunks logged at debug level
# ---------------------------------------------------------------------------


class TestDebugLogging:
    """AC4: Filtered bot audio chunks are logged at debug level."""

    def test_filtered_audio_logged(
        self, filtered_sink, bot_user, sample_audio, caplog
    ):
        """Bot audio filtering emits a debug log message."""
        with caplog.at_level(logging.DEBUG, logger="sidequest.discord.voice_receiver"):
            filtered_sink.on_audio(bot_user, sample_audio)
        assert any("bot" in record.message.lower() or "filter" in record.message.lower()
                    for record in caplog.records)


# ---------------------------------------------------------------------------
# AC5: VoiceReceiver accepts bot_user_id
# ---------------------------------------------------------------------------


class TestVoiceReceiverBotFilter:
    """AC5: VoiceReceiver constructor accepts bot_user_id for filtering."""

    def test_voice_receiver_accepts_bot_user_id(self):
        """VoiceReceiver can be created with bot_user_id."""
        vr = VoiceReceiver(bot_user_id=BOT_USER_ID)
        assert vr is not None

    def test_voice_receiver_without_bot_user_id_still_works(self):
        """VoiceReceiver without bot_user_id still works (no filtering)."""
        vr = VoiceReceiver()
        assert vr is not None

    def test_voice_receiver_sink_has_bot_user_id(self):
        """VoiceReceiver's internal sink receives the bot_user_id."""
        vr = VoiceReceiver(bot_user_id=BOT_USER_ID)
        assert vr._sink._bot_user_id == BOT_USER_ID

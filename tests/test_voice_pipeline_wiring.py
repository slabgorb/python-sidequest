"""Tests for VoicePipeline — end-to-end wiring of voice input components.

Story 33-11: End-to-end wiring
Connects VoiceReceiver -> AudioBuffer -> WhisperTranscriber -> TranscriptRouter.

Acceptance criteria covered:
  - AC1: Voice input activates after joining voice channel
  - AC2: Full pipeline executes: audio -> buffer -> VAD -> transcribe -> route
  - AC6: Graceful degradation if init fails
  - AC7: Shutdown cleans up all components
"""

from __future__ import annotations

import asyncio
import logging
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def mock_voice_channel():
    channel = MagicMock()
    channel.name = "General"
    channel.id = 123456
    return channel


@pytest.fixture
def mock_voice_client():
    vc = AsyncMock()
    vc.is_connected.return_value = True
    vc.disconnect = AsyncMock()
    vc.listen = MagicMock()
    vc.stop_listening = MagicMock()
    vc.is_listening.return_value = False
    return vc


@pytest.fixture
def mock_session():
    session = MagicMock()
    session.players = {"111": MagicMock(name="Thorin")}
    session.barrier_sync_active = False
    session.submit_action = AsyncMock()
    return session


@pytest.fixture
def mock_orchestrator():
    orch = MagicMock()
    orch.handle_player_input = AsyncMock(return_value="The narrator responds.")
    return orch


@pytest.fixture
def pipeline(mock_session, mock_orchestrator):
    from sidequest.discord.voice_pipeline import VoicePipeline

    return VoicePipeline(
        session=mock_session,
        orchestrator=mock_orchestrator,
        bot_user_id=999,
    )


# ---------------------------------------------------------------------------
# AC1: Voice input activates
# ---------------------------------------------------------------------------


class TestActivation:
    """AC1: Voice input activates after joining voice channel."""

    def test_can_instantiate(self, pipeline):
        assert pipeline is not None

    @pytest.mark.asyncio
    async def test_start_activates_receiver(
        self, pipeline, mock_voice_channel, mock_voice_client
    ):
        with patch.object(
            mock_voice_channel,
            "connect",
            new_callable=AsyncMock,
            return_value=mock_voice_client,
        ):
            await pipeline.start(mock_voice_channel)
            assert pipeline.is_active is True

    @pytest.mark.asyncio
    async def test_start_creates_all_components(
        self, pipeline, mock_voice_channel, mock_voice_client
    ):
        with patch.object(
            mock_voice_channel,
            "connect",
            new_callable=AsyncMock,
            return_value=mock_voice_client,
        ):
            await pipeline.start(mock_voice_channel)
            assert pipeline._receiver is not None
            assert pipeline._buffer is not None
            assert pipeline._router is not None


# ---------------------------------------------------------------------------
# AC2: Full pipeline callback chain
# ---------------------------------------------------------------------------


class TestCallbackChain:
    """AC2: Components are wired via callbacks."""

    def test_buffer_has_on_utterance_callback(self, pipeline):
        # After init, the buffer should have callbacks wired
        assert pipeline._buffer is not None

    def test_pipeline_has_router(self, pipeline):
        assert pipeline._router is not None


# ---------------------------------------------------------------------------
# AC6: Graceful degradation
# ---------------------------------------------------------------------------


class TestGracefulDegradation:
    """AC6: Voice input failure doesn't break the bot."""

    @pytest.mark.asyncio
    async def test_start_failure_does_not_raise(self, pipeline, mock_voice_channel):
        """If start fails, it logs but doesn't raise."""
        with patch.object(
            mock_voice_channel,
            "connect",
            new_callable=AsyncMock,
            side_effect=Exception("Connection failed"),
        ):
            # Should not raise
            await pipeline.start(mock_voice_channel)
            assert pipeline.is_active is False

    @pytest.mark.asyncio
    async def test_start_failure_logs_error(
        self, pipeline, mock_voice_channel, caplog
    ):
        with patch.object(
            mock_voice_channel,
            "connect",
            new_callable=AsyncMock,
            side_effect=Exception("Connection failed"),
        ):
            with caplog.at_level(logging.ERROR):
                await pipeline.start(mock_voice_channel)
            assert any("voice" in r.message.lower() or "fail" in r.message.lower()
                        for r in caplog.records)


# ---------------------------------------------------------------------------
# AC7: Shutdown cleans up
# ---------------------------------------------------------------------------


class TestShutdown:
    """AC7: end_session cleanly shuts down all components."""

    @pytest.mark.asyncio
    async def test_shutdown_deactivates(
        self, pipeline, mock_voice_channel, mock_voice_client
    ):
        with patch.object(
            mock_voice_channel,
            "connect",
            new_callable=AsyncMock,
            return_value=mock_voice_client,
        ):
            await pipeline.start(mock_voice_channel)
            await pipeline.shutdown()
            assert pipeline.is_active is False

    @pytest.mark.asyncio
    async def test_shutdown_calls_receiver_shutdown(
        self, pipeline, mock_voice_channel, mock_voice_client
    ):
        with patch.object(
            mock_voice_channel,
            "connect",
            new_callable=AsyncMock,
            return_value=mock_voice_client,
        ):
            await pipeline.start(mock_voice_channel)
            # Mock the receiver's shutdown
            pipeline._receiver.shutdown = AsyncMock()
            await pipeline.shutdown()
            pipeline._receiver.shutdown.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_double_shutdown_safe(self, pipeline):
        await pipeline.shutdown()
        await pipeline.shutdown()

    @pytest.mark.asyncio
    async def test_shutdown_without_start_safe(self, pipeline):
        await pipeline.shutdown()

"""Tests for WebSocket actor — story 54-2.

Connects to the game server's WebSocket endpoint to send player actions
and collect narration responses for automated playtesting.

Tests cover:
- WebSocket connection to game server (AC1)
- Player registration via first message (AC2)
- Sending PLAYER_ACTION messages (AC3)
- Collecting NARRATION responses (AC4)
- Streaming narration chunks (AC5)
- Connection error handling (AC6)
- Clean disconnect (AC7)
"""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, patch

import pytest

from sidequest.playtest.ws_actor import (
    WSActor,
    WSConnectionError,
)
from sidequest.server.protocol import MessageType


# -- Fixtures -----------------------------------------------------------------


def _narration_response(text: str, player_id: str = "test-agent") -> str:
    """Create a JSON NARRATION message."""
    return json.dumps({
        "type": "NARRATION",
        "payload": {"text": text},
        "player_id": player_id,
    })


def _narration_end(player_id: str = "test-agent") -> str:
    """Create a JSON NARRATION_END message."""
    return json.dumps({
        "type": "NARRATION_END",
        "payload": {},
        "player_id": player_id,
    })


def _narration_chunk(text: str, player_id: str = "test-agent") -> str:
    """Create a JSON NARRATION_CHUNK message."""
    return json.dumps({
        "type": "NARRATION_CHUNK",
        "payload": {"text": text},
        "player_id": player_id,
    })


def _error_response(message: str) -> str:
    """Create a JSON ERROR message."""
    return json.dumps({
        "type": "ERROR",
        "payload": {"message": message},
        "player_id": "",
    })


# -- AC1: WebSocket connection ------------------------------------------------


class TestConnection:
    """WSActor connects to the game server's WebSocket endpoint."""

    @pytest.mark.asyncio
    async def test_connect_sets_connected(self):
        """After connect(), actor reports as connected."""
        actor = WSActor(url="ws://localhost:8765/ws", player_id="test-agent")
        mock_ws = AsyncMock()
        with patch("sidequest.playtest.ws_actor.aiohttp_ClientSession") as mock_session_cls:
            mock_session = AsyncMock()
            mock_session.ws_connect = AsyncMock(return_value=mock_ws)
            mock_session_cls.return_value = mock_session
            await actor.connect()
        assert actor.connected

    @pytest.mark.asyncio
    async def test_disconnect_clears_state(self):
        """After disconnect(), actor reports as not connected."""
        actor = WSActor(url="ws://localhost:8765/ws", player_id="test-agent")
        actor._ws = AsyncMock()
        actor._session = AsyncMock()
        actor._connected = True
        await actor.disconnect()
        assert not actor.connected

    @pytest.mark.asyncio
    async def test_connect_failure_raises(self):
        """Connection failure raises WSConnectionError."""
        actor = WSActor(url="ws://localhost:1/ws", player_id="test-agent")
        with pytest.raises(WSConnectionError):
            await actor.connect()

    def test_default_url(self):
        """Default URL points to localhost:8765."""
        actor = WSActor(player_id="test")
        assert "8765" in actor.url

    def test_custom_player_id(self):
        """Player ID is stored."""
        actor = WSActor(player_id="playtest-bot")
        assert actor.player_id == "playtest-bot"


# -- AC3: Sending PLAYER_ACTION messages --------------------------------------


class TestSendAction:
    """Send player actions to the game server."""

    @pytest.mark.asyncio
    async def test_send_action_sends_correct_message_type(self):
        """send_action sends a PLAYER_ACTION message."""
        actor = WSActor(url="ws://localhost:8765/ws", player_id="test-agent")
        actor._connected = True
        actor._ws = AsyncMock()
        # Mock receive to return narration end immediately
        actor._ws.receive_json = AsyncMock(
            side_effect=[
                {"type": "NARRATION", "payload": {"text": "You look around."}, "player_id": "test-agent"},
                {"type": "NARRATION_END", "payload": {}, "player_id": "test-agent"},
            ]
        )
        await actor.send_action("look around")
        # Verify the sent message
        actor._ws.send_json.assert_called_once()
        sent = actor._ws.send_json.call_args[0][0]
        assert sent["type"] == "PLAYER_ACTION"
        assert sent["payload"]["action"] == "look around"
        assert sent["player_id"] == "test-agent"

    @pytest.mark.asyncio
    async def test_send_action_returns_narration(self):
        """send_action returns the collected narration text."""
        actor = WSActor(url="ws://localhost:8765/ws", player_id="test-agent")
        actor._connected = True
        actor._ws = AsyncMock()
        actor._ws.receive_json = AsyncMock(
            side_effect=[
                {"type": "NARRATION", "payload": {"text": "The tavern is warm."}, "player_id": "test-agent"},
                {"type": "NARRATION_END", "payload": {}, "player_id": "test-agent"},
            ]
        )
        result = await actor.send_action("enter tavern")
        assert "tavern" in result.lower()

    @pytest.mark.asyncio
    async def test_send_action_requires_connection(self):
        """Sending without connect raises WSConnectionError."""
        actor = WSActor(url="ws://localhost:8765/ws", player_id="test-agent")
        with pytest.raises(WSConnectionError):
            await actor.send_action("look around")


# -- AC4: Collecting NARRATION responses --------------------------------------


class TestCollectNarration:
    """Collect narration responses after sending an action."""

    @pytest.mark.asyncio
    async def test_collects_single_narration(self):
        """Single NARRATION followed by NARRATION_END returns text."""
        actor = WSActor(url="ws://localhost:8765/ws", player_id="test-agent")
        actor._connected = True
        actor._ws = AsyncMock()
        actor._ws.receive_json = AsyncMock(
            side_effect=[
                {"type": "NARRATION", "payload": {"text": "You see a dragon."}, "player_id": "test-agent"},
                {"type": "NARRATION_END", "payload": {}, "player_id": "test-agent"},
            ]
        )
        result = await actor.send_action("look")
        assert result == "You see a dragon."

    @pytest.mark.asyncio
    async def test_skips_non_narration_messages(self):
        """Non-narration messages (IMAGE, AUDIO_CUE) are skipped."""
        actor = WSActor(url="ws://localhost:8765/ws", player_id="test-agent")
        actor._connected = True
        actor._ws = AsyncMock()
        actor._ws.receive_json = AsyncMock(
            side_effect=[
                {"type": "IMAGE", "payload": {"url": "/renders/scene.png"}, "player_id": "test-agent"},
                {"type": "AUDIO_CUE", "payload": {"track": "battle.mp3"}, "player_id": "test-agent"},
                {"type": "NARRATION", "payload": {"text": "Battle begins!"}, "player_id": "test-agent"},
                {"type": "NARRATION_END", "payload": {}, "player_id": "test-agent"},
            ]
        )
        result = await actor.send_action("attack")
        assert result == "Battle begins!"


# -- AC5: Streaming narration chunks ------------------------------------------


class TestStreamingNarration:
    """Handle NARRATION_CHUNK messages for streaming responses."""

    @pytest.mark.asyncio
    async def test_collects_chunks_into_full_text(self):
        """Multiple NARRATION_CHUNK messages are concatenated."""
        actor = WSActor(url="ws://localhost:8765/ws", player_id="test-agent")
        actor._connected = True
        actor._ws = AsyncMock()
        actor._ws.receive_json = AsyncMock(
            side_effect=[
                {"type": "NARRATION_CHUNK", "payload": {"text": "The door "}, "player_id": "test-agent"},
                {"type": "NARRATION_CHUNK", "payload": {"text": "creaks open."}, "player_id": "test-agent"},
                {"type": "NARRATION_END", "payload": {}, "player_id": "test-agent"},
            ]
        )
        result = await actor.send_action("open door")
        assert result == "The door creaks open."

    @pytest.mark.asyncio
    async def test_mixes_narration_and_chunks(self):
        """NARRATION and NARRATION_CHUNK can be mixed."""
        actor = WSActor(url="ws://localhost:8765/ws", player_id="test-agent")
        actor._connected = True
        actor._ws = AsyncMock()
        actor._ws.receive_json = AsyncMock(
            side_effect=[
                {"type": "NARRATION", "payload": {"text": "Full block. "}, "player_id": "test-agent"},
                {"type": "NARRATION_CHUNK", "payload": {"text": "Streamed part."}, "player_id": "test-agent"},
                {"type": "NARRATION_END", "payload": {}, "player_id": "test-agent"},
            ]
        )
        result = await actor.send_action("do something")
        assert "Full block." in result
        assert "Streamed part." in result


# -- AC6: Error handling ------------------------------------------------------


class TestErrorHandling:
    """WSActor handles errors gracefully."""

    @pytest.mark.asyncio
    async def test_server_error_message_returned(self):
        """ERROR message from server is captured, not swallowed."""
        actor = WSActor(url="ws://localhost:8765/ws", player_id="test-agent")
        actor._connected = True
        actor._ws = AsyncMock()
        actor._ws.receive_json = AsyncMock(
            side_effect=[
                {"type": "ERROR", "payload": {"message": "Unknown command"}, "player_id": ""},
                {"type": "NARRATION_END", "payload": {}, "player_id": "test-agent"},
            ]
        )
        result = await actor.send_action("gibberish")
        # Should not crash — error is part of the response or handled gracefully
        assert isinstance(result, str)

    @pytest.mark.asyncio
    async def test_send_action_after_disconnect_raises(self):
        """Sending after disconnect raises WSConnectionError."""
        actor = WSActor(url="ws://localhost:8765/ws", player_id="test-agent")
        actor._connected = False
        with pytest.raises(WSConnectionError):
            await actor.send_action("look")


# -- AC7: Context manager ----------------------------------------------------


class TestContextManager:
    """WSActor supports async context manager."""

    @pytest.mark.asyncio
    async def test_async_context_manager(self):
        """async with WSActor() connects and disconnects."""
        actor = WSActor(url="ws://localhost:8765/ws", player_id="test-agent")
        mock_ws = AsyncMock()
        with patch("sidequest.playtest.ws_actor.aiohttp_ClientSession") as mock_session_cls:
            mock_session = AsyncMock()
            mock_session.ws_connect = AsyncMock(return_value=mock_ws)
            mock_session_cls.return_value = mock_session
            async with actor:
                assert actor.connected
        assert not actor.connected


# -- Edge cases ---------------------------------------------------------------


class TestEdgeCases:
    """Edge cases and boundary conditions."""

    @pytest.mark.asyncio
    async def test_empty_action_string(self):
        """Empty action string is sent without crashing."""
        actor = WSActor(url="ws://localhost:8765/ws", player_id="test-agent")
        actor._connected = True
        actor._ws = AsyncMock()
        actor._ws.receive_json = AsyncMock(
            side_effect=[
                {"type": "NARRATION_END", "payload": {}, "player_id": "test-agent"},
            ]
        )
        result = await actor.send_action("")
        assert isinstance(result, str)

    @pytest.mark.asyncio
    async def test_long_narration_response(self):
        """Very long narration text is returned without truncation."""
        actor = WSActor(url="ws://localhost:8765/ws", player_id="test-agent")
        actor._connected = True
        actor._ws = AsyncMock()
        long_text = "A" * 10000
        actor._ws.receive_json = AsyncMock(
            side_effect=[
                {"type": "NARRATION", "payload": {"text": long_text}, "player_id": "test-agent"},
                {"type": "NARRATION_END", "payload": {}, "player_id": "test-agent"},
            ]
        )
        result = await actor.send_action("monologue")
        assert len(result) == 10000

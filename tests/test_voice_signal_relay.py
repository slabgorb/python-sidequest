"""Tests for VOICE_SIGNAL relay through game server WebSocket.

Story 57-32: WebRTC signaling through game server — VOICE_SIGNAL relay between browser peers.

Acceptance criteria covered:
  AC-1: Server relays offer to target
  AC-2: Server relays answer back
  AC-3: ICE candidates relayed
  AC-4: Missing target handled gracefully
"""

import json
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from sidequest.server.app import GameServer
from sidequest.server.protocol import GameMessage, MessageType


@pytest.fixture
def server():
    """Create a GameServer instance for testing."""
    srv = GameServer(genre="test", save_dir=None)
    return srv


def make_ws(closed=False):
    """Create a mock WebSocket."""
    ws = AsyncMock()
    ws.closed = closed
    ws.send_json = AsyncMock()
    return ws


class TestVoiceSignalDispatch:
    """VOICE_SIGNAL is routed from _dispatch to _handle_voice_signal."""

    @pytest.mark.asyncio
    async def test_dispatch_routes_voice_signal(self, server):
        """VOICE_SIGNAL messages reach _handle_voice_signal."""
        ws = make_ws()
        server.clients["sender"] = ws
        server.clients["target"] = make_ws()

        msg = GameMessage(
            type=MessageType.VOICE_SIGNAL,
            payload={"target": "target", "signal": {"type": "offer", "sdp": "test-sdp"}},
            player_id="sender",
        )

        # Should not raise — VOICE_SIGNAL is handled, not falling through to default
        await server._dispatch("sender", msg, ws)


class TestVoiceSignalRelayOffer:
    """AC-1: Server relays SDP offer to target peer."""

    @pytest.mark.asyncio
    async def test_offer_relayed_to_target(self, server):
        """Client A sends VOICE_SIGNAL offer targeting Client B. Server forwards it."""
        ws_a = make_ws()
        ws_b = make_ws()
        server.clients["player_a"] = ws_a
        server.clients["player_b"] = ws_b

        msg = GameMessage(
            type=MessageType.VOICE_SIGNAL,
            payload={
                "target": "player_b",
                "signal": {"type": "offer", "sdp": "sdp-offer-from-a"},
            },
            player_id="player_a",
        )

        await server._handle_voice_signal("player_a", msg, ws_a)

        # Target should receive the forwarded signal
        ws_b.send_json.assert_called_once()
        sent = ws_b.send_json.call_args[0][0]
        assert sent["type"] == MessageType.VOICE_SIGNAL.value
        assert sent["payload"]["from"] == "player_a"
        assert sent["payload"]["signal"]["type"] == "offer"
        assert sent["payload"]["signal"]["sdp"] == "sdp-offer-from-a"

    @pytest.mark.asyncio
    async def test_offer_not_sent_back_to_sender(self, server):
        """The sender should NOT receive their own signal back."""
        ws_a = make_ws()
        ws_b = make_ws()
        server.clients["player_a"] = ws_a
        server.clients["player_b"] = ws_b

        msg = GameMessage(
            type=MessageType.VOICE_SIGNAL,
            payload={
                "target": "player_b",
                "signal": {"type": "offer", "sdp": "sdp-offer"},
            },
            player_id="player_a",
        )

        await server._handle_voice_signal("player_a", msg, ws_a)

        # Sender should NOT have received anything
        ws_a.send_json.assert_not_called()


class TestVoiceSignalRelayAnswer:
    """AC-2: Server relays SDP answer back to initiator."""

    @pytest.mark.asyncio
    async def test_answer_relayed_to_target(self, server):
        """Client B sends VOICE_SIGNAL answer targeting Client A. Server forwards it."""
        ws_a = make_ws()
        ws_b = make_ws()
        server.clients["player_a"] = ws_a
        server.clients["player_b"] = ws_b

        msg = GameMessage(
            type=MessageType.VOICE_SIGNAL,
            payload={
                "target": "player_a",
                "signal": {"type": "answer", "sdp": "sdp-answer-from-b"},
            },
            player_id="player_b",
        )

        await server._handle_voice_signal("player_b", msg, ws_b)

        ws_a.send_json.assert_called_once()
        sent = ws_a.send_json.call_args[0][0]
        assert sent["type"] == MessageType.VOICE_SIGNAL.value
        assert sent["payload"]["from"] == "player_b"
        assert sent["payload"]["signal"]["type"] == "answer"
        assert sent["payload"]["signal"]["sdp"] == "sdp-answer-from-b"


class TestVoiceSignalRelayIce:
    """AC-3: ICE candidates relayed between peers."""

    @pytest.mark.asyncio
    async def test_ice_candidate_relayed(self, server):
        """ICE candidate from A is forwarded to B."""
        ws_a = make_ws()
        ws_b = make_ws()
        server.clients["player_a"] = ws_a
        server.clients["player_b"] = ws_b

        msg = GameMessage(
            type=MessageType.VOICE_SIGNAL,
            payload={
                "target": "player_b",
                "signal": {
                    "type": "candidate",
                    "candidate": {"candidate": "ice-candidate-1", "sdpMid": "0"},
                },
            },
            player_id="player_a",
        )

        await server._handle_voice_signal("player_a", msg, ws_a)

        ws_b.send_json.assert_called_once()
        sent = ws_b.send_json.call_args[0][0]
        assert sent["payload"]["signal"]["type"] == "candidate"
        assert sent["payload"]["signal"]["candidate"]["candidate"] == "ice-candidate-1"
        assert sent["payload"]["from"] == "player_a"


class TestVoiceSignalMissingTarget:
    """AC-4: Missing target handled gracefully."""

    @pytest.mark.asyncio
    async def test_missing_target_no_error(self, server):
        """Signal targeting disconnected player is dropped silently."""
        ws_a = make_ws()
        server.clients["player_a"] = ws_a
        # player_b is NOT in clients (disconnected)

        msg = GameMessage(
            type=MessageType.VOICE_SIGNAL,
            payload={
                "target": "player_b",
                "signal": {"type": "offer", "sdp": "sdp-offer"},
            },
            player_id="player_a",
        )

        # Should not raise
        await server._handle_voice_signal("player_a", msg, ws_a)

    @pytest.mark.asyncio
    async def test_missing_target_no_message_sent(self, server):
        """No message sent when target is missing."""
        ws_a = make_ws()
        server.clients["player_a"] = ws_a

        msg = GameMessage(
            type=MessageType.VOICE_SIGNAL,
            payload={
                "target": "player_b",
                "signal": {"type": "offer", "sdp": "sdp-offer"},
            },
            player_id="player_a",
        )

        await server._handle_voice_signal("player_a", msg, ws_a)

        # Sender should not receive any message either
        ws_a.send_json.assert_not_called()

    @pytest.mark.asyncio
    async def test_closed_target_no_message_sent(self, server):
        """No message sent when target WebSocket is closed."""
        ws_a = make_ws()
        ws_b = make_ws(closed=True)
        server.clients["player_a"] = ws_a
        server.clients["player_b"] = ws_b

        msg = GameMessage(
            type=MessageType.VOICE_SIGNAL,
            payload={
                "target": "player_b",
                "signal": {"type": "offer", "sdp": "sdp-offer"},
            },
            player_id="player_a",
        )

        await server._handle_voice_signal("player_a", msg, ws_a)

        ws_b.send_json.assert_not_called()

    @pytest.mark.asyncio
    async def test_no_target_field_graceful(self, server):
        """Signal with no target field is dropped silently."""
        ws_a = make_ws()
        server.clients["player_a"] = ws_a

        msg = GameMessage(
            type=MessageType.VOICE_SIGNAL,
            payload={
                "signal": {"type": "offer", "sdp": "sdp-offer"},
            },
            player_id="player_a",
        )

        # Should not raise
        await server._handle_voice_signal("player_a", msg, ws_a)

    @pytest.mark.asyncio
    async def test_empty_signal_relayed(self, server):
        """Signal with empty signal payload still gets relayed (no server-side validation)."""
        ws_a = make_ws()
        ws_b = make_ws()
        server.clients["player_a"] = ws_a
        server.clients["player_b"] = ws_b

        msg = GameMessage(
            type=MessageType.VOICE_SIGNAL,
            payload={
                "target": "player_b",
            },
            player_id="player_a",
        )

        await server._handle_voice_signal("player_a", msg, ws_a)

        ws_b.send_json.assert_called_once()
        sent = ws_b.send_json.call_args[0][0]
        assert sent["payload"]["signal"] == {}

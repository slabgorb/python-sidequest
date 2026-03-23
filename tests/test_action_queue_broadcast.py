"""Tests for action queue broadcast — story 52-4.

Players see each other's pending actions during the collect window.

Acceptance criteria:
  AC1: ACTION_QUEUE exists in protocol
  AC2: Broadcast fires on each submit
  AC3: Payload shape is correct
  AC4: Broadcast fires on flush (window_open: false)
  AC5: Player names resolved
  AC6: window_expires_at is a future timestamp
"""

from __future__ import annotations

import time
from unittest.mock import AsyncMock, MagicMock

import pytest

from sidequest.server.protocol import GameMessage, MessageType
from sidequest.server.collect_window import CollectWindow, PendingAction


# ---------------------------------------------------------------------------
# AC1: ACTION_QUEUE in protocol
# ---------------------------------------------------------------------------


class TestActionQueueProtocol:
    """AC1: ACTION_QUEUE message type exists."""

    def test_action_queue_exists(self):
        assert hasattr(MessageType, "ACTION_QUEUE")
        assert MessageType.ACTION_QUEUE.value == "ACTION_QUEUE"

    def test_round_trip_serialization(self):
        msg = GameMessage(
            type=MessageType.ACTION_QUEUE,
            payload={"pending": [], "window_open": True, "window_expires_at": 0.0},
        )
        d = msg.to_dict()
        restored = GameMessage.from_dict(d)
        assert restored.type == MessageType.ACTION_QUEUE
        assert restored.payload["window_open"] is True


# ---------------------------------------------------------------------------
# AC2: Broadcast fires on each submit
# ---------------------------------------------------------------------------


class TestBroadcastOnSubmit:
    """AC2: Each submit triggers a broadcast with the current queue."""

    @pytest.mark.asyncio
    async def test_broadcast_called_on_submit(self):
        broadcasts = []

        async def capture_broadcast():
            broadcasts.append("called")

        on_flush = AsyncMock()
        cw = CollectWindow(
            on_flush=on_flush,
            player_count=lambda: 2,
            broadcast_queue=capture_broadcast,
        )

        await cw.submit("player-1", "I grab the torch")
        assert len(broadcasts) == 1

        await cw.submit("player-2", "I draw my sword")
        assert len(broadcasts) == 2


# ---------------------------------------------------------------------------
# AC3: Payload shape
# ---------------------------------------------------------------------------


class TestPayloadShape:
    """AC3: ACTION_QUEUE payload has correct structure."""

    @pytest.mark.asyncio
    async def test_pending_action_fields(self):
        """PendingAction has all required fields."""
        action = PendingAction(
            player_id="player-1",
            action="I search",
            frame_tag="ACTION",
        )
        assert action.player_id == "player-1"
        assert action.action == "I search"
        assert action.frame_tag == "ACTION"
        assert action.submitted_at > 0

    def test_action_queue_payload_structure(self):
        """Verify expected payload keys for ACTION_QUEUE."""
        payload = {
            "pending": [
                {
                    "player_id": "player-abc",
                    "player_name": "Eryndal",
                    "action": "I search the bookshelf",
                    "frame_tag": "ACTION",
                    "submitted_at": 1742900000.123,
                }
            ],
            "window_open": True,
            "window_expires_at": 1742900003.123,
        }
        msg = GameMessage(type=MessageType.ACTION_QUEUE, payload=payload)
        d = msg.to_dict()
        assert d["payload"]["window_open"] is True
        assert len(d["payload"]["pending"]) == 1
        entry = d["payload"]["pending"][0]
        assert "player_id" in entry
        assert "player_name" in entry
        assert "action" in entry
        assert "frame_tag" in entry
        assert "submitted_at" in entry


# ---------------------------------------------------------------------------
# AC4: Broadcast on flush
# ---------------------------------------------------------------------------


class TestBroadcastOnFlush:
    """AC4: Flush sends a final broadcast with window_open: false."""

    @pytest.mark.asyncio
    async def test_broadcast_fires_on_flush(self):
        broadcasts = []

        async def capture_broadcast():
            broadcasts.append("called")

        on_flush = AsyncMock()
        cw = CollectWindow(
            on_flush=on_flush,
            player_count=lambda: 2,
            broadcast_queue=capture_broadcast,
        )

        await cw.submit("player-1", "I search")
        # One broadcast from submit
        assert len(broadcasts) == 1

        await cw.flush()
        # Second broadcast from flush (clearing the queue)
        assert len(broadcasts) == 2


# ---------------------------------------------------------------------------
# AC5: Player names resolved
# ---------------------------------------------------------------------------


class TestPlayerNameResolution:
    """AC5: Build ACTION_QUEUE payload with player names from server."""

    def test_build_queue_payload(self):
        """Helper function builds correct payload with player names."""
        from sidequest.server.action_queue import build_queue_payload

        pending = [
            PendingAction(player_id="p1", action="I search", frame_tag="ACTION"),
            PendingAction(player_id="p2", action="I guard", frame_tag="ACTION"),
        ]
        player_names = {"p1": "Eryndal", "p2": "Thandrel"}
        payload = build_queue_payload(
            pending, player_names, window_open=True, window_expires_at=time.time() + 3.0,
        )
        assert payload["window_open"] is True
        assert len(payload["pending"]) == 2
        assert payload["pending"][0]["player_name"] == "Eryndal"
        assert payload["pending"][1]["player_name"] == "Thandrel"

    def test_missing_player_name_falls_back(self):
        """Unknown player_id uses player_id as the name."""
        from sidequest.server.action_queue import build_queue_payload

        pending = [
            PendingAction(player_id="unknown-id", action="I look", frame_tag="ACTION"),
        ]
        payload = build_queue_payload(
            pending, {}, window_open=True, window_expires_at=time.time() + 3.0,
        )
        assert payload["pending"][0]["player_name"] == "unknown-id"


# ---------------------------------------------------------------------------
# AC6: window_expires_at is a future timestamp
# ---------------------------------------------------------------------------


class TestWindowExpiresAt:
    """AC6: window_expires_at is in the future when window is open."""

    @pytest.mark.asyncio
    async def test_expires_at_is_set(self):
        """CollectWindow.expires_at is set after submit in multi-player."""
        on_flush = AsyncMock()
        cw = CollectWindow(on_flush=on_flush, player_count=lambda: 2)

        await cw.submit("player-1", "I search")
        assert cw.expires_at is not None
        assert cw.expires_at > time.monotonic()

    @pytest.mark.asyncio
    async def test_expires_at_cleared_after_flush(self):
        """expires_at is None after flush."""
        on_flush = AsyncMock()
        cw = CollectWindow(on_flush=on_flush, player_count=lambda: 2)

        await cw.submit("player-1", "I search")
        await cw.flush()
        assert cw.expires_at is None

    def test_build_payload_has_expires_at(self):
        """build_queue_payload includes window_expires_at."""
        from sidequest.server.action_queue import build_queue_payload

        future = time.time() + 3.0
        payload = build_queue_payload([], {}, window_open=True, window_expires_at=future)
        assert payload["window_expires_at"] == future
        assert payload["window_expires_at"] > time.time()

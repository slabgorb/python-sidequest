"""Tests for CollectWindow — story 52-2.

Adaptive timer that batches player actions before narrator call.

Acceptance criteria:
  AC1: Solo player — zero delay (flush immediately)
  AC2: Two players — 3-second timer
  AC3: Timer resets on second submission
  AC4: Batch contains both actions
  AC5: Duplicate submission replaces previous
  AC6: Manual flush cancels timer and fires immediately
  AC7: Empty flush is a no-op
  AC8: Player count lookup is live
"""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest

from sidequest.server.collect_window import CollectWindow, PendingAction


# ---------------------------------------------------------------------------
# AC1: Solo player — zero delay
# ---------------------------------------------------------------------------


class TestSoloPlayerZeroDelay:
    """AC1: Solo player flushes immediately with no timer wait."""

    @pytest.mark.asyncio
    async def test_solo_flush_immediate(self):
        """When player_count == 1, on_flush is called within the same submit."""
        on_flush = AsyncMock()
        cw = CollectWindow(
            on_flush=on_flush,
            player_count=lambda: 1,
        )

        await cw.submit("player-1", "I open the door")
        on_flush.assert_called_once()

    @pytest.mark.asyncio
    async def test_solo_flush_contains_action(self):
        """Solo flush delivers the submitted action."""
        on_flush = AsyncMock()
        cw = CollectWindow(on_flush=on_flush, player_count=lambda: 1)

        await cw.submit("player-1", "I look around")
        batch = on_flush.call_args[0][0]
        assert len(batch) == 1
        assert batch[0].player_id == "player-1"
        assert batch[0].action == "I look around"


# ---------------------------------------------------------------------------
# AC2: Two players — 3-second timer
# ---------------------------------------------------------------------------


class TestTwoPlayerTimer:
    """AC2: Two-player session uses a 3-second timer."""

    @pytest.mark.asyncio
    async def test_timer_delay_is_3s(self):
        """With 2 players, the timer is 3 seconds."""
        on_flush = AsyncMock()
        cw = CollectWindow(on_flush=on_flush, player_count=lambda: 2)

        await cw.submit("player-1", "I search the room")
        # Flush should NOT have been called yet
        on_flush.assert_not_called()

        # Wait for the timer to fire
        await asyncio.sleep(3.1)
        on_flush.assert_called_once()

    @pytest.mark.asyncio
    async def test_four_players_5s_delay(self):
        """With 4+ players, the timer is 5 seconds."""
        on_flush = AsyncMock()
        cw = CollectWindow(on_flush=on_flush, player_count=lambda: 4)

        await cw.submit("player-1", "I search")
        on_flush.assert_not_called()

        await asyncio.sleep(3.5)
        on_flush.assert_not_called()  # Still within 5s window

        await asyncio.sleep(2.0)
        on_flush.assert_called_once()


# ---------------------------------------------------------------------------
# AC3: Timer resets on second submission
# ---------------------------------------------------------------------------


class TestTimerReset:
    """AC3: Timer resets when a new action arrives within the window."""

    @pytest.mark.asyncio
    async def test_timer_resets_on_second_submit(self):
        """Second submit resets the 3s timer from that point."""
        on_flush = AsyncMock()
        cw = CollectWindow(on_flush=on_flush, player_count=lambda: 2)

        await cw.submit("player-1", "I open the door")
        await asyncio.sleep(0.1)
        await cw.submit("player-2", "I draw my sword")

        # At 2.5s from second submit, flush should NOT have fired
        await asyncio.sleep(2.5)
        on_flush.assert_not_called()

        # At 3.1s from second submit, flush SHOULD have fired
        await asyncio.sleep(0.7)
        on_flush.assert_called_once()


# ---------------------------------------------------------------------------
# AC4: Batch contains both actions
# ---------------------------------------------------------------------------


class TestBatchContents:
    """AC4: on_flush receives all pending actions."""

    @pytest.mark.asyncio
    async def test_batch_has_both_players(self):
        """Two players submit; batch contains both actions."""
        on_flush = AsyncMock()
        cw = CollectWindow(on_flush=on_flush, player_count=lambda: 2)

        await cw.submit("player-1", "I grab the torch")
        await cw.submit("player-2", "I ready my crossbow")

        # Wait for timer
        await asyncio.sleep(3.2)
        on_flush.assert_called_once()
        batch = on_flush.call_args[0][0]
        assert len(batch) == 2
        ids = {a.player_id for a in batch}
        assert ids == {"player-1", "player-2"}

    @pytest.mark.asyncio
    async def test_pending_action_fields(self):
        """PendingAction has correct fields."""
        on_flush = AsyncMock()
        cw = CollectWindow(on_flush=on_flush, player_count=lambda: 1)

        await cw.submit("player-1", "I attack", frame_tag="ACTION")
        batch = on_flush.call_args[0][0]
        action = batch[0]
        assert isinstance(action, PendingAction)
        assert action.player_id == "player-1"
        assert action.action == "I attack"
        assert action.frame_tag == "ACTION"
        assert action.submitted_at > 0


# ---------------------------------------------------------------------------
# AC5: Duplicate submission replaces
# ---------------------------------------------------------------------------


class TestDuplicateSubmission:
    """AC5: Same player submitting twice replaces the first action."""

    @pytest.mark.asyncio
    async def test_duplicate_replaces(self):
        """Same player_id twice: only the second action appears in batch."""
        on_flush = AsyncMock()
        cw = CollectWindow(on_flush=on_flush, player_count=lambda: 2)

        await cw.submit("player-1", "I attack")
        await cw.submit("player-1", "I dodge")

        await asyncio.sleep(3.2)
        batch = on_flush.call_args[0][0]
        assert len(batch) == 1
        assert batch[0].action == "I dodge"


# ---------------------------------------------------------------------------
# AC6: Manual flush
# ---------------------------------------------------------------------------


class TestManualFlush:
    """AC6: flush() cancels timer and fires on_flush immediately."""

    @pytest.mark.asyncio
    async def test_manual_flush_fires_immediately(self):
        """Calling flush() delivers the batch without waiting for timer."""
        on_flush = AsyncMock()
        cw = CollectWindow(on_flush=on_flush, player_count=lambda: 2)

        await cw.submit("player-1", "I search the room")
        on_flush.assert_not_called()

        await cw.flush()
        on_flush.assert_called_once()
        batch = on_flush.call_args[0][0]
        assert len(batch) == 1


# ---------------------------------------------------------------------------
# AC7: Empty flush is a no-op
# ---------------------------------------------------------------------------


class TestEmptyFlush:
    """AC7: flush() with nothing pending does not call on_flush."""

    @pytest.mark.asyncio
    async def test_empty_flush_no_callback(self):
        """Fresh CollectWindow.flush() does not fire on_flush."""
        on_flush = AsyncMock()
        cw = CollectWindow(on_flush=on_flush, player_count=lambda: 2)

        await cw.flush()
        on_flush.assert_not_called()


# ---------------------------------------------------------------------------
# AC8: Player count lookup is live
# ---------------------------------------------------------------------------


class TestLivePlayerCount:
    """AC8: Timer delay updates when player_count changes between submits."""

    @pytest.mark.asyncio
    async def test_player_count_changes_delay(self):
        """When a third player joins mid-window, next timer uses updated count."""
        call_count = 0

        def dynamic_count():
            nonlocal call_count
            call_count += 1
            # First submit: 2 players (3s), second submit: 4 players (5s)
            return 2 if call_count <= 1 else 4

        on_flush = AsyncMock()
        cw = CollectWindow(on_flush=on_flush, player_count=dynamic_count)

        await cw.submit("player-1", "I search")
        await asyncio.sleep(0.1)
        await cw.submit("player-2", "I guard")

        # At 3.5s: would have fired under 3s, but second submit uses 5s
        await asyncio.sleep(3.5)
        on_flush.assert_not_called()

        # At 5.1s from second submit: should have fired
        await asyncio.sleep(1.7)
        on_flush.assert_called_once()


# ---------------------------------------------------------------------------
# Additional: broadcast_queue callback
# ---------------------------------------------------------------------------


class TestBroadcastQueue:
    """CollectWindow calls broadcast_queue on submit and flush."""

    @pytest.mark.asyncio
    async def test_broadcast_on_submit(self):
        """broadcast_queue is called when a player submits."""
        broadcast = AsyncMock()
        on_flush = AsyncMock()
        cw = CollectWindow(
            on_flush=on_flush,
            player_count=lambda: 2,
            broadcast_queue=broadcast,
        )

        await cw.submit("player-1", "I look around")
        broadcast.assert_called_once()

    @pytest.mark.asyncio
    async def test_broadcast_on_flush(self):
        """broadcast_queue is called after flush to clear the queue display."""
        broadcast = AsyncMock()
        on_flush = AsyncMock()
        cw = CollectWindow(
            on_flush=on_flush,
            player_count=lambda: 2,
            broadcast_queue=broadcast,
        )

        await cw.submit("player-1", "I search")
        broadcast.reset_mock()

        await cw.flush()
        broadcast.assert_called_once()

    @pytest.mark.asyncio
    async def test_pending_property(self):
        """The pending property returns current actions sorted by time."""
        on_flush = AsyncMock()
        cw = CollectWindow(on_flush=on_flush, player_count=lambda: 2)

        await cw.submit("player-1", "first")
        await cw.submit("player-2", "second")

        pending = cw.pending
        assert len(pending) == 2
        assert pending[0].player_id == "player-1"
        assert pending[1].player_id == "player-2"


# ---------------------------------------------------------------------------
# Lifecycle
# ---------------------------------------------------------------------------


class TestLifecycle:
    """CollectWindow start/stop lifecycle."""

    @pytest.mark.asyncio
    async def test_stop_cancels_timer(self):
        """stop() cancels any pending timer."""
        on_flush = AsyncMock()
        cw = CollectWindow(on_flush=on_flush, player_count=lambda: 2)

        await cw.submit("player-1", "I run")
        await cw.stop()

        await asyncio.sleep(3.5)
        on_flush.assert_not_called()

    @pytest.mark.asyncio
    async def test_stop_clears_pending(self):
        """stop() clears all pending actions."""
        on_flush = AsyncMock()
        cw = CollectWindow(on_flush=on_flush, player_count=lambda: 2)

        await cw.submit("player-1", "I run")
        await cw.stop()
        assert len(cw.pending) == 0

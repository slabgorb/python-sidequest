"""Collect window — adaptive timer that batches player actions before narrator call.

Groups concurrent player actions during a configurable delay window,
then flushes the batch to the narrator as a single turn. Timer resets
on each new submission. Delay scales with connected player count.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field


@dataclass
class PendingAction:
    """A player action waiting in the collect window."""

    player_id: str
    action: str
    frame_tag: str = ""
    submitted_at: float = field(default_factory=time.monotonic)


# Default timer table: delay based on connected player count
def _default_timer_for_count(player_count: int) -> float:
    """Return the collect window delay in seconds for a given player count."""
    if player_count <= 1:
        return 0.0
    if player_count <= 3:
        return 3.0
    return 5.0


class CollectWindow:
    """Server-side action batcher with adaptive timer.

    Args:
        on_flush: Async callback receiving the batched actions when the timer fires.
        player_count: Callable returning the current number of connected players.
        broadcast_queue: Async callback called after each submit to broadcast the pending queue.
        timer_for_count: Optional override for the delay-by-player-count function.
    """

    def __init__(
        self,
        on_flush: Callable[[list[PendingAction]], Awaitable[None]],
        player_count: Callable[[], int],
        broadcast_queue: Callable[[], Awaitable[None]] | None = None,
        timer_for_count: Callable[[int], float] | None = None,
    ) -> None:
        self._on_flush = on_flush
        self._player_count = player_count
        self._broadcast_queue = broadcast_queue
        self._timer_for_count = timer_for_count or _default_timer_for_count
        self._pending: dict[str, PendingAction] = {}
        self._timer_task: asyncio.Task | None = None
        self._expires_at: float | None = None

    @property
    def pending(self) -> list[PendingAction]:
        """Current pending actions, ordered by submission time."""
        return sorted(self._pending.values(), key=lambda a: a.submitted_at)

    @property
    def expires_at(self) -> float | None:
        """Monotonic timestamp when the current timer will fire, or None."""
        return self._expires_at

    async def submit(self, player_id: str, action: str, frame_tag: str = "") -> None:
        """Submit a player action into the collect window.

        Replaces any existing action from the same player (idempotent).
        Resets the timer based on the current player count.
        """
        self._pending[player_id] = PendingAction(
            player_id=player_id,
            action=action,
            frame_tag=frame_tag,
        )

        delay = self._timer_for_count(self._player_count())

        if delay <= 0:
            # Solo player or zero-delay: flush immediately
            await self._do_flush()
            return

        # Cancel existing timer and start a new one
        self._cancel_timer()
        self._expires_at = time.monotonic() + delay
        self._timer_task = asyncio.create_task(self._timer_countdown(delay))

        # Broadcast updated queue to all clients
        if self._broadcast_queue is not None:
            await self._broadcast_queue()

    async def flush(self) -> None:
        """Manually flush the collect window — cancels timer, fires callback."""
        if not self._pending:
            return
        await self._do_flush()

    async def start(self) -> None:
        """Lifecycle: start the collect window (no-op currently)."""

    async def stop(self) -> None:
        """Lifecycle: stop the collect window and cancel any pending timer."""
        self._cancel_timer()
        self._pending.clear()

    async def _timer_countdown(self, delay: float) -> None:
        """Wait for the delay, then flush."""
        try:
            await asyncio.sleep(delay)
            await self._do_flush()
        except asyncio.CancelledError:
            pass

    async def _do_flush(self) -> None:
        """Fire the on_flush callback and clear state."""
        self._cancel_timer()
        batch = self.pending  # sorted copy
        self._pending.clear()
        self._expires_at = None
        await self._on_flush(batch)

        # Broadcast cleared queue
        if self._broadcast_queue is not None:
            await self._broadcast_queue()

    def _cancel_timer(self) -> None:
        """Cancel the running timer task if any."""
        if self._timer_task is not None and not self._timer_task.done():
            self._timer_task.cancel()
            self._timer_task = None

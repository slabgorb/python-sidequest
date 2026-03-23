"""Idle timer — soft nudge when no player input for N seconds.

Server-side timer that detects player inactivity and triggers a narrator
nudge to keep the game moving. Intentionally a gentle ambient reminder,
not a forced turn or timeout.
"""

from __future__ import annotations

import asyncio
import logging
import os
from collections.abc import Awaitable, Callable

log = logging.getLogger(__name__)

DEFAULT_IDLE_TIMEOUT = 45.0
POLL_INTERVAL = 10.0
MIN_TIMEOUT = 10.0
MAX_TIMEOUT = 300.0


def _load_idle_timeout() -> float:
    """Load idle timeout from SQ_IDLE_TIMEOUT_SECONDS env var."""
    raw = os.environ.get("SQ_IDLE_TIMEOUT_SECONDS", "")
    if not raw:
        return DEFAULT_IDLE_TIMEOUT
    try:
        value = float(raw)
        if MIN_TIMEOUT <= value <= MAX_TIMEOUT:
            return value
        log.warning(
            "SQ_IDLE_TIMEOUT_SECONDS=%s out of range [%s, %s], using default %s",
            raw, MIN_TIMEOUT, MAX_TIMEOUT, DEFAULT_IDLE_TIMEOUT,
        )
        return DEFAULT_IDLE_TIMEOUT
    except ValueError:
        log.warning(
            "SQ_IDLE_TIMEOUT_SECONDS=%r is not a valid number, using default %s",
            raw, DEFAULT_IDLE_TIMEOUT,
        )
        return DEFAULT_IDLE_TIMEOUT


class IdleTimer:
    """Tracks player inactivity and fires a nudge callback.

    Args:
        on_idle: Async callback called when idle threshold is reached.
        has_clients: Callable returning whether any clients are connected.
        is_cinematic: Optional callable returning whether CINEMATIC mode is active.
        timeout: Override idle timeout (default: from env var or 45s).
    """

    def __init__(
        self,
        on_idle: Callable[[], Awaitable[None]],
        has_clients: Callable[[], bool],
        is_cinematic: Callable[[], bool] | None = None,
        timeout: float | None = None,
    ) -> None:
        self._on_idle = on_idle
        self._has_clients = has_clients
        self._is_cinematic = is_cinematic or (lambda: False)
        self._timeout = timeout if timeout is not None else _load_idle_timeout()
        self._last_input_at: float = 0.0
        self._task: asyncio.Task | None = None

    @property
    def timeout(self) -> float:
        """The idle timeout in seconds."""
        return self._timeout

    @property
    def last_input_at(self) -> float:
        """Monotonic timestamp of last player input."""
        return self._last_input_at

    def mark_input(self) -> None:
        """Reset the idle timer — call on every player input."""
        loop = asyncio.get_event_loop()
        self._last_input_at = loop.time()

    def start(self) -> None:
        """Start the idle check loop."""
        if self._task is not None:
            return
        self.mark_input()
        self._task = asyncio.create_task(self._check_loop())

    def stop(self) -> None:
        """Stop the idle check loop."""
        if self._task is not None:
            self._task.cancel()
            self._task = None

    async def _check_loop(self) -> None:
        """Poll for idle state every POLL_INTERVAL seconds."""
        try:
            while True:
                await asyncio.sleep(POLL_INTERVAL)
                await self._check_loop_once()
        except asyncio.CancelledError:
            pass

    async def _check_loop_once(self) -> None:
        """Single idle check — extracted for testability."""
        loop = asyncio.get_event_loop()
        elapsed = loop.time() - self._last_input_at

        if elapsed < self._timeout:
            return
        if not self._has_clients():
            return
        if self._is_cinematic():
            return

        await self._on_idle()
        # Reset to prevent double-prompt
        self._last_input_at = loop.time()

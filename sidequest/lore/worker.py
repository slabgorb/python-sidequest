"""LoreIndexWorker — async background queue for embedding and indexing lore fragments."""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Callable, Awaitable

from sidequest.lore.models import LoreFragment

logger = logging.getLogger(__name__)


class LoreIndexWorker:
    """Background worker that embeds and indexes lore fragments via asyncio.Queue."""

    def __init__(
        self,
        embed_fn: Callable[[str], Awaitable[list[float]]],
        store: Any = None,
    ) -> None:
        self._embed_fn = embed_fn
        self._store = store
        self._queue: asyncio.Queue[LoreFragment] = asyncio.Queue()
        self._task: asyncio.Task | None = None

    def enqueue(self, fragment: LoreFragment) -> None:
        """Add a fragment to the processing queue (non-blocking, sync)."""
        self._queue.put_nowait(fragment)

    def start(self) -> None:
        """Start the background processing loop."""
        self._task = asyncio.get_event_loop().create_task(self._run_loop())

    async def stop(self) -> None:
        """Cancel the background task and wait for it to finish."""
        if self._task is None:
            return
        self._task.cancel()
        try:
            await self._task
        except asyncio.CancelledError:
            pass
        self._task = None

    async def join(self) -> None:
        """Wait until all enqueued items have been processed."""
        await self._queue.join()

    def is_running(self) -> bool:
        """Check whether the background task is active."""
        return self._task is not None and not self._task.done()

    async def _run_loop(self) -> None:
        """Process fragments from the queue: embed then store."""
        while True:
            fragment = await self._queue.get()
            try:
                embedding = await self._embed_fn(fragment.content)
                if self._store is not None:
                    await self._store.insert(fragment, embedding)
            except Exception:
                logger.warning("Failed to process fragment %s", fragment.id, exc_info=True)
            finally:
                self._queue.task_done()

"""Async queue that processes StageCues through a Renderer in background."""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import Awaitable, Callable

log = logging.getLogger(__name__)

from sidequest.renderer.base import Renderer
from sidequest.renderer.models import RenderResult, StageCue

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sidequest.media.cache import SceneCache


class RenderQueue:
    """Async queue that processes StageCues through a Renderer in background."""

    def __init__(
        self,
        renderer: Renderer,
        on_complete: Callable[[RenderResult], Awaitable[None]],
    ) -> None:
        self._renderer = renderer
        self._on_complete = on_complete
        self._queue: asyncio.Queue[StageCue] = asyncio.Queue()
        self._task: asyncio.Task[None] | None = None

    async def start(self) -> None:
        """Start the background worker."""
        self._task = asyncio.create_task(self._worker())

    async def stop(self) -> None:
        """Drain queue and stop the worker."""
        if self._task:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
            self._task = None

    async def submit(self, cue: StageCue) -> None:
        """Enqueue a render request."""
        await self._queue.put(cue)

    async def _worker(self) -> None:
        """Process cues one at a time (GPU is the bottleneck)."""
        while True:
            cue = await self._queue.get()
            log.info("RenderQueue processing cue: tier=%s subject=%s", cue.tier, cue.subject)
            try:
                result = await self._renderer.render(cue)
                log.info("RenderQueue cue complete: tier=%s path=%s", cue.tier, result.image_path)
                await self._on_complete(result)
            except Exception as exc:
                log.warning("Render failed for cue %s: %s", cue.tier, exc)
            finally:
                self._queue.task_done()


class CachedRenderQueue:
    """RenderQueue wrapper that checks SceneCache before rendering."""

    def __init__(
        self,
        renderer: Renderer,
        cache: SceneCache,
        on_complete: Callable[[RenderResult], Awaitable[None]],
    ) -> None:
        self._renderer = renderer
        self._cache = cache
        self._on_complete = on_complete
        self._queue: asyncio.Queue[StageCue] = asyncio.Queue()
        self._task: asyncio.Task[None] | None = None

    async def start(self) -> None:
        self._task = asyncio.create_task(self._worker())

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
            self._task = None

    async def submit(self, cue: StageCue) -> None:
        await self._queue.put(cue)

    async def _worker(self) -> None:
        while True:
            cue = await self._queue.get()
            try:
                cached = self._cache.get(cue)
                if cached is not None:
                    await self._on_complete(cached)
                else:
                    result = await self._renderer.render(cue)
                    self._cache.put(cue, result)
                    await self._on_complete(result)
            except Exception as exc:
                log.warning("Render failed for cue %s: %s", cue.tier, exc)
            finally:
                self._queue.task_done()

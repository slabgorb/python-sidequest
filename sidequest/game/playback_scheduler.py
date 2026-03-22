"""PlaybackScheduler core — priority queue, window estimation, and cancellation.

Story 30-1: Speculative pre-generation during voice playback windows (8-35s).
Story 30-4: Cancellation system for speculative work.
Story 30-5: Cache hit rate and utilization telemetry.
Story 30-6: Voice timing integration — actual TTS duration, interruption, telemetry.

The scheduler owns the priority queue, window timing, capacity overflow,
drama-weighted resource allocation, and task lifecycle (spawn/cancel).
"""

from __future__ import annotations

import asyncio
import heapq
import logging
import time
from dataclasses import dataclass, field
from enum import IntEnum
from typing import Any, Callable, Coroutine, Optional

from sidequest.game.speculative_task_protocol import SpeculativeTaskProtocol

logger = logging.getLogger(__name__)


class TaskPriority(IntEnum):
    """Standard priority levels for speculative tasks (lower = higher priority)."""

    NARRATOR_PREGEN = 1
    PLAYER_ACTION_PREGEN = 2
    WORLD_STATE = 3
    NPC_REACTION = 4
    IMAGE_PRERENDER = 5
    MUSIC_TRANSITION = 6
    TROPE_PROGRESSION = 7


@dataclass
class SpeculativeTask:
    """A unit of speculative work to run during a voice playback window."""

    priority: int
    name: str
    estimated_cost_ms: int
    coroutine_factory: Callable[..., Coroutine[Any, Any, Any]]


@dataclass
class WindowEstimate:
    """Estimated compute window available during voice playback."""

    voice_ms: int
    total_ms: int
    remaining_ms: int = field(init=False)

    def __post_init__(self) -> None:
        self.remaining_ms = self.total_ms

    def consume(self, cost_ms: int) -> None:
        """Subtract cost from remaining time, clamping at zero."""
        self.remaining_ms = max(0, self.remaining_ms - cost_ms)

    def can_fit(self, task: SpeculativeTask) -> bool:
        """Return True if the task fits within remaining window."""
        return task.estimated_cost_ms <= self.remaining_ms


_WINDOW_MIN_MS = 8_000
_WINDOW_MAX_MS = 35_000
_DELIBERATION_BUFFER_MS = 5_000
_DEFAULT_MAX_QUEUE = 20


class PlaybackScheduler:
    """Coordinates speculative pre-generation during voice playback."""

    def __init__(
        self,
        composer: Any,
        state: Any,
        max_queue_size: int = _DEFAULT_MAX_QUEUE,
    ) -> None:
        self._composer = composer
        self._state = state
        self._max_queue_size = max_queue_size
        self._queue: list[tuple[int, int, SpeculativeTask]] = []
        self._counter = 0  # Tie-breaker for FIFO on equal priority
        self._is_active = False
        self._current_window: WindowEstimate | None = None
        self._current_drama_weight: float | None = None
        self._speculative_cache: dict[str, str] = {}
        self._task_group: list[asyncio.Task[Any]] | None = None
        self._deadline: float | None = None
        self._voice_duration_ms: int = 0
        # No cache lock needed: asyncio is single-threaded and CPython dict
        # get/set are atomic, so concurrent coroutines cannot observe partial
        # writes to _speculative_cache.
        self._metrics: dict[str, int] = self._empty_metrics()

    @staticmethod
    def _empty_metrics() -> dict[str, int]:
        """Return a fresh zeroed metrics dict."""
        return {
            "cache_hits": 0,
            "cache_misses": 0,
            "tasks_spawned": 0,
            "tasks_completed": 0,
            "tasks_cancelled": 0,
            "tasks_self_cancelled": 0,
            "voice_duration_ms": 0,
            "tasks_completed_before_voice_end": 0,
        }

    # -- Properties ------------------------------------------------------------

    @property
    def queue_size(self) -> int:
        return len(self._queue)

    @property
    def max_queue_size(self) -> int:
        return self._max_queue_size

    @property
    def is_full(self) -> bool:
        return self.queue_size >= self._max_queue_size

    @property
    def is_active(self) -> bool:
        return self._is_active

    # -- Queue operations ------------------------------------------------------

    def enqueue(self, task: SpeculativeTask) -> bool:
        """Add a task to the priority queue. Returns False if rejected."""
        if self.is_full:
            # Find the lowest-priority (highest number) task in queue
            worst = max(self._queue, key=lambda entry: entry[0])
            if task.priority >= worst[0]:
                # New task is same or lower priority than worst — reject
                return False
            # Evict the worst task
            self._queue.remove(worst)
            heapq.heapify(self._queue)

        self._counter += 1
        heapq.heappush(self._queue, (task.priority, self._counter, task))
        return True

    def dequeue(self) -> Optional[SpeculativeTask]:
        """Remove and return the highest-priority task, or None if empty."""
        if not self._queue:
            return None
        _, _, task = heapq.heappop(self._queue)
        return task

    def clear(self) -> None:
        """Remove all enqueued tasks."""
        self._queue.clear()

    # -- Window estimation -----------------------------------------------------

    def estimate_window(self, duration_ms: int) -> WindowEstimate:
        """Estimate available compute window from voice playback duration."""
        duration_ms = max(0, duration_ms)
        total = duration_ms + _DELIBERATION_BUFFER_MS
        total = max(_WINDOW_MIN_MS, min(_WINDOW_MAX_MS, total))
        return WindowEstimate(voice_ms=max(0, duration_ms), total_ms=total)

    # -- Drama-weighted allocation ---------------------------------------------

    def allowed_task_categories(self, drama_weight: float) -> set[TaskPriority]:
        """Return the set of task priorities allowed at the given drama weight."""
        dw = max(0.0, min(1.0, drama_weight))
        allowed: set[TaskPriority] = {TaskPriority.NARRATOR_PREGEN}

        if dw >= 0.30:
            allowed |= {TaskPriority.WORLD_STATE, TaskPriority.MUSIC_TRANSITION}
        if dw >= 0.60:
            allowed.add(TaskPriority.IMAGE_PRERENDER)
        if dw >= 0.80:
            allowed |= {TaskPriority.NPC_REACTION, TaskPriority.TROPE_PROGRESSION}

        return allowed

    # -- Task spawning ---------------------------------------------------------

    def spawn_task(self, task: "SpeculativeTaskProtocol") -> None:
        """Spawn a speculative task in the background.

        Raises RuntimeError if the scheduler is not active.
        The task wrapper checks remaining window time and self-cancels
        if insufficient before running the expensive coroutine.
        """
        if not self._is_active:
            raise RuntimeError("Cannot spawn task when scheduler is not active")

        async def _run() -> None:
            # Self-cancellation: check real wall-clock time against deadline
            if self._deadline is not None:
                remaining_ms = (self._deadline - time.monotonic()) * 1000
                if task.estimated_cost_ms > remaining_ms:
                    logger.info(
                        "Self-cancel skip: task '%s' needs %dms "
                        "but only %.0fms remaining in window",
                        task.name,
                        task.estimated_cost_ms,
                        remaining_ms,
                    )
                    self._metrics["tasks_self_cancelled"] += 1
                    return
            await task.coroutine_factory()
            self._metrics["tasks_completed"] += 1
            if self._is_active and self._deadline is not None:
                if time.monotonic() < self._deadline:
                    self._metrics["tasks_completed_before_voice_end"] += 1

        self._metrics["tasks_spawned"] += 1
        t = asyncio.get_running_loop().create_task(_run())
        if self._task_group is not None:
            self._task_group.append(t)

    # -- Async lifecycle -------------------------------------------------------

    async def on_playback_start(self, duration_ms: int, drama_weight: float) -> None:
        """Begin the speculative work window.

        If a previous task group is still running (no prior on_player_input),
        cancel it before creating a fresh one to avoid orphaned tasks.
        Resets telemetry counters for the new cycle.
        """
        await self._cancel_task_group()
        self._metrics = self._empty_metrics()
        clamped_duration = max(0, duration_ms)
        self._voice_duration_ms = clamped_duration
        self._metrics["voice_duration_ms"] = clamped_duration
        self._current_window = self.estimate_window(duration_ms)
        self._current_drama_weight = drama_weight
        self._is_active = True
        self._task_group = []
        self._deadline = time.monotonic() + clamped_duration / 1000

        # Auto-enqueue speculative tasks based on combat state
        try:
            self._auto_enqueue_tasks(drama_weight)
        except (TypeError, AttributeError):
            pass

    def _auto_enqueue_tasks(self, drama_weight: float) -> None:
        """Auto-enqueue speculative tasks based on game state."""
        from sidequest.game.npc_speculative_task import NpcSpeculativeTask
        from sidequest.game.player_action_speculative_task import PlayerActionSpeculativeTask

        combat = getattr(self._state, "combat", None)
        if combat is None:
            return

        try:
            in_combat = bool(combat.in_combat)
        except (TypeError, AttributeError):
            in_combat = False

        # Non-combat: enqueue image pre-render if drama allows
        if not in_combat:
            if TaskPriority.IMAGE_PRERENDER in self.allowed_task_categories(drama_weight):
                render_queue = getattr(self, "_render_queue", None)
                if render_queue is not None:
                    from sidequest.game.image_prerender_task import ImagePreRenderTask

                    task = ImagePreRenderTask(
                        state=self._state,
                        render_queue=render_queue,
                        drama_weight=drama_weight,
                    )
                    self.enqueue(task)
            return

        if not in_combat:
            return

        turn_order = getattr(combat, "turn_order", [])
        current_idx = getattr(combat, "current_turn_index", 0)

        # AC5: Enqueue NPC task if NPC is next in turn order
        if turn_order and current_idx < len(turn_order) - 1:
            next_actor = turn_order[current_idx + 1]
            if next_actor != "player" and next_actor.startswith("npc"):
                npcs = getattr(self._state, "npcs", None)
                npc = npcs.get(next_actor) if npcs else None
                if npc is not None:
                    task = NpcSpeculativeTask(
                        npc_id=npc.id,
                        npc_name=npc.name,
                        action="attack",
                        composer=self._composer,
                        state=self._state,
                        drama_weight=drama_weight,
                    )
                    self.enqueue(task)

        # AC6: Enqueue 3 player action speculative tasks
        for action in ("attack", "defend", "flee"):
            task = PlayerActionSpeculativeTask(
                action=action,
                composer=self._composer,
                state=self._state,
                drama_weight=drama_weight,
            )
            self.enqueue(task)

    async def _cancel_task_group(self) -> None:
        """Cancel all tasks in the current group and clear it."""
        if self._task_group is not None:
            cancelled_count = 0
            for t in self._task_group:
                if not t.done():
                    t.cancel()
                    cancelled_count += 1
            self._metrics["tasks_cancelled"] += cancelled_count
            if self._task_group:
                results = await asyncio.gather(
                    *self._task_group, return_exceptions=True
                )
                for r in results:
                    if isinstance(r, Exception) and not isinstance(
                        r, asyncio.CancelledError
                    ):
                        logger.error("Speculative task failed: %s", r)
            self._task_group = None

    async def on_player_input(self) -> None:
        """Player acted — cancel remaining speculative work.

        Cancels all running tasks, waits for them to finish, and clears
        the task group. Safe to call when idle or multiple times.
        """
        await self._cancel_task_group()
        self._is_active = False
        self._deadline = None

    async def on_voice_interrupted(self) -> None:
        """Voice playback was interrupted (skip/mute) — cancel speculative work.

        Distinct from on_player_input: voice interruption means playback was
        cut short, while player input means the player took their next action.
        Both cancel speculative work, but they're separate telemetry events.
        Safe to call when idle or multiple times.
        """
        await self._cancel_task_group()
        self._is_active = False
        self._deadline = None

    # -- Cache -----------------------------------------------------------------

    def get_cached_response(self, key: str) -> Optional[str]:
        """Return cached speculative result, or None on miss."""
        result = self._speculative_cache.get(key)
        if result is not None:
            self._metrics["cache_hits"] += 1
        else:
            self._metrics["cache_misses"] += 1
        return result

    def get_metrics(self) -> dict[str, int]:
        """Return a snapshot of all telemetry counters."""
        return dict(self._metrics)

    def clear_cache(self) -> None:
        """Empty the speculative cache and reset metrics."""
        self._speculative_cache.clear()
        self._metrics = self._empty_metrics()

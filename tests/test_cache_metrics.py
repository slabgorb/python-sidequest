"""Tests for PlaybackScheduler cache hit rate and utilization telemetry.

Story 30-5: Speculative cache hit rate and utilization telemetry (1pt).

Acceptance criteria:
  AC1: Track cache hits vs misses in get_cached_response()
  AC2: Track total tasks spawned, completed, cancelled, and self-cancelled
  AC3: get_metrics() method returning a dict with all counters
  AC4: Metrics reset on clear_cache() or new playback cycle
  AC5: Test coverage for all counters
"""

from __future__ import annotations

import asyncio
import time
from unittest.mock import AsyncMock, MagicMock

import pytest

from sidequest.game.playback_scheduler import (
    PlaybackScheduler,
    SpeculativeTask,
    TaskPriority,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def mock_composer():
    return MagicMock()


@pytest.fixture
def mock_state():
    state = MagicMock()
    state.combat = MagicMock()
    state.combat.drama_weight = 0.5
    state.combat.in_combat = True
    return state


@pytest.fixture
def scheduler(mock_composer, mock_state):
    return PlaybackScheduler(composer=mock_composer, state=mock_state)


def _make_task(name: str = "test_task", cost_ms: int = 100, priority: int = TaskPriority.NARRATOR_PREGEN):
    return SpeculativeTask(
        priority=priority,
        name=name,
        estimated_cost_ms=cost_ms,
        coroutine_factory=AsyncMock(),
    )


# ---------------------------------------------------------------------------
# AC1: Cache hit/miss tracking
# ---------------------------------------------------------------------------


class TestCacheHitMissTracking:
    def test_cache_miss_increments_counter(self, scheduler):
        scheduler.get_cached_response("nonexistent")
        assert scheduler.get_metrics()["cache_misses"] == 1

    def test_cache_hit_increments_counter(self, scheduler):
        scheduler._speculative_cache["key"] = "value"
        scheduler.get_cached_response("key")
        assert scheduler.get_metrics()["cache_hits"] == 1

    def test_multiple_hits_and_misses(self, scheduler):
        scheduler._speculative_cache["a"] = "val_a"
        scheduler._speculative_cache["b"] = "val_b"

        scheduler.get_cached_response("a")  # hit
        scheduler.get_cached_response("b")  # hit
        scheduler.get_cached_response("c")  # miss
        scheduler.get_cached_response("d")  # miss
        scheduler.get_cached_response("a")  # hit

        m = scheduler.get_metrics()
        assert m["cache_hits"] == 3
        assert m["cache_misses"] == 2

    def test_hit_returns_value_and_miss_returns_none(self, scheduler):
        scheduler._speculative_cache["k"] = "v"
        assert scheduler.get_cached_response("k") == "v"
        assert scheduler.get_cached_response("missing") is None


# ---------------------------------------------------------------------------
# AC2: Task lifecycle counters
# ---------------------------------------------------------------------------


class TestTaskSpawnedCounter:
    @pytest.mark.asyncio
    async def test_spawn_increments_spawned(self, scheduler):
        await scheduler.on_playback_start(10_000, 0.5)
        task = _make_task()
        scheduler.spawn_task(task)
        assert scheduler.get_metrics()["tasks_spawned"] == 1

    @pytest.mark.asyncio
    async def test_multiple_spawns(self, scheduler):
        await scheduler.on_playback_start(10_000, 0.5)
        for i in range(3):
            scheduler.spawn_task(_make_task(name=f"t{i}"))
        assert scheduler.get_metrics()["tasks_spawned"] == 3


class TestTaskCompletedCounter:
    @pytest.mark.asyncio
    async def test_completed_task_increments_counter(self, scheduler):
        await scheduler.on_playback_start(10_000, 0.5)
        task = _make_task()
        scheduler.spawn_task(task)
        # Let the event loop run so the task completes
        await asyncio.sleep(0)
        assert scheduler.get_metrics()["tasks_completed"] == 1

    @pytest.mark.asyncio
    async def test_multiple_completions(self, scheduler):
        await scheduler.on_playback_start(10_000, 0.5)
        for i in range(3):
            scheduler.spawn_task(_make_task(name=f"t{i}"))
        await asyncio.sleep(0)
        assert scheduler.get_metrics()["tasks_completed"] == 3


class TestTaskCancelledCounter:
    @pytest.mark.asyncio
    async def test_cancel_running_tasks(self, scheduler):
        blocker = asyncio.Event()

        async def slow_work():
            await blocker.wait()

        await scheduler.on_playback_start(10_000, 0.5)
        task = SpeculativeTask(
            priority=TaskPriority.NARRATOR_PREGEN,
            name="slow",
            estimated_cost_ms=100,
            coroutine_factory=slow_work,
        )
        scheduler.spawn_task(task)
        await asyncio.sleep(0)  # let the task start

        await scheduler.on_player_input()  # cancels running tasks
        assert scheduler.get_metrics()["tasks_cancelled"] == 1

    @pytest.mark.asyncio
    async def test_already_done_tasks_not_counted_as_cancelled(self, scheduler):
        await scheduler.on_playback_start(10_000, 0.5)
        task = _make_task()
        scheduler.spawn_task(task)
        await asyncio.sleep(0)  # let task complete

        await scheduler.on_player_input()
        # Task already done, should not be counted as cancelled
        assert scheduler.get_metrics()["tasks_cancelled"] == 0


class TestTaskSelfCancelledCounter:
    @pytest.mark.asyncio
    async def test_self_cancel_when_deadline_exceeded(self, scheduler):
        await scheduler.on_playback_start(10_000, 0.5)
        # Set deadline in the past so self-cancel triggers
        scheduler._deadline = time.monotonic() - 1.0

        task = _make_task(cost_ms=5000)
        scheduler.spawn_task(task)
        await asyncio.sleep(0)  # let _run execute

        assert scheduler.get_metrics()["tasks_self_cancelled"] == 1
        assert scheduler.get_metrics()["tasks_completed"] == 0


# ---------------------------------------------------------------------------
# AC3: get_metrics() returns dict with all counters
# ---------------------------------------------------------------------------


class TestGetMetrics:
    def test_returns_all_keys(self, scheduler):
        m = scheduler.get_metrics()
        expected_keys = {
            "cache_hits",
            "cache_misses",
            "tasks_spawned",
            "tasks_completed",
            "tasks_cancelled",
            "tasks_self_cancelled",
            "voice_duration_ms",
            "tasks_completed_before_voice_end",
        }
        assert set(m.keys()) == expected_keys

    def test_initial_values_are_zero(self, scheduler):
        m = scheduler.get_metrics()
        assert all(v == 0 for v in m.values())

    def test_returns_snapshot_not_reference(self, scheduler):
        m = scheduler.get_metrics()
        m["cache_hits"] = 999
        assert scheduler.get_metrics()["cache_hits"] == 0


# ---------------------------------------------------------------------------
# AC4: Metrics reset on clear_cache() or new playback cycle
# ---------------------------------------------------------------------------


class TestMetricsReset:
    def test_clear_cache_resets_metrics(self, scheduler):
        scheduler._speculative_cache["k"] = "v"
        scheduler.get_cached_response("k")
        scheduler.get_cached_response("miss")
        assert scheduler.get_metrics()["cache_hits"] == 1

        scheduler.clear_cache()
        m = scheduler.get_metrics()
        assert all(v == 0 for v in m.values())

    @pytest.mark.asyncio
    async def test_on_playback_start_resets_metrics(self, scheduler):
        # Accumulate some metrics
        scheduler.get_cached_response("miss")
        assert scheduler.get_metrics()["cache_misses"] == 1

        await scheduler.on_playback_start(10_000, 0.5)
        m = scheduler.get_metrics()
        # Cache/task counters reset to 0; voice_duration_ms is set to the new value
        assert m["cache_misses"] == 0
        assert m["cache_hits"] == 0
        assert m["tasks_spawned"] == 0
        assert m["tasks_completed"] == 0
        assert m["tasks_cancelled"] == 0
        assert m["tasks_self_cancelled"] == 0

    @pytest.mark.asyncio
    async def test_metrics_accumulate_within_cycle(self, scheduler):
        await scheduler.on_playback_start(10_000, 0.5)

        scheduler.spawn_task(_make_task(name="t1"))
        scheduler.spawn_task(_make_task(name="t2"))
        await asyncio.sleep(0)

        scheduler._speculative_cache["x"] = "val"
        scheduler.get_cached_response("x")
        scheduler.get_cached_response("y")

        m = scheduler.get_metrics()
        assert m["tasks_spawned"] == 2
        assert m["tasks_completed"] == 2
        assert m["cache_hits"] == 1
        assert m["cache_misses"] == 1

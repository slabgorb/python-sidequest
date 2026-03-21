"""Tests for PlaybackScheduler cancellation system.

Story 30-4: Cancellation system for speculative work
TDD RED — all tests should FAIL until implementation exists.

When a player acts during voice playback, the scheduler must cancel all
running speculative tasks immediately (<50ms), preserve completed cache
entries, maintain cache consistency, and allow new playback to resume.

Acceptance criteria:
  AC1: TaskGroup cleanup on cancellation (cancel within 50ms)
  AC2: Cache state consistency during concurrent cancellation
  AC3: Re-enable new playback after cancellation
  AC4: Cancellation idempotency (no errors when idle)
  AC5: Task self-cancellation on time exhaustion
  AC6: Cancellation preserves cache hits from completed tasks
"""

from __future__ import annotations

import asyncio
import time
from unittest.mock import AsyncMock, MagicMock

import pytest

from sidequest.game.playback_scheduler import (
    PlaybackScheduler,
    SpeculativeTask,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def mock_composer():
    """Mock GamePromptComposer."""
    return MagicMock()


@pytest.fixture
def mock_state():
    """Mock GameState with combat drama_weight."""
    state = MagicMock()
    state.combat = MagicMock()
    state.combat.drama_weight = 0.5
    state.combat.in_combat = True
    return state


@pytest.fixture
def scheduler(mock_composer, mock_state):
    """PlaybackScheduler with default configuration."""
    return PlaybackScheduler(composer=mock_composer, state=mock_state)


def _make_task(
    priority: int = 1,
    name: str = "test_task",
    estimated_cost_ms: int = 1000,
    coroutine_factory=None,
) -> SpeculativeTask:
    """Helper to create a SpeculativeTask with optional custom coroutine."""
    if coroutine_factory is None:
        coroutine_factory = AsyncMock(return_value="result")
    return SpeculativeTask(
        priority=priority,
        name=name,
        estimated_cost_ms=estimated_cost_ms,
        coroutine_factory=coroutine_factory,
    )


async def _slow_task(duration_s: float = 5.0) -> str:
    """A coroutine that takes a long time — should be cancelled."""
    await asyncio.sleep(duration_s)
    return "slow_result"


async def _fast_task(cache: dict, key: str, value: str) -> str:
    """A coroutine that completes quickly and writes to cache."""
    cache[key] = value
    return value


async def _medium_task(cache: dict, key: str, value: str, delay: float = 0.5) -> str:
    """A coroutine that takes a bit and writes to cache."""
    await asyncio.sleep(delay)
    cache[key] = value
    return value


# ===========================================================================
# AC-1: TaskGroup Cleanup on Cancellation
# ===========================================================================


class TestTaskGroupCleanup:
    """TaskGroup is cancelled and cleared when player acts early."""

    @pytest.mark.asyncio
    async def test_on_player_input_cancels_running_tasks(self, scheduler):
        """Spawned tasks receive CancelledError when on_player_input() fires."""
        cancelled = []

        async def cancellable_task(name: str):
            try:
                await asyncio.sleep(10)
            except asyncio.CancelledError:
                cancelled.append(name)
                raise

        # Start playback and spawn 3 tasks with different durations
        await scheduler.on_playback_start(duration_ms=15_000, drama_weight=0.5)
        scheduler.spawn_task(
            _make_task(
                priority=1,
                name="task_a",
                coroutine_factory=lambda: cancellable_task("task_a"),
            )
        )
        scheduler.spawn_task(
            _make_task(
                priority=2,
                name="task_b",
                coroutine_factory=lambda: cancellable_task("task_b"),
            )
        )
        scheduler.spawn_task(
            _make_task(
                priority=3,
                name="task_c",
                coroutine_factory=lambda: cancellable_task("task_c"),
            )
        )

        # Give tasks a moment to start
        await asyncio.sleep(0.01)

        # Player types — cancel everything
        await scheduler.on_player_input()

        assert len(cancelled) == 3, f"Expected 3 cancellations, got {cancelled}"

    @pytest.mark.asyncio
    async def test_cancellation_completes_within_50ms(self, scheduler):
        """All tasks are cancelled within 50ms of on_player_input()."""
        await scheduler.on_playback_start(duration_ms=15_000, drama_weight=0.5)

        for i in range(3):
            scheduler.spawn_task(
                _make_task(
                    priority=i + 1,
                    name=f"slow_{i}",
                    estimated_cost_ms=5000,
                    coroutine_factory=lambda: _slow_task(10.0),
                )
            )

        await asyncio.sleep(0.01)

        start = time.monotonic()
        await scheduler.on_player_input()
        elapsed_ms = (time.monotonic() - start) * 1000

        assert elapsed_ms < 50, f"Cancellation took {elapsed_ms:.1f}ms, expected <50ms"

    @pytest.mark.asyncio
    async def test_task_group_reference_cleared_after_cancel(self, scheduler):
        """_task_group is set to None after cancellation."""
        await scheduler.on_playback_start(duration_ms=10_000, drama_weight=0.5)

        scheduler.spawn_task(
            _make_task(
                priority=1,
                name="t",
                coroutine_factory=lambda: _slow_task(5.0),
            )
        )
        await asyncio.sleep(0.01)
        await scheduler.on_player_input()

        assert scheduler._task_group is None


# ===========================================================================
# AC-2: Cache State Consistency During Concurrent Cancellation
# ===========================================================================


class TestCacheConsistency:
    """Cache never enters a partially-mutated state during cancellation."""

    @pytest.mark.asyncio
    async def test_concurrent_writes_and_cancel_produce_valid_cache(self, scheduler):
        """Cache reads always return valid complete values or None."""
        cache = scheduler._speculative_cache

        async def writing_task(key: str, value: str):
            """Simulates a task that writes to cache."""
            await asyncio.sleep(0.01)
            cache[key] = value
            await asyncio.sleep(5)  # Hold open to be cancelled

        await scheduler.on_playback_start(duration_ms=15_000, drama_weight=0.5)

        scheduler.spawn_task(
            _make_task(
                priority=1,
                name="writer_a",
                coroutine_factory=lambda: writing_task("key_a", "value_a"),
            )
        )
        scheduler.spawn_task(
            _make_task(
                priority=2,
                name="writer_b",
                coroutine_factory=lambda: writing_task("key_b", "value_b"),
            )
        )

        # Let writes happen
        await asyncio.sleep(0.05)

        # Cancel mid-flight
        await scheduler.on_player_input()

        # Reads must be valid (complete value or None)
        for key in ["key_a", "key_b"]:
            result = scheduler.get_cached_response(key)
            assert result is None or isinstance(result, str)

    @pytest.mark.asyncio
    async def test_cache_reads_are_atomic_without_lock(self, scheduler):
        """Cache uses a plain dict — reads are atomic under asyncio's single-threaded
        event loop and CPython's atomic dict get/set, so no lock is needed."""
        # Verify cache is a plain dict (no lock indirection)
        assert isinstance(scheduler._speculative_cache, dict)
        # Concurrent write + read must always yield a complete value or None
        scheduler._speculative_cache["key"] = "complete_value"
        result = scheduler.get_cached_response("key")
        assert result == "complete_value" or result is None


# ===========================================================================
# AC-3: Re-enable New Playback After Cancellation
# ===========================================================================


class TestPlaybackReenablement:
    """New playback can start after cancellation."""

    @pytest.mark.asyncio
    async def test_new_playback_after_cancel_creates_fresh_task_group(self, scheduler):
        """After cancel → new on_playback_start() → new task_group is usable."""
        # First cycle
        await scheduler.on_playback_start(duration_ms=10_000, drama_weight=0.5)
        scheduler.spawn_task(
            _make_task(
                priority=1,
                name="first_cycle",
                coroutine_factory=lambda: _slow_task(5.0),
            )
        )
        await asyncio.sleep(0.01)
        await scheduler.on_player_input()

        # Second cycle
        await scheduler.on_playback_start(duration_ms=12_000, drama_weight=0.6)

        ran = False

        async def marker_task():
            nonlocal ran
            ran = True

        scheduler.spawn_task(
            _make_task(
                priority=1,
                name="second_cycle",
                coroutine_factory=marker_task,
            )
        )

        # Let the marker task run
        await asyncio.sleep(0.1)
        await scheduler.on_player_input()

        assert ran, "Task in second playback cycle should have executed"

    @pytest.mark.asyncio
    async def test_scheduler_is_active_after_new_playback(self, scheduler):
        """Scheduler re-enters active state after cancel + new playback."""
        await scheduler.on_playback_start(duration_ms=10_000, drama_weight=0.5)
        await scheduler.on_player_input()
        assert scheduler.is_active is False

        await scheduler.on_playback_start(duration_ms=10_000, drama_weight=0.5)
        assert scheduler.is_active is True


# ===========================================================================
# AC-4: Cancellation Idempotency
# ===========================================================================


class TestCancellationIdempotency:
    """on_player_input() is safe to call in any state without raising."""

    @pytest.mark.asyncio
    async def test_cancel_when_idle_no_error(self, scheduler):
        """on_player_input() when no playback is active doesn't raise."""
        await scheduler.on_player_input()
        assert scheduler.is_active is False

    @pytest.mark.asyncio
    async def test_cancel_twice_no_error(self, scheduler):
        """Double on_player_input() doesn't raise."""
        await scheduler.on_playback_start(duration_ms=10_000, drama_weight=0.5)
        await scheduler.on_player_input()
        await scheduler.on_player_input()
        assert scheduler.is_active is False

    @pytest.mark.asyncio
    async def test_cancel_without_spawned_tasks_no_error(self, scheduler):
        """on_player_input() after on_playback_start() but with no spawned tasks."""
        await scheduler.on_playback_start(duration_ms=10_000, drama_weight=0.5)
        # No tasks spawned
        await scheduler.on_player_input()
        assert scheduler.is_active is False

    @pytest.mark.asyncio
    async def test_cancel_after_all_tasks_completed_no_error(self, scheduler):
        """Cancelling when all spawned tasks already finished is safe."""
        completed = False

        async def instant_task():
            nonlocal completed
            completed = True

        await scheduler.on_playback_start(duration_ms=10_000, drama_weight=0.5)
        scheduler.spawn_task(
            _make_task(
                priority=1,
                name="instant",
                coroutine_factory=instant_task,
            )
        )
        # Let it complete
        await asyncio.sleep(0.1)
        assert completed

        # Cancel after completion — should not raise
        await scheduler.on_player_input()
        assert scheduler.is_active is False


# ===========================================================================
# AC-5: Task Self-Cancellation on Time Exhaustion
# ===========================================================================


class TestSelfCancellation:
    """Tasks check remaining window time and exit early if insufficient."""

    @pytest.mark.asyncio
    async def test_task_exits_early_when_window_too_short(self, scheduler):
        """A task needing 5s in a 2s window cancels itself before starting work."""
        work_started = False

        async def expensive_task():
            nonlocal work_started
            work_started = True
            await asyncio.sleep(5)
            return "expensive_result"

        # Small window — 2 second voice playback
        await scheduler.on_playback_start(duration_ms=2_000, drama_weight=0.5)

        scheduler.spawn_task(
            _make_task(
                priority=1,
                name="too_expensive",
                estimated_cost_ms=5_000,
                coroutine_factory=expensive_task,
            )
        )

        await asyncio.sleep(0.2)
        await scheduler.on_player_input()

        assert not work_started, (
            "Expensive task should self-cancel before starting work "
            "when window is too short"
        )

    @pytest.mark.asyncio
    async def test_task_runs_when_window_sufficient(self, scheduler):
        """A task that fits in the window runs normally."""
        work_started = False

        async def cheap_task():
            nonlocal work_started
            work_started = True
            return "cheap_result"

        # Large window
        await scheduler.on_playback_start(duration_ms=20_000, drama_weight=0.5)

        scheduler.spawn_task(
            _make_task(
                priority=1,
                name="affordable",
                estimated_cost_ms=1_000,
                coroutine_factory=cheap_task,
            )
        )

        await asyncio.sleep(0.1)
        await scheduler.on_player_input()

        assert work_started, "Cheap task should run when window is sufficient"

    @pytest.mark.asyncio
    async def test_self_cancelled_task_logs_reason(self, scheduler, caplog):
        """Self-cancelled tasks log that they exited due to time exhaustion."""
        import logging

        with caplog.at_level(logging.INFO):
            await scheduler.on_playback_start(duration_ms=1_000, drama_weight=0.5)
            scheduler.spawn_task(
                _make_task(
                    priority=1,
                    name="too_slow",
                    estimated_cost_ms=15_000,
                    coroutine_factory=lambda: _slow_task(15.0),
                )
            )
            await asyncio.sleep(0.1)
            await scheduler.on_player_input()

        # Should log something about time exhaustion / self-cancellation
        cancel_logs = [
            r for r in caplog.records
            if "too_slow" in r.message and ("cancel" in r.message.lower() or "skip" in r.message.lower())
        ]
        assert len(cancel_logs) > 0, (
            "Expected log entry about self-cancellation of 'too_slow' task"
        )


# ===========================================================================
# AC-6: Cancellation Preserves Cache Hits from Completed Tasks
# ===========================================================================


class TestCachePreservation:
    """Completed task results survive sibling cancellation."""

    @pytest.mark.asyncio
    async def test_fast_task_cache_survives_sibling_cancel(self, scheduler):
        """Task 1 (fast) completes and caches; tasks 2-3 (slow) are cancelled.
        Cache retains task 1's result."""

        async def fast_cacher():
            scheduler._speculative_cache["attack"] = "The orc staggers!"
            return "The orc staggers!"

        await scheduler.on_playback_start(duration_ms=15_000, drama_weight=0.5)

        # Task 1 — fast, completes before cancel
        scheduler.spawn_task(
            _make_task(
                priority=1,
                name="fast_narrator",
                estimated_cost_ms=500,
                coroutine_factory=fast_cacher,
            )
        )
        # Tasks 2 and 3 — slow, will be cancelled
        scheduler.spawn_task(
            _make_task(
                priority=2,
                name="slow_npc",
                estimated_cost_ms=5000,
                coroutine_factory=lambda: _slow_task(5.0),
            )
        )
        scheduler.spawn_task(
            _make_task(
                priority=3,
                name="slow_world",
                estimated_cost_ms=5000,
                coroutine_factory=lambda: _slow_task(5.0),
            )
        )

        # Let fast task complete
        await asyncio.sleep(0.1)

        # Player acts
        await scheduler.on_player_input()

        # Fast task's cache entry must survive
        result = scheduler.get_cached_response("attack")
        assert result == "The orc staggers!", (
            f"Expected cached result from completed task, got {result!r}"
        )

    @pytest.mark.asyncio
    async def test_cancelled_task_does_not_corrupt_existing_cache(self, scheduler):
        """A cancelled task doesn't remove or overwrite completed cache entries."""
        # Pre-seed cache as if an earlier task completed
        scheduler._speculative_cache["defend"] = "Shield raised!"

        async def overwriter():
            await asyncio.sleep(0.5)
            # If not cancelled, this would overwrite
            scheduler._speculative_cache["defend"] = "CORRUPTED"

        await scheduler.on_playback_start(duration_ms=15_000, drama_weight=0.5)
        scheduler.spawn_task(
            _make_task(
                priority=1,
                name="overwriter",
                coroutine_factory=overwriter,
            )
        )

        await asyncio.sleep(0.05)  # Before overwriter finishes
        await scheduler.on_player_input()

        assert scheduler.get_cached_response("defend") == "Shield raised!"

    @pytest.mark.asyncio
    async def test_multiple_completed_tasks_all_cached(self, scheduler):
        """Multiple fast tasks all contribute to cache before cancel."""

        async def cache_writer(key: str, value: str):
            scheduler._speculative_cache[key] = value

        await scheduler.on_playback_start(duration_ms=15_000, drama_weight=0.5)

        scheduler.spawn_task(
            _make_task(
                priority=1,
                name="narrator",
                coroutine_factory=lambda: cache_writer("attack", "Sword strikes!"),
            )
        )
        scheduler.spawn_task(
            _make_task(
                priority=2,
                name="npc",
                coroutine_factory=lambda: cache_writer("flee", "You run away!"),
            )
        )
        scheduler.spawn_task(
            _make_task(
                priority=3,
                name="slow_bg",
                coroutine_factory=lambda: _slow_task(5.0),
            )
        )

        await asyncio.sleep(0.1)
        await scheduler.on_player_input()

        assert scheduler.get_cached_response("attack") == "Sword strikes!"
        assert scheduler.get_cached_response("flee") == "You run away!"


# ===========================================================================
# Integration: spawn_task method existence
# ===========================================================================


class TestSpawnTaskInterface:
    """PlaybackScheduler must expose a spawn_task() method for the cancellation system."""

    def test_spawn_task_method_exists(self, scheduler):
        """spawn_task() is a callable method on PlaybackScheduler."""
        assert hasattr(scheduler, "spawn_task"), (
            "PlaybackScheduler must have a spawn_task() method"
        )
        assert callable(scheduler.spawn_task)

    @pytest.mark.asyncio
    async def test_spawn_task_requires_active_scheduler(self, scheduler):
        """spawn_task() raises or rejects when scheduler is not active."""
        task = _make_task(priority=1, name="orphan")
        with pytest.raises((RuntimeError, ValueError)):
            scheduler.spawn_task(task)

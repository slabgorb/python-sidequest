"""Tests for PlaybackScheduler core — priority queue and window estimation.

Story 30-1: PlaybackScheduler core — priority queue and window estimation
TDD RED — all tests should FAIL until implementation exists.

PlaybackScheduler is the coordinator that receives a signal when voice
playback starts, estimates the available compute window (8-35s), and fires
speculative tasks in priority order. It owns the priority queue, window
timing, capacity overflow, and drama-weighted resource allocation.

Acceptance criteria:
  AC1: Priority queue implementation for speculative work items
  AC2: Voice playback window estimation (8-35 second window)
  AC3: Configurable queue capacity with overflow handling
  AC4: Window timing respects drama-weighted resource allocation
  AC5: Full test coverage for all priority queue operations

PRD: docs/prd-playback-scheduler.md
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from sidequest.game.playback_scheduler import (
    PlaybackScheduler,
    SpeculativeTask,
    TaskPriority,
    WindowEstimate,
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


@pytest.fixture
def scheduler_small_capacity(mock_composer, mock_state):
    """PlaybackScheduler with small queue capacity for overflow tests."""
    return PlaybackScheduler(
        composer=mock_composer, state=mock_state, max_queue_size=3
    )


def _make_task(
    priority: int = 1,
    name: str = "test_task",
    estimated_cost_ms: int = 1000,
) -> SpeculativeTask:
    """Helper to create a SpeculativeTask."""
    return SpeculativeTask(
        priority=priority,
        name=name,
        estimated_cost_ms=estimated_cost_ms,
        coroutine_factory=AsyncMock(return_value="result"),
    )


# ===========================================================================
# AC1: Priority queue implementation for speculative work items
# ===========================================================================


class TestPriorityQueueBasic:
    """Priority queue accepts, orders, and yields speculative tasks."""

    def test_scheduler_can_be_created(self, scheduler):
        """PlaybackScheduler instantiates without error."""
        assert scheduler is not None

    def test_enqueue_single_task(self, scheduler):
        """A single task can be enqueued."""
        task = _make_task(priority=1, name="narrator_pregen")
        scheduler.enqueue(task)
        assert scheduler.queue_size == 1

    def test_enqueue_multiple_tasks(self, scheduler):
        """Multiple tasks can be enqueued."""
        for i in range(5):
            scheduler.enqueue(_make_task(priority=i + 1, name=f"task_{i}"))
        assert scheduler.queue_size == 5

    def test_dequeue_returns_highest_priority_first(self, scheduler):
        """Tasks dequeue in priority order (lower number = higher priority)."""
        scheduler.enqueue(_make_task(priority=3, name="low"))
        scheduler.enqueue(_make_task(priority=1, name="high"))
        scheduler.enqueue(_make_task(priority=2, name="mid"))

        first = scheduler.dequeue()
        assert first.name == "high"

        second = scheduler.dequeue()
        assert second.name == "mid"

        third = scheduler.dequeue()
        assert third.name == "low"

    def test_dequeue_empty_returns_none(self, scheduler):
        """Dequeue on empty queue returns None, not an exception."""
        result = scheduler.dequeue()
        assert result is None

    def test_queue_size_after_dequeue(self, scheduler):
        """Queue size decrements after dequeue."""
        scheduler.enqueue(_make_task(priority=1, name="a"))
        scheduler.enqueue(_make_task(priority=2, name="b"))
        assert scheduler.queue_size == 2

        scheduler.dequeue()
        assert scheduler.queue_size == 1

    def test_clear_empties_queue(self, scheduler):
        """clear() removes all enqueued tasks."""
        for i in range(5):
            scheduler.enqueue(_make_task(priority=i, name=f"t{i}"))
        scheduler.clear()
        assert scheduler.queue_size == 0

    def test_same_priority_fifo(self, scheduler):
        """Tasks with identical priority dequeue in FIFO order."""
        scheduler.enqueue(_make_task(priority=1, name="first"))
        scheduler.enqueue(_make_task(priority=1, name="second"))
        scheduler.enqueue(_make_task(priority=1, name="third"))

        assert scheduler.dequeue().name == "first"
        assert scheduler.dequeue().name == "second"
        assert scheduler.dequeue().name == "third"


class TestTaskPriorityEnum:
    """TaskPriority enum defines the standard priority levels from the PRD."""

    def test_narrator_pregen_is_highest(self):
        """Speculative narrator pre-gen is priority 1 (highest)."""
        assert TaskPriority.NARRATOR_PREGEN == 1

    def test_player_action_pregen(self):
        """Player action pre-gen is priority 2."""
        assert TaskPriority.PLAYER_ACTION_PREGEN == 2

    def test_world_state_update(self):
        """World state update is priority 3."""
        assert TaskPriority.WORLD_STATE == 3

    def test_npc_reaction(self):
        """NPC reaction pre-gen is priority 4."""
        assert TaskPriority.NPC_REACTION == 4

    def test_image_prerender(self):
        """Image pre-render is priority 5."""
        assert TaskPriority.IMAGE_PRERENDER == 5

    def test_music_transition(self):
        """Music transition is priority 6."""
        assert TaskPriority.MUSIC_TRANSITION == 6

    def test_trope_progression(self):
        """Trope progression is priority 7 (lowest)."""
        assert TaskPriority.TROPE_PROGRESSION == 7

    def test_priorities_are_ordered(self):
        """All priorities maintain strict ordering."""
        ordered = [
            TaskPriority.NARRATOR_PREGEN,
            TaskPriority.PLAYER_ACTION_PREGEN,
            TaskPriority.WORLD_STATE,
            TaskPriority.NPC_REACTION,
            TaskPriority.IMAGE_PRERENDER,
            TaskPriority.MUSIC_TRANSITION,
            TaskPriority.TROPE_PROGRESSION,
        ]
        for i in range(len(ordered) - 1):
            assert ordered[i] < ordered[i + 1]


# ===========================================================================
# AC2: Voice playback window estimation (8-35 second window)
# ===========================================================================


class TestWindowEstimation:
    """Window estimation calculates available compute time from voice duration."""

    def test_estimate_from_duration_ms(self, scheduler):
        """Basic window estimate from a voice duration."""
        estimate = scheduler.estimate_window(duration_ms=10_000)
        assert isinstance(estimate, WindowEstimate)

    def test_window_includes_voice_duration(self, scheduler):
        """Window voice_ms matches the input duration."""
        estimate = scheduler.estimate_window(duration_ms=12_000)
        assert estimate.voice_ms == 12_000

    def test_window_includes_deliberation_buffer(self, scheduler):
        """Window adds estimated player deliberation time beyond voice."""
        estimate = scheduler.estimate_window(duration_ms=10_000)
        # Total should exceed voice duration (deliberation buffer added)
        assert estimate.total_ms > estimate.voice_ms

    def test_minimum_window_floor(self, scheduler):
        """Even very short voice clips get a minimum window of 8 seconds."""
        estimate = scheduler.estimate_window(duration_ms=1_000)
        assert estimate.total_ms >= 8_000

    def test_maximum_window_ceiling(self, scheduler):
        """Window never exceeds 35 seconds regardless of voice length."""
        estimate = scheduler.estimate_window(duration_ms=30_000)
        assert estimate.total_ms <= 35_000

    def test_window_remaining_decreases_with_cost(self, scheduler):
        """remaining_ms on the estimate decreases as tasks are costed."""
        estimate = scheduler.estimate_window(duration_ms=15_000)
        initial = estimate.remaining_ms
        estimate.consume(3_000)
        assert estimate.remaining_ms == initial - 3_000

    def test_window_cannot_go_negative(self, scheduler):
        """Consuming more than remaining doesn't produce negative time."""
        estimate = scheduler.estimate_window(duration_ms=8_000)
        estimate.consume(estimate.remaining_ms + 5_000)
        assert estimate.remaining_ms == 0

    def test_window_has_enough_time_for_task(self, scheduler):
        """can_fit() returns True when task fits within remaining window."""
        estimate = scheduler.estimate_window(duration_ms=15_000)
        task = _make_task(estimated_cost_ms=2_000)
        assert estimate.can_fit(task) is True

    def test_window_rejects_oversized_task(self, scheduler):
        """can_fit() returns False when task exceeds remaining window."""
        estimate = scheduler.estimate_window(duration_ms=8_000)
        # Consume most of the window
        estimate.consume(estimate.remaining_ms - 500)
        task = _make_task(estimated_cost_ms=2_000)
        assert estimate.can_fit(task) is False


# ===========================================================================
# AC3: Configurable queue capacity with overflow handling
# ===========================================================================


class TestQueueCapacityOverflow:
    """Queue has configurable max capacity and handles overflow gracefully."""

    def test_default_capacity(self, scheduler):
        """Default queue capacity is reasonable (>= 10)."""
        assert scheduler.max_queue_size >= 10

    def test_custom_capacity(self, scheduler_small_capacity):
        """Custom capacity is respected."""
        assert scheduler_small_capacity.max_queue_size == 3

    def test_enqueue_up_to_capacity(self, scheduler_small_capacity):
        """Can enqueue up to max capacity."""
        for i in range(3):
            scheduler_small_capacity.enqueue(_make_task(priority=i + 1, name=f"t{i}"))
        assert scheduler_small_capacity.queue_size == 3

    def test_overflow_drops_lowest_priority(self, scheduler_small_capacity):
        """When at capacity, enqueuing drops the lowest-priority task."""
        scheduler_small_capacity.enqueue(_make_task(priority=1, name="high"))
        scheduler_small_capacity.enqueue(_make_task(priority=2, name="mid"))
        scheduler_small_capacity.enqueue(_make_task(priority=3, name="low"))

        # Queue full. Adding a higher-priority task drops "low".
        scheduler_small_capacity.enqueue(_make_task(priority=1, name="new_high"))
        assert scheduler_small_capacity.queue_size == 3

        # "low" should have been evicted
        names = []
        while scheduler_small_capacity.queue_size > 0:
            names.append(scheduler_small_capacity.dequeue().name)
        assert "low" not in names

    def test_overflow_rejects_if_lower_than_all(self, scheduler_small_capacity):
        """If the new task is lower priority than all queued, it's rejected."""
        scheduler_small_capacity.enqueue(_make_task(priority=1, name="a"))
        scheduler_small_capacity.enqueue(_make_task(priority=2, name="b"))
        scheduler_small_capacity.enqueue(_make_task(priority=3, name="c"))

        # Priority 10 is lower than everything — should be rejected
        result = scheduler_small_capacity.enqueue(
            _make_task(priority=10, name="reject_me")
        )
        assert result is False
        assert scheduler_small_capacity.queue_size == 3

    def test_overflow_returns_true_on_success(self, scheduler_small_capacity):
        """enqueue() returns True when task is accepted."""
        result = scheduler_small_capacity.enqueue(
            _make_task(priority=1, name="accepted")
        )
        assert result is True

    def test_is_full_property(self, scheduler_small_capacity):
        """is_full is True when queue is at capacity."""
        assert scheduler_small_capacity.is_full is False
        for i in range(3):
            scheduler_small_capacity.enqueue(_make_task(priority=i, name=f"t{i}"))
        assert scheduler_small_capacity.is_full is True


# ===========================================================================
# AC4: Drama-weighted resource allocation
# ===========================================================================


class TestDramaWeightedAllocation:
    """drama_weight controls which categories of speculative tasks are allowed."""

    def test_low_drama_allows_text_only(self, scheduler, mock_state):
        """drama_weight < 0.30 → only text pre-gen tasks allowed."""
        mock_state.combat.drama_weight = 0.10
        allowed = scheduler.allowed_task_categories(drama_weight=0.10)
        assert TaskPriority.NARRATOR_PREGEN in allowed
        assert TaskPriority.IMAGE_PRERENDER not in allowed
        assert TaskPriority.MUSIC_TRANSITION not in allowed

    def test_medium_drama_adds_world_state_and_music(self, scheduler, mock_state):
        """0.30 <= drama_weight < 0.60 → text + world state + music."""
        allowed = scheduler.allowed_task_categories(drama_weight=0.45)
        assert TaskPriority.NARRATOR_PREGEN in allowed
        assert TaskPriority.WORLD_STATE in allowed
        assert TaskPriority.MUSIC_TRANSITION in allowed
        assert TaskPriority.IMAGE_PRERENDER not in allowed
        assert TaskPriority.NPC_REACTION not in allowed

    def test_high_drama_adds_image(self, scheduler, mock_state):
        """0.60 <= drama_weight < 0.80 → all above + image pre-render."""
        allowed = scheduler.allowed_task_categories(drama_weight=0.70)
        assert TaskPriority.IMAGE_PRERENDER in allowed
        assert TaskPriority.NARRATOR_PREGEN in allowed
        assert TaskPriority.NPC_REACTION not in allowed

    def test_maximum_drama_allows_all(self, scheduler, mock_state):
        """drama_weight >= 0.80 → full speculative suite."""
        allowed = scheduler.allowed_task_categories(drama_weight=0.90)
        assert TaskPriority.NARRATOR_PREGEN in allowed
        assert TaskPriority.WORLD_STATE in allowed
        assert TaskPriority.NPC_REACTION in allowed
        assert TaskPriority.IMAGE_PRERENDER in allowed
        assert TaskPriority.MUSIC_TRANSITION in allowed
        assert TaskPriority.TROPE_PROGRESSION in allowed

    def test_zero_drama_still_allows_narrator(self, scheduler):
        """Even at 0.0 drama, narrator pre-gen is allowed (always valuable)."""
        allowed = scheduler.allowed_task_categories(drama_weight=0.0)
        assert TaskPriority.NARRATOR_PREGEN in allowed

    def test_boundary_030(self, scheduler):
        """Exactly 0.30 falls into medium drama tier."""
        allowed = scheduler.allowed_task_categories(drama_weight=0.30)
        assert TaskPriority.WORLD_STATE in allowed

    def test_boundary_060(self, scheduler):
        """Exactly 0.60 falls into high drama tier."""
        allowed = scheduler.allowed_task_categories(drama_weight=0.60)
        assert TaskPriority.IMAGE_PRERENDER in allowed

    def test_boundary_080(self, scheduler):
        """Exactly 0.80 falls into maximum drama tier."""
        allowed = scheduler.allowed_task_categories(drama_weight=0.80)
        assert TaskPriority.TROPE_PROGRESSION in allowed


# ===========================================================================
# AC5: Async lifecycle — on_playback_start / on_player_input / cache
# ===========================================================================


class TestPlaybackLifecycle:
    """The async lifecycle: start playback → run speculative tasks → player input."""

    @pytest.mark.asyncio
    async def test_on_playback_start_creates_window(self, scheduler):
        """on_playback_start() begins the speculative work window."""
        await scheduler.on_playback_start(duration_ms=12_000, drama_weight=0.5)
        assert scheduler.is_active is True
        assert scheduler._current_window is not None
        assert scheduler._current_window.voice_ms == 12_000
        assert scheduler._current_drama_weight == 0.5

    @pytest.mark.asyncio
    async def test_on_player_input_cancels_work(self, scheduler):
        """on_player_input() cancels remaining speculative tasks."""
        await scheduler.on_playback_start(duration_ms=15_000, drama_weight=0.5)
        await scheduler.on_player_input()
        assert scheduler.is_active is False

    @pytest.mark.asyncio
    async def test_cached_response_returns_none_on_miss(self, scheduler):
        """get_cached_response() returns None when no speculative hit."""
        result = scheduler.get_cached_response("attack")
        assert result is None

    @pytest.mark.asyncio
    async def test_cached_response_returns_value_on_hit(self, scheduler):
        """get_cached_response() returns cached text when speculative hit."""
        # Manually seed the cache to test retrieval
        scheduler._speculative_cache["attack"] = "The orc staggers back!"
        result = scheduler.get_cached_response("attack")
        assert result == "The orc staggers back!"

    @pytest.mark.asyncio
    async def test_on_player_input_preserves_cache(self, scheduler):
        """Cancellation doesn't clear already-completed cache entries."""
        scheduler._speculative_cache["defend"] = "You raise your shield."
        await scheduler.on_playback_start(duration_ms=10_000, drama_weight=0.5)
        await scheduler.on_player_input()
        assert scheduler.get_cached_response("defend") == "You raise your shield."

    @pytest.mark.asyncio
    async def test_clear_cache(self, scheduler):
        """clear_cache() empties the speculative cache."""
        scheduler._speculative_cache["attack"] = "cached"
        scheduler.clear_cache()
        assert scheduler.get_cached_response("attack") is None

    @pytest.mark.asyncio
    async def test_not_active_before_playback(self, scheduler):
        """Scheduler is not active before on_playback_start()."""
        assert scheduler.is_active is False


# ===========================================================================
# Edge cases and paranoia
# ===========================================================================


class TestEdgeCases:
    """Edge cases that a paranoid test engineer would worry about."""

    def test_negative_duration_clamped(self, scheduler):
        """Negative duration_ms is clamped to minimum window."""
        estimate = scheduler.estimate_window(duration_ms=-100)
        assert estimate.total_ms >= 8_000

    def test_zero_duration(self, scheduler):
        """Zero duration_ms still produces minimum window."""
        estimate = scheduler.estimate_window(duration_ms=0)
        assert estimate.total_ms >= 8_000

    def test_huge_duration_clamped(self, scheduler):
        """Absurdly large duration is clamped to 35s ceiling."""
        estimate = scheduler.estimate_window(duration_ms=999_999)
        assert estimate.total_ms <= 35_000

    def test_drama_weight_below_zero_treated_as_zero(self, scheduler):
        """Negative drama_weight is treated as 0.0."""
        allowed = scheduler.allowed_task_categories(drama_weight=-0.5)
        # Should behave like 0.0 — narrator only
        assert TaskPriority.NARRATOR_PREGEN in allowed
        assert TaskPriority.IMAGE_PRERENDER not in allowed

    def test_drama_weight_above_one_treated_as_one(self, scheduler):
        """drama_weight > 1.0 is treated as 1.0 (full suite)."""
        allowed = scheduler.allowed_task_categories(drama_weight=1.5)
        assert TaskPriority.TROPE_PROGRESSION in allowed

    @pytest.mark.asyncio
    async def test_double_on_player_input_is_safe(self, scheduler):
        """Calling on_player_input() twice doesn't raise."""
        await scheduler.on_playback_start(duration_ms=10_000, drama_weight=0.5)
        await scheduler.on_player_input()
        await scheduler.on_player_input()  # Should be a no-op
        assert scheduler.is_active is False

    @pytest.mark.asyncio
    async def test_on_player_input_without_start_is_safe(self, scheduler):
        """on_player_input() without prior on_playback_start() doesn't raise."""
        await scheduler.on_player_input()
        assert scheduler.is_active is False

    def test_speculative_task_has_required_fields(self):
        """SpeculativeTask requires priority, name, estimated_cost_ms, coroutine_factory."""
        task = _make_task(priority=1, name="test", estimated_cost_ms=500)
        assert task.priority == 1
        assert task.name == "test"
        assert task.estimated_cost_ms == 500
        assert callable(task.coroutine_factory)

    def test_window_estimate_remaining_starts_at_total(self, scheduler):
        """remaining_ms starts equal to total_ms."""
        estimate = scheduler.estimate_window(duration_ms=15_000)
        assert estimate.remaining_ms == estimate.total_ms

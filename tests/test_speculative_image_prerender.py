"""Tests for Speculative image pre-render during playback.

Story 30-8: Speculative image pre-render during playback
TDD RED — all tests should FAIL until implementation exists.

During voice playback windows (8-35s), speculatively pre-render the NEXT
likely scene image using current game state (location, NPCs, mood). Submit
the render to CachedRenderQueue so it's cached when actually requested.
Cancel if the player acts before rendering completes.

Acceptance criteria:
  AC1: Speculative image queuing — images enqueued in PlaybackScheduler
       with IMAGE_PRERENDER priority during voice playback windows
  AC2: Window-aware rendering — render duration estimated and scheduled to
       complete before player input is expected
  AC3: Resource-aware rendering — respects drama-weighted allocation
       (doesn't starve other speculation)
  AC4: Cancellation integration — in-flight renders respect cancellation
       system from 30-4
  AC5: Channel delivery — pre-rendered images delivered to game channel
  AC6: Test coverage — all image pre-render paths have failing tests

Depends on: 30-1 (PlaybackScheduler core), 30-4 (Cancellation system)
"""

from __future__ import annotations

import asyncio
import inspect
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.game.playback_scheduler import (
    PlaybackScheduler,
    TaskPriority,
)
from sidequest.game.speculative_task_protocol import SpeculativeTaskProtocol
from sidequest.renderer.models import RenderTier, StageCue


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def mock_composer():
    """Mock GamePromptComposer."""
    composer = MagicMock()
    composer.compose_turn_message = AsyncMock(return_value="NPC narration")
    composer.compose_player_action = AsyncMock(return_value="Player narration")
    return composer


@pytest.fixture
def mock_state():
    """Mock GameState with location, NPCs, and atmosphere for scene prediction."""
    state = MagicMock()
    state.location = "ruined_temple"
    state.atmosphere = "ominous"
    state.combat = MagicMock()
    state.combat.in_combat = False
    state.combat.drama_weight = 0.7
    state.npc_registry = MagicMock()
    state.npc_registry.active_npcs = MagicMock(return_value=["npc-001", "npc-002"])
    state.characters = [MagicMock(name="Kira")]
    return state


@pytest.fixture
def mock_render_queue():
    """Mock CachedRenderQueue."""
    queue = MagicMock()
    queue.submit = AsyncMock()
    return queue


@pytest.fixture
def scheduler(mock_composer, mock_state):
    """PlaybackScheduler instance for image pre-render testing."""
    return PlaybackScheduler(composer=mock_composer, state=mock_state)


# ===========================================================================
# AC1: ImagePreRenderTask class and protocol conformance
# ===========================================================================


class TestImagePreRenderTaskExists:
    """ImagePreRenderTask can be imported and instantiated."""

    def test_image_task_is_importable(self):
        """ImagePreRenderTask can be imported from sidequest.game."""
        from sidequest.game.image_prerender_task import ImagePreRenderTask

        assert ImagePreRenderTask is not None

    def test_image_task_can_be_created(self, mock_state, mock_render_queue):
        """ImagePreRenderTask instantiates with required fields."""
        from sidequest.game.image_prerender_task import ImagePreRenderTask

        task = ImagePreRenderTask(
            state=mock_state,
            render_queue=mock_render_queue,
            drama_weight=0.7,
        )
        assert task is not None

    def test_image_task_satisfies_protocol(self, mock_state, mock_render_queue):
        """ImagePreRenderTask satisfies SpeculativeTaskProtocol."""
        from sidequest.game.image_prerender_task import ImagePreRenderTask

        task = ImagePreRenderTask(
            state=mock_state,
            render_queue=mock_render_queue,
            drama_weight=0.7,
        )
        assert isinstance(task, SpeculativeTaskProtocol)

    def test_image_task_has_priority_image_prerender(self, mock_state, mock_render_queue):
        """ImagePreRenderTask.priority is TaskPriority.IMAGE_PRERENDER."""
        from sidequest.game.image_prerender_task import ImagePreRenderTask

        task = ImagePreRenderTask(
            state=mock_state,
            render_queue=mock_render_queue,
            drama_weight=0.7,
        )
        assert task.priority == TaskPriority.IMAGE_PRERENDER

    def test_image_task_has_descriptive_name(self, mock_state, mock_render_queue):
        """ImagePreRenderTask.name includes location context."""
        from sidequest.game.image_prerender_task import ImagePreRenderTask

        task = ImagePreRenderTask(
            state=mock_state,
            render_queue=mock_render_queue,
            drama_weight=0.7,
        )
        assert isinstance(task.name, str)
        assert "image_prerender" in task.name

    def test_image_task_has_coroutine_factory(self, mock_state, mock_render_queue):
        """ImagePreRenderTask.coroutine_factory is callable."""
        from sidequest.game.image_prerender_task import ImagePreRenderTask

        task = ImagePreRenderTask(
            state=mock_state,
            render_queue=mock_render_queue,
            drama_weight=0.7,
        )
        assert callable(task.coroutine_factory)

    def test_image_task_has_should_cancel(self, mock_state, mock_render_queue):
        """ImagePreRenderTask has should_cancel method."""
        from sidequest.game.image_prerender_task import ImagePreRenderTask

        task = ImagePreRenderTask(
            state=mock_state,
            render_queue=mock_render_queue,
            drama_weight=0.7,
        )
        assert hasattr(task, "should_cancel")
        assert callable(task.should_cancel)


# ===========================================================================
# AC1 + AC2: StageCue generation from game state
# ===========================================================================


class TestStageCueGeneration:
    """ImagePreRenderTask generates a StageCue from current game state."""

    def test_task_generates_stage_cue(self, mock_state, mock_render_queue):
        """ImagePreRenderTask.build_cue() returns a StageCue."""
        from sidequest.game.image_prerender_task import ImagePreRenderTask

        task = ImagePreRenderTask(
            state=mock_state,
            render_queue=mock_render_queue,
            drama_weight=0.7,
        )
        cue = task.build_cue()
        assert isinstance(cue, StageCue)

    def test_cue_uses_current_location(self, mock_state, mock_render_queue):
        """Generated StageCue.location matches game state location."""
        from sidequest.game.image_prerender_task import ImagePreRenderTask

        task = ImagePreRenderTask(
            state=mock_state,
            render_queue=mock_render_queue,
            drama_weight=0.7,
        )
        cue = task.build_cue()
        assert cue.location == "ruined_temple"

    def test_cue_uses_atmosphere_as_mood(self, mock_state, mock_render_queue):
        """Generated StageCue.mood derives from game state atmosphere."""
        from sidequest.game.image_prerender_task import ImagePreRenderTask

        task = ImagePreRenderTask(
            state=mock_state,
            render_queue=mock_render_queue,
            drama_weight=0.7,
        )
        cue = task.build_cue()
        assert cue.mood == "ominous"

    def test_cue_tier_is_scene_illustration(self, mock_state, mock_render_queue):
        """Default speculative render tier is SCENE_ILLUSTRATION."""
        from sidequest.game.image_prerender_task import ImagePreRenderTask

        task = ImagePreRenderTask(
            state=mock_state,
            render_queue=mock_render_queue,
            drama_weight=0.7,
        )
        cue = task.build_cue()
        assert cue.tier == RenderTier.SCENE_ILLUSTRATION

    def test_cue_includes_active_characters(self, mock_state, mock_render_queue):
        """StageCue.characters populated from state NPCs and player characters."""
        from sidequest.game.image_prerender_task import ImagePreRenderTask

        task = ImagePreRenderTask(
            state=mock_state,
            render_queue=mock_render_queue,
            drama_weight=0.7,
        )
        cue = task.build_cue()
        assert isinstance(cue.characters, list)
        assert len(cue.characters) > 0

    def test_cue_subject_describes_scene(self, mock_state, mock_render_queue):
        """StageCue.subject contains a meaningful scene description."""
        from sidequest.game.image_prerender_task import ImagePreRenderTask

        task = ImagePreRenderTask(
            state=mock_state,
            render_queue=mock_render_queue,
            drama_weight=0.7,
        )
        cue = task.build_cue()
        assert isinstance(cue.subject, str)
        assert len(cue.subject) > 0


# ===========================================================================
# AC2: Window-aware rendering — estimated cost scales with drama
# ===========================================================================


class TestWindowAwareRendering:
    """Render cost estimation reflects drama weight and fits in window."""

    def test_estimated_cost_is_positive(self, mock_state, mock_render_queue):
        """estimated_cost_ms returns a positive integer."""
        from sidequest.game.image_prerender_task import ImagePreRenderTask

        task = ImagePreRenderTask(
            state=mock_state,
            render_queue=mock_render_queue,
            drama_weight=0.7,
        )
        assert isinstance(task.estimated_cost_ms, int)
        assert task.estimated_cost_ms > 0

    def test_cost_scales_with_drama_weight(self, mock_state, mock_render_queue):
        """Higher drama weight increases render cost (more elaborate scene)."""
        from sidequest.game.image_prerender_task import ImagePreRenderTask

        low = ImagePreRenderTask(
            state=mock_state,
            render_queue=mock_render_queue,
            drama_weight=0.2,
        )
        high = ImagePreRenderTask(
            state=mock_state,
            render_queue=mock_render_queue,
            drama_weight=0.9,
        )
        assert low.estimated_cost_ms < high.estimated_cost_ms

    def test_cost_is_in_reasonable_range(self, mock_state, mock_render_queue):
        """Image render cost should be 2-8 seconds (image gen is slower than LLM)."""
        from sidequest.game.image_prerender_task import ImagePreRenderTask

        task = ImagePreRenderTask(
            state=mock_state,
            render_queue=mock_render_queue,
            drama_weight=0.5,
        )
        assert 2000 <= task.estimated_cost_ms <= 8000


# ===========================================================================
# AC3: Resource-aware — drama-weighted allocation
# ===========================================================================


class TestDramaWeightedAllocation:
    """IMAGE_PRERENDER only allowed at drama >= 0.60."""

    def test_image_prerender_allowed_at_high_drama(self, scheduler):
        """IMAGE_PRERENDER is in allowed_task_categories at drama 0.7."""
        allowed = scheduler.allowed_task_categories(0.7)
        assert TaskPriority.IMAGE_PRERENDER in allowed

    def test_image_prerender_blocked_at_low_drama(self, scheduler):
        """IMAGE_PRERENDER is NOT in allowed_task_categories at drama 0.3."""
        allowed = scheduler.allowed_task_categories(0.3)
        assert TaskPriority.IMAGE_PRERENDER not in allowed

    def test_image_prerender_boundary_at_060(self, scheduler):
        """IMAGE_PRERENDER becomes allowed at exactly drama 0.60."""
        allowed = scheduler.allowed_task_categories(0.60)
        assert TaskPriority.IMAGE_PRERENDER in allowed

    def test_image_prerender_blocked_at_059(self, scheduler):
        """IMAGE_PRERENDER is NOT allowed at drama 0.59."""
        allowed = scheduler.allowed_task_categories(0.59)
        assert TaskPriority.IMAGE_PRERENDER not in allowed


# ===========================================================================
# AC4: Cancellation integration
# ===========================================================================


class TestCancellation:
    """ImagePreRenderTask respects the cancellation system."""

    def test_should_cancel_when_insufficient_time(self, mock_state, mock_render_queue):
        """should_cancel returns True when remaining_ms < estimated_cost_ms."""
        from sidequest.game.image_prerender_task import ImagePreRenderTask

        task = ImagePreRenderTask(
            state=mock_state,
            render_queue=mock_render_queue,
            drama_weight=0.7,
        )
        assert task.should_cancel(remaining_ms=100) is True

    def test_should_cancel_false_when_sufficient_time(self, mock_state, mock_render_queue):
        """should_cancel returns False when remaining_ms >= estimated_cost_ms."""
        from sidequest.game.image_prerender_task import ImagePreRenderTask

        task = ImagePreRenderTask(
            state=mock_state,
            render_queue=mock_render_queue,
            drama_weight=0.7,
        )
        assert task.should_cancel(remaining_ms=50_000) is False

    def test_should_cancel_boundary_exact_fit(self, mock_state, mock_render_queue):
        """should_cancel returns False when remaining_ms == estimated_cost_ms."""
        from sidequest.game.image_prerender_task import ImagePreRenderTask

        task = ImagePreRenderTask(
            state=mock_state,
            render_queue=mock_render_queue,
            drama_weight=0.7,
        )
        cost = task.estimated_cost_ms
        assert task.should_cancel(remaining_ms=cost) is False

    def test_should_cancel_boundary_one_less(self, mock_state, mock_render_queue):
        """should_cancel returns True when remaining_ms == cost - 1."""
        from sidequest.game.image_prerender_task import ImagePreRenderTask

        task = ImagePreRenderTask(
            state=mock_state,
            render_queue=mock_render_queue,
            drama_weight=0.7,
        )
        cost = task.estimated_cost_ms
        assert task.should_cancel(remaining_ms=cost - 1) is True

    @pytest.mark.asyncio
    async def test_player_input_cancels_image_task(self, scheduler, mock_state, mock_render_queue):
        """on_player_input cancels in-flight image pre-render tasks."""
        from sidequest.game.image_prerender_task import ImagePreRenderTask

        task = ImagePreRenderTask(
            state=mock_state,
            render_queue=mock_render_queue,
            drama_weight=0.7,
        )

        await scheduler.on_playback_start(duration_ms=15_000, drama_weight=0.7)
        scheduler.enqueue(task)

        # Player acts early — should cancel
        await scheduler.on_player_input()
        assert scheduler.is_active is False


# ===========================================================================
# AC1: Coroutine submits cue to CachedRenderQueue
# ===========================================================================


class TestRenderQueueSubmission:
    """ImagePreRenderTask coroutine submits StageCue to CachedRenderQueue."""

    @pytest.mark.asyncio
    async def test_execute_submits_cue_to_render_queue(self, mock_state, mock_render_queue):
        """Coroutine factory submits a StageCue to the render queue."""
        from sidequest.game.image_prerender_task import ImagePreRenderTask

        task = ImagePreRenderTask(
            state=mock_state,
            render_queue=mock_render_queue,
            drama_weight=0.7,
        )

        await task.coroutine_factory()

        mock_render_queue.submit.assert_called_once()
        submitted_cue = mock_render_queue.submit.call_args[0][0]
        assert isinstance(submitted_cue, StageCue)

    @pytest.mark.asyncio
    async def test_submitted_cue_matches_build_cue(self, mock_state, mock_render_queue):
        """The StageCue submitted to queue matches what build_cue() produces."""
        from sidequest.game.image_prerender_task import ImagePreRenderTask

        task = ImagePreRenderTask(
            state=mock_state,
            render_queue=mock_render_queue,
            drama_weight=0.7,
        )

        expected_cue = task.build_cue()
        await task.coroutine_factory()

        submitted_cue = mock_render_queue.submit.call_args[0][0]
        assert submitted_cue.location == expected_cue.location
        assert submitted_cue.mood == expected_cue.mood
        assert submitted_cue.tier == expected_cue.tier


# ===========================================================================
# AC1: PlaybackScheduler auto-enqueues image task during non-combat
# ===========================================================================


class TestAutoEnqueueImageTask:
    """PlaybackScheduler._auto_enqueue_tasks enqueues image pre-render outside combat."""

    @pytest.mark.asyncio
    async def test_auto_enqueue_image_during_non_combat(self, mock_composer, mock_state, mock_render_queue):
        """on_playback_start enqueues ImagePreRenderTask when NOT in combat."""
        mock_state.combat.in_combat = False

        sched = PlaybackScheduler(composer=mock_composer, state=mock_state)
        # Attach render queue so auto-enqueue can create image tasks
        sched._render_queue = mock_render_queue

        await sched.on_playback_start(duration_ms=15_000, drama_weight=0.7)

        # Should have enqueued at least one image pre-render task
        assert sched.queue_size >= 1
        task = sched.dequeue()
        assert task is not None
        assert task.priority == TaskPriority.IMAGE_PRERENDER

    @pytest.mark.asyncio
    async def test_auto_enqueue_skips_image_at_low_drama(self, mock_composer, mock_state, mock_render_queue):
        """on_playback_start does NOT enqueue image task when drama < 0.60."""
        mock_state.combat.in_combat = False

        sched = PlaybackScheduler(composer=mock_composer, state=mock_state)
        sched._render_queue = mock_render_queue

        await sched.on_playback_start(duration_ms=15_000, drama_weight=0.3)

        # No image tasks — drama too low
        has_image_task = False
        while sched.queue_size > 0:
            t = sched.dequeue()
            if t and t.priority == TaskPriority.IMAGE_PRERENDER:
                has_image_task = True
        assert has_image_task is False

    @pytest.mark.asyncio
    async def test_combat_still_enqueues_npc_and_player_tasks(self, mock_composer, mock_state):
        """Existing combat auto-enqueue (NPC + player) still works."""
        mock_state.combat.in_combat = True
        mock_state.combat.turn_order = ["player", "npc-001"]
        mock_state.combat.current_turn_index = 0

        mock_npc = MagicMock()
        mock_npc.id = "npc-001"
        mock_npc.name = "Goblin"
        mock_state.npcs = {"npc-001": mock_npc}

        sched = PlaybackScheduler(composer=mock_composer, state=mock_state)
        await sched.on_playback_start(duration_ms=15_000, drama_weight=0.7)

        # Should have combat tasks (NPC + player actions)
        assert sched.queue_size >= 1


# ===========================================================================
# AC5: Cache integration — pre-rendered image used on cache hit
# ===========================================================================


class TestCacheIntegration:
    """CachedRenderQueue serves pre-rendered images on matching cue."""

    def test_cache_key_deterministic_for_same_state(self, mock_state, mock_render_queue):
        """Same game state produces same StageCue (same cache key)."""
        from sidequest.game.image_prerender_task import ImagePreRenderTask

        task1 = ImagePreRenderTask(
            state=mock_state,
            render_queue=mock_render_queue,
            drama_weight=0.7,
        )
        task2 = ImagePreRenderTask(
            state=mock_state,
            render_queue=mock_render_queue,
            drama_weight=0.7,
        )

        cue1 = task1.build_cue()
        cue2 = task2.build_cue()

        # Same state → same cue → same cache key
        from sidequest.media.cache import cache_key

        assert cache_key(cue1) == cache_key(cue2)

    def test_cache_key_changes_when_location_changes(self, mock_state, mock_render_queue):
        """Different location produces different cache key."""
        from sidequest.game.image_prerender_task import ImagePreRenderTask
        from sidequest.media.cache import cache_key

        task1 = ImagePreRenderTask(
            state=mock_state,
            render_queue=mock_render_queue,
            drama_weight=0.7,
        )
        cue1 = task1.build_cue()

        # Change location
        mock_state.location = "dark_forest"
        task2 = ImagePreRenderTask(
            state=mock_state,
            render_queue=mock_render_queue,
            drama_weight=0.7,
        )
        cue2 = task2.build_cue()

        assert cache_key(cue1) != cache_key(cue2)

    def test_task_has_cache_key_property(self, mock_state, mock_render_queue):
        """ImagePreRenderTask.cache_key returns a string for scheduler cache."""
        from sidequest.game.image_prerender_task import ImagePreRenderTask

        task = ImagePreRenderTask(
            state=mock_state,
            render_queue=mock_render_queue,
            drama_weight=0.7,
        )
        assert isinstance(task.cache_key, str)
        assert len(task.cache_key) > 0


# ===========================================================================
# Edge cases
# ===========================================================================


class TestEdgeCases:
    """Edge cases for image pre-render task."""

    def test_empty_location_still_builds_cue(self, mock_state, mock_render_queue):
        """Task builds a StageCue even when location is empty string."""
        from sidequest.game.image_prerender_task import ImagePreRenderTask

        mock_state.location = ""
        task = ImagePreRenderTask(
            state=mock_state,
            render_queue=mock_render_queue,
            drama_weight=0.5,
        )
        cue = task.build_cue()
        assert isinstance(cue, StageCue)
        assert cue.location == ""

    def test_empty_atmosphere_still_builds_cue(self, mock_state, mock_render_queue):
        """Task builds a StageCue even when atmosphere is empty."""
        from sidequest.game.image_prerender_task import ImagePreRenderTask

        mock_state.atmosphere = ""
        task = ImagePreRenderTask(
            state=mock_state,
            render_queue=mock_render_queue,
            drama_weight=0.5,
        )
        cue = task.build_cue()
        assert isinstance(cue, StageCue)
        assert cue.mood == ""

    def test_should_cancel_with_zero_remaining(self, mock_state, mock_render_queue):
        """should_cancel(0) returns True — no time left."""
        from sidequest.game.image_prerender_task import ImagePreRenderTask

        task = ImagePreRenderTask(
            state=mock_state,
            render_queue=mock_render_queue,
            drama_weight=0.7,
        )
        assert task.should_cancel(remaining_ms=0) is True

    def test_should_cancel_with_negative_remaining(self, mock_state, mock_render_queue):
        """should_cancel with negative remaining returns True — past deadline."""
        from sidequest.game.image_prerender_task import ImagePreRenderTask

        task = ImagePreRenderTask(
            state=mock_state,
            render_queue=mock_render_queue,
            drama_weight=0.7,
        )
        assert task.should_cancel(remaining_ms=-500) is True

    def test_image_task_interchangeable_with_npc_task(self, mock_state, mock_render_queue):
        """ImagePreRenderTask can be stored alongside NPC tasks in typed collection."""
        from sidequest.game.image_prerender_task import ImagePreRenderTask
        from sidequest.game.npc_speculative_task import NpcSpeculativeTask

        image_task = ImagePreRenderTask(
            state=mock_state,
            render_queue=mock_render_queue,
            drama_weight=0.7,
        )
        npc_task = NpcSpeculativeTask(
            npc_id="npc-001",
            npc_name="Goblin",
            action="attack",
            composer=MagicMock(),
            state=mock_state,
            drama_weight=0.5,
        )

        tasks: list[SpeculativeTaskProtocol] = [image_task, npc_task]
        for task in tasks:
            assert isinstance(task, SpeculativeTaskProtocol)
            assert isinstance(task.priority, int)
            assert isinstance(task.name, str)
            assert isinstance(task.estimated_cost_ms, int)
            assert callable(task.coroutine_factory)
            assert isinstance(task.should_cancel(remaining_ms=10_000), bool)

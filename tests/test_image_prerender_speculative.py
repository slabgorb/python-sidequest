"""Tests for speculative image pre-render during playback.

Story 30-8: Speculative image pre-render during playback
TDD RED — all tests should FAIL until implementation exists.

During voice playback (8-35s window from 30-1), speculatively render a
scene illustration or character portrait. By the time the narrator
finishes speaking, the image should be ready to display.

Acceptance criteria:
  AC1: Start speculative image generation on playback window open
  AC2: Image generation respects priority queue and cancellation
  AC3: Generated image available to rendering pipeline
  AC4: Telemetry for speculative image generation
"""

from __future__ import annotations

import asyncio
import time
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.game.playback_scheduler import PlaybackScheduler, TaskPriority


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
    state.combat.drama_weight = 0.7
    state.combat.in_combat = False
    return state


@pytest.fixture
def scheduler(mock_composer, mock_state):
    return PlaybackScheduler(composer=mock_composer, state=mock_state)


# ===========================================================================
# AC1: Start speculative image generation on playback window open
# ===========================================================================


class TestImagePrerenderTaskExists:
    """An ImagePrerenderSpeculativeTask must exist and conform to the protocol."""

    def test_import_image_prerender_task(self):
        """ImagePrerenderSpeculativeTask can be imported."""
        from sidequest.game.image_prerender_speculative_task import (
            ImagePrerenderSpeculativeTask,
        )

        assert ImagePrerenderSpeculativeTask is not None

    def test_conforms_to_speculative_task_protocol(self):
        """ImagePrerenderSpeculativeTask satisfies SpeculativeTaskProtocol."""
        from sidequest.game.image_prerender_speculative_task import (
            ImagePrerenderSpeculativeTask,
        )
        from sidequest.game.speculative_task_protocol import SpeculativeTaskProtocol

        task = ImagePrerenderSpeculativeTask(
            narration_text="The orc raises its blade in the torchlight.",
            composer=MagicMock(),
            state=MagicMock(),
            drama_weight=0.7,
        )
        assert isinstance(task, SpeculativeTaskProtocol), (
            "ImagePrerenderSpeculativeTask must satisfy SpeculativeTaskProtocol"
        )

    def test_task_has_required_protocol_fields(self):
        """Task exposes priority, name, estimated_cost_ms, coroutine_factory."""
        from sidequest.game.image_prerender_speculative_task import (
            ImagePrerenderSpeculativeTask,
        )

        task = ImagePrerenderSpeculativeTask(
            narration_text="A dragon breathes fire.",
            composer=MagicMock(),
            state=MagicMock(),
            drama_weight=0.5,
        )
        assert hasattr(task, "priority")
        assert hasattr(task, "name")
        assert hasattr(task, "estimated_cost_ms")
        assert hasattr(task, "coroutine_factory")
        assert callable(task.coroutine_factory)

    def test_task_name_identifies_image_prerender(self):
        """Task name includes 'image_prerender' for telemetry identification."""
        from sidequest.game.image_prerender_speculative_task import (
            ImagePrerenderSpeculativeTask,
        )

        task = ImagePrerenderSpeculativeTask(
            narration_text="The castle looms ahead.",
            composer=MagicMock(),
            state=MagicMock(),
            drama_weight=0.5,
        )
        assert "image_prerender" in task.name, (
            f"Task name '{task.name}' must contain 'image_prerender'"
        )

    def test_task_uses_narration_text_as_context(self):
        """Task stores narration text for use as image prompt context."""
        from sidequest.game.image_prerender_speculative_task import (
            ImagePrerenderSpeculativeTask,
        )

        narration = "The ancient tome glows with eldritch light."
        task = ImagePrerenderSpeculativeTask(
            narration_text=narration,
            composer=MagicMock(),
            state=MagicMock(),
            drama_weight=0.5,
        )
        assert task.narration_text == narration


# ===========================================================================
# AC2: Image generation respects priority queue and cancellation
# ===========================================================================


class TestImagePrerenderPriority:
    """Image pre-render must use IMAGE_PRERENDER priority (5)."""

    def test_priority_is_image_prerender(self):
        """Task priority is TaskPriority.IMAGE_PRERENDER (5)."""
        from sidequest.game.image_prerender_speculative_task import (
            ImagePrerenderSpeculativeTask,
        )

        task = ImagePrerenderSpeculativeTask(
            narration_text="Battle scene.",
            composer=MagicMock(),
            state=MagicMock(),
            drama_weight=0.7,
        )
        assert task.priority == TaskPriority.IMAGE_PRERENDER, (
            f"Expected priority {TaskPriority.IMAGE_PRERENDER}, got {task.priority}"
        )

    def test_priority_lower_than_narrator_and_player(self):
        """Image prerender is lower priority than NPC and player action tasks."""
        from sidequest.game.image_prerender_speculative_task import (
            ImagePrerenderSpeculativeTask,
        )

        task = ImagePrerenderSpeculativeTask(
            narration_text="Scene.",
            composer=MagicMock(),
            state=MagicMock(),
            drama_weight=0.5,
        )
        assert task.priority > TaskPriority.NARRATOR_PREGEN, (
            "Image prerender should be lower priority than narrator"
        )
        assert task.priority > TaskPriority.PLAYER_ACTION_PREGEN, (
            "Image prerender should be lower priority than player action"
        )

    def test_should_cancel_when_insufficient_time(self):
        """should_cancel returns True when remaining_ms < estimated_cost_ms."""
        from sidequest.game.image_prerender_speculative_task import (
            ImagePrerenderSpeculativeTask,
        )

        task = ImagePrerenderSpeculativeTask(
            narration_text="Scene.",
            composer=MagicMock(),
            state=MagicMock(),
            drama_weight=0.5,
        )
        assert task.should_cancel(remaining_ms=100) is True, (
            "Should cancel when remaining time is less than estimated cost"
        )

    def test_should_not_cancel_when_sufficient_time(self):
        """should_cancel returns False when remaining_ms >= estimated_cost_ms."""
        from sidequest.game.image_prerender_speculative_task import (
            ImagePrerenderSpeculativeTask,
        )

        task = ImagePrerenderSpeculativeTask(
            narration_text="Scene.",
            composer=MagicMock(),
            state=MagicMock(),
            drama_weight=0.5,
        )
        assert task.should_cancel(remaining_ms=999_999) is False

    @pytest.mark.asyncio
    async def test_enqueue_into_scheduler(self, scheduler):
        """Task can be enqueued into PlaybackScheduler."""
        from sidequest.game.image_prerender_speculative_task import (
            ImagePrerenderSpeculativeTask,
        )

        task = ImagePrerenderSpeculativeTask(
            narration_text="The knight draws her sword.",
            composer=MagicMock(),
            state=MagicMock(),
            drama_weight=0.7,
        )
        result = scheduler.enqueue(task)
        assert result is True
        assert scheduler.queue_size == 1


# ===========================================================================
# AC3: Generated image available to rendering pipeline
# ===========================================================================


class TestImagePrerenderOutput:
    """Generated image must be consumable by the rendering pipeline."""

    def test_task_has_output_path_property(self):
        """Task exposes output_path for where the rendered image will be written."""
        from sidequest.game.image_prerender_speculative_task import (
            ImagePrerenderSpeculativeTask,
        )

        task = ImagePrerenderSpeculativeTask(
            narration_text="The tavern interior.",
            composer=MagicMock(),
            state=MagicMock(),
            drama_weight=0.5,
        )
        assert hasattr(task, "output_path"), (
            "Task must expose output_path for rendering pipeline"
        )

    def test_task_has_cache_key(self):
        """Task has a cache_key for deduplication."""
        from sidequest.game.image_prerender_speculative_task import (
            ImagePrerenderSpeculativeTask,
        )

        task = ImagePrerenderSpeculativeTask(
            narration_text="The forest clearing.",
            composer=MagicMock(),
            state=MagicMock(),
            drama_weight=0.5,
        )
        assert hasattr(task, "cache_key"), (
            "Task must have cache_key for result deduplication"
        )
        assert "image_prerender" in task.cache_key

    @pytest.mark.asyncio
    async def test_coroutine_factory_returns_path(self):
        """The coroutine factory returns a path to the generated image."""
        from sidequest.game.image_prerender_speculative_task import (
            ImagePrerenderSpeculativeTask,
        )

        mock_composer = MagicMock()
        # Mock the rendering call to return a fake path
        mock_composer.compose_image_prompt = MagicMock(
            return_value="A dramatic scene of battle"
        )

        task = ImagePrerenderSpeculativeTask(
            narration_text="Swords clash in the rain.",
            composer=mock_composer,
            state=MagicMock(),
            drama_weight=0.7,
            render_fn=AsyncMock(return_value=Path("/tmp/test_render.png")),
        )
        result = await task.coroutine_factory()
        assert result is not None, "Coroutine must return a result (image path)"


# ===========================================================================
# AC4: Telemetry for speculative image generation
# ===========================================================================


class TestImagePrerenderTelemetry:
    """Telemetry must track generation timing and utilization."""

    def test_estimated_cost_ms_is_positive(self):
        """estimated_cost_ms returns a positive value."""
        from sidequest.game.image_prerender_speculative_task import (
            ImagePrerenderSpeculativeTask,
        )

        task = ImagePrerenderSpeculativeTask(
            narration_text="Scene.",
            composer=MagicMock(),
            state=MagicMock(),
            drama_weight=0.5,
        )
        assert task.estimated_cost_ms > 0, (
            f"estimated_cost_ms must be positive, got {task.estimated_cost_ms}"
        )

    def test_estimated_cost_scales_with_drama_weight(self):
        """Higher drama weight should increase estimated cost."""
        from sidequest.game.image_prerender_speculative_task import (
            ImagePrerenderSpeculativeTask,
        )

        low_drama = ImagePrerenderSpeculativeTask(
            narration_text="Scene.",
            composer=MagicMock(),
            state=MagicMock(),
            drama_weight=0.1,
        )
        high_drama = ImagePrerenderSpeculativeTask(
            narration_text="Scene.",
            composer=MagicMock(),
            state=MagicMock(),
            drama_weight=0.9,
        )
        assert high_drama.estimated_cost_ms > low_drama.estimated_cost_ms, (
            f"High drama ({high_drama.estimated_cost_ms}ms) should cost more "
            f"than low drama ({low_drama.estimated_cost_ms}ms)"
        )

    def test_task_tracks_was_used(self):
        """Task has a was_used flag for tracking utilization."""
        from sidequest.game.image_prerender_speculative_task import (
            ImagePrerenderSpeculativeTask,
        )

        task = ImagePrerenderSpeculativeTask(
            narration_text="Scene.",
            composer=MagicMock(),
            state=MagicMock(),
            drama_weight=0.5,
        )
        assert hasattr(task, "was_used"), (
            "Task must track whether generated image was displayed"
        )
        assert task.was_used is False, "was_used should default to False"

    def test_task_tracks_was_cancelled(self):
        """Task has a was_cancelled flag."""
        from sidequest.game.image_prerender_speculative_task import (
            ImagePrerenderSpeculativeTask,
        )

        task = ImagePrerenderSpeculativeTask(
            narration_text="Scene.",
            composer=MagicMock(),
            state=MagicMock(),
            drama_weight=0.5,
        )
        assert hasattr(task, "was_cancelled"), (
            "Task must track cancellation events"
        )
        assert task.was_cancelled is False, "was_cancelled should default to False"


# ===========================================================================
# Edge cases
# ===========================================================================


class TestImagePrerenderEdgeCases:
    """Edge cases for image prerender task."""

    def test_empty_narration_text(self):
        """Task handles empty narration text without crashing."""
        from sidequest.game.image_prerender_speculative_task import (
            ImagePrerenderSpeculativeTask,
        )

        task = ImagePrerenderSpeculativeTask(
            narration_text="",
            composer=MagicMock(),
            state=MagicMock(),
            drama_weight=0.5,
        )
        assert task.narration_text == ""
        assert task.estimated_cost_ms > 0

    def test_very_long_narration_text(self):
        """Task handles very long narration (should truncate for image prompt)."""
        from sidequest.game.image_prerender_speculative_task import (
            ImagePrerenderSpeculativeTask,
        )

        long_text = "The orc charges. " * 500
        task = ImagePrerenderSpeculativeTask(
            narration_text=long_text,
            composer=MagicMock(),
            state=MagicMock(),
            drama_weight=0.5,
        )
        assert task.narration_text == long_text
        assert task.estimated_cost_ms > 0

    def test_drama_weight_clamped(self):
        """Negative or >1.0 drama weight doesn't crash."""
        from sidequest.game.image_prerender_speculative_task import (
            ImagePrerenderSpeculativeTask,
        )

        task_neg = ImagePrerenderSpeculativeTask(
            narration_text="Scene.",
            composer=MagicMock(),
            state=MagicMock(),
            drama_weight=-0.5,
        )
        task_over = ImagePrerenderSpeculativeTask(
            narration_text="Scene.",
            composer=MagicMock(),
            state=MagicMock(),
            drama_weight=1.5,
        )
        assert task_neg.estimated_cost_ms > 0
        assert task_over.estimated_cost_ms > 0

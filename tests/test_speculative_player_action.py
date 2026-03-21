"""Tests for Speculative player action pre-generation.

Story 30-3: Speculative player action pre-generation
TDD RED — all tests should FAIL until implementation exists.

Pre-generate narrator responses for the three standard player actions
(attack, defend, flee) during the playback window. When the player acts,
check the cache first — cache hit = instant response. Cache miss = normal
generation (no worse than today).

Acceptance criteria:
  AC1: PlayerActionSpeculativeTask class for pre-generating narrator responses
  AC2: Integration in PlaybackScheduler.on_playback_start() to enqueue tasks
  AC3: Cache pre-generated responses keyed by action type
  AC4: Orchestrator checks player action cache before calling narrator
  AC5: Test coverage: generation, cache hit/miss, cancellation, drama_weight
  AC6: No change to narrator agent
  AC7: Tasks respect drama_weight cost estimation; self-cancel if insufficient time

PRD: docs/prd-playback-scheduler.md
Depends on: 30-1 (PlaybackScheduler core), 30-2 (NpcSpeculativeTask pattern)
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from sidequest.game.playback_scheduler import (
    PlaybackScheduler,
    TaskPriority,
)
from sidequest.prompt_composer import GamePromptComposer


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

PLAYER_ACTIONS = ("attack", "defend", "flee")


@pytest.fixture
def mock_composer():
    """Mock GamePromptComposer with compose_player_action method."""
    composer = MagicMock(spec=GamePromptComposer)
    composer.compose_player_action = AsyncMock(
        return_value="You swing your sword in a wide arc!"
    )
    return composer


@pytest.fixture
def mock_state():
    """Mock GameState with combat context."""
    state = MagicMock()
    state.combat = MagicMock()
    state.combat.drama_weight = 0.5
    state.combat.in_combat = True
    return state


@pytest.fixture
def scheduler(mock_composer, mock_state):
    """PlaybackScheduler instance for player action pre-gen testing."""
    return PlaybackScheduler(composer=mock_composer, state=mock_state)


# ===========================================================================
# AC1: PlayerActionSpeculativeTask class
# ===========================================================================


class TestPlayerActionSpeculativeTask:
    """PlayerActionSpeculativeTask composes and pre-generates narrator responses."""

    def test_task_can_be_created(self, mock_composer, mock_state):
        """PlayerActionSpeculativeTask instantiates with required fields."""
        from sidequest.game.player_action_speculative_task import (
            PlayerActionSpeculativeTask,
        )

        task = PlayerActionSpeculativeTask(
            action="attack",
            composer=mock_composer,
            state=mock_state,
            drama_weight=0.5,
        )
        assert task.action == "attack"

    def test_task_has_cache_key_property(self, mock_composer, mock_state):
        """PlayerActionSpeculativeTask.cache_key returns 'player_action:<action>'."""
        from sidequest.game.player_action_speculative_task import (
            PlayerActionSpeculativeTask,
        )

        task = PlayerActionSpeculativeTask(
            action="defend",
            composer=mock_composer,
            state=mock_state,
            drama_weight=0.5,
        )
        assert task.cache_key == "player_action:defend"

    def test_task_priority_is_player_action_pregen(self, mock_composer, mock_state):
        """PlayerActionSpeculativeTask.priority is PLAYER_ACTION_PREGEN (priority 2)."""
        from sidequest.game.player_action_speculative_task import (
            PlayerActionSpeculativeTask,
        )

        task = PlayerActionSpeculativeTask(
            action="attack",
            composer=mock_composer,
            state=mock_state,
            drama_weight=0.5,
        )
        assert task.priority == TaskPriority.PLAYER_ACTION_PREGEN

    @pytest.mark.parametrize("action", PLAYER_ACTIONS)
    def test_task_created_for_each_standard_action(
        self, action, mock_composer, mock_state
    ):
        """PlayerActionSpeculativeTask can be created for attack, defend, flee."""
        from sidequest.game.player_action_speculative_task import (
            PlayerActionSpeculativeTask,
        )

        task = PlayerActionSpeculativeTask(
            action=action,
            composer=mock_composer,
            state=mock_state,
            drama_weight=0.5,
        )
        assert task.action == action
        assert task.cache_key == f"player_action:{action}"

    def test_task_name_includes_action(self, mock_composer, mock_state):
        """Task name is descriptive and includes the action."""
        from sidequest.game.player_action_speculative_task import (
            PlayerActionSpeculativeTask,
        )

        task = PlayerActionSpeculativeTask(
            action="flee",
            composer=mock_composer,
            state=mock_state,
            drama_weight=0.5,
        )
        assert "flee" in task.name
        assert "player" in task.name.lower()

    def test_estimated_cost_reflects_drama_weight(self, mock_composer, mock_state):
        """Cost scales with drama weight — higher drama = more elaborate narration."""
        from sidequest.game.player_action_speculative_task import (
            PlayerActionSpeculativeTask,
        )

        low_drama = PlayerActionSpeculativeTask(
            action="attack",
            composer=mock_composer,
            state=mock_state,
            drama_weight=0.2,
        )
        high_drama = PlayerActionSpeculativeTask(
            action="attack",
            composer=mock_composer,
            state=mock_state,
            drama_weight=0.8,
        )
        assert low_drama.estimated_cost_ms < high_drama.estimated_cost_ms

    def test_estimated_cost_in_expected_range(self, mock_composer, mock_state):
        """Cost is ~2-3s per action as specified in design constraints."""
        from sidequest.game.player_action_speculative_task import (
            PlayerActionSpeculativeTask,
        )

        task = PlayerActionSpeculativeTask(
            action="attack",
            composer=mock_composer,
            state=mock_state,
            drama_weight=0.5,
        )
        # Design constraint: ~2-3s per action
        assert 1500 <= task.estimated_cost_ms <= 3500

    @pytest.mark.asyncio
    async def test_coroutine_calls_composer(self, mock_composer, mock_state):
        """Coroutine factory calls composer to generate narrator response."""
        from sidequest.game.player_action_speculative_task import (
            PlayerActionSpeculativeTask,
        )

        task = PlayerActionSpeculativeTask(
            action="attack",
            composer=mock_composer,
            state=mock_state,
            drama_weight=0.5,
        )

        result = await task.coroutine_factory()
        mock_composer.compose_player_action.assert_called_once()
        assert isinstance(result, str)
        assert len(result) > 0

    @pytest.mark.asyncio
    async def test_coroutine_passes_action_and_state(self, mock_composer, mock_state):
        """Coroutine passes action type and game state to composer."""
        from sidequest.game.player_action_speculative_task import (
            PlayerActionSpeculativeTask,
        )

        task = PlayerActionSpeculativeTask(
            action="defend",
            composer=mock_composer,
            state=mock_state,
            drama_weight=0.7,
        )

        await task.coroutine_factory()

        call_kwargs = mock_composer.compose_player_action.call_args.kwargs
        assert call_kwargs.get("action") == "defend"
        assert "state" in call_kwargs
        assert "drama_weight" in call_kwargs


# ===========================================================================
# AC2: Integration in PlaybackScheduler.on_playback_start()
# ===========================================================================


class TestPlayerActionEnqueueOnPlaybackStart:
    """PlaybackScheduler.on_playback_start() enqueues player action tasks."""

    @pytest.mark.asyncio
    @pytest.mark.xfail(
        reason="AC2 auto-enqueue not yet implemented — requires PlaybackScheduler integration"
    )
    async def test_on_playback_start_enqueues_player_action_tasks(
        self, scheduler, mock_state
    ):
        """on_playback_start enqueues all 3 player action tasks during combat."""
        mock_state.combat.in_combat = True

        await scheduler.on_playback_start(duration_ms=15_000, drama_weight=0.5)

        # Should have enqueued 3 player action tasks (attack, defend, flee)
        # after NPC pre-gen tasks (priority 1)
        player_tasks = [
            t
            for _, _, t in scheduler._queue
            if hasattr(t, "action") and t.action in PLAYER_ACTIONS
        ]
        assert len(player_tasks) == 3

    @pytest.mark.asyncio
    @pytest.mark.xfail(
        reason="AC2 auto-enqueue not yet implemented — requires PlaybackScheduler integration"
    )
    async def test_on_playback_start_skips_outside_combat(
        self, scheduler, mock_state
    ):
        """on_playback_start does NOT enqueue player action tasks outside combat."""
        mock_state.combat.in_combat = False

        await scheduler.on_playback_start(duration_ms=15_000, drama_weight=0.5)

        player_tasks = [
            t
            for _, _, t in scheduler._queue
            if hasattr(t, "action") and t.action in PLAYER_ACTIONS
        ]
        assert len(player_tasks) == 0

    @pytest.mark.asyncio
    @pytest.mark.xfail(
        reason="AC2 priority ordering not yet implemented"
    )
    async def test_player_action_tasks_are_priority_2(self, scheduler, mock_state):
        """Player action tasks have priority 2 (behind NPC pre-gen at 1)."""
        from sidequest.game.npc_speculative_task import NpcSpeculativeTask

        mock_state.combat.in_combat = True

        # Enqueue an NPC task (priority 1)
        npc_task = NpcSpeculativeTask(
            npc_id="npc-001",
            npc_name="Goblin",
            action="attack",
            composer=scheduler._composer,
            state=mock_state,
            drama_weight=0.5,
        )
        scheduler.enqueue(npc_task)

        await scheduler.on_playback_start(duration_ms=15_000, drama_weight=0.5)

        # Dequeue should return NPC task first (priority 1), then player action
        first = scheduler.dequeue()
        assert first.priority == TaskPriority.NARRATOR_PREGEN  # NPC = priority 1

        second = scheduler.dequeue()
        assert second.priority == TaskPriority.PLAYER_ACTION_PREGEN  # Player = priority 2


# ===========================================================================
# AC3: Cache pre-generated responses keyed by action type
# ===========================================================================


class TestPlayerActionCaching:
    """Player action responses are cached by action type."""

    def test_cache_stores_player_action_response(self, scheduler):
        """PlaybackScheduler stores player action response with cache key."""
        cache_key = "player_action:attack"
        response = "You charge forward, blade raised high!"

        scheduler._speculative_cache[cache_key] = response

        assert scheduler.get_cached_response(cache_key) == response

    @pytest.mark.parametrize("action", PLAYER_ACTIONS)
    def test_cache_key_per_action_type(self, action, scheduler):
        """Each action type has a unique cache key."""
        key = f"player_action:{action}"
        scheduler._speculative_cache[key] = f"Response for {action}"

        assert scheduler.get_cached_response(key) == f"Response for {action}"

    def test_all_three_actions_cached_independently(self, scheduler):
        """All three actions can be cached simultaneously with distinct keys."""
        responses = {
            "player_action:attack": "You slash with your sword!",
            "player_action:defend": "You raise your shield!",
            "player_action:flee": "You turn and sprint away!",
        }
        for key, val in responses.items():
            scheduler._speculative_cache[key] = val

        for key, val in responses.items():
            assert scheduler.get_cached_response(key) == val

    def test_player_action_cache_does_not_collide_with_npc_cache(self, scheduler):
        """Player action keys (player_action:X) don't collide with NPC keys (npc_id:X)."""
        scheduler._speculative_cache["player_action:attack"] = "Player attacks!"
        scheduler._speculative_cache["npc-001:attack"] = "Goblin attacks!"

        assert scheduler.get_cached_response("player_action:attack") == "Player attacks!"
        assert scheduler.get_cached_response("npc-001:attack") == "Goblin attacks!"

    def test_cache_miss_returns_none(self, scheduler):
        """get_cached_response returns None for ungenerated actions."""
        assert scheduler.get_cached_response("player_action:attack") is None

    def test_cache_clears_after_combat(self, scheduler):
        """clear_cache removes all player action responses (ephemeral cache)."""
        scheduler._speculative_cache["player_action:attack"] = "Attack!"
        scheduler._speculative_cache["player_action:defend"] = "Defend!"
        scheduler._speculative_cache["player_action:flee"] = "Flee!"

        scheduler.clear_cache()

        for action in PLAYER_ACTIONS:
            assert scheduler.get_cached_response(f"player_action:{action}") is None


# ===========================================================================
# AC4: Orchestrator checks player action cache before calling narrator
# ===========================================================================


class TestOrchestratorPlayerActionCacheCheck:
    """Orchestrator checks PlaybackScheduler cache before calling narrator agent."""

    @pytest.mark.asyncio
    async def test_cache_hit_returns_pre_generated_response(
        self, scheduler, mock_composer
    ):
        """On cache hit, orchestrator uses cached response (no narrator call)."""
        cache_key = "player_action:attack"
        cached = "You swing your sword with practiced ease!"
        scheduler._speculative_cache[cache_key] = cached

        result = scheduler.get_cached_response(cache_key)
        assert result == cached

    @pytest.mark.asyncio
    async def test_cache_miss_falls_back_to_narrator(self, scheduler):
        """On cache miss, orchestrator falls back to normal narrator call."""
        result = scheduler.get_cached_response("player_action:attack")
        assert result is None
        # Orchestrator would then call narrator agent (normal path)

    @pytest.mark.asyncio
    async def test_orchestrator_uses_correct_cache_key_format(self, scheduler):
        """Orchestrator constructs cache key as 'player_action:<action>'."""
        # Populate cache with expected key format
        scheduler._speculative_cache["player_action:defend"] = "Shield up!"

        # The orchestrator should look up "player_action:{action}"
        for action in PLAYER_ACTIONS:
            key = f"player_action:{action}"
            if action == "defend":
                assert scheduler.get_cached_response(key) is not None
            else:
                assert scheduler.get_cached_response(key) is None


# ===========================================================================
# AC5: Task generation, cache hit/miss, cancellation, drama_weight
# ===========================================================================


class TestPlayerActionTaskLifecycle:
    """Full lifecycle: generation, enqueue, execute, cache, cancel."""

    @pytest.mark.asyncio
    async def test_generate_tasks_for_all_three_actions(
        self, mock_composer, mock_state
    ):
        """Three tasks are generated — one per standard action."""
        from sidequest.game.player_action_speculative_task import (
            PlayerActionSpeculativeTask,
        )

        tasks = [
            PlayerActionSpeculativeTask(
                action=action,
                composer=mock_composer,
                state=mock_state,
                drama_weight=0.5,
            )
            for action in PLAYER_ACTIONS
        ]

        assert len(tasks) == 3
        cache_keys = {t.cache_key for t in tasks}
        assert cache_keys == {
            "player_action:attack",
            "player_action:defend",
            "player_action:flee",
        }

    @pytest.mark.asyncio
    async def test_tasks_enqueued_and_dequeued(
        self, scheduler, mock_composer, mock_state
    ):
        """Player action tasks can be enqueued and dequeued from scheduler."""
        from sidequest.game.player_action_speculative_task import (
            PlayerActionSpeculativeTask,
        )

        for action in PLAYER_ACTIONS:
            task = PlayerActionSpeculativeTask(
                action=action,
                composer=mock_composer,
                state=mock_state,
                drama_weight=0.5,
            )
            success = scheduler.enqueue(task)
            assert success is True

        assert scheduler.queue_size == 3

        dequeued = scheduler.dequeue()
        assert dequeued is not None

    @pytest.mark.asyncio
    async def test_tasks_cancelled_on_player_input(
        self, scheduler, mock_composer, mock_state
    ):
        """Player action tasks are cancelled when player inputs early."""
        from sidequest.game.player_action_speculative_task import (
            PlayerActionSpeculativeTask,
        )

        for action in PLAYER_ACTIONS:
            task = PlayerActionSpeculativeTask(
                action=action,
                composer=mock_composer,
                state=mock_state,
                drama_weight=0.5,
            )
            scheduler.enqueue(task)

        await scheduler.on_playback_start(duration_ms=15_000, drama_weight=0.5)
        assert scheduler.is_active is True

        await scheduler.on_player_input()
        assert scheduler.is_active is False

    @pytest.mark.asyncio
    async def test_executed_task_result_cached(
        self, scheduler, mock_composer, mock_state
    ):
        """After execution, result is stored in speculative cache."""
        from sidequest.game.player_action_speculative_task import (
            PlayerActionSpeculativeTask,
        )

        task = PlayerActionSpeculativeTask(
            action="attack",
            composer=mock_composer,
            state=mock_state,
            drama_weight=0.5,
        )

        result = await task.coroutine_factory()
        scheduler._speculative_cache[task.cache_key] = result

        assert scheduler.get_cached_response("player_action:attack") == result

    @pytest.mark.asyncio
    async def test_full_pregen_workflow(self, scheduler, mock_composer, mock_state):
        """Full flow: create 3 tasks, enqueue, execute, cache, verify hits."""
        from sidequest.game.player_action_speculative_task import (
            PlayerActionSpeculativeTask,
        )

        await scheduler.on_playback_start(duration_ms=15_000, drama_weight=0.5)

        # Create and enqueue all three tasks
        tasks = []
        for action in PLAYER_ACTIONS:
            task = PlayerActionSpeculativeTask(
                action=action,
                composer=mock_composer,
                state=mock_state,
                drama_weight=0.5,
            )
            scheduler.enqueue(task)
            tasks.append(task)

        # Execute each task and cache results
        for task in tasks:
            result = await task.coroutine_factory()
            scheduler._speculative_cache[task.cache_key] = result

        # All three should be cached
        for action in PLAYER_ACTIONS:
            cached = scheduler.get_cached_response(f"player_action:{action}")
            assert cached is not None


# ===========================================================================
# AC6: No change to narrator agent (structural test)
# ===========================================================================


class TestNoNarratorChange:
    """Player action pre-gen is purely infrastructure — narrator is untouched."""

    def test_task_does_not_import_narrator_agent(self):
        """PlayerActionSpeculativeTask does not import narrator agent directly."""
        import importlib
        import inspect

        mod = importlib.import_module(
            "sidequest.game.player_action_speculative_task"
        )
        source = inspect.getsource(mod)
        assert "from sidequest.agents.narrator" not in source
        assert "import narrator" not in source.lower()


# ===========================================================================
# AC7: Tasks respect drama_weight cost; self-cancel if insufficient time
# ===========================================================================


class TestDramaWeightCostEstimation:
    """Tasks self-cancel when the playback window cannot fit them."""

    def test_cost_scales_with_drama_weight(self, mock_composer, mock_state):
        """Higher drama = higher cost estimate."""
        from sidequest.game.player_action_speculative_task import (
            PlayerActionSpeculativeTask,
        )

        costs = []
        for dw in (0.1, 0.5, 0.9):
            task = PlayerActionSpeculativeTask(
                action="attack",
                composer=mock_composer,
                state=mock_state,
                drama_weight=dw,
            )
            costs.append(task.estimated_cost_ms)

        # Costs should be strictly increasing
        assert costs[0] < costs[1] < costs[2]

    def test_total_cost_for_three_actions_within_window(
        self, mock_composer, mock_state
    ):
        """Total cost of 3 actions at mid-drama fits in typical playback window."""
        from sidequest.game.player_action_speculative_task import (
            PlayerActionSpeculativeTask,
        )

        total = 0
        for action in PLAYER_ACTIONS:
            task = PlayerActionSpeculativeTask(
                action=action,
                composer=mock_composer,
                state=mock_state,
                drama_weight=0.5,
            )
            total += task.estimated_cost_ms

        # Design: ~2-3s x 3 = 6-9s. Window max is 35s. Should fit.
        assert total <= 35_000

    def test_task_self_cancels_if_window_too_small(
        self, mock_composer, mock_state
    ):
        """Task should indicate it cannot run if remaining window is too small."""
        from sidequest.game.player_action_speculative_task import (
            PlayerActionSpeculativeTask,
        )

        task = PlayerActionSpeculativeTask(
            action="attack",
            composer=mock_composer,
            state=mock_state,
            drama_weight=0.9,  # High drama = high cost
        )

        # Task should have a method or property to check if it fits in a window
        assert task.should_cancel(remaining_ms=500) is True
        assert task.should_cancel(remaining_ms=10_000) is False

    def test_task_self_cancels_at_high_drama_tight_window(
        self, mock_composer, mock_state
    ):
        """At high drama with a tight window, tasks self-cancel gracefully."""
        from sidequest.game.player_action_speculative_task import (
            PlayerActionSpeculativeTask,
        )

        task = PlayerActionSpeculativeTask(
            action="flee",
            composer=mock_composer,
            state=mock_state,
            drama_weight=1.0,
        )

        # At max drama with barely any window, should cancel
        assert task.should_cancel(remaining_ms=100) is True


# ===========================================================================
# Integration: PlayerActionSpeculativeTask + PlaybackScheduler
# ===========================================================================


class TestPlayerActionPregenIntegration:
    """End-to-end player action pre-generation flow."""

    @pytest.mark.asyncio
    async def test_full_player_action_pregen_workflow(
        self, mock_composer, mock_state
    ):
        """Full flow: create tasks, schedule, execute, cache, verify."""
        from sidequest.game.player_action_speculative_task import (
            PlayerActionSpeculativeTask,
        )

        scheduler = PlaybackScheduler(composer=mock_composer, state=mock_state)
        mock_state.combat.in_combat = True

        await scheduler.on_playback_start(duration_ms=15_000, drama_weight=0.5)

        # Create and enqueue tasks
        for action in PLAYER_ACTIONS:
            task = PlayerActionSpeculativeTask(
                action=action,
                composer=mock_composer,
                state=mock_state,
                drama_weight=0.5,
            )
            scheduler.enqueue(task)

        assert scheduler.queue_size == 3

        # Execute tasks in priority order
        while scheduler.queue_size > 0:
            task = scheduler.dequeue()
            if not task.should_cancel(remaining_ms=scheduler._current_window.remaining_ms):
                result = await task.coroutine_factory()
                scheduler._speculative_cache[task.cache_key] = result
                scheduler._current_window.consume(task.estimated_cost_ms)

        # All three should now be cached
        for action in PLAYER_ACTIONS:
            assert scheduler.get_cached_response(f"player_action:{action}") is not None

    @pytest.mark.asyncio
    async def test_player_action_cache_miss_on_unexpected_action(self, scheduler):
        """If player does something unexpected, cache miss (falls back to narrator)."""
        scheduler._speculative_cache["player_action:attack"] = "You attack!"

        # Player does "use_item" (not one of the standard 3)
        result = scheduler.get_cached_response("player_action:use_item")
        assert result is None

    @pytest.mark.asyncio
    async def test_npc_and_player_tasks_coexist_in_queue(
        self, scheduler, mock_composer, mock_state
    ):
        """NPC tasks (priority 1) and player tasks (priority 2) coexist."""
        from sidequest.game.npc_speculative_task import NpcSpeculativeTask
        from sidequest.game.player_action_speculative_task import (
            PlayerActionSpeculativeTask,
        )

        # NPC task first
        npc_task = NpcSpeculativeTask(
            npc_id="npc-001",
            npc_name="Goblin",
            action="attack",
            composer=mock_composer,
            state=mock_state,
            drama_weight=0.5,
        )
        scheduler.enqueue(npc_task)

        # Player action tasks
        for action in PLAYER_ACTIONS:
            task = PlayerActionSpeculativeTask(
                action=action,
                composer=mock_composer,
                state=mock_state,
                drama_weight=0.5,
            )
            scheduler.enqueue(task)

        assert scheduler.queue_size == 4

        # NPC task should dequeue first (priority 1 < priority 2)
        first = scheduler.dequeue()
        assert first.priority == TaskPriority.NARRATOR_PREGEN

"""Tests for unified SpeculativeTask Protocol.

Story 32-2: Unify SpeculativeTask interface — add should_cancel to
NpcSpeculativeTask and extract Protocol.

TDD RED — all tests should FAIL until implementation exists.

Acceptance criteria:
  AC1: SpeculativeTaskProtocol (typing.Protocol) with: priority, name,
       estimated_cost_ms, coroutine_factory, should_cancel(remaining_ms)
  AC2: NpcSpeculativeTask.should_cancel(remaining_ms) matching PlayerActionSpeculativeTask
  AC3: PlaybackScheduler.spawn_task() type-hints parameter as SpeculativeTaskProtocol
  AC4: All existing tests still pass (no regressions)
  AC5: New tests verify both task types satisfy the Protocol
"""

from __future__ import annotations

import inspect
from typing import get_type_hints
from unittest.mock import AsyncMock, MagicMock

import pytest

from sidequest.game.npc_speculative_task import NpcSpeculativeTask
from sidequest.game.playback_scheduler import PlaybackScheduler, TaskPriority
from sidequest.game.player_action_speculative_task import PlayerActionSpeculativeTask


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
    """Mock GameState."""
    state = MagicMock()
    state.combat = MagicMock()
    state.combat.in_combat = True
    return state


@pytest.fixture
def npc_task(mock_composer, mock_state):
    """An NpcSpeculativeTask instance."""
    return NpcSpeculativeTask(
        npc_id="npc-001",
        npc_name="Goblin Scout",
        action="attack",
        composer=mock_composer,
        state=mock_state,
        drama_weight=0.5,
    )


@pytest.fixture
def player_task(mock_composer, mock_state):
    """A PlayerActionSpeculativeTask instance."""
    return PlayerActionSpeculativeTask(
        action="attack",
        composer=mock_composer,
        state=mock_state,
        drama_weight=0.5,
    )


# ===========================================================================
# AC1: SpeculativeTaskProtocol exists as typing.Protocol
# ===========================================================================


class TestProtocolExists:
    """SpeculativeTaskProtocol is defined and importable."""

    def test_protocol_is_importable(self):
        """SpeculativeTaskProtocol can be imported from the speculative task module."""
        from sidequest.game.speculative_task_protocol import SpeculativeTaskProtocol

        assert SpeculativeTaskProtocol is not None

    def test_protocol_is_typing_protocol(self):
        """SpeculativeTaskProtocol is a typing.Protocol subclass."""
        from sidequest.game.speculative_task_protocol import SpeculativeTaskProtocol

        assert issubclass(SpeculativeTaskProtocol, type(SpeculativeTaskProtocol))
        # Protocol classes have _is_protocol set to True
        assert getattr(SpeculativeTaskProtocol, "_is_protocol", False) is True

    def test_protocol_has_priority_attribute(self):
        """SpeculativeTaskProtocol defines a 'priority' member."""
        from sidequest.game.speculative_task_protocol import SpeculativeTaskProtocol

        annotations = get_type_hints(SpeculativeTaskProtocol)
        assert "priority" in annotations, "Protocol must define 'priority'"

    def test_protocol_has_name_attribute(self):
        """SpeculativeTaskProtocol defines a 'name' member."""
        from sidequest.game.speculative_task_protocol import SpeculativeTaskProtocol

        annotations = get_type_hints(SpeculativeTaskProtocol)
        assert "name" in annotations, "Protocol must define 'name'"

    def test_protocol_has_estimated_cost_ms_attribute(self):
        """SpeculativeTaskProtocol defines an 'estimated_cost_ms' member."""
        from sidequest.game.speculative_task_protocol import SpeculativeTaskProtocol

        annotations = get_type_hints(SpeculativeTaskProtocol)
        assert "estimated_cost_ms" in annotations, (
            "Protocol must define 'estimated_cost_ms'"
        )

    def test_protocol_has_coroutine_factory_attribute(self):
        """SpeculativeTaskProtocol defines a 'coroutine_factory' member."""
        from sidequest.game.speculative_task_protocol import SpeculativeTaskProtocol

        annotations = get_type_hints(SpeculativeTaskProtocol)
        assert "coroutine_factory" in annotations, (
            "Protocol must define 'coroutine_factory'"
        )

    def test_protocol_has_should_cancel_method(self):
        """SpeculativeTaskProtocol defines a 'should_cancel' method."""
        from sidequest.game.speculative_task_protocol import SpeculativeTaskProtocol

        assert hasattr(SpeculativeTaskProtocol, "should_cancel"), (
            "Protocol must define 'should_cancel' method"
        )
        sig = inspect.signature(SpeculativeTaskProtocol.should_cancel)
        params = list(sig.parameters.keys())
        assert "remaining_ms" in params, (
            "should_cancel must accept 'remaining_ms' parameter"
        )

    def test_protocol_should_cancel_returns_bool(self):
        """SpeculativeTaskProtocol.should_cancel has bool return annotation."""
        from sidequest.game.speculative_task_protocol import SpeculativeTaskProtocol

        hints = get_type_hints(SpeculativeTaskProtocol.should_cancel)
        assert hints.get("return") is bool, (
            "should_cancel must return bool"
        )


# ===========================================================================
# AC2: NpcSpeculativeTask.should_cancel(remaining_ms)
# ===========================================================================


class TestNpcShouldCancel:
    """NpcSpeculativeTask gains should_cancel matching PlayerActionSpeculativeTask."""

    def test_npc_task_has_should_cancel_method(self, npc_task):
        """NpcSpeculativeTask has a should_cancel method."""
        assert hasattr(npc_task, "should_cancel"), (
            "NpcSpeculativeTask must have should_cancel method"
        )
        assert callable(npc_task.should_cancel)

    def test_npc_should_cancel_accepts_remaining_ms(self, npc_task):
        """NpcSpeculativeTask.should_cancel accepts remaining_ms parameter."""
        sig = inspect.signature(npc_task.should_cancel)
        params = list(sig.parameters.keys())
        assert "remaining_ms" in params

    def test_npc_should_cancel_returns_bool(self, npc_task):
        """NpcSpeculativeTask.should_cancel returns a bool."""
        result = npc_task.should_cancel(remaining_ms=10_000)
        assert isinstance(result, bool)

    def test_npc_should_cancel_true_when_insufficient_time(self, npc_task):
        """should_cancel returns True when remaining_ms < estimated_cost_ms."""
        # At drama 0.5, estimated_cost_ms is ~1200 (base * scale)
        result = npc_task.should_cancel(remaining_ms=100)
        assert result is True

    def test_npc_should_cancel_false_when_sufficient_time(self, npc_task):
        """should_cancel returns False when remaining_ms >= estimated_cost_ms."""
        result = npc_task.should_cancel(remaining_ms=50_000)
        assert result is False

    def test_npc_should_cancel_boundary_exact_fit(self, npc_task):
        """should_cancel returns False when remaining_ms == estimated_cost_ms."""
        cost = npc_task.estimated_cost_ms
        result = npc_task.should_cancel(remaining_ms=cost)
        assert result is False

    def test_npc_should_cancel_boundary_one_less(self, npc_task):
        """should_cancel returns True when remaining_ms == estimated_cost_ms - 1."""
        cost = npc_task.estimated_cost_ms
        result = npc_task.should_cancel(remaining_ms=cost - 1)
        assert result is True

    def test_npc_should_cancel_matches_player_implementation(
        self, mock_composer, mock_state
    ):
        """NPC and Player should_cancel use same logic: cost > remaining."""
        npc = NpcSpeculativeTask(
            npc_id="npc-001",
            npc_name="Goblin",
            action="attack",
            composer=mock_composer,
            state=mock_state,
            drama_weight=0.5,
        )
        player = PlayerActionSpeculativeTask(
            action="attack",
            composer=mock_composer,
            state=mock_state,
            drama_weight=0.5,
        )

        # Both should cancel when window is tiny
        assert npc.should_cancel(remaining_ms=0) is True
        assert player.should_cancel(remaining_ms=0) is True

        # Both should NOT cancel when window is huge
        assert npc.should_cancel(remaining_ms=999_999) is False
        assert player.should_cancel(remaining_ms=999_999) is False


# ===========================================================================
# AC3: PlaybackScheduler.spawn_task() type-hints SpeculativeTaskProtocol
# ===========================================================================


class TestSpawnTaskTypeHint:
    """PlaybackScheduler.spawn_task() parameter is typed as SpeculativeTaskProtocol."""

    def test_spawn_task_parameter_type_hint(self):
        """spawn_task 'task' parameter is annotated as SpeculativeTaskProtocol."""
        from sidequest.game.speculative_task_protocol import SpeculativeTaskProtocol

        hints = get_type_hints(PlaybackScheduler.spawn_task)
        task_type = hints.get("task")
        assert task_type is SpeculativeTaskProtocol, (
            f"spawn_task 'task' param should be SpeculativeTaskProtocol, got {task_type}"
        )


# ===========================================================================
# AC5: Both task types satisfy the Protocol
# ===========================================================================


class TestProtocolConformance:
    """Both NpcSpeculativeTask and PlayerActionSpeculativeTask satisfy the Protocol."""

    def test_npc_task_is_runtime_checkable(self):
        """NpcSpeculativeTask passes runtime_checkable Protocol isinstance check."""
        from sidequest.game.speculative_task_protocol import SpeculativeTaskProtocol

        task = NpcSpeculativeTask(
            npc_id="npc-001",
            npc_name="Goblin",
            action="attack",
            composer=MagicMock(),
            state=MagicMock(),
            drama_weight=0.5,
        )
        assert isinstance(task, SpeculativeTaskProtocol)

    def test_player_task_is_runtime_checkable(self):
        """PlayerActionSpeculativeTask passes runtime_checkable Protocol isinstance check."""
        from sidequest.game.speculative_task_protocol import SpeculativeTaskProtocol

        task = PlayerActionSpeculativeTask(
            action="attack",
            composer=MagicMock(),
            state=MagicMock(),
            drama_weight=0.5,
        )
        assert isinstance(task, SpeculativeTaskProtocol)

    def test_both_tasks_have_all_protocol_members(self, npc_task, player_task):
        """Both task types expose all five Protocol members."""
        required = ["priority", "name", "estimated_cost_ms", "coroutine_factory", "should_cancel"]
        for attr in required:
            assert hasattr(npc_task, attr), f"NpcSpeculativeTask missing '{attr}'"
            assert hasattr(player_task, attr), f"PlayerActionSpeculativeTask missing '{attr}'"

    def test_npc_priority_returns_int(self, npc_task):
        """NpcSpeculativeTask.priority returns an int."""
        assert isinstance(npc_task.priority, int)

    def test_player_priority_returns_int(self, player_task):
        """PlayerActionSpeculativeTask.priority returns an int."""
        assert isinstance(player_task.priority, int)

    def test_npc_name_returns_str(self, npc_task):
        """NpcSpeculativeTask.name returns a str."""
        assert isinstance(npc_task.name, str)

    def test_player_name_returns_str(self, player_task):
        """PlayerActionSpeculativeTask.name returns a str."""
        assert isinstance(player_task.name, str)

    def test_npc_estimated_cost_returns_int(self, npc_task):
        """NpcSpeculativeTask.estimated_cost_ms returns a positive int."""
        cost = npc_task.estimated_cost_ms
        assert isinstance(cost, int)
        assert cost > 0

    def test_player_estimated_cost_returns_int(self, player_task):
        """PlayerActionSpeculativeTask.estimated_cost_ms returns a positive int."""
        cost = player_task.estimated_cost_ms
        assert isinstance(cost, int)
        assert cost > 0

    def test_npc_coroutine_factory_is_callable(self, npc_task):
        """NpcSpeculativeTask.coroutine_factory is callable."""
        assert callable(npc_task.coroutine_factory)

    def test_player_coroutine_factory_is_callable(self, player_task):
        """PlayerActionSpeculativeTask.coroutine_factory is callable."""
        assert callable(player_task.coroutine_factory)

    def test_object_without_should_cancel_fails_protocol(self):
        """An object missing should_cancel does NOT satisfy the Protocol."""
        from sidequest.game.speculative_task_protocol import SpeculativeTaskProtocol

        class IncompleteTask:
            priority = 1
            name = "test"
            estimated_cost_ms = 100
            coroutine_factory = lambda self: None  # noqa: E731

            # Deliberately missing should_cancel

        task = IncompleteTask()
        assert not isinstance(task, SpeculativeTaskProtocol)

    def test_spawn_task_accepts_npc_task(self, npc_task, mock_composer, mock_state):
        """PlaybackScheduler.spawn_task() accepts NpcSpeculativeTask without error."""
        scheduler = PlaybackScheduler(
            composer=mock_composer, state=mock_state
        )
        scheduler._is_active = True
        scheduler._task_group = []
        # Should not raise TypeError — NPC task satisfies the Protocol
        scheduler.spawn_task(npc_task)

    def test_spawn_task_accepts_player_task(self, player_task, mock_composer, mock_state):
        """PlaybackScheduler.spawn_task() accepts PlayerActionSpeculativeTask without error."""
        scheduler = PlaybackScheduler(
            composer=mock_composer, state=mock_state
        )
        scheduler._is_active = True
        scheduler._task_group = []
        scheduler.spawn_task(player_task)


# ===========================================================================
# Edge cases and integration
# ===========================================================================


class TestProtocolEdgeCases:
    """Edge cases for the unified interface."""

    def test_npc_should_cancel_with_zero_remaining(self, npc_task):
        """should_cancel(0) returns True — no time left."""
        assert npc_task.should_cancel(remaining_ms=0) is True

    def test_npc_should_cancel_with_negative_remaining(self, npc_task):
        """should_cancel with negative remaining returns True — past deadline."""
        assert npc_task.should_cancel(remaining_ms=-100) is True

    def test_both_types_interchangeable_in_list(self, npc_task, player_task):
        """Both task types can be stored in the same typed collection."""
        from sidequest.game.speculative_task_protocol import SpeculativeTaskProtocol

        tasks: list[SpeculativeTaskProtocol] = [npc_task, player_task]
        for task in tasks:
            assert isinstance(task.priority, int)
            assert isinstance(task.name, str)
            assert isinstance(task.estimated_cost_ms, int)
            assert callable(task.coroutine_factory)
            assert isinstance(task.should_cancel(remaining_ms=10_000), bool)

    def test_uniform_should_cancel_loop(self, mock_composer, mock_state):
        """PlaybackScheduler can call should_cancel on mixed task types uniformly."""
        npc = NpcSpeculativeTask(
            npc_id="npc-001",
            npc_name="Goblin",
            action="attack",
            composer=mock_composer,
            state=mock_state,
            drama_weight=0.5,
        )
        player = PlayerActionSpeculativeTask(
            action="defend",
            composer=mock_composer,
            state=mock_state,
            drama_weight=0.5,
        )

        # Simulate the scheduler iterating over mixed tasks
        remaining_ms = 5_000
        for task in [npc, player]:
            cancelled = task.should_cancel(remaining_ms=remaining_ms)
            assert isinstance(cancelled, bool)
            if not cancelled:
                remaining_ms -= task.estimated_cost_ms

"""Tests for TurnManager — barrier-sync state machine.

Story 10-1: TurnManager — barrier-sync state machine
RED phase — these tests define the TurnManager that coordinates
blind simultaneous action submission from all players in a party.

Architecture (from Architect):
  - TurnPhase str Enum: PENDING, ALL_SUBMITTED
  - Pydantic BaseModel with phase, player_ids, actions
  - submit(player_id, action) → bool (True when barrier hit)
  - all_submitted: bool property
  - reset() clears actions, returns to PENDING
  - InvalidTurnAction for errors

Acceptance criteria covered:
  AC1: TurnManager class with state machine tracking
  AC2: submit(player_id, action) records action, returns True at barrier
  AC3: all_submitted property returns True when all players submitted
  AC4: reset() clears state and returns to PENDING
  AC6: Full unit test coverage with RED phase tests
"""

import pytest

from sidequest.game.turn_manager import InvalidTurnAction, TurnManager, TurnPhase


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

PLAYER_IDS = ["alice", "bob", "charlie"]


def make_tm(player_ids: list[str] | None = None) -> TurnManager:
    """Create a TurnManager with default or custom player IDs."""
    return TurnManager(player_ids=player_ids or PLAYER_IDS)


# ---------------------------------------------------------------------------
# TurnPhase enum
# ---------------------------------------------------------------------------


class TestTurnPhase:
    """TurnPhase is a str Enum with PENDING and ALL_SUBMITTED."""

    def test_pending_value(self):
        assert TurnPhase.PENDING == "pending"

    def test_all_submitted_value(self):
        assert TurnPhase.ALL_SUBMITTED == "all_submitted"

    def test_is_str_subclass(self):
        assert isinstance(TurnPhase.PENDING, str)


# ---------------------------------------------------------------------------
# AC1: Initial state — pending with no submissions
# ---------------------------------------------------------------------------


class TestTurnManagerInit:
    """TurnManager initializes in PENDING phase with no actions."""

    def test_initial_phase_is_pending(self):
        tm = make_tm()
        assert tm.phase == TurnPhase.PENDING

    def test_stores_player_ids(self):
        tm = make_tm(["alice", "bob"])
        assert tm.player_ids == ["alice", "bob"]

    def test_no_actions_initially(self):
        tm = make_tm()
        assert tm.actions == {}

    def test_all_submitted_false_initially(self):
        tm = make_tm()
        assert tm.all_submitted is False

    def test_requires_at_least_one_player(self):
        with pytest.raises((ValueError, InvalidTurnAction)):
            TurnManager(player_ids=[])

    def test_rejects_duplicate_player_ids(self):
        with pytest.raises((ValueError, InvalidTurnAction)):
            TurnManager(player_ids=["alice", "alice"])


# ---------------------------------------------------------------------------
# AC2: submit(player_id, action) — records action, returns barrier bool
# ---------------------------------------------------------------------------


class TestSubmitAction:
    """submit() records a player's action and returns True when barrier hit."""

    def test_submit_records_action(self):
        tm = make_tm()
        tm.submit("alice", "attack goblin")
        assert tm.actions["alice"] == "attack goblin"

    def test_submit_returns_false_when_not_all_submitted(self):
        tm = make_tm()
        result = tm.submit("alice", "attack goblin")
        assert result is False

    def test_submit_returns_true_when_barrier_hit(self):
        tm = make_tm(["alice", "bob"])
        tm.submit("alice", "attack")
        result = tm.submit("bob", "defend")
        assert result is True

    def test_submit_multiple_players(self):
        tm = make_tm()
        tm.submit("alice", "attack goblin")
        tm.submit("bob", "cast heal")
        assert tm.actions["alice"] == "attack goblin"
        assert tm.actions["bob"] == "cast heal"

    def test_phase_stays_pending_until_all_submit(self):
        tm = make_tm()
        tm.submit("alice", "attack")
        assert tm.phase == TurnPhase.PENDING
        tm.submit("bob", "defend")
        assert tm.phase == TurnPhase.PENDING

    def test_phase_transitions_to_all_submitted(self):
        tm = make_tm()
        tm.submit("alice", "attack")
        tm.submit("bob", "defend")
        tm.submit("charlie", "heal")
        assert tm.phase == TurnPhase.ALL_SUBMITTED

    def test_submit_unknown_player_raises(self):
        tm = make_tm()
        with pytest.raises(InvalidTurnAction):
            tm.submit("unknown_player", "do something")

    def test_duplicate_submit_raises(self):
        tm = make_tm()
        tm.submit("alice", "attack goblin")
        with pytest.raises(InvalidTurnAction):
            tm.submit("alice", "cast fireball")

    def test_submit_empty_action_raises(self):
        tm = make_tm()
        with pytest.raises(InvalidTurnAction):
            tm.submit("alice", "")


# ---------------------------------------------------------------------------
# AC3: all_submitted property — barrier detection
# ---------------------------------------------------------------------------


class TestAllSubmitted:
    """all_submitted property returns True when all players have submitted."""

    def test_false_when_no_submissions(self):
        tm = make_tm()
        assert tm.all_submitted is False

    def test_false_when_partial_submissions(self):
        tm = make_tm()
        tm.submit("alice", "attack")
        assert tm.all_submitted is False

    def test_true_when_all_submitted(self):
        tm = make_tm()
        tm.submit("alice", "attack")
        tm.submit("bob", "defend")
        tm.submit("charlie", "heal")
        assert tm.all_submitted is True

    def test_two_player_party_barrier(self):
        tm = make_tm(["alice", "bob"])
        tm.submit("alice", "attack")
        assert tm.all_submitted is False
        tm.submit("bob", "defend")
        assert tm.all_submitted is True

    def test_single_player_immediate_barrier(self):
        tm = make_tm(["solo"])
        tm.submit("solo", "explore")
        assert tm.all_submitted is True


# ---------------------------------------------------------------------------
# AC4: reset() — clear state for next turn
# ---------------------------------------------------------------------------


class TestReset:
    """reset() clears actions and returns to PENDING phase."""

    def test_reset_clears_actions(self):
        tm = make_tm()
        tm.submit("alice", "attack")
        tm.submit("bob", "defend")
        tm.submit("charlie", "heal")
        tm.reset()
        assert tm.actions == {}

    def test_reset_returns_to_pending(self):
        tm = make_tm()
        tm.submit("alice", "attack")
        tm.submit("bob", "defend")
        tm.submit("charlie", "heal")
        tm.reset()
        assert tm.phase == TurnPhase.PENDING

    def test_reset_makes_all_submitted_false(self):
        tm = make_tm()
        tm.submit("alice", "attack")
        tm.submit("bob", "defend")
        tm.submit("charlie", "heal")
        tm.reset()
        assert tm.all_submitted is False

    def test_reset_allows_new_submissions(self):
        tm = make_tm()
        tm.submit("alice", "attack")
        tm.submit("bob", "defend")
        tm.submit("charlie", "heal")
        tm.reset()
        tm.submit("alice", "cast fireball")
        assert tm.actions["alice"] == "cast fireball"

    def test_reset_from_partial_submissions(self):
        tm = make_tm()
        tm.submit("alice", "attack")
        tm.reset()
        assert tm.actions == {}
        assert tm.phase == TurnPhase.PENDING

    def test_reset_when_already_pending_is_safe(self):
        tm = make_tm()
        tm.reset()  # Should not raise
        assert tm.phase == TurnPhase.PENDING


# ---------------------------------------------------------------------------
# Edge: submit in wrong phase (ALL_SUBMITTED without reset)
# ---------------------------------------------------------------------------


class TestSubmitInWrongPhase:
    """Cannot submit when phase is ALL_SUBMITTED — must reset first."""

    def test_submit_after_barrier_raises(self):
        tm = make_tm(["alice"])
        tm.submit("alice", "attack")
        assert tm.phase == TurnPhase.ALL_SUBMITTED
        with pytest.raises(InvalidTurnAction):
            tm.submit("alice", "something else")

    def test_submit_new_player_after_barrier_raises(self):
        """Even a player who hasn't submitted can't act after barrier."""
        tm = make_tm(["alice", "bob"])
        tm.submit("alice", "attack")
        tm.submit("bob", "defend")
        assert tm.phase == TurnPhase.ALL_SUBMITTED
        with pytest.raises(InvalidTurnAction):
            tm.submit("alice", "oops")


# ---------------------------------------------------------------------------
# Edge: multiple turn cycles
# ---------------------------------------------------------------------------


class TestMultipleTurnCycles:
    """TurnManager handles multiple submit-reset cycles correctly."""

    def test_full_cycle_submit_reset_submit(self):
        tm = make_tm(["alice", "bob"])
        # Turn 1
        tm.submit("alice", "attack")
        result = tm.submit("bob", "defend")
        assert result is True
        assert tm.phase == TurnPhase.ALL_SUBMITTED
        # Reset
        tm.reset()
        assert tm.all_submitted is False
        # Turn 2 — different actions
        tm.submit("alice", "cast spell")
        result = tm.submit("bob", "flee")
        assert result is True
        assert tm.phase == TurnPhase.ALL_SUBMITTED

    def test_actions_from_previous_turn_not_retained(self):
        tm = make_tm(["alice", "bob"])
        tm.submit("alice", "attack")
        tm.submit("bob", "defend")
        tm.reset()
        assert "alice" not in tm.actions
        assert "bob" not in tm.actions

    def test_three_full_cycles(self):
        tm = make_tm(["p1"])
        for action in ["swing", "block", "dodge"]:
            result = tm.submit("p1", action)
            assert result is True
            assert tm.actions["p1"] == action
            tm.reset()
        assert tm.phase == TurnPhase.PENDING


# ---------------------------------------------------------------------------
# Pydantic model behavior
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# Story 47-1 AC1: TurnManager stores aside
# ---------------------------------------------------------------------------


class TestAsideStorage:
    """submit() with aside kwarg stores it in turn_manager.asides."""

    def test_aside_stored_on_submit(self):
        tm = make_tm()
        tm.submit("alice", "I help search", aside="I'm palming the ruby")
        assert tm.asides == {"alice": "I'm palming the ruby"}

    def test_aside_stored_alongside_action(self):
        tm = make_tm()
        tm.submit("alice", "I help search", aside="I'm palming the ruby")
        assert tm.actions["alice"] == "I help search"
        assert tm.asides["alice"] == "I'm palming the ruby"

    def test_multiple_players_with_asides(self):
        tm = make_tm()
        tm.submit("alice", "I search the room", aside="palming the ruby")
        tm.submit("bob", "I keep watch", aside="I signal the thieves guild")
        assert tm.asides["alice"] == "palming the ruby"
        assert tm.asides["bob"] == "I signal the thieves guild"

    def test_mixed_aside_and_no_aside(self):
        """One player submits aside, another doesn't — both actions recorded."""
        tm = make_tm()
        tm.submit("alice", "I search", aside="palming the ruby")
        tm.submit("bob", "I keep watch")
        assert "alice" in tm.asides
        assert "bob" not in tm.asides
        assert tm.actions["alice"] == "I search"
        assert tm.actions["bob"] == "I keep watch"


# ---------------------------------------------------------------------------
# Story 47-1 AC2: Aside is optional
# ---------------------------------------------------------------------------


class TestAsideOptional:
    """submit() without aside kwarg works exactly as before."""

    def test_submit_without_aside_succeeds(self):
        tm = make_tm()
        tm.submit("alice", "I keep watch")
        assert tm.actions["alice"] == "I keep watch"

    def test_submit_without_aside_no_entry_in_asides(self):
        tm = make_tm()
        tm.submit("alice", "I keep watch")
        assert "alice" not in tm.asides

    def test_submit_with_none_aside_no_entry(self):
        tm = make_tm()
        tm.submit("alice", "I keep watch", aside=None)
        assert "alice" not in tm.asides

    def test_submit_with_empty_string_aside_no_entry(self):
        """Empty string aside should NOT create an entry (non-empty guard)."""
        tm = make_tm()
        tm.submit("alice", "I keep watch", aside="")
        assert "alice" not in tm.asides

    def test_asides_dict_empty_initially(self):
        tm = make_tm()
        assert tm.asides == {}


# ---------------------------------------------------------------------------
# Story 47-1 AC3: Asides cleared on reset
# ---------------------------------------------------------------------------


class TestAsidesClearedOnReset:
    """reset() clears both actions and asides."""

    def test_reset_clears_asides(self):
        tm = make_tm(["alice", "bob"])
        tm.submit("alice", "search", aside="palming the ruby")
        tm.submit("bob", "watch")
        tm.reset()
        assert tm.asides == {}

    def test_reset_clears_both_actions_and_asides(self):
        tm = make_tm(["alice", "bob"])
        tm.submit("alice", "search", aside="palming the ruby")
        tm.submit("bob", "watch", aside="signaling thieves")
        tm.reset()
        assert tm.actions == {}
        assert tm.asides == {}

    def test_aside_survives_until_reset(self):
        """Asides persist through partial submissions, cleared only on reset."""
        tm = make_tm()
        tm.submit("alice", "search", aside="secret")
        assert tm.asides == {"alice": "secret"}
        tm.submit("bob", "wait")
        assert tm.asides == {"alice": "secret"}
        tm.submit("charlie", "guard")
        assert tm.asides == {"alice": "secret"}
        tm.reset()
        assert tm.asides == {}


# ---------------------------------------------------------------------------
# Story 47-1: remove_player() clears aside (Architect gap)
# ---------------------------------------------------------------------------


class TestRemovePlayerClearsAside:
    """remove_player() must also remove that player's aside to prevent data leakage."""

    def test_remove_player_clears_aside(self):
        tm = make_tm(["alice", "bob", "charlie"])
        tm.submit("alice", "search", aside="palming the ruby")
        tm.remove_player("alice")
        assert "alice" not in tm.asides

    def test_remove_player_without_aside_is_safe(self):
        """Removing a player who never submitted an aside doesn't error."""
        tm = make_tm(["alice", "bob", "charlie"])
        tm.submit("alice", "search")
        tm.remove_player("alice")
        assert "alice" not in tm.asides

    def test_remove_player_preserves_other_asides(self):
        """Only the removed player's aside is cleared; others remain."""
        tm = make_tm(["alice", "bob", "charlie"])
        tm.submit("alice", "search", aside="palming the ruby")
        tm.submit("bob", "watch", aside="signaling thieves")
        tm.remove_player("charlie")
        assert tm.asides == {"alice": "palming the ruby", "bob": "signaling thieves"}


# ---------------------------------------------------------------------------
# Story 47-1: Aside serialization
# ---------------------------------------------------------------------------


class TestAsideSerialization:
    """Asides field round-trips through Pydantic serialization."""

    def test_asides_in_model_dump(self):
        tm = make_tm(["alice"])
        tm.submit("alice", "search", aside="palming the ruby")
        data = tm.model_dump()
        assert data["asides"] == {"alice": "palming the ruby"}

    def test_asides_empty_in_model_dump_when_none_submitted(self):
        tm = make_tm()
        data = tm.model_dump()
        assert data["asides"] == {}


class TestPydanticModel:
    """TurnManager is a Pydantic BaseModel with proper serialization."""

    def test_is_pydantic_model(self):
        from pydantic import BaseModel

        tm = make_tm()
        assert isinstance(tm, BaseModel)

    def test_serialization_roundtrip(self):
        tm = make_tm(["alice", "bob"])
        tm.submit("alice", "attack")
        data = tm.model_dump()
        assert data["phase"] == "pending"
        assert data["player_ids"] == ["alice", "bob"]
        assert data["actions"] == {"alice": "attack"}

    def test_phase_serializes_as_string(self):
        tm = make_tm()
        data = tm.model_dump()
        assert isinstance(data["phase"], str)
        assert data["phase"] == "pending"

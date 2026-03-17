"""Tests for TurnManager — barrier-sync state machine.

Story 10-1: TurnManager — barrier-sync state machine
RED phase — these tests define the TurnManager that coordinates
blind simultaneous action submission from all players in a party.

The TurnManager:
  - Tracks turn state: pending, submitted (per-player), all_submitted
  - Accepts action submissions from each player
  - Detects when all players have submitted (barrier reached)
  - Resets for the next turn cycle

Acceptance criteria covered:
  AC1: TurnManager class with state machine tracking
  AC2: submit(player_id, action) records player action
  AC3: check_all_submitted() returns True when all players submitted
  AC4: reset() clears state and returns to pending
  AC6: Full unit test coverage with RED phase tests
"""

import pytest

from sidequest.game.turn_manager import TurnManager


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

PLAYER_IDS = ["alice", "bob", "charlie"]


def make_turn_manager(player_ids: list[str] | None = None) -> TurnManager:
    """Create a TurnManager with default or custom player IDs."""
    return TurnManager(player_ids=player_ids or PLAYER_IDS)


# ---------------------------------------------------------------------------
# AC1: TurnManager state machine — initial state
# ---------------------------------------------------------------------------


class TestTurnManagerInit:
    """TurnManager initializes in the pending state with no submissions."""

    def test_initial_state_is_pending(self):
        tm = make_turn_manager()
        assert tm.state == "pending"

    def test_stores_player_ids(self):
        tm = make_turn_manager(["alice", "bob"])
        assert tm.player_ids == ["alice", "bob"]

    def test_no_submissions_initially(self):
        tm = make_turn_manager()
        assert tm.submissions == {}

    def test_pending_players_equals_all_players_initially(self):
        tm = make_turn_manager()
        assert set(tm.pending_players) == set(PLAYER_IDS)

    def test_requires_at_least_one_player(self):
        with pytest.raises((ValueError, TypeError)):
            TurnManager(player_ids=[])

    def test_rejects_duplicate_player_ids(self):
        with pytest.raises(ValueError):
            TurnManager(player_ids=["alice", "alice"])


# ---------------------------------------------------------------------------
# AC2: submit(player_id, action) — records player actions
# ---------------------------------------------------------------------------


class TestSubmitAction:
    """submit() records a player's action for the current turn."""

    def test_submit_records_action(self):
        tm = make_turn_manager()
        tm.submit("alice", "attack goblin")
        assert tm.submissions["alice"] == "attack goblin"

    def test_submit_removes_player_from_pending(self):
        tm = make_turn_manager()
        tm.submit("alice", "attack goblin")
        assert "alice" not in tm.pending_players

    def test_submit_preserves_other_pending_players(self):
        tm = make_turn_manager()
        tm.submit("alice", "attack goblin")
        assert "bob" in tm.pending_players
        assert "charlie" in tm.pending_players

    def test_submit_multiple_players(self):
        tm = make_turn_manager()
        tm.submit("alice", "attack goblin")
        tm.submit("bob", "cast heal")
        assert tm.submissions["alice"] == "attack goblin"
        assert tm.submissions["bob"] == "cast heal"

    def test_submit_unknown_player_raises(self):
        tm = make_turn_manager()
        with pytest.raises((ValueError, KeyError)):
            tm.submit("unknown_player", "do something")

    def test_double_submit_same_player_raises(self):
        tm = make_turn_manager()
        tm.submit("alice", "attack goblin")
        with pytest.raises(ValueError):
            tm.submit("alice", "cast fireball")

    def test_submit_empty_action_raises(self):
        tm = make_turn_manager()
        with pytest.raises(ValueError):
            tm.submit("alice", "")


# ---------------------------------------------------------------------------
# AC3: check_all_submitted() — barrier detection
# ---------------------------------------------------------------------------


class TestCheckAllSubmitted:
    """check_all_submitted() returns True when all players have submitted."""

    def test_false_when_no_submissions(self):
        tm = make_turn_manager()
        assert tm.check_all_submitted() is False

    def test_false_when_partial_submissions(self):
        tm = make_turn_manager()
        tm.submit("alice", "attack goblin")
        assert tm.check_all_submitted() is False

    def test_true_when_all_submitted(self):
        tm = make_turn_manager()
        tm.submit("alice", "attack goblin")
        tm.submit("bob", "cast heal")
        tm.submit("charlie", "defend")
        assert tm.check_all_submitted() is True

    def test_state_transitions_to_all_submitted(self):
        tm = make_turn_manager()
        tm.submit("alice", "attack goblin")
        tm.submit("bob", "cast heal")
        tm.submit("charlie", "defend")
        assert tm.state == "all_submitted"

    def test_state_stays_pending_until_all_submit(self):
        tm = make_turn_manager()
        tm.submit("alice", "attack goblin")
        assert tm.state == "pending"
        tm.submit("bob", "cast heal")
        assert tm.state == "pending"

    def test_two_player_party_barrier(self):
        tm = make_turn_manager(["alice", "bob"])
        tm.submit("alice", "attack")
        assert tm.check_all_submitted() is False
        tm.submit("bob", "defend")
        assert tm.check_all_submitted() is True

    def test_single_player_party_immediate_barrier(self):
        tm = make_turn_manager(["solo_player"])
        tm.submit("solo_player", "explore")
        assert tm.check_all_submitted() is True


# ---------------------------------------------------------------------------
# AC4: reset() — clear state for next turn
# ---------------------------------------------------------------------------


class TestReset:
    """reset() clears submissions and returns to pending state."""

    def test_reset_clears_submissions(self):
        tm = make_turn_manager()
        tm.submit("alice", "attack goblin")
        tm.submit("bob", "cast heal")
        tm.submit("charlie", "defend")
        tm.reset()
        assert tm.submissions == {}

    def test_reset_returns_to_pending_state(self):
        tm = make_turn_manager()
        tm.submit("alice", "attack goblin")
        tm.submit("bob", "cast heal")
        tm.submit("charlie", "defend")
        tm.reset()
        assert tm.state == "pending"

    def test_reset_restores_all_pending_players(self):
        tm = make_turn_manager()
        tm.submit("alice", "attack goblin")
        tm.submit("bob", "cast heal")
        tm.submit("charlie", "defend")
        tm.reset()
        assert set(tm.pending_players) == set(PLAYER_IDS)

    def test_reset_allows_new_submissions(self):
        tm = make_turn_manager()
        tm.submit("alice", "attack goblin")
        tm.submit("bob", "cast heal")
        tm.submit("charlie", "defend")
        tm.reset()
        # Should accept new submissions after reset
        tm.submit("alice", "cast fireball")
        assert tm.submissions["alice"] == "cast fireball"

    def test_reset_from_partial_submissions(self):
        tm = make_turn_manager()
        tm.submit("alice", "attack goblin")
        tm.reset()
        assert tm.submissions == {}
        assert tm.state == "pending"

    def test_reset_when_already_pending(self):
        tm = make_turn_manager()
        tm.reset()  # Should not raise
        assert tm.state == "pending"


# ---------------------------------------------------------------------------
# Edge cases: submit after reset cycle
# ---------------------------------------------------------------------------


class TestMultipleTurnCycles:
    """TurnManager handles multiple submit-reset cycles correctly."""

    def test_full_cycle_submit_reset_submit(self):
        tm = make_turn_manager(["alice", "bob"])
        # Turn 1
        tm.submit("alice", "attack")
        tm.submit("bob", "defend")
        assert tm.check_all_submitted() is True
        # Reset
        tm.reset()
        assert tm.check_all_submitted() is False
        # Turn 2 — different actions
        tm.submit("alice", "cast spell")
        tm.submit("bob", "flee")
        assert tm.check_all_submitted() is True

    def test_actions_from_previous_turn_not_retained(self):
        tm = make_turn_manager(["alice", "bob"])
        tm.submit("alice", "attack")
        tm.submit("bob", "defend")
        tm.reset()
        # Previous actions gone
        assert "alice" not in tm.submissions
        assert "bob" not in tm.submissions


# ---------------------------------------------------------------------------
# Edge cases: get_actions retrieval
# ---------------------------------------------------------------------------


class TestGetActions:
    """Retrieve submitted actions once barrier is reached."""

    def test_get_actions_returns_all_submissions(self):
        tm = make_turn_manager(["alice", "bob"])
        tm.submit("alice", "attack goblin")
        tm.submit("bob", "cast heal")
        actions = tm.get_actions()
        assert actions == {"alice": "attack goblin", "bob": "cast heal"}

    def test_get_actions_before_all_submitted_raises(self):
        tm = make_turn_manager(["alice", "bob"])
        tm.submit("alice", "attack goblin")
        with pytest.raises(ValueError):
            tm.get_actions()

    def test_get_actions_returns_copy_not_reference(self):
        tm = make_turn_manager(["alice", "bob"])
        tm.submit("alice", "attack")
        tm.submit("bob", "defend")
        actions = tm.get_actions()
        actions["alice"] = "tampered"
        assert tm.submissions["alice"] == "attack"


# ---------------------------------------------------------------------------
# Edge cases: submit after all_submitted (without reset)
# ---------------------------------------------------------------------------


class TestSubmitAfterBarrier:
    """Cannot submit after barrier is reached without resetting."""

    def test_submit_after_all_submitted_raises(self):
        tm = make_turn_manager(["alice"])
        tm.submit("alice", "attack")
        assert tm.check_all_submitted() is True
        with pytest.raises(ValueError):
            tm.submit("alice", "something else")

"""Tests for SessionStats — per-player and session-level game statistics.

Story 14-6: Discord /stats command
RED phase — these tests define the SessionStats Pydantic model that tracks
turn-by-turn game metrics for the /stats command.

Architecture:
  - SessionStats is a Pydantic BaseModel
  - Tracks per-player action counts, session turn count, action history
  - Computes fun metrics (most creative action, biggest bluff, damage dealt)
  - record_turn(actions, turn_number) records a completed turn's actions
  - get_player_stats(player_id) returns per-player summary
  - get_session_summary() returns session-level stats
  - get_highlights() returns fun metric badges
  - Serializable for persistence between turns

Acceptance criteria covered:
  AC1: Per-player stats (actions submitted, damage dealt)
  AC2: Session-level stats (turn count, total actions)
  AC3: Fun metrics (highlights/badges)
  AC6: Stats are persisted (Pydantic model, serializable)
"""

from __future__ import annotations

import pytest

from sidequest.game.session_stats import SessionStats


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def make_stats() -> SessionStats:
    """Create a fresh SessionStats."""
    return SessionStats()


def _record_sample_turns(stats: SessionStats) -> None:
    """Record a few sample turns for testing."""
    stats.record_turn(
        actions={"player_1": "I attack the goblin", "player_2": "I sneak past the guard"},
        turn_number=1,
    )
    stats.record_turn(
        actions={"player_1": "I defend with my shield", "player_2": "I pick the lock"},
        turn_number=2,
    )
    stats.record_turn(
        actions={"player_1": "I charge the dragon", "player_2": "I search for treasure"},
        turn_number=3,
    )


# ---------------------------------------------------------------------------
# Model basics
# ---------------------------------------------------------------------------


class TestSessionStatsModel:
    """SessionStats is a Pydantic BaseModel with proper defaults."""

    def test_is_pydantic_model(self):
        from pydantic import BaseModel

        stats = make_stats()
        assert isinstance(stats, BaseModel)

    def test_initial_turn_count_is_zero(self):
        stats = make_stats()
        assert stats.turn_count == 0

    def test_initial_total_actions_is_zero(self):
        stats = make_stats()
        assert stats.total_actions == 0

    def test_serialization_roundtrip(self):
        stats = make_stats()
        _record_sample_turns(stats)
        data = stats.model_dump()
        restored = SessionStats(**data)
        assert restored.turn_count == stats.turn_count
        assert restored.total_actions == stats.total_actions


# ---------------------------------------------------------------------------
# AC2: Session-level stats — record_turn and get_session_summary
# ---------------------------------------------------------------------------


class TestRecordTurn:
    """record_turn tracks turns and actions."""

    def test_record_turn_increments_turn_count(self):
        stats = make_stats()
        stats.record_turn(actions={"p1": "attack"}, turn_number=1)
        assert stats.turn_count == 1

    def test_record_multiple_turns(self):
        stats = make_stats()
        _record_sample_turns(stats)
        assert stats.turn_count == 3

    def test_record_turn_tracks_total_actions(self):
        stats = make_stats()
        _record_sample_turns(stats)
        # 3 turns × 2 players = 6 actions
        assert stats.total_actions == 6

    def test_record_turn_with_varying_player_counts(self):
        stats = make_stats()
        stats.record_turn(actions={"p1": "attack", "p2": "defend", "p3": "heal"}, turn_number=1)
        stats.record_turn(actions={"p1": "loot", "p2": "search"}, turn_number=2)
        assert stats.total_actions == 5


class TestSessionSummary:
    """get_session_summary returns session-level stats."""

    def test_summary_includes_turn_count(self):
        stats = make_stats()
        _record_sample_turns(stats)
        summary = stats.get_session_summary()
        assert summary["turn_count"] == 3

    def test_summary_includes_total_actions(self):
        stats = make_stats()
        _record_sample_turns(stats)
        summary = stats.get_session_summary()
        assert summary["total_actions"] == 6

    def test_summary_includes_player_count(self):
        stats = make_stats()
        _record_sample_turns(stats)
        summary = stats.get_session_summary()
        assert summary["player_count"] == 2

    def test_empty_summary(self):
        stats = make_stats()
        summary = stats.get_session_summary()
        assert summary["turn_count"] == 0
        assert summary["total_actions"] == 0


# ---------------------------------------------------------------------------
# AC1: Per-player stats
# ---------------------------------------------------------------------------


class TestPlayerStats:
    """get_player_stats returns per-player action counts and details."""

    def test_player_action_count(self):
        stats = make_stats()
        _record_sample_turns(stats)
        ps = stats.get_player_stats("player_1")
        assert ps["action_count"] == 3

    def test_player_actions_list(self):
        """Player stats include the list of actions they've taken."""
        stats = make_stats()
        _record_sample_turns(stats)
        ps = stats.get_player_stats("player_1")
        assert len(ps["actions"]) == 3
        assert "I attack the goblin" in ps["actions"]

    def test_unknown_player_returns_empty(self):
        """Querying stats for a player with no history returns zero counts."""
        stats = make_stats()
        _record_sample_turns(stats)
        ps = stats.get_player_stats("nonexistent")
        assert ps["action_count"] == 0

    def test_multiple_players_tracked_independently(self):
        stats = make_stats()
        _record_sample_turns(stats)
        ps1 = stats.get_player_stats("player_1")
        ps2 = stats.get_player_stats("player_2")
        assert ps1["action_count"] == 3
        assert ps2["action_count"] == 3
        assert ps1["actions"] != ps2["actions"]


# ---------------------------------------------------------------------------
# AC3: Fun metrics / highlights
# ---------------------------------------------------------------------------


class TestHighlights:
    """get_highlights returns fun metric badges."""

    def test_highlights_returns_dict(self):
        stats = make_stats()
        _record_sample_turns(stats)
        highlights = stats.get_highlights()
        assert isinstance(highlights, dict)

    def test_highlights_has_most_active_player(self):
        """Highlights include who submitted the most actions."""
        stats = make_stats()
        # Give player_1 more actions
        stats.record_turn(actions={"player_1": "attack", "player_2": "defend"}, turn_number=1)
        stats.record_turn(actions={"player_1": "charge"}, turn_number=2)
        highlights = stats.get_highlights()
        assert "most_active" in highlights

    def test_highlights_has_longest_action(self):
        """Highlights include the longest action text submitted."""
        stats = make_stats()
        stats.record_turn(
            actions={
                "player_1": "I swing my sword",
                "player_2": "I perform an elaborate backflip over the dragon's tail while casting a spell",
            },
            turn_number=1,
        )
        highlights = stats.get_highlights()
        assert "longest_action" in highlights

    def test_highlights_empty_when_no_turns(self):
        """Highlights are empty or minimal with no recorded turns."""
        stats = make_stats()
        highlights = stats.get_highlights()
        assert isinstance(highlights, dict)

    def test_highlights_include_player_id(self):
        """Highlight entries reference which player earned them."""
        stats = make_stats()
        _record_sample_turns(stats)
        highlights = stats.get_highlights()
        # At least one highlight should reference a player
        values = str(highlights.values())
        assert any(pid in values for pid in ["player_1", "player_2"])

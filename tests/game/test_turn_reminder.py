"""Tests for TurnReminder — gentle reminders for players who haven't submitted.

Story 14-1: Gentle turn reminders for players who haven't submitted
RED phase — these tests define the TurnReminder that nudges players who
haven't submitted their action within a configurable delay.

FR38: System sends gentle reminders to players who haven't submitted their action.

Architecture:
  - TurnReminder works alongside MultiplayerSession
  - Configurable reminder_delay (seconds before first reminder)
  - Tracks turn start time and whether reminders have been sent
  - Identifies pending players from MultiplayerSession.pending_players
  - Generates reminder messages with actionable context (character name, turn number)
  - Does not re-remind players who have already been reminded this turn
  - Resets reminder state when a new turn starts

Acceptance criteria covered:
  AC1: System detects when a player has not submitted action within turn timeout period
  AC2: Gentle reminder message is sent to the player
  AC3: Reminder includes actionable context (what decision they need to make)
  AC4: Test coverage exists for reminder detection and delivery
"""

from __future__ import annotations

import asyncio
import time
from unittest.mock import AsyncMock, patch

import pytest

from sidequest.game.character import Character
from sidequest.game.turn_reminder import TurnReminder


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

PLAYER_IDS = ["player_1", "player_2", "player_3"]

CHARACTERS = {
    "player_1": Character(name="Aldric", char_class="Fighter", player_name="Alice"),
    "player_2": Character(name="Brynn", char_class="Rogue", player_name="Bob"),
    "player_3": Character(name="Cass", char_class="Cleric", player_name="Charlie"),
}


def make_reminder(
    *,
    reminder_delay: float = 30.0,
    players: dict[str, Character] | None = None,
) -> TurnReminder:
    """Create a TurnReminder with defaults."""
    return TurnReminder(
        players=players or CHARACTERS,
        reminder_delay=reminder_delay,
    )


# ---------------------------------------------------------------------------
# AC1: Detection — knows when players are overdue
# ---------------------------------------------------------------------------


class TestReminderDetection:
    """AC1: System detects when a player has not submitted within the delay."""

    def test_no_players_due_before_delay(self):
        """Before reminder_delay elapses, no players are due for a reminder."""
        reminder = make_reminder(reminder_delay=30.0)
        pending = {"player_1", "player_2"}
        assert reminder.players_due_for_reminder(pending) == set()

    def test_players_due_after_delay(self):
        """After reminder_delay elapses, pending players are due for a reminder."""
        reminder = make_reminder(reminder_delay=0.0)
        pending = {"player_1", "player_2"}
        due = reminder.players_due_for_reminder(pending)
        assert due == {"player_1", "player_2"}

    def test_no_pending_means_no_reminders(self):
        """If no players are pending, no reminders are due even after delay."""
        reminder = make_reminder(reminder_delay=0.0)
        assert reminder.players_due_for_reminder(set()) == set()

    def test_already_reminded_players_excluded(self):
        """Players who have already been reminded this turn are not due again."""
        reminder = make_reminder(reminder_delay=0.0)
        pending = {"player_1", "player_2"}
        # First check — both are due
        due = reminder.players_due_for_reminder(pending)
        assert due == {"player_1", "player_2"}
        # Mark them as reminded
        reminder.mark_reminded(due)
        # Second check — neither is due
        assert reminder.players_due_for_reminder(pending) == set()

    def test_newly_pending_player_still_gets_reminded(self):
        """A player not previously reminded who is still pending gets flagged."""
        reminder = make_reminder(reminder_delay=0.0)
        # Remind only player_1
        reminder.mark_reminded({"player_1"})
        pending = {"player_1", "player_2"}
        due = reminder.players_due_for_reminder(pending)
        assert due == {"player_2"}

    def test_turn_start_time_recorded(self):
        """TurnReminder records when the current turn started."""
        before = time.monotonic()
        reminder = make_reminder()
        after = time.monotonic()
        assert before <= reminder.turn_started_at <= after

    def test_delay_measured_from_turn_start(self):
        """Due check compares elapsed time since turn_started_at, not wall clock."""
        reminder = make_reminder(reminder_delay=10.0)
        # Simulate turn started 11 seconds ago
        reminder.turn_started_at = time.monotonic() - 11.0
        pending = {"player_1"}
        assert reminder.players_due_for_reminder(pending) == {"player_1"}

    def test_delay_not_yet_elapsed(self):
        """If delay hasn't elapsed since turn start, no one is due."""
        reminder = make_reminder(reminder_delay=10.0)
        # Turn just started (default)
        pending = {"player_1"}
        assert reminder.players_due_for_reminder(pending) == set()


# ---------------------------------------------------------------------------
# AC2: Reminder message generation
# ---------------------------------------------------------------------------


class TestReminderMessages:
    """AC2: Gentle reminder message is generated for each overdue player."""

    def test_generates_message_for_player(self):
        """Generates a non-empty reminder message string for a player."""
        reminder = make_reminder()
        msg = reminder.build_reminder_message("player_1", turn_number=3)
        assert isinstance(msg, str)
        assert len(msg) > 0

    def test_message_includes_character_name(self):
        """Reminder addresses the player by their character name, not player ID."""
        reminder = make_reminder()
        msg = reminder.build_reminder_message("player_1", turn_number=1)
        assert "Aldric" in msg

    def test_message_includes_turn_number(self):
        """Reminder includes the turn number for context."""
        reminder = make_reminder()
        msg = reminder.build_reminder_message("player_1", turn_number=5)
        assert "5" in msg

    def test_message_tone_is_gentle(self):
        """Message should be encouraging, not punitive — no 'warning' or 'penalty'."""
        reminder = make_reminder()
        msg = reminder.build_reminder_message("player_1", turn_number=1).lower()
        assert "warning" not in msg
        assert "penalty" not in msg
        assert "punish" not in msg

    def test_message_prompts_action(self):
        """Message should encourage the player to submit their turn."""
        reminder = make_reminder()
        msg = reminder.build_reminder_message("player_1", turn_number=1).lower()
        # Should contain some call-to-action language
        assert any(
            word in msg for word in ["action", "turn", "submit", "waiting", "ready"]
        )

    def test_different_players_get_personalized_messages(self):
        """Each player's message uses their own character name."""
        reminder = make_reminder()
        msg1 = reminder.build_reminder_message("player_1", turn_number=1)
        msg2 = reminder.build_reminder_message("player_2", turn_number=1)
        assert "Aldric" in msg1
        assert "Brynn" in msg2
        assert "Aldric" not in msg2

    def test_unknown_player_raises(self):
        """Building a reminder for an unknown player_id raises ValueError."""
        reminder = make_reminder()
        with pytest.raises((ValueError, KeyError)):
            reminder.build_reminder_message("unknown_player", turn_number=1)


# ---------------------------------------------------------------------------
# AC1+AC2: Collecting reminders for all due players
# ---------------------------------------------------------------------------


class TestCollectReminders:
    """Convenience method that returns all due reminders in one call."""

    def test_collect_returns_dict_of_messages(self):
        """collect_reminders returns {player_id: message} for due players."""
        reminder = make_reminder(reminder_delay=0.0)
        pending = {"player_1", "player_2"}
        result = reminder.collect_reminders(pending, turn_number=1)
        assert isinstance(result, dict)
        assert set(result.keys()) == {"player_1", "player_2"}
        assert all(isinstance(v, str) for v in result.values())

    def test_collect_returns_empty_when_none_due(self):
        """Returns empty dict when no players are due."""
        reminder = make_reminder(reminder_delay=30.0)
        pending = {"player_1"}
        result = reminder.collect_reminders(pending, turn_number=1)
        assert result == {}

    def test_collect_marks_players_as_reminded(self):
        """After collecting, those players should not be due again."""
        reminder = make_reminder(reminder_delay=0.0)
        pending = {"player_1", "player_2"}
        reminder.collect_reminders(pending, turn_number=1)
        # Second call — already reminded
        result = reminder.collect_reminders(pending, turn_number=1)
        assert result == {}

    def test_collect_skips_already_reminded(self):
        """Players already reminded are excluded from collection."""
        reminder = make_reminder(reminder_delay=0.0)
        reminder.mark_reminded({"player_1"})
        pending = {"player_1", "player_2"}
        result = reminder.collect_reminders(pending, turn_number=1)
        assert "player_1" not in result
        assert "player_2" in result


# ---------------------------------------------------------------------------
# Turn lifecycle — reset between turns
# ---------------------------------------------------------------------------


class TestTurnReset:
    """Reminder state resets when a new turn begins."""

    def test_reset_clears_reminded_set(self):
        """After reset, previously reminded players can be reminded again."""
        reminder = make_reminder(reminder_delay=0.0)
        reminder.mark_reminded({"player_1", "player_2"})
        reminder.reset_for_new_turn()
        pending = {"player_1", "player_2"}
        due = reminder.players_due_for_reminder(pending)
        assert due == {"player_1", "player_2"}

    def test_reset_updates_turn_start_time(self):
        """Reset updates turn_started_at to the current time."""
        reminder = make_reminder()
        old_start = reminder.turn_started_at
        # Small sleep so the time actually changes
        reminder.turn_started_at = old_start - 100  # Simulate old turn
        reminder.reset_for_new_turn()
        assert reminder.turn_started_at > old_start - 100

    def test_reset_allows_fresh_reminder_cycle(self):
        """Full cycle: remind → reset → remind again works."""
        reminder = make_reminder(reminder_delay=0.0)
        pending = {"player_1"}
        # Turn 1 reminder
        r1 = reminder.collect_reminders(pending, turn_number=1)
        assert "player_1" in r1
        # No more reminders this turn
        assert reminder.collect_reminders(pending, turn_number=1) == {}
        # New turn
        reminder.reset_for_new_turn()
        # Reminder fires again
        r2 = reminder.collect_reminders(pending, turn_number=2)
        assert "player_1" in r2


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------


class TestConfiguration:
    """Reminder delay is configurable."""

    def test_default_delay(self):
        """Default reminder delay is 30 seconds."""
        reminder = TurnReminder(players=CHARACTERS)
        assert reminder.reminder_delay == 30.0

    def test_custom_delay(self):
        """Reminder delay can be set at construction."""
        reminder = make_reminder(reminder_delay=45.0)
        assert reminder.reminder_delay == 45.0

    def test_zero_delay_allowed(self):
        """Zero delay means remind immediately (useful for testing)."""
        reminder = make_reminder(reminder_delay=0.0)
        assert reminder.reminder_delay == 0.0

    def test_negative_delay_rejected(self):
        """Negative delay should be rejected."""
        with pytest.raises((ValueError, TypeError)):
            make_reminder(reminder_delay=-5.0)

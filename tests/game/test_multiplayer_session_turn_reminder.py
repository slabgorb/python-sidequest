"""Tests for TurnReminder wiring into MultiplayerSession.

Story 23-12: Wire TurnReminder into MultiplayerSession
RED phase — these tests define the integration contract between TurnReminder
and MultiplayerSession. TurnReminder (story 14-1) is fully built and tested.
MultiplayerSession (story 10-3) is fully built and tested. This story wires
them together.

Integration requirements:
  1. MultiplayerSession.__init__ creates a TurnReminder with its players dict
  2. MultiplayerSession accepts optional reminder_delay parameter
  3. MultiplayerSession.check_reminders() delegates to TurnReminder.collect_reminders()
  4. Reminders use current turn_number from MultiplayerSession
  5. TurnReminder resets when a turn resolves (reset_for_new_turn)
  6. Player add/remove is reflected in TurnReminder (shared players dict)
"""

from __future__ import annotations

import time
from unittest.mock import AsyncMock, patch

import pytest

from sidequest.game.character import Character
from sidequest.game.multiplayer_session import MultiplayerSession, TurnStatus
from sidequest.game.turn_reminder import TurnReminder


# ---------------------------------------------------------------------------
# Helpers (mirrors test_multiplayer_session.py conventions)
# ---------------------------------------------------------------------------

CHARACTERS = {
    "player_1": Character(name="Aldric", char_class="Fighter", player_name="Alice"),
    "player_2": Character(name="Brynn", char_class="Rogue", player_name="Bob"),
    "player_3": Character(name="Cass", char_class="Cleric", player_name="Charlie"),
}

MOCK_NARRATION = "The party presses onward through the dungeon."


def make_mock_orchestrator(narration: str = MOCK_NARRATION) -> AsyncMock:
    mock = AsyncMock()
    mock.handle_player_input = AsyncMock(return_value=narration)
    return mock


def make_session(
    orchestrator: AsyncMock | None = None,
    players: dict[str, Character] | None = None,
    reminder_delay: float = 30.0,
) -> MultiplayerSession:
    return MultiplayerSession(
        orchestrator=orchestrator or make_mock_orchestrator(),
        players=players or dict(CHARACTERS),
        reminder_delay=reminder_delay,
    )


# ---------------------------------------------------------------------------
# Wiring: MultiplayerSession creates TurnReminder
# ---------------------------------------------------------------------------


class TestTurnReminderWiring:
    """MultiplayerSession.__init__ creates and owns a TurnReminder."""

    def test_session_has_turn_reminder_attribute(self):
        session = make_session()
        assert hasattr(session, "turn_reminder")

    def test_turn_reminder_is_correct_type(self):
        session = make_session()
        assert isinstance(session.turn_reminder, TurnReminder)

    def test_turn_reminder_shares_players_dict(self):
        """TurnReminder should reference the same players dict, so add/remove
        mutations are automatically visible."""
        session = make_session()
        assert session.turn_reminder.players is session.players

    def test_default_reminder_delay(self):
        session = make_session()
        assert session.turn_reminder.reminder_delay == 30.0

    def test_custom_reminder_delay_passed_through(self):
        session = make_session(reminder_delay=60.0)
        assert session.turn_reminder.reminder_delay == 60.0

    def test_zero_delay_accepted(self):
        session = make_session(reminder_delay=0.0)
        assert session.turn_reminder.reminder_delay == 0.0


# ---------------------------------------------------------------------------
# check_reminders: delegates to TurnReminder.collect_reminders
# ---------------------------------------------------------------------------


class TestCheckReminders:
    """MultiplayerSession.check_reminders() collects due reminders."""

    def test_check_reminders_exists(self):
        session = make_session()
        assert callable(getattr(session, "check_reminders", None))

    def test_check_reminders_returns_dict(self):
        session = make_session()
        result = session.check_reminders()
        assert isinstance(result, dict)

    def test_no_reminders_before_delay_elapses(self):
        """Before reminder_delay seconds, no reminders are due."""
        session = make_session(reminder_delay=30.0)
        result = session.check_reminders()
        assert result == {}

    def test_reminders_for_all_pending_after_delay(self):
        """After delay elapses and no one has submitted, all players get reminders."""
        session = make_session(reminder_delay=0.0)
        # With delay=0, reminders are immediately due for all pending players
        result = session.check_reminders()
        assert set(result.keys()) == {"player_1", "player_2", "player_3"}

    @pytest.mark.asyncio
    async def test_reminders_only_for_pending_players(self):
        """Players who already submitted should not get reminders."""
        session = make_session(reminder_delay=0.0)
        await session.submit_action("player_1", "attack goblin")
        result = session.check_reminders()
        assert "player_1" not in result
        assert "player_2" in result
        assert "player_3" in result

    def test_reminder_messages_contain_character_name(self):
        """Reminder messages should address the player by character name."""
        session = make_session(reminder_delay=0.0)
        result = session.check_reminders()
        assert "Aldric" in result["player_1"]
        assert "Brynn" in result["player_2"]
        assert "Cass" in result["player_3"]

    def test_reminder_messages_contain_turn_number(self):
        """Reminder messages should reference the current turn number."""
        session = make_session(reminder_delay=0.0)
        result = session.check_reminders()
        # Turn 1 is the initial turn
        for msg in result.values():
            assert "turn 1" in msg

    @pytest.mark.asyncio
    async def test_reminder_turn_number_advances_with_session(self):
        """After a turn resolves, reminders reference the new turn number."""
        session = make_session(reminder_delay=0.0)
        # Complete turn 1
        await session.submit_action("player_1", "attack")
        await session.submit_action("player_2", "dodge")
        await session.submit_action("player_3", "heal")
        # Now on turn 2 — check reminders
        result = session.check_reminders()
        for msg in result.values():
            assert "turn 2" in msg

    def test_no_duplicate_reminders_same_turn(self):
        """Once reminded, a player should not be reminded again in the same turn."""
        session = make_session(reminder_delay=0.0)
        first = session.check_reminders()
        assert len(first) == 3
        second = session.check_reminders()
        assert second == {}


# ---------------------------------------------------------------------------
# TurnReminder resets on turn resolution
# ---------------------------------------------------------------------------


class TestTurnReminderResetsOnNewTurn:
    """When a turn resolves, TurnReminder state resets for the new turn."""

    @pytest.mark.asyncio
    async def test_reminded_set_cleared_after_resolution(self):
        """After turn resolves, the reminded set is empty."""
        session = make_session(reminder_delay=0.0)
        # Trigger reminders (marks all as reminded)
        session.check_reminders()
        assert session.turn_reminder._reminded != set()
        # Resolve the turn
        await session.submit_action("player_1", "attack")
        await session.submit_action("player_2", "dodge")
        await session.submit_action("player_3", "heal")
        # After resolution, reminded should be cleared
        assert session.turn_reminder._reminded == set()

    @pytest.mark.asyncio
    async def test_reminders_available_again_next_turn(self):
        """After turn resolves, pending players can be reminded again."""
        session = make_session(reminder_delay=0.0)
        session.check_reminders()
        # Resolve turn 1
        await session.submit_action("player_1", "attack")
        await session.submit_action("player_2", "dodge")
        await session.submit_action("player_3", "heal")
        # Turn 2: all players pending again, should get reminders
        result = session.check_reminders()
        assert len(result) == 3

    @pytest.mark.asyncio
    async def test_turn_reminder_reset_not_called_on_failed_turn(self):
        """If orchestrator fails, turn doesn't advance — reminders stay as-is."""
        orch = make_mock_orchestrator()
        orch.handle_player_input = AsyncMock(
            side_effect=RuntimeError("Agent timed out")
        )
        session = make_session(orchestrator=orch, reminder_delay=0.0)
        session.check_reminders()  # mark all as reminded
        reminded_before = set(session.turn_reminder._reminded)
        # Try to resolve — will fail
        await session.submit_action("player_1", "attack")
        await session.submit_action("player_2", "dodge")
        with pytest.raises(RuntimeError):
            await session.submit_action("player_3", "heal")
        # Reminded set should NOT have been cleared (turn didn't succeed)
        assert session.turn_reminder._reminded == reminded_before


# ---------------------------------------------------------------------------
# Player mutations reflected in TurnReminder
# ---------------------------------------------------------------------------


class TestPlayerMutationsSyncTurnReminder:
    """Adding/removing players is visible to TurnReminder via shared dict."""

    def test_added_player_visible_in_turn_reminder(self):
        session = make_session(reminder_delay=0.0)
        new_char = Character(name="Dara", char_class="Wizard", player_name="Dave")
        session.add_player("player_4", new_char)
        result = session.check_reminders()
        assert "player_4" in result
        assert "Dara" in result["player_4"]

    def test_removed_player_not_in_reminders(self):
        session = make_session(reminder_delay=0.0)
        session.remove_player("player_3")
        result = session.check_reminders()
        assert "player_3" not in result
        assert len(result) == 2

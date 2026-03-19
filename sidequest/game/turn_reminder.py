"""Gentle turn reminders for players who haven't submitted their action."""

from __future__ import annotations

import time

from sidequest.game.character import Character


class TurnReminder:
    """Tracks and generates gentle reminders for players who haven't submitted."""

    def __init__(
        self,
        players: dict[str, Character],
        reminder_delay: float = 30.0,
    ) -> None:
        if reminder_delay < 0:
            raise ValueError("reminder_delay must be non-negative")
        self.players = players
        self.reminder_delay = reminder_delay
        self.turn_started_at: float = time.monotonic()
        self._reminded: set[str] = set()

    def players_due_for_reminder(self, pending: set[str]) -> set[str]:
        """Return player IDs from *pending* that are overdue and not yet reminded."""
        elapsed = time.monotonic() - self.turn_started_at
        if elapsed < self.reminder_delay:
            return set()
        return pending - self._reminded

    def mark_reminded(self, player_ids: set[str]) -> None:
        """Record that these players have been reminded this turn."""
        self._reminded |= player_ids

    def build_reminder_message(self, player_id: str, *, turn_number: int) -> str:
        """Build a gentle reminder message for a single player."""
        character = self.players[player_id]  # raises KeyError if unknown
        return (
            f"Hey {character.name}, it's turn {turn_number} and we're "
            f"waiting on your action. Take your time — just a friendly "
            f"nudge to submit when you're ready!"
        )

    def collect_reminders(
        self, pending: set[str], *, turn_number: int
    ) -> dict[str, str]:
        """Return {player_id: message} for all due players and mark them reminded."""
        due = self.players_due_for_reminder(pending)
        if not due:
            return {}
        result = {pid: self.build_reminder_message(pid, turn_number=turn_number) for pid in due}
        self.mark_reminded(due)
        return result

    def reset_for_new_turn(self) -> None:
        """Clear reminder state for a new turn."""
        self._reminded = set()
        self.turn_started_at = time.monotonic()

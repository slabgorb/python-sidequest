"""TurnManager — barrier-sync state machine for multiplayer turns.

Coordinates blind simultaneous action submission from all players in a party.
Players submit actions independently; once all have submitted (barrier reached),
the turn resolves and can be reset for the next cycle.
"""

from __future__ import annotations


class TurnManager:
    """State machine tracking player action submissions for a single turn.

    States:
        pending — waiting for one or more players to submit
        all_submitted — every player has submitted (barrier reached)
    """

    def __init__(self, player_ids: list[str]) -> None:
        if not player_ids:
            raise ValueError("At least one player is required")
        if len(player_ids) != len(set(player_ids)):
            raise ValueError("Duplicate player IDs are not allowed")

        self._player_ids: list[str] = list(player_ids)
        self._submissions: dict[str, str] = {}
        self._pending: set[str] = set(player_ids)

    @property
    def state(self) -> str:
        if not self._pending and self._submissions:
            return "all_submitted"
        return "pending"

    @property
    def player_ids(self) -> list[str]:
        return list(self._player_ids)

    @property
    def submissions(self) -> dict[str, str]:
        return dict(self._submissions)

    @property
    def pending_players(self) -> list[str]:
        return list(self._pending)

    def submit(self, player_id: str, action: str) -> None:
        """Record a player's action for the current turn."""
        if not action:
            raise ValueError("Action cannot be empty")
        if player_id not in self._player_ids:
            raise ValueError(f"Unknown player: {player_id}")
        if self.state == "all_submitted":
            raise ValueError("Cannot submit after barrier reached; call reset() first")
        if player_id not in self._pending:
            raise ValueError(f"Player {player_id} has already submitted")

        self._submissions[player_id] = action
        self._pending.discard(player_id)

    def check_all_submitted(self) -> bool:
        """Return True when all players have submitted their actions."""
        return self.state == "all_submitted"

    def reset(self) -> None:
        """Clear all submissions and return to pending state."""
        self._submissions.clear()
        self._pending = set(self._player_ids)

    def get_actions(self) -> dict[str, str]:
        """Return a copy of all submitted actions. Raises if barrier not reached."""
        if not self.check_all_submitted():
            raise ValueError("Not all players have submitted")
        return dict(self._submissions)

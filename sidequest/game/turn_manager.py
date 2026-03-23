"""TurnManager — barrier-sync state machine for multiplayer turns.

Coordinates blind simultaneous action submission from all players in a party.
Players submit actions independently; once all have submitted (barrier reached),
the turn resolves and can be reset for the next cycle.
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, field_validator


class TurnPhase(str, Enum):
    """Phases of a turn cycle."""

    PENDING = "pending"
    ALL_SUBMITTED = "all_submitted"


class InvalidTurnAction(Exception):
    """Raised when a turn action is invalid."""


class TurnManager(BaseModel):
    """State machine tracking player action submissions for a single turn."""

    player_ids: list[str]
    actions: dict[str, str] = {}
    asides: dict[str, str] = {}
    phase: TurnPhase = TurnPhase.PENDING

    @field_validator("player_ids")
    @classmethod
    def _validate_player_ids(cls, v: list[str]) -> list[str]:
        if not v:
            raise ValueError("At least one player is required")
        if len(v) != len(set(v)):
            raise ValueError("Duplicate player IDs are not allowed")
        return v

    @property
    def all_submitted(self) -> bool:
        """True when every player has submitted an action."""
        return self.phase == TurnPhase.ALL_SUBMITTED

    def submit(self, player_id: str, action: str, *, aside: str | None = None) -> bool:
        """Record a player's action. Returns True when barrier is reached."""
        if not action:
            raise InvalidTurnAction("Action cannot be empty")
        if player_id not in self.player_ids:
            raise InvalidTurnAction(f"Unknown player: {player_id}")
        if self.phase == TurnPhase.ALL_SUBMITTED:
            raise InvalidTurnAction("Cannot submit after barrier; call reset() first")
        if player_id in self.actions:
            raise InvalidTurnAction(f"Player {player_id} has already submitted")

        self.actions[player_id] = action
        if aside:
            self.asides[player_id] = aside

        if len(self.actions) == len(self.player_ids):
            self.phase = TurnPhase.ALL_SUBMITTED
            return True
        return False

    def remove_player(self, player_id: str) -> bool:
        """Remove a player from the turn barrier.

        Returns True if removal caused the barrier to be met.
        Raises InvalidTurnAction if player unknown, is the last player,
        or phase is ALL_SUBMITTED.
        """
        if player_id not in self.player_ids:
            raise InvalidTurnAction(f"Unknown player: {player_id}")
        if len(self.player_ids) <= 1:
            raise InvalidTurnAction("Cannot remove the last player")
        if self.phase == TurnPhase.ALL_SUBMITTED:
            raise InvalidTurnAction("Cannot remove player after barrier reached")
        self.player_ids.remove(player_id)
        self.actions.pop(player_id, None)
        self.asides.pop(player_id, None)
        if self.actions and len(self.actions) == len(self.player_ids):
            self.phase = TurnPhase.ALL_SUBMITTED
            return True
        return False

    def add_player(self, player_id: str) -> None:
        """Add a new player to the turn barrier.

        Raises InvalidTurnAction if the player already exists or the barrier
        has already been reached (ALL_SUBMITTED).
        """
        if not player_id:
            raise InvalidTurnAction("Player ID cannot be empty")
        if player_id in self.player_ids:
            raise InvalidTurnAction(f"Player {player_id} already exists")
        if self.phase == TurnPhase.ALL_SUBMITTED:
            raise InvalidTurnAction("Cannot add player after barrier reached")
        self.player_ids.append(player_id)

    def reset(self) -> None:
        """Clear all actions and return to PENDING phase."""
        self.actions.clear()
        self.asides.clear()
        self.phase = TurnPhase.PENDING

"""MultiplayerSession — coordinate TurnManager + Orchestrator + response delivery.

Coordinates the full multiplayer turn cycle: collect actions from all players
via barrier-sync, compose into a [PARTY ACTIONS] prompt, send to the Orchestrator,
and deliver narration to all players.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING

from sidequest.game.message_composer import MessageComposer
from sidequest.game.turn_manager import TurnManager
from sidequest.game.turn_reminder import TurnReminder

if TYPE_CHECKING:
    from sidequest.game.character import Character
    from sidequest.orchestrator import Orchestrator
    from sidequest.scenario.engine import ScenarioAssignment


class TurnStatus(str, Enum):
    """Status of a turn after an action submission."""

    WAITING = "waiting"
    RESOLVED = "resolved"


@dataclass
class TurnResult:
    """Result of a submit_action call."""

    status: TurnStatus
    narration: dict[str, str] | None = None


class MultiplayerSession:
    """Coordinates multiplayer turns over the Orchestrator."""

    def __init__(
        self,
        orchestrator: Orchestrator,
        players: dict[str, Character],
        perception: object | None = None,
        reminder_delay: float = 30.0,
        scenario_assignment: ScenarioAssignment | None = None,
    ) -> None:
        self.orchestrator = orchestrator
        self.players = players
        self.perception = perception
        self.scenario_assignment = scenario_assignment
        self.turn_manager = TurnManager(player_ids=list(players.keys()))
        self.composer = MessageComposer()
        self.turn_number: int = 1
        self.turn_reminder = TurnReminder(players=players, reminder_delay=reminder_delay)

    def check_reminders(self) -> dict[str, str]:
        """Collect due reminders for pending players."""
        return self.turn_reminder.collect_reminders(
            self.pending_players, turn_number=self.turn_number
        )

    @property
    def pending_players(self) -> set[str]:
        """Player IDs that haven't submitted an action this turn."""
        return set(self.turn_manager.player_ids) - set(self.turn_manager.actions.keys())

    def remove_player(self, player_id: str) -> int:
        """Remove a player mid-session. Returns the remaining player count."""
        if player_id not in self.players:
            raise ValueError(f"Player {player_id} not in session")
        self.turn_manager.remove_player(player_id)
        del self.players[player_id]
        return len(self.players)

    def add_player(self, player_id: str, character: Character) -> int:
        """Add a new player mid-session. Returns the new total player count."""
        if not player_id:
            raise ValueError("Player ID cannot be empty")
        if player_id in self.players:
            raise ValueError(f"Player {player_id} already exists")
        self.players[player_id] = character
        self.turn_manager.add_player(player_id)
        return len(self.players)

    async def generate_snapshot(self, player_id: str) -> str:
        """Generate a catch-up narration snapshot for a newly joined player."""
        if player_id not in self.players:
            raise KeyError(f"Unknown player: {player_id}")
        character = self.players[player_id]
        party_names = [
            c.name for pid, c in self.players.items() if pid != player_id
        ]
        party_str = ", ".join(party_names) if party_names else "no one yet"
        return (
            f"Welcome, {character.name}! You are joining the party alongside "
            f"{party_str}. The adventure is on turn {self.turn_number}."
        )

    async def submit_action(self, player_id: str, action: str) -> TurnResult:
        """Submit a player's action. Returns RESOLVED with narration when all players have submitted."""
        barrier_reached = self.turn_manager.submit(player_id, action)
        if not barrier_reached:
            return TurnResult(status=TurnStatus.WAITING)
        return await self._resolve_turn()

    async def _resolve_turn(self) -> TurnResult:
        """All players submitted — compose prompt, send to orchestrator, reset."""
        # Map player_ids to character names for the composed prompt
        named_actions = {
            self.players[pid].name: action
            for pid, action in self.turn_manager.actions.items()
        }
        prompt = self.composer.compose(named_actions)

        try:
            # Send to orchestrator
            narration = await self.orchestrator.handle_player_input(prompt)
        except Exception:
            # Reset TurnManager so players can retry — without this,
            # TurnManager stays in ALL_SUBMITTED and rejects all future actions
            self.turn_manager.reset()
            raise

        # Perception rewrites (pluggable — custom client will provide its own)
        if self.perception is not None and hasattr(self.perception, "rewrite_for_players"):
            result = await self.perception.rewrite_for_players(narration, self.players)
            player_narration = result.narration
        else:
            # No perception rewriter — all players see the same narration
            player_narration = {pid: str(narration) for pid in self.players}

        # Reset for next turn
        self.turn_manager.reset()
        self.turn_reminder.reset_for_new_turn()
        self.turn_number += 1

        return TurnResult(status=TurnStatus.RESOLVED, narration=player_narration)

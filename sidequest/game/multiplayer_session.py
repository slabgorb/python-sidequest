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

if TYPE_CHECKING:
    from sidequest.discord.perception import PerceptionRewriter
    from sidequest.game.character import Character
    from sidequest.orchestrator import Orchestrator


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
        perception: PerceptionRewriter | None = None,
    ) -> None:
        # Lazy import to avoid circular dependency
        if perception is None:
            from sidequest.discord.perception import PerceptionRewriter
            perception = PerceptionRewriter()
        
        self.orchestrator = orchestrator
        self.players = players
        self.perception = perception
        self.turn_manager = TurnManager(player_ids=list(players.keys()))
        self.composer = MessageComposer()
        self.turn_number: int = 1

    @property
    def pending_players(self) -> set[str]:
        """Player IDs that haven't submitted an action this turn."""
        return set(self.turn_manager.player_ids) - set(self.turn_manager.actions.keys())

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

        # Perception rewrites (zero-cost if no statuses active)
        result = await self.perception.rewrite_for_players(narration, self.players)

        # Reset for next turn
        self.turn_manager.reset()
        self.turn_number += 1

        return TurnResult(status=TurnStatus.RESOLVED, narration=result.narration)

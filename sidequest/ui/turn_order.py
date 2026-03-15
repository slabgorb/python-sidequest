"""TurnOrderDisplay — initiative tracker widget."""

from __future__ import annotations

from textual.widget import Widget

from sidequest.game.state import GameState


class TurnOrderDisplay(Widget):
    """Shows turn order, current combatant, and round number during combat."""

    DEFAULT_CSS = """
    TurnOrderDisplay {
        height: auto;
        width: 100%;
    }
    """

    def __init__(
        self,
        game_state: GameState | None = None,
        *,
        id: str | None = None,
    ) -> None:
        super().__init__(id=id)
        self._game_state = game_state or GameState()

    @property
    def current_combatant(self) -> str:
        """Return the name of the current combatant."""
        return self._game_state.combat.current_turn

    def refresh_turn_order(self) -> None:
        """Re-render to reflect updated combat state."""
        self.refresh()

    def render(self) -> str:
        """Text representation of turn order for display and testing."""
        combat = self._game_state.combat
        if not combat.in_combat or not combat.turn_order:
            return ""

        lines = [f"Round {combat.round_number}"]
        for name in combat.turn_order:
            marker = ">> " if name == combat.current_turn else "   "
            # Show enemy HP if available
            enemy = next(
                (e for e in combat.enemies if e.get("name") == name),
                None,
            )
            if enemy:
                hp_str = f" ({enemy['hp']}/{enemy['max_hp']})"
                lines.append(f"{marker}{name}{hp_str}")
            else:
                lines.append(f"{marker}{name}")

        return "\n".join(lines)

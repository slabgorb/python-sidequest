"""Fixture factories for Sidequest test objects."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

from sidequest.game.character import Character
from sidequest.game.combat_models import Enemy
from sidequest.game.state import CombatState, GameState


def make_game_state(
    *,
    characters: list[Character] | None = None,
    location: str = "The crossroads outside a small village",
) -> GameState:
    """Create a GameState with sensible defaults for testing."""
    if characters is None:
        characters = [
            Character(
                name="Thrain", char_class="Fighter", race="Dwarf", hp=12, max_hp=12
            ),
            Character(name="Elara", char_class="Wizard", race="Elf", hp=6, max_hp=6),
        ]
    return GameState(
        characters=characters,
        location=location,
        time_of_day="dusk",
        quest_log={"Find the missing merchant": "active"},
    )


def make_combat_state(
    *,
    characters: list[Character] | None = None,
    enemies: list[Enemy] | None = None,
) -> GameState:
    """Create a GameState in active combat."""
    state = make_game_state(characters=characters)
    if enemies is None:
        enemies = [Enemy(name="Goblin", hp=8, max_hp=8)]
    state.combat = CombatState(
        in_combat=True,
        turn_order=["Thrain", "Goblin", "Elara"],
        current_turn="Thrain",
        available_actions=["attack", "defend", "flee"],
        enemies=enemies,
        round_number=1,
    )
    return state


def make_mock_orchestrator(
    *,
    response: str = "You see a dark cave.",
    game_state: GameState | None = None,
) -> MagicMock:
    """Create a mock orchestrator with canned response."""
    orch = MagicMock()
    orch.handle_player_input = AsyncMock(return_value=response)
    orch.start = AsyncMock()
    orch.stop = AsyncMock()
    orch.state = game_state
    return orch

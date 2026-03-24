"""Slash command: /status — mechanical character state.

Story 32-18: Returns HP, AC, level, class, race, conditions.
"""

from __future__ import annotations

from sidequest.game.mechanical_query import query_character_snapshot
from sidequest.game.state import GameState
from sidequest.slash_commands.router import SlashCommandRouter


def _find_character(state: GameState, args: str):
    """Find a character by name or return the first one."""
    name = args.strip()
    if name:
        for char in state.characters:
            if char.name.lower() == name.lower():
                return char
        return None
    return state.characters[0] if state.characters else None


def handle_status(state: GameState, args: str) -> str:
    """Return mechanical status for a character."""
    if not state.characters:
        return "No character found."

    char = _find_character(state, args)
    if char is None:
        return "No character found."

    snap = query_character_snapshot(char, inventory_philosophy=state.inventory_philosophy)

    lines = [
        f"=== {snap.name} ===",
        f"Race: {snap.race} | Class: {snap.char_class}",
        f"Level: {snap.level}",
        f"HP: {snap.hp}/{snap.max_hp}",
        f"AC: {snap.ac}",
    ]

    if snap.conditions:
        lines.append(f"Conditions: {', '.join(snap.conditions)}")
    else:
        lines.append("Conditions: None")

    if snap.abilities:
        lines.append(f"Abilities: {', '.join(snap.abilities)}")

    return "\n".join(lines)


def register_status_command(router: SlashCommandRouter) -> None:
    """Register /status and /character with the router."""
    router.register("status", handle_status)
    router.register("character", handle_status)

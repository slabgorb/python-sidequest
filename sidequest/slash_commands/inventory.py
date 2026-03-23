"""Slash command: /inventory — item listing with weight/capacity.

Story 32-18: Returns items by category, weight tracking, gold.
"""

from __future__ import annotations

from sidequest.game.item import ItemCategory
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


def handle_inventory(state: GameState, args: str) -> str:
    """Return inventory listing for a character."""
    if not state.characters:
        return "No character found."

    char = _find_character(state, args)
    if char is None:
        return "No character found."

    snap = query_character_snapshot(char, inventory_philosophy=state.inventory_philosophy)
    inv = snap.inventory

    if not inv.items and not inv.unstructured and inv.gold == 0:
        return f"{snap.name}'s inventory is empty."

    lines = [f"=== {snap.name}'s Inventory ==="]

    # Group items by category
    by_category: dict[str, list[str]] = {}
    for item in inv.items:
        cat = item.category.value if isinstance(item.category, ItemCategory) else str(item.category)
        by_category.setdefault(cat, []).append(f"{item.name} ({item.weight} lbs)")

    for cat, items in sorted(by_category.items()):
        lines.append(f"[{cat.capitalize()}]")
        for entry in items:
            lines.append(f"  {entry}")

    if inv.unstructured:
        lines.append("[Other]")
        for item_name in inv.unstructured:
            lines.append(f"  {item_name}")

    # Weight line
    weight_line = f"Weight: {inv.total_weight}"
    if inv.carry_limit is not None:
        weight_line += f" / {inv.carry_limit}"
    lines.append(weight_line)

    if inv.gold > 0:
        lines.append(f"Gold: {inv.gold}")

    return "\n".join(lines)


def register_inventory_command(router: SlashCommandRouter) -> None:
    """Register /inventory with the router."""
    router.register("inventory", handle_inventory)

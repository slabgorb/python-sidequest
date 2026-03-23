"""Unified mechanical query — extracts a read-only snapshot from a Character.

Story 32-18: Both /status and /inventory derive from this shared model.
"""

from __future__ import annotations

from pydantic import BaseModel

from sidequest.game.character import Character
from sidequest.game.item import Item
from sidequest.genre.models import InventoryPhilosophy


class InventorySummary(BaseModel):
    """Mechanical view of a character's inventory."""

    items: list[Item] = []
    unstructured: list[str] = []
    gold: int = 0
    total_weight: float = 0.0
    carry_limit: int | None = None


class MechanicalSnapshot(BaseModel):
    """Read-only mechanical state extracted from a Character."""

    name: str
    race: str
    char_class: str
    level: int
    hp: int
    max_hp: int
    ac: int
    conditions: list[str] = []
    abilities: list[str] = []
    inventory: InventorySummary = InventorySummary()


def query_character_snapshot(
    character: Character,
    *,
    inventory_philosophy: InventoryPhilosophy | None = None,
) -> MechanicalSnapshot:
    """Extract a mechanical snapshot from a Character instance."""
    inv = character.inventory
    return MechanicalSnapshot(
        name=character.name,
        race=character.race,
        char_class=character.char_class,
        level=character.level,
        hp=character.hp,
        max_hp=character.max_hp,
        ac=character.ac,
        conditions=list(character.statuses),
        abilities=list(character.known_abilities),
        inventory=InventorySummary(
            items=list(inv.items),
            unstructured=list(inv.unstructured),
            gold=inv.gold,
            total_weight=inv.total_weight(),
            carry_limit=inventory_philosophy.carry_limit if inventory_philosophy else None,
        ),
    )

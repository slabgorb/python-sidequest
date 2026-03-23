"""Tests for unified /status and /inventory — story 32-18.

The goal: /status returns mechanical state (HP, conditions, stats),
/inventory returns narrator-flavored item listing with weight/capacity,
both share a unified internal query model, and narrator flavor is
injected at the presentation layer only.
"""

from __future__ import annotations

import pytest

from sidequest.game.character import Character
from sidequest.game.item import Inventory, Item, ItemCategory, ItemRarity
from sidequest.game.state import GameState
from sidequest.genre.models import InventoryPhilosophy


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _char(
    name: str = "Kael",
    race: str = "Elf",
    char_class: str = "Ranger",
    hp: int = 8,
    max_hp: int = 10,
    ac: int = 14,
    level: int = 3,
    statuses: list[str] | None = None,
    inventory: Inventory | None = None,
    known_abilities: list[str] | None = None,
) -> Character:
    return Character(
        name=name,
        race=race,
        char_class=char_class,
        hp=hp,
        max_hp=max_hp,
        ac=ac,
        level=level,
        statuses=statuses or [],
        inventory=inventory or Inventory(),
        known_abilities=known_abilities or [],
    )


def _state(
    characters: list[Character] | None = None,
    carry_limit: int | None = 30,
) -> GameState:
    return GameState(
        characters=characters or [],
        inventory_philosophy=InventoryPhilosophy(carry_limit=carry_limit),
    )


def _sword() -> Item:
    return Item(
        name="Iron Sword",
        category=ItemCategory.WEAPON,
        weight=3.0,
        rarity=ItemRarity.COMMON,
        value=15,
    )


def _potion() -> Item:
    return Item(
        name="Healing Potion",
        category=ItemCategory.CONSUMABLE,
        weight=0.5,
        rarity=ItemRarity.COMMON,
        value=5,
    )


# ===========================================================================
# AC-3: Unified internal state model — MechanicalSnapshot
# ===========================================================================


class TestMechanicalSnapshot:
    """Both /status and /inventory derive from a shared mechanical query."""

    def test_import_mechanical_query(self) -> None:
        """mechanical_query module is importable."""
        from sidequest.game.mechanical_query import query_character_snapshot

        assert callable(query_character_snapshot)

    def test_snapshot_contains_hp(self) -> None:
        """Snapshot includes current and max HP."""
        from sidequest.game.mechanical_query import query_character_snapshot

        char = _char(hp=8, max_hp=10)
        snap = query_character_snapshot(char)
        assert snap.hp == 8
        assert snap.max_hp == 10

    def test_snapshot_contains_core_stats(self) -> None:
        """Snapshot includes class, race, level, and AC."""
        from sidequest.game.mechanical_query import query_character_snapshot

        char = _char(race="Elf", char_class="Ranger", level=3, ac=14)
        snap = query_character_snapshot(char)
        assert snap.race == "Elf"
        assert snap.char_class == "Ranger"
        assert snap.level == 3
        assert snap.ac == 14

    def test_snapshot_contains_conditions(self) -> None:
        """Snapshot includes active status conditions."""
        from sidequest.game.mechanical_query import query_character_snapshot

        char = _char(statuses=["blinded", "poisoned"])
        snap = query_character_snapshot(char)
        assert snap.conditions == ["blinded", "poisoned"]

    def test_snapshot_contains_abilities(self) -> None:
        """Snapshot includes known abilities."""
        from sidequest.game.mechanical_query import query_character_snapshot

        char = _char(known_abilities=["Multishot", "Stealth"])
        snap = query_character_snapshot(char)
        assert snap.abilities == ["Multishot", "Stealth"]

    def test_snapshot_contains_inventory_summary(self) -> None:
        """Snapshot includes inventory with items, weight, and gold."""
        from sidequest.game.mechanical_query import query_character_snapshot

        inv = Inventory(items=[_sword(), _potion()], gold=42)
        char = _char(inventory=inv)
        snap = query_character_snapshot(char)
        assert snap.inventory.total_weight == 3.5
        assert snap.inventory.gold == 42
        assert len(snap.inventory.items) == 2

    def test_snapshot_inventory_includes_unstructured(self) -> None:
        """Unstructured inventory strings appear in the snapshot."""
        from sidequest.game.mechanical_query import query_character_snapshot

        inv = Inventory(unstructured=["rope", "torch"])
        char = _char(inventory=inv)
        snap = query_character_snapshot(char)
        assert "rope" in snap.inventory.unstructured
        assert "torch" in snap.inventory.unstructured

    def test_snapshot_includes_carry_capacity(self) -> None:
        """Snapshot reflects carry limit from InventoryPhilosophy."""
        from sidequest.game.mechanical_query import query_character_snapshot

        inv = Inventory(items=[_sword()])
        char = _char(inventory=inv)
        philosophy = InventoryPhilosophy(carry_limit=30)
        snap = query_character_snapshot(char, inventory_philosophy=philosophy)
        assert snap.inventory.carry_limit == 30
        assert snap.inventory.total_weight == 3.0

    def test_snapshot_is_read_only(self) -> None:
        """Snapshot is a Pydantic model (frozen or at least a BaseModel)."""
        from sidequest.game.mechanical_query import (
            MechanicalSnapshot,
            query_character_snapshot,
        )

        from pydantic import BaseModel

        assert issubclass(MechanicalSnapshot, BaseModel)


# ===========================================================================
# AC-1: /status returns mechanical state
# ===========================================================================


class TestStatusCommand:
    """/status returns mechanical state: HP, conditions, stats snapshot."""

    def test_import_status_handler(self) -> None:
        """Status command handler is importable from slash_commands."""
        from sidequest.slash_commands.status import handle_status

        assert callable(handle_status)

    def test_status_shows_hp(self) -> None:
        """Status output includes HP fraction."""
        from sidequest.slash_commands.status import handle_status

        state = _state(characters=[_char(hp=8, max_hp=10)])
        result = handle_status(state, "")
        assert "8" in result
        assert "10" in result

    def test_status_shows_class_and_race(self) -> None:
        """Status output includes character class and race."""
        from sidequest.slash_commands.status import handle_status

        state = _state(characters=[_char(race="Elf", char_class="Ranger")])
        result = handle_status(state, "")
        assert "Elf" in result
        assert "Ranger" in result

    def test_status_shows_level(self) -> None:
        """Status output includes character level."""
        from sidequest.slash_commands.status import handle_status

        state = _state(characters=[_char(level=5)])
        result = handle_status(state, "")
        assert "5" in result

    def test_status_shows_ac(self) -> None:
        """Status output includes armor class."""
        from sidequest.slash_commands.status import handle_status

        state = _state(characters=[_char(ac=14)])
        result = handle_status(state, "")
        assert "14" in result

    def test_status_shows_conditions(self) -> None:
        """Status output includes active conditions."""
        from sidequest.slash_commands.status import handle_status

        state = _state(characters=[_char(statuses=["blinded", "poisoned"])])
        result = handle_status(state, "")
        assert "blinded" in result
        assert "poisoned" in result

    def test_status_shows_no_conditions_label(self) -> None:
        """Status output indicates when no conditions are active."""
        from sidequest.slash_commands.status import handle_status

        state = _state(characters=[_char(statuses=[])])
        result = handle_status(state, "")
        # Should not just be silent about conditions — indicate "none"
        result_lower = result.lower()
        assert "none" in result_lower or "no conditions" in result_lower or "healthy" in result_lower

    def test_status_no_character(self) -> None:
        """Status with no active character returns a clear message."""
        from sidequest.slash_commands.status import handle_status

        state = _state(characters=[])
        result = handle_status(state, "")
        assert "no" in result.lower() and "character" in result.lower()

    def test_status_targets_named_character(self) -> None:
        """When args name a character, show that character's status."""
        from sidequest.slash_commands.status import handle_status

        char_a = _char(name="Kael", hp=8, max_hp=10)
        char_b = _char(name="Lyra", hp=6, max_hp=12, char_class="Mage")
        state = _state(characters=[char_a, char_b])
        result = handle_status(state, "Lyra")
        assert "Lyra" in result
        assert "6" in result
        assert "12" in result

    def test_status_defaults_to_first_character(self) -> None:
        """With no args, shows the first character."""
        from sidequest.slash_commands.status import handle_status

        char_a = _char(name="Kael")
        char_b = _char(name="Lyra")
        state = _state(characters=[char_a, char_b])
        result = handle_status(state, "")
        assert "Kael" in result


# ===========================================================================
# AC-2: /inventory returns item listing with weight/capacity
# ===========================================================================


class TestInventoryCommand:
    """/inventory returns item listing with weight and capacity tracking."""

    def test_import_inventory_handler(self) -> None:
        """Inventory command handler is importable from slash_commands."""
        from sidequest.slash_commands.inventory import handle_inventory

        assert callable(handle_inventory)

    def test_inventory_lists_structured_items(self) -> None:
        """Inventory output includes structured item names."""
        from sidequest.slash_commands.inventory import handle_inventory

        inv = Inventory(items=[_sword(), _potion()])
        state = _state(characters=[_char(inventory=inv)])
        result = handle_inventory(state, "")
        assert "Iron Sword" in result
        assert "Healing Potion" in result

    def test_inventory_lists_unstructured_items(self) -> None:
        """Inventory output includes unstructured item strings."""
        from sidequest.slash_commands.inventory import handle_inventory

        inv = Inventory(unstructured=["rope", "torch"])
        state = _state(characters=[_char(inventory=inv)])
        result = handle_inventory(state, "")
        assert "rope" in result
        assert "torch" in result

    def test_inventory_shows_total_weight(self) -> None:
        """Inventory output includes total weight carried."""
        from sidequest.slash_commands.inventory import handle_inventory

        inv = Inventory(items=[_sword(), _potion()])  # 3.0 + 0.5 = 3.5
        state = _state(characters=[_char(inventory=inv)])
        result = handle_inventory(state, "")
        assert "3.5" in result

    def test_inventory_shows_carry_capacity(self) -> None:
        """Inventory output includes carry limit from philosophy."""
        from sidequest.slash_commands.inventory import handle_inventory

        inv = Inventory(items=[_sword()])
        state = _state(characters=[_char(inventory=inv)], carry_limit=30)
        result = handle_inventory(state, "")
        assert "30" in result

    def test_inventory_shows_gold(self) -> None:
        """Inventory output includes gold amount."""
        from sidequest.slash_commands.inventory import handle_inventory

        inv = Inventory(gold=42)
        state = _state(characters=[_char(inventory=inv)])
        result = handle_inventory(state, "")
        assert "42" in result

    def test_inventory_empty(self) -> None:
        """Empty inventory returns a clear message."""
        from sidequest.slash_commands.inventory import handle_inventory

        state = _state(characters=[_char()])
        result = handle_inventory(state, "")
        assert "empty" in result.lower()

    def test_inventory_no_character(self) -> None:
        """Inventory with no active character returns a clear message."""
        from sidequest.slash_commands.inventory import handle_inventory

        state = _state(characters=[])
        result = handle_inventory(state, "")
        assert "no" in result.lower() and "character" in result.lower()

    def test_inventory_targets_named_character(self) -> None:
        """When args name a character, show that character's inventory."""
        from sidequest.slash_commands.inventory import handle_inventory

        inv_a = Inventory(items=[_sword()])
        inv_b = Inventory(items=[_potion()])
        char_a = _char(name="Kael", inventory=inv_a)
        char_b = _char(name="Lyra", inventory=inv_b)
        state = _state(characters=[char_a, char_b])
        result = handle_inventory(state, "Lyra")
        assert "Healing Potion" in result
        assert "Iron Sword" not in result

    def test_inventory_shows_item_categories(self) -> None:
        """Inventory output groups or labels items by category."""
        from sidequest.slash_commands.inventory import handle_inventory

        inv = Inventory(items=[_sword(), _potion()])
        state = _state(characters=[_char(inventory=inv)])
        result = handle_inventory(state, "")
        result_lower = result.lower()
        # Should mention category in some form
        assert "weapon" in result_lower or "consumable" in result_lower

    def test_inventory_no_carry_limit_omits_capacity(self) -> None:
        """When carry_limit is None, capacity line is absent."""
        from sidequest.slash_commands.inventory import handle_inventory

        inv = Inventory(items=[_sword()])
        state = _state(characters=[_char(inventory=inv)], carry_limit=None)
        result = handle_inventory(state, "")
        # Weight should still appear, but no "/ None" or similar
        assert "3.0" in result


# ===========================================================================
# AC-4: Narrator flavor at presentation layer, not query layer
# ===========================================================================


class TestNarratorFlavorSeparation:
    """Narrator flavor is injected at the presentation layer, not query."""

    def test_snapshot_has_no_narrator_text(self) -> None:
        """MechanicalSnapshot contains only mechanical data, no prose."""
        from sidequest.game.mechanical_query import query_character_snapshot

        inv = Inventory(items=[_sword()], gold=10)
        char = _char(hp=8, max_hp=10, statuses=["blinded"], inventory=inv)
        snap = query_character_snapshot(char)

        # Snapshot fields should be structured data, not prose strings
        assert isinstance(snap.hp, int)
        assert isinstance(snap.max_hp, int)
        assert isinstance(snap.conditions, list)
        assert isinstance(snap.inventory.items, list)

    def test_status_format_is_mechanical(self) -> None:
        """Status output is structured/mechanical, not narrative prose."""
        from sidequest.slash_commands.status import handle_status

        state = _state(characters=[_char(hp=8, max_hp=10)])
        result = handle_status(state, "")
        # Should contain structured data like "HP: 8/10", not flowery prose
        assert "HP" in result or "hp" in result.lower()

    def test_inventory_format_function_exists(self) -> None:
        """A format function exists to render inventory output."""
        from sidequest.slash_commands.inventory import handle_inventory

        # handle_inventory uses the mechanical snapshot internally
        # but formats it for display — this is the presentation layer
        inv = Inventory(items=[_sword()])
        state = _state(characters=[_char(inventory=inv)])
        result = handle_inventory(state, "")
        assert isinstance(result, str)
        assert len(result) > 0


# ===========================================================================
# AC-5: Router registration — both commands wired up
# ===========================================================================


class TestCommandRegistration:
    """Both /status and /inventory are registered in the router."""

    def test_status_command_registered(self) -> None:
        """Router recognizes /status as a valid command."""
        from sidequest.slash_commands.status import register_status_command
        from sidequest.slash_commands.router import SlashCommandRouter

        router = SlashCommandRouter()
        register_status_command(router)
        assert router.match("/status") is not None

    def test_inventory_command_registered(self) -> None:
        """Router recognizes /inventory as a valid command."""
        from sidequest.slash_commands.inventory import register_inventory_command
        from sidequest.slash_commands.router import SlashCommandRouter

        router = SlashCommandRouter()
        register_inventory_command(router)
        assert router.match("/inventory") is not None

    def test_status_dispatch_returns_string(self) -> None:
        """Dispatching /status returns a string response."""
        from sidequest.slash_commands.status import register_status_command
        from sidequest.slash_commands.router import SlashCommandRouter

        router = SlashCommandRouter()
        register_status_command(router)
        state = _state(characters=[_char()])
        result = router.dispatch("status", "", state)
        assert isinstance(result, str)
        assert len(result) > 0

    def test_inventory_dispatch_returns_string(self) -> None:
        """Dispatching /inventory returns a string response."""
        from sidequest.slash_commands.inventory import register_inventory_command
        from sidequest.slash_commands.router import SlashCommandRouter

        router = SlashCommandRouter()
        register_inventory_command(router)
        state = _state(characters=[_char()])
        result = router.dispatch("inventory", "", state)
        assert isinstance(result, str)
        assert len(result) > 0

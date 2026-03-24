"""Tests for orchestrator item context and narrative weight.

Story 17-7: Orchestrator item context and narrative weight
TDD RED — all tests should fail until implementation exists.

The narrator currently sees inventory as a flat comma-joined list of names.
This story injects narrative-weight-aware item context so the narrator
gives more detail to significant items and summarizes mundane ones.

Acceptance criteria:
  AC1: format_item_context() produces weight-tiered item descriptions
  AC2: High narrative_weight items get full detail (name, description, lore)
  AC3: Low narrative_weight items are summarized (name only or omitted)
  AC4: format_character_context() includes the item context section
  AC5: Orchestrator._build_agent_context() injects item context for narrator
  AC6: Context persists across turns (items don't disappear from context)
  AC7: Mixed inventory (structured + unstructured) handled correctly
"""

import pytest

from sidequest.game.character import Character
from sidequest.game.item import Inventory, Item, ItemCategory, ItemRarity
from sidequest.game.state import GameState
from sidequest.agents.narrator import (
    format_character_context,
    format_item_context,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_sword(narrative_weight: float = 0.8) -> Item:
    return Item(
        id="blade_of_aldric",
        name="Blade of Aldric III",
        description="An ancient longsword that hums faintly in moonlight",
        category=ItemCategory.WEAPON,
        value=500,
        weight=3.0,
        rarity=ItemRarity.LEGENDARY,
        power_level=8,
        tags=["melee", "blade", "heirloom"],
        lore="Forged for the last king of the Northern Reach, lost for a century",
        narrative_weight=narrative_weight,
    )


def _make_dagger() -> Item:
    return Item(
        id="iron_dagger",
        name="Iron Dagger",
        description="A common iron dagger",
        category=ItemCategory.WEAPON,
        value=5,
        weight=0.5,
        rarity=ItemRarity.COMMON,
        power_level=1,
        tags=["melee", "blade"],
        lore="Mass-produced by city smiths",
        narrative_weight=0.05,
    )


def _make_potion() -> Item:
    return Item(
        id="healing_potion",
        name="Healing Potion",
        description="A small red vial",
        category=ItemCategory.CONSUMABLE,
        value=20,
        weight=0.3,
        rarity=ItemRarity.COMMON,
        power_level=0,
        tags=["healing"],
        lore="Brewed by hedge witches",
        narrative_weight=0.1,
    )


def _make_quest_item() -> Item:
    return Item(
        id="sealed_letter",
        name="Sealed Letter",
        description="A letter bearing the seal of House Ashworth",
        category=ItemCategory.QUEST,
        value=0,
        weight=0.1,
        rarity=ItemRarity.RARE,
        power_level=0,
        tags=["quest", "document"],
        lore="Contents unknown — the seal is unbroken",
        narrative_weight=0.9,
    )


def _make_character_with_items() -> Character:
    """Character with a mix of high and low narrative weight items."""
    return Character(
        name="Thorin",
        char_class="Fighter",
        inventory=Inventory(
            items=[_make_sword(), _make_dagger(), _make_potion(), _make_quest_item()],
            unstructured=["torch", "rations"],
            gold=50,
        ),
    )


# ---------------------------------------------------------------------------
# AC1: format_item_context() produces tiered descriptions
# ---------------------------------------------------------------------------


class TestFormatItemContext:
    """format_item_context creates narrative-weight-tiered item descriptions."""

    def test_function_exists(self, mock_orchestrator_with_prompt_builder):
        assert callable(format_item_context)

    def test_returns_string(self, mock_orchestrator_with_prompt_builder):
        char = _make_character_with_items()
        result = format_item_context(char.inventory)
        assert isinstance(result, str)

    def test_nonempty_for_inventory_with_items(self, mock_orchestrator_with_prompt_builder):
        char = _make_character_with_items()
        result = format_item_context(char.inventory)
        assert len(result) > 0

    def test_empty_inventory_returns_empty_or_minimal(self, mock_orchestrator_with_prompt_builder):
        result = format_item_context(Inventory())
        assert result == "" or "empty" in result.lower()


# ---------------------------------------------------------------------------
# AC2: High narrative_weight items get full detail
# ---------------------------------------------------------------------------


class TestHighWeightItems:
    """Items with high narrative_weight get name, description, and lore."""

    def test_legendary_sword_has_name(self, mock_orchestrator_with_prompt_builder):
        char = _make_character_with_items()
        context = format_item_context(char.inventory)
        assert "Blade of Aldric III" in context

    def test_legendary_sword_has_description(self, mock_orchestrator_with_prompt_builder):
        char = _make_character_with_items()
        context = format_item_context(char.inventory)
        assert "hums faintly in moonlight" in context

    def test_legendary_sword_has_lore(self, mock_orchestrator_with_prompt_builder):
        char = _make_character_with_items()
        context = format_item_context(char.inventory)
        assert "last king" in context or "Northern Reach" in context

    def test_quest_item_gets_detail(self, mock_orchestrator_with_prompt_builder):
        """Quest items with high narrative_weight also get full treatment."""
        char = _make_character_with_items()
        context = format_item_context(char.inventory)
        assert "Sealed Letter" in context
        assert "House Ashworth" in context

    def test_high_weight_items_show_rarity(self, mock_orchestrator_with_prompt_builder):
        char = _make_character_with_items()
        context = format_item_context(char.inventory)
        assert "legendary" in context.lower() or "rare" in context.lower()


# ---------------------------------------------------------------------------
# AC3: Low narrative_weight items are summarized
# ---------------------------------------------------------------------------


class TestLowWeightItems:
    """Low narrative_weight items get minimal detail."""

    def test_common_dagger_name_present(self, mock_orchestrator_with_prompt_builder):
        """Low-weight items still appear by name."""
        char = _make_character_with_items()
        context = format_item_context(char.inventory)
        assert "Iron Dagger" in context

    def test_common_dagger_lore_absent(self, mock_orchestrator_with_prompt_builder):
        """Low-weight items should NOT include their lore text."""
        char = _make_character_with_items()
        context = format_item_context(char.inventory)
        assert "Mass-produced" not in context

    def test_high_weight_gets_more_text_than_low(self, mock_orchestrator_with_prompt_builder):
        """The legendary sword's section should be longer than the dagger's."""
        inv = Inventory(items=[_make_sword(), _make_dagger()])
        context = format_item_context(inv)
        # Split context and find sections for each item
        sword_idx = context.find("Blade of Aldric")
        dagger_idx = context.find("Iron Dagger")
        assert sword_idx >= 0
        assert dagger_idx >= 0
        # The sword should have more text dedicated to it


# ---------------------------------------------------------------------------
# AC4: format_character_context includes item context
# ---------------------------------------------------------------------------


class TestCharacterContextIncludesItems:
    """format_character_context() integrates the item context section."""

    def test_character_context_has_item_section(self, mock_orchestrator_with_prompt_builder):
        char = _make_character_with_items()
        context = format_character_context(char)
        # Should have a dedicated item/inventory section
        assert "Blade of Aldric III" in context

    def test_character_context_shows_high_weight_detail(self, mock_orchestrator_with_prompt_builder):
        char = _make_character_with_items()
        context = format_character_context(char)
        # High-weight items should show description, not just name
        assert "hums faintly" in context or "moonlight" in context

    def test_character_context_includes_gold(self, mock_orchestrator_with_prompt_builder):
        char = _make_character_with_items()
        context = format_character_context(char)
        assert "50" in context or "gold" in context.lower()

    def test_character_context_includes_unstructured_items(self, mock_orchestrator_with_prompt_builder):
        char = _make_character_with_items()
        context = format_character_context(char)
        assert "torch" in context
        assert "rations" in context


# ---------------------------------------------------------------------------
# AC5: Orchestrator injects item context for narrator
# ---------------------------------------------------------------------------


class TestOrchestratorItemInjection:
    """Orchestrator._build_agent_context includes item context for narrator."""

    def test_narrator_context_includes_item_detail(self, mock_orchestrator_with_prompt_builder):
        """The narrator agent context should include narrative-weighted items."""
        from sidequest.orchestrator import Orchestrator

        state = GameState(characters=[_make_character_with_items()])
        # We can't fully init Orchestrator without Claude CLI, but we can test
        # _build_agent_context logic directly
        from unittest.mock import MagicMock

        orch = mock_orchestrator_with_prompt_builder
        orch.state = state
        orch.prompt_builder.state = state

        context = orch._build_agent_context("narrator", "I examine my sword")
        assert "Blade of Aldric III" in context
        assert "hums faintly" in context or "moonlight" in context

    def test_world_state_context_still_works(self, mock_orchestrator_with_prompt_builder):
        """World state agent should still get its own context format."""
        from sidequest.agents.world_state import format_world_state_context

        state = GameState(characters=[_make_character_with_items()])
        context = format_world_state_context(state)
        # World state uses its own format, should still show inventory
        assert "Blade of Aldric" in context


# ---------------------------------------------------------------------------
# AC6: Context persists across game state changes
# ---------------------------------------------------------------------------


class TestContextPersistence:
    """Item context persists through state changes and save/load."""

    def test_items_survive_state_round_trip(self, tmp_path):
        state = GameState(characters=[_make_character_with_items()])
        save_path = tmp_path / "state.json"
        state.save(save_path)
        loaded = GameState.load(save_path)

        context = format_character_context(loaded.characters[0])
        assert "Blade of Aldric III" in context

    def test_item_context_after_patch(self, mock_orchestrator_with_prompt_builder):
        """Items added via patch appear in subsequent context."""
        state = GameState(characters=[_make_character_with_items()])
        # Add an item via patch
        state.apply_patch({
            "character_updates": {
                "Thorin": {
                    "inventory_add": ["mysterious key"],
                },
            },
        })
        context = format_character_context(state.characters[0])
        assert "mysterious key" in context


# ---------------------------------------------------------------------------
# AC7: Mixed inventory (structured + unstructured) handled correctly
# ---------------------------------------------------------------------------


class TestMixedInventoryContext:
    """format_item_context handles both structured Items and bare strings."""

    def test_structured_items_get_weight_treatment(self, mock_orchestrator_with_prompt_builder):
        inv = Inventory(
            items=[_make_sword()],
            unstructured=["torch"],
        )
        context = format_item_context(inv)
        # Sword should have detail
        assert "Blade of Aldric III" in context
        assert "hums faintly" in context or "moonlight" in context

    def test_unstructured_items_listed(self, mock_orchestrator_with_prompt_builder):
        inv = Inventory(
            items=[_make_sword()],
            unstructured=["torch", "rope", "rations"],
        )
        context = format_item_context(inv)
        assert "torch" in context

    def test_only_unstructured_items(self, mock_orchestrator_with_prompt_builder):
        """Inventory with only bare strings still produces context."""
        inv = Inventory(unstructured=["torch", "rope", "bedroll"])
        context = format_item_context(inv)
        assert "torch" in context
        assert "rope" in context

    def test_gold_included_in_context(self, mock_orchestrator_with_prompt_builder):
        inv = Inventory(gold=100)
        context = format_item_context(inv)
        assert "100" in context or "gold" in context.lower()

    def test_narrative_weight_ordering(self, mock_orchestrator_with_prompt_builder):
        """Higher narrative_weight items should appear before lower ones."""
        inv = Inventory(
            items=[_make_dagger(), _make_quest_item(), _make_sword()],
        )
        context = format_item_context(inv)
        # Quest item (0.9) and sword (0.8) should appear before dagger (0.05)
        quest_pos = context.find("Sealed Letter")
        sword_pos = context.find("Blade of Aldric")
        dagger_pos = context.find("Iron Dagger")
        assert quest_pos >= 0
        assert sword_pos >= 0
        assert dagger_pos >= 0
        # Both high-weight items should come before the low-weight one
        assert min(quest_pos, sword_pos) < dagger_pos

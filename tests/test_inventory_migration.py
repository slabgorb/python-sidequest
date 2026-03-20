"""Tests for Character and NPC inventory migration to structured Inventory type.

Story 17-2: Character and NPC inventory migration
RED phase — these tests define the required migration from list[str] to Inventory.

Acceptance criteria:
  AC1: Character.inventory is Inventory type (not list[str])
  AC2: NPC.inventory is Inventory type (not list[str])
  AC3: Backward compat — old save data {"inventory": ["sword"]} migrates to
       Inventory(unstructured=["sword"]) via Pydantic validator
  AC4: apply_patch() inventory_add/inventory_remove use the Inventory API
  AC5: Character sheet renders both structured items and unstructured strings
  AC6: Narrator agent format_character_context handles Inventory type
  AC7: NPC agent format_npc_context handles Inventory type
  AC8: CharacterBuilder.build() returns Character with Inventory, not list
"""

from __future__ import annotations

from sidequest.game.character import Character
from sidequest.game.item import Inventory, Item, ItemCategory
from sidequest.game.npc import NPC
from sidequest.game.state import GameState


# ---------------------------------------------------------------------------
# AC1: Character.inventory is Inventory type
# ---------------------------------------------------------------------------


class TestCharacterInventoryType:
    def test_character_default_inventory_is_inventory_instance(self):
        """Character with no inventory kwarg should have Inventory, not list."""
        char = Character(name="Aldric")
        assert isinstance(char.inventory, Inventory), (
            f"Expected Inventory, got {type(char.inventory).__name__}"
        )

    def test_character_default_inventory_is_empty(self):
        char = Character(name="Aldric")
        assert char.inventory.items == []
        assert char.inventory.unstructured == []
        assert char.inventory.gold == 0

    def test_character_inventory_not_list(self):
        """Regression guard — inventory must NOT be list[str] after migration."""
        char = Character(name="Aldric")
        assert not isinstance(char.inventory, list), (
            "Character.inventory is still list[str] — migration not applied"
        )

    def test_character_accepts_inventory_object_directly(self):
        """Can construct Character with an explicit Inventory object."""
        inv = Inventory(unstructured=["rope", "torch"], gold=5)
        char = Character(name="Aldric", inventory=inv)
        assert char.inventory.unstructured == ["rope", "torch"]
        assert char.inventory.gold == 5


# ---------------------------------------------------------------------------
# AC2: NPC.inventory is Inventory type
# ---------------------------------------------------------------------------


class TestNPCInventoryType:
    def test_npc_default_inventory_is_inventory_instance(self):
        npc = NPC(name="Blacksmith", role="merchant")
        assert isinstance(npc.inventory, Inventory), (
            f"Expected Inventory, got {type(npc.inventory).__name__}"
        )

    def test_npc_default_inventory_is_empty(self):
        npc = NPC(name="Blacksmith", role="merchant")
        assert npc.inventory.items == []
        assert npc.inventory.unstructured == []

    def test_npc_inventory_not_list(self):
        npc = NPC(name="Blacksmith", role="merchant")
        assert not isinstance(npc.inventory, list), (
            "NPC.inventory is still list[str] — migration not applied"
        )

    def test_npc_accepts_inventory_object_directly(self):
        inv = Inventory(unstructured=["hammer", "tongs"])
        npc = NPC(name="Blacksmith", role="merchant", inventory=inv)
        assert npc.inventory.unstructured == ["hammer", "tongs"]


# ---------------------------------------------------------------------------
# AC3: Backward compatibility — old save data migrates automatically
# ---------------------------------------------------------------------------


class TestInventoryBackwardCompat:
    def test_character_list_str_inventory_migrates_to_unstructured(self):
        """Old save: {"inventory": ["sword", "shield"]} → Inventory.unstructured."""
        data = {"name": "Elara", "inventory": ["sword", "shield"]}
        char = Character.model_validate(data)
        assert isinstance(char.inventory, Inventory)
        assert set(char.inventory.unstructured) == {"sword", "shield"}
        assert char.inventory.items == []

    def test_character_empty_list_migrates_to_empty_inventory(self):
        data = {"name": "Elara", "inventory": []}
        char = Character.model_validate(data)
        assert isinstance(char.inventory, Inventory)
        assert char.inventory.unstructured == []

    def test_character_single_item_list_migrates(self):
        data = {"name": "Elara", "inventory": ["healing potion"]}
        char = Character.model_validate(data)
        assert isinstance(char.inventory, Inventory)
        assert "healing potion" in char.inventory.unstructured

    def test_npc_list_str_inventory_migrates_to_unstructured(self):
        data = {
            "name": "Blacksmith",
            "role": "merchant",
            "inventory": ["hammer", "anvil"],
        }
        npc = NPC.model_validate(data)
        assert isinstance(npc.inventory, Inventory)
        assert set(npc.inventory.unstructured) == {"hammer", "anvil"}

    def test_character_json_roundtrip_preserves_inventory(self):
        """Save/load round-trip preserves structured inventory."""
        inv = Inventory(unstructured=["dagger", "coin pouch"], gold=12)
        char = Character(name="Elara", inventory=inv)
        json_data = char.model_dump()
        char2 = Character.model_validate(json_data)
        assert isinstance(char2.inventory, Inventory)
        assert char2.inventory.gold == 12
        assert set(char2.inventory.unstructured) == {"dagger", "coin pouch"}

    def test_npc_json_roundtrip_preserves_inventory(self):
        inv = Inventory(unstructured=["shield"], gold=0)
        npc = NPC(name="Guard", role="guard", inventory=inv)
        json_data = npc.model_dump()
        npc2 = NPC.model_validate(json_data)
        assert isinstance(npc2.inventory, Inventory)
        assert npc2.inventory.unstructured == ["shield"]

    def test_game_state_with_legacy_character_inventory_loads(self):
        """GameState loaded from old save data with list[str] inventories."""
        data = {
            "location": "tavern",
            "characters": [
                {
                    "name": "Elara",
                    "inventory": ["Longsword", "Shield", "Healing Potion"],
                }
            ],
        }
        state = GameState.model_validate(data)
        char = state.characters[0]
        assert isinstance(char.inventory, Inventory)
        assert set(char.inventory.unstructured) == {
            "Longsword",
            "Shield",
            "Healing Potion",
        }


# ---------------------------------------------------------------------------
# AC4: apply_patch inventory_add/inventory_remove work with Inventory API
# ---------------------------------------------------------------------------


class TestApplyPatchInventory:
    def _make_state(self, unstructured: list[str] | None = None) -> GameState:
        inv = Inventory(unstructured=unstructured or [])
        return GameState(characters=[Character(name="Elara", inventory=inv)])

    def test_inventory_add_appears_in_inventory(self):
        state = self._make_state()
        state.apply_patch({"inventory_add": ["torch", "rope"]})
        inv = state.characters[0].inventory
        all_names = inv.unstructured + [i.name for i in inv.items]
        assert "torch" in all_names
        assert "rope" in all_names

    def test_inventory_remove_removes_from_unstructured(self):
        state = self._make_state(["torch", "rope"])
        state.apply_patch({"inventory_remove": ["torch"]})
        inv = state.characters[0].inventory
        all_names = inv.unstructured + [i.name for i in inv.items]
        assert "torch" not in all_names
        assert "rope" in all_names

    def test_inventory_remove_structured_item_by_name(self):
        """Removing a structured Item by name should work."""
        sword = Item(name="Longsword", category=ItemCategory.WEAPON)
        inv = Inventory(items=[sword], unstructured=[])
        state = GameState(characters=[Character(name="Elara", inventory=inv)])
        state.apply_patch({"inventory_remove": ["Longsword"]})
        inv = state.characters[0].inventory
        assert not any(i.name == "Longsword" for i in inv.items)

    def test_inventory_remove_nonexistent_item_is_noop(self):
        state = self._make_state(["torch"])
        state.apply_patch({"inventory_remove": ["nonexistent"]})
        assert "torch" in state.characters[0].inventory.unstructured

    def test_inventory_add_then_remove_round_trip(self):
        state = self._make_state()
        state.apply_patch({"inventory_add": ["healing potion"]})
        state.apply_patch({"inventory_remove": ["healing potion"]})
        inv = state.characters[0].inventory
        all_names = inv.unstructured + [i.name for i in inv.items]
        assert "healing potion" not in all_names

    def test_patch_with_no_inventory_keys_leaves_inventory_unchanged(self):
        state = self._make_state(["sword"])
        state.apply_patch({"location": "market"})
        assert "sword" in state.characters[0].inventory.unstructured


# ---------------------------------------------------------------------------
# AC5: Character sheet renders structured items and unstructured strings
# ---------------------------------------------------------------------------


class TestCharacterSheetInventoryRendering:
    def test_character_sheet_renders_unstructured_items(self):
        from sidequest.ui.character_sheet import CharacterSheet

        inv = Inventory(unstructured=["rope", "torch"])
        char = Character(name="Aldric", inventory=inv)
        sheet = CharacterSheet(char)
        rendered = sheet.render()
        assert "rope" in rendered
        assert "torch" in rendered

    def test_character_sheet_renders_structured_items(self):
        from sidequest.ui.character_sheet import CharacterSheet

        sword = Item(name="Longsword", category=ItemCategory.WEAPON)
        inv = Inventory(items=[sword])
        char = Character(name="Aldric", inventory=inv)
        sheet = CharacterSheet(char)
        rendered = sheet.render()
        assert "Longsword" in rendered

    def test_character_sheet_renders_empty_inventory(self):
        """Empty inventory should render gracefully (no crash)."""
        from sidequest.ui.character_sheet import CharacterSheet

        char = Character(name="Aldric")
        sheet = CharacterSheet(char)
        rendered = sheet.render()
        assert "Inventory" in rendered or rendered is not None

    def test_character_sheet_renders_mixed_inventory(self):
        """Both structured items and unstructured strings rendered."""
        from sidequest.ui.character_sheet import CharacterSheet

        sword = Item(name="Shortsword", category=ItemCategory.WEAPON)
        inv = Inventory(items=[sword], unstructured=["old coin"])
        char = Character(name="Aldric", inventory=inv)
        sheet = CharacterSheet(char)
        rendered = sheet.render()
        assert "Shortsword" in rendered
        assert "old coin" in rendered


# ---------------------------------------------------------------------------
# AC6: Narrator agent format_character_context handles Inventory type
# ---------------------------------------------------------------------------


class TestNarratorInventoryContext:
    def test_format_character_context_includes_unstructured_items(self):
        from sidequest.agents.narrator import format_character_context

        inv = Inventory(unstructured=["rusty dagger", "map"])
        char = Character(name="Elara", inventory=inv)
        context = format_character_context(char)
        assert "rusty dagger" in context
        assert "map" in context

    def test_format_character_context_includes_structured_items(self):
        from sidequest.agents.narrator import format_character_context

        sword = Item(name="Flamebrand", category=ItemCategory.WEAPON)
        inv = Inventory(items=[sword])
        char = Character(name="Elara", inventory=inv)
        context = format_character_context(char)
        assert "Flamebrand" in context

    def test_format_character_context_empty_inventory_no_crash(self):
        from sidequest.agents.narrator import format_character_context

        char = Character(name="Elara")
        context = format_character_context(char)
        assert isinstance(context, str)

    def test_format_character_context_does_not_stringify_inventory_object(self):
        """Should not render something like 'Inventory(items=[], unstructured=...)'."""
        from sidequest.agents.narrator import format_character_context

        inv = Inventory(unstructured=["torch"])
        char = Character(name="Elara", inventory=inv)
        context = format_character_context(char)
        assert "Inventory(" not in context
        assert "unstructured=" not in context


# ---------------------------------------------------------------------------
# AC7: NPC agent format_npc_context handles Inventory type
# ---------------------------------------------------------------------------


class TestNPCAgentInventoryContext:
    def test_format_npc_context_includes_unstructured_inventory(self):
        from sidequest.agents.npc import format_npc_context

        inv = Inventory(unstructured=["trade goods", "lockbox"])
        npc = NPC(name="Merchant", role="merchant", inventory=inv)
        context = format_npc_context(npc)
        assert "trade goods" in context
        assert "lockbox" in context

    def test_format_npc_context_includes_structured_items(self):
        from sidequest.agents.npc import format_npc_context

        potion = Item(name="Healing Potion", category=ItemCategory.CONSUMABLE)
        inv = Inventory(items=[potion])
        npc = NPC(name="Merchant", role="merchant", inventory=inv)
        context = format_npc_context(npc)
        assert "Healing Potion" in context

    def test_format_npc_context_empty_inventory_no_crash(self):
        from sidequest.agents.npc import format_npc_context

        npc = NPC(name="Guard", role="guard")
        context = format_npc_context(npc)
        assert isinstance(context, str)

    def test_format_npc_context_does_not_stringify_inventory_object(self):
        from sidequest.agents.npc import format_npc_context

        inv = Inventory(unstructured=["sword"])
        npc = NPC(name="Guard", role="guard", inventory=inv)
        context = format_npc_context(npc)
        assert "Inventory(" not in context
        assert "unstructured=" not in context


# ---------------------------------------------------------------------------
# AC8: CharacterBuilder.build() returns Character with Inventory, not list
# ---------------------------------------------------------------------------


class TestCharacterBuilderInventory:
    def _make_builder(self):
        """Minimal builder setup — empty scene list so start() transitions to CONFIRMATION."""
        from sidequest.game.character_builder import CharacterBuilder
        from unittest.mock import MagicMock

        pack = MagicMock()
        pack.char_creation = []  # empty list: list(pack.char_creation) == []
        # Mock inventory config with starting_gold
        pack.inventory.starting_gold = {'fighter': 0, 'rogue': 0}
        return CharacterBuilder(pack)

    def test_built_character_inventory_is_inventory_type(self):
        builder = self._make_builder()
        builder.start()  # transitions to CONFIRMATION when scenes is empty
        builder.name = "Aldric"
        builder.char_class = "Fighter"
        builder.race = "Human"
        char = builder.build()
        assert isinstance(char.inventory, Inventory), (
            f"CharacterBuilder.build() returned inventory of type "
            f"{type(char.inventory).__name__}, expected Inventory"
        )

    def test_built_character_inventory_starts_empty(self):
        builder = self._make_builder()
        builder.start()
        builder.name = "Aldric"
        builder.char_class = "Fighter"
        builder.race = "Human"
        char = builder.build()
        assert char.inventory.items == []
        assert char.inventory.unstructured == []
        assert char.inventory.gold == 0

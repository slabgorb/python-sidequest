"""Tests for per-character inventory targeting.

Story 17-4: Per-character inventory targeting (bug fix)
TDD RED — all tests should fail until implementation exists.

Bug: GameState.apply_patch always targets characters[0] for inventory_add/remove.
In a multi-character party, items should be targetable to specific characters.

The fix introduces character_updates.{name}.inventory_add/inventory_remove as the
per-character targeting mechanism, while keeping the top-level fields as a fallback
for the "active character" (first character, backward compat).

Acceptance criteria:
  AC1: inventory_add/remove in character_updates targets the named character
  AC2: Top-level inventory_add/remove still works (backward compat, targets first char)
  AC3: Multi-character party: each character's inventory is independent
  AC4: WorldStatePatch schema accepts per-character inventory fields
  AC5: Invalid character names in inventory targeting are handled gracefully
  AC6: Mixed operations: per-character + top-level in same patch
"""

import pytest

from sidequest.game.character import Character
from sidequest.game.item import Inventory, Item, ItemCategory, ItemRarity
from sidequest.game.state import GameState
from sidequest.agents.world_state import WorldStatePatch, validate_patch


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_party() -> GameState:
    """Create a GameState with a 2-character party, each with distinct inventory."""
    fighter = Character(
        name="Thorin",
        char_class="Fighter",
        inventory=Inventory(unstructured=["iron sword", "shield"]),
    )
    wizard = Character(
        name="Elara",
        char_class="Wizard",
        inventory=Inventory(unstructured=["oak staff", "spellbook"]),
    )
    return GameState(characters=[fighter, wizard])


def _make_three_party() -> GameState:
    """Create a GameState with 3 characters for edge case testing."""
    return GameState(
        characters=[
            Character(
                name="Thorin",
                char_class="Fighter",
                inventory=Inventory(unstructured=["iron sword"]),
            ),
            Character(
                name="Elara",
                char_class="Wizard",
                inventory=Inventory(unstructured=["oak staff"]),
            ),
            Character(
                name="Lyra",
                char_class="Rogue",
                inventory=Inventory(unstructured=["lockpicks"]),
            ),
        ]
    )


# ---------------------------------------------------------------------------
# AC1: Per-character inventory targeting via character_updates
# ---------------------------------------------------------------------------


class TestPerCharacterInventoryAdd:
    """Inventory additions targeted to a specific character."""

    def test_add_item_to_second_character(self):
        """Items added via character_updates target the named character, not char[0]."""
        state = _make_party()
        patch = {
            "character_updates": {
                "Elara": {
                    "inventory_add": ["wand of sparks"],
                },
            },
        }
        state.apply_patch(patch)
        assert "wand of sparks" in state.characters[1].inventory
        assert "wand of sparks" not in state.characters[0].inventory

    def test_add_item_to_first_character_by_name(self):
        """Explicitly targeting the first character by name works."""
        state = _make_party()
        patch = {
            "character_updates": {
                "Thorin": {
                    "inventory_add": ["health potion"],
                },
            },
        }
        state.apply_patch(patch)
        assert "health potion" in state.characters[0].inventory

    def test_add_multiple_items_to_character(self):
        state = _make_party()
        patch = {
            "character_updates": {
                "Elara": {
                    "inventory_add": ["scroll of fireball", "ink bottle"],
                },
            },
        }
        state.apply_patch(patch)
        assert "scroll of fireball" in state.characters[1].inventory
        assert "ink bottle" in state.characters[1].inventory

    def test_add_items_to_different_characters_same_patch(self):
        """A single patch can target multiple characters."""
        state = _make_party()
        patch = {
            "character_updates": {
                "Thorin": {
                    "inventory_add": ["whetstone"],
                },
                "Elara": {
                    "inventory_add": ["quill"],
                },
            },
        }
        state.apply_patch(patch)
        assert "whetstone" in state.characters[0].inventory
        assert "whetstone" not in state.characters[1].inventory
        assert "quill" in state.characters[1].inventory
        assert "quill" not in state.characters[0].inventory


class TestPerCharacterInventoryRemove:
    """Inventory removals targeted to a specific character."""

    def test_remove_item_from_second_character(self):
        state = _make_party()
        patch = {
            "character_updates": {
                "Elara": {
                    "inventory_remove": ["oak staff"],
                },
            },
        }
        state.apply_patch(patch)
        assert "oak staff" not in state.characters[1].inventory
        # First character's inventory unchanged
        assert "iron sword" in state.characters[0].inventory

    def test_remove_item_from_first_character_by_name(self):
        state = _make_party()
        patch = {
            "character_updates": {
                "Thorin": {
                    "inventory_remove": ["shield"],
                },
            },
        }
        state.apply_patch(patch)
        assert "shield" not in state.characters[0].inventory

    def test_remove_nonexistent_item_is_noop(self):
        """Removing an item not in inventory should not raise."""
        state = _make_party()
        patch = {
            "character_updates": {
                "Elara": {
                    "inventory_remove": ["phantom blade"],
                },
            },
        }
        # Should not raise
        state.apply_patch(patch)
        # Inventory unchanged
        assert "oak staff" in state.characters[1].inventory

    def test_add_and_remove_same_character_same_patch(self):
        """A character can have items added and removed in the same patch."""
        state = _make_party()
        patch = {
            "character_updates": {
                "Elara": {
                    "inventory_add": ["enchanted robe"],
                    "inventory_remove": ["spellbook"],
                },
            },
        }
        state.apply_patch(patch)
        assert "enchanted robe" in state.characters[1].inventory
        assert "spellbook" not in state.characters[1].inventory


# ---------------------------------------------------------------------------
# AC2: Backward compatibility — top-level inventory_add/remove
# ---------------------------------------------------------------------------


class TestTopLevelInventoryBackwardCompat:
    """Top-level inventory_add/remove still works (targets first character)."""

    def test_top_level_add_targets_first_character(self):
        state = _make_party()
        patch = {"inventory_add": ["old iron key"]}
        state.apply_patch(patch)
        assert "old iron key" in state.characters[0].inventory

    def test_top_level_remove_targets_first_character(self):
        state = _make_party()
        patch = {"inventory_remove": ["iron sword"]}
        state.apply_patch(patch)
        assert "iron sword" not in state.characters[0].inventory

    def test_top_level_does_not_affect_other_characters(self):
        state = _make_party()
        patch = {"inventory_add": ["torch"]}
        state.apply_patch(patch)
        assert "torch" not in state.characters[1].inventory

    def test_top_level_with_empty_characters_is_noop(self):
        """No characters → top-level inventory ops are silently ignored."""
        state = GameState(characters=[])
        patch = {"inventory_add": ["orphaned item"]}
        # Should not raise
        state.apply_patch(patch)


# ---------------------------------------------------------------------------
# AC3: Multi-character inventory independence
# ---------------------------------------------------------------------------


class TestMultiCharacterIndependence:
    """Each character's inventory is truly independent."""

    def test_three_characters_independent_adds(self):
        state = _make_three_party()
        patch = {
            "character_updates": {
                "Thorin": {"inventory_add": ["shield"]},
                "Elara": {"inventory_add": ["scroll"]},
                "Lyra": {"inventory_add": ["poison vial"]},
            },
        }
        state.apply_patch(patch)
        assert "shield" in state.characters[0].inventory
        assert "shield" not in state.characters[1].inventory
        assert "shield" not in state.characters[2].inventory
        assert "scroll" in state.characters[1].inventory
        assert "poison vial" in state.characters[2].inventory

    def test_removing_from_one_does_not_affect_others(self):
        """If two characters have an item with the same name, removing from one
        does not affect the other."""
        state = GameState(
            characters=[
                Character(
                    name="A",
                    inventory=Inventory(unstructured=["torch"]),
                ),
                Character(
                    name="B",
                    inventory=Inventory(unstructured=["torch"]),
                ),
            ]
        )
        patch = {
            "character_updates": {
                "A": {"inventory_remove": ["torch"]},
            },
        }
        state.apply_patch(patch)
        assert "torch" not in state.characters[0].inventory
        assert "torch" in state.characters[1].inventory

    def test_structured_item_removal_by_name(self):
        """Per-character remove should work for structured Item objects too."""
        sword = Item(
            id="sword-1",
            name="Iron Sword",
            category=ItemCategory.WEAPON,
            rarity=ItemRarity.COMMON,
        )
        state = GameState(
            characters=[
                Character(
                    name="Thorin",
                    inventory=Inventory(items=[sword]),
                ),
                Character(name="Elara"),
            ]
        )
        patch = {
            "character_updates": {
                "Thorin": {"inventory_remove": ["Iron Sword"]},
            },
        }
        state.apply_patch(patch)
        assert "Iron Sword" not in state.characters[0].inventory


# ---------------------------------------------------------------------------
# AC4: WorldStatePatch schema accepts per-character inventory fields
# ---------------------------------------------------------------------------


class TestWorldStatePatchSchema:
    """WorldStatePatch should accept inventory fields in character_updates."""

    def test_patch_accepts_character_inventory_add(self):
        patch = WorldStatePatch(
            character_updates={
                "Thorin": {"inventory_add": ["healing potion"]},
            }
        )
        assert patch.character_updates is not None
        assert "inventory_add" in patch.character_updates["Thorin"]

    def test_patch_accepts_character_inventory_remove(self):
        patch = WorldStatePatch(
            character_updates={
                "Elara": {"inventory_remove": ["broken wand"]},
            }
        )
        assert patch.character_updates is not None
        assert "inventory_remove" in patch.character_updates["Elara"]

    def test_validate_patch_with_character_inventory(self):
        raw = {
            "character_updates": {
                "Thorin": {
                    "inventory_add": ["iron key"],
                    "emotional_state": "determined",
                },
            },
        }
        patch = validate_patch(raw)
        assert patch.character_updates["Thorin"]["inventory_add"] == ["iron key"]

    def test_validate_patch_json_string_with_character_inventory(self):
        import json

        raw = json.dumps({
            "character_updates": {
                "Elara": {"inventory_add": ["magic scroll"]},
            },
        })
        patch = validate_patch(raw)
        assert patch.character_updates["Elara"]["inventory_add"] == ["magic scroll"]


# ---------------------------------------------------------------------------
# AC5: Invalid character names handled gracefully
# ---------------------------------------------------------------------------


class TestInvalidCharacterNames:
    """Unknown character names in per-character inventory ops are handled."""

    def test_unknown_character_name_ignored(self):
        """Inventory ops for unknown characters should not raise."""
        state = _make_party()
        patch = {
            "character_updates": {
                "Gandalf": {
                    "inventory_add": ["pipe"],
                },
            },
        }
        # Should not raise — unknown characters are silently skipped
        state.apply_patch(patch)
        # Existing inventories unchanged
        assert len(list(state.characters[0].inventory)) == 2
        assert len(list(state.characters[1].inventory)) == 2

    def test_case_sensitive_character_name(self):
        """Character names are case-sensitive — 'thorin' != 'Thorin'."""
        state = _make_party()
        patch = {
            "character_updates": {
                "thorin": {
                    "inventory_add": ["misrouted item"],
                },
            },
        }
        state.apply_patch(patch)
        # Should NOT appear in Thorin's inventory (case mismatch)
        assert "misrouted item" not in state.characters[0].inventory


# ---------------------------------------------------------------------------
# AC6: Mixed operations — per-character + top-level in same patch
# ---------------------------------------------------------------------------


class TestMixedOperations:
    """Per-character and top-level inventory ops in the same patch."""

    def test_top_level_and_per_character_same_patch(self):
        """Top-level adds to char[0], per-character adds to named char."""
        state = _make_party()
        patch = {
            "inventory_add": ["generic potion"],
            "character_updates": {
                "Elara": {
                    "inventory_add": ["wizard hat"],
                },
            },
        }
        state.apply_patch(patch)
        assert "generic potion" in state.characters[0].inventory
        assert "wizard hat" in state.characters[1].inventory
        assert "wizard hat" not in state.characters[0].inventory

    def test_per_character_overrides_with_other_updates(self):
        """Per-character inventory ops work alongside other character_updates."""
        state = _make_party()
        patch = {
            "character_updates": {
                "Thorin": {
                    "inventory_add": ["trophy"],
                    "emotional_state": "triumphant",
                    "goals_add": ["celebrate victory"],
                },
                "Elara": {
                    "inventory_remove": ["spellbook"],
                    "situation": "lost her spellbook in the fire",
                },
            },
        }
        state.apply_patch(patch)
        assert "trophy" in state.characters[0].inventory
        assert "spellbook" not in state.characters[1].inventory
        assert state.characters[0].narrative_state.emotional_state == "triumphant"
        assert "celebrate victory" in state.characters[0].narrative_state.goals


# ---------------------------------------------------------------------------
# World state context rendering includes per-character inventory
# ---------------------------------------------------------------------------


class TestWorldStateContextRendering:
    """format_world_state_context should show each character's inventory."""

    def test_context_shows_each_characters_inventory(self):
        from sidequest.agents.world_state import format_world_state_context

        state = _make_party()
        context = format_world_state_context(state)
        # Both characters' inventories should appear
        assert "iron sword" in context
        assert "shield" in context
        assert "oak staff" in context
        assert "spellbook" in context


# ---------------------------------------------------------------------------
# Save/load round-trip preserves per-character inventory
# ---------------------------------------------------------------------------


class TestSaveLoadRoundTrip:
    """Per-character inventory survives JSON serialization."""

    def test_round_trip_preserves_inventories(self, tmp_path):
        state = _make_party()
        save_path = tmp_path / "state.json"
        state.save(save_path)

        loaded = GameState.load(save_path)
        assert "iron sword" in loaded.characters[0].inventory
        assert "shield" in loaded.characters[0].inventory
        assert "oak staff" in loaded.characters[1].inventory
        assert "spellbook" in loaded.characters[1].inventory

    def test_round_trip_after_per_character_patch(self, tmp_path):
        state = _make_party()
        patch = {
            "character_updates": {
                "Elara": {
                    "inventory_add": ["enchanted gem"],
                },
            },
        }
        state.apply_patch(patch)

        save_path = tmp_path / "state.json"
        state.save(save_path)
        loaded = GameState.load(save_path)

        assert "enchanted gem" in loaded.characters[1].inventory
        assert "enchanted gem" not in loaded.characters[0].inventory

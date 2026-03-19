"""Tests for ad-hoc item promotion (coal-to-diamond).

Story 17-10: Ad-hoc item promotion (3 pts)
TDD RED — all tests should fail until implementation exists.

Unstructured inventory strings can be promoted to full structured Items at
runtime when they become narratively significant. This story wires that
capability into the state patch system and catalog lookup.

Acceptance criteria:
  AC1: State patch supports inventory_promote operations per character
  AC2: Promotion resolves catalog items when InventoryConfig is available
  AC3: Promotion without catalog creates Item from provided kwargs
  AC4: Promoted items gain narrative_weight (they became significant)
  AC5: Failed promotion (item not in unstructured) handled gracefully
  AC6: World state agent can trigger promotions via patch
  AC7: Existing promote_unstructured() still works standalone
"""

import pytest

from sidequest.game.character import Character
from sidequest.game.item import Inventory, Item, ItemCategory, ItemRarity
from sidequest.game.npc import NPC
from sidequest.game.state import GameState
from sidequest.genre.models import (
    CurrencyConfig,
    InventoryConfig,
    InventoryPhilosophy,
    ItemCatalogEntry,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_catalog() -> InventoryConfig:
    return InventoryConfig(
        currency=CurrencyConfig(name="gold", denominations=["gold"]),
        item_catalog=[
            ItemCatalogEntry(
                id="worn_sword",
                name="Worn Sword",
                description="A blade with many notches",
                category="weapon",
                value=5,
                weight=2.0,
                rarity="common",
                power_level=1,
                tags=["melee", "blade"],
                lore="Seen better days, but still sharp enough",
                narrative_weight=0.3,
            ),
            ItemCatalogEntry(
                id="old_key",
                name="Old Key",
                description="A rusted iron key with an ornate bow",
                category="tool",
                value=0,
                weight=0.1,
                rarity="uncommon",
                power_level=0,
                tags=["key", "quest"],
                lore="Opens something long forgotten",
                narrative_weight=0.7,
            ),
        ],
        starting_equipment={},
        philosophy=InventoryPhilosophy(),
    )


def _make_state_with_unstructured() -> GameState:
    return GameState(
        characters=[
            Character(
                name="Thorin",
                char_class="Fighter",
                inventory=Inventory(
                    unstructured=["worn sword", "old key", "torch", "rations"],
                    gold=50,
                ),
            ),
            Character(
                name="Elara",
                char_class="Wizard",
                inventory=Inventory(
                    unstructured=["oak staff", "mysterious scroll"],
                    gold=20,
                ),
            ),
        ]
    )


# ---------------------------------------------------------------------------
# AC1: State patch supports inventory_promote per character
# ---------------------------------------------------------------------------


class TestStatePatchPromotion:
    """GameState.apply_patch handles inventory_promote operations."""

    def test_promote_via_character_updates(self):
        """inventory_promote in character_updates promotes the named item."""
        state = _make_state_with_unstructured()
        patch = {
            "character_updates": {
                "Thorin": {
                    "inventory_promote": [
                        {
                            "name": "worn sword",
                            "category": "weapon",
                            "value": 5,
                            "weight": 2.0,
                            "rarity": "common",
                        },
                    ],
                },
            },
        }
        state.apply_patch(patch)
        # Should be promoted from unstructured to structured
        assert "worn sword" not in state.characters[0].inventory.unstructured
        sword = state.characters[0].inventory.find_by_name("worn sword")
        assert sword is not None
        assert isinstance(sword, Item)

    def test_promote_second_character(self):
        state = _make_state_with_unstructured()
        patch = {
            "character_updates": {
                "Elara": {
                    "inventory_promote": [
                        {
                            "name": "mysterious scroll",
                            "category": "quest",
                            "value": 0,
                            "weight": 0.1,
                        },
                    ],
                },
            },
        }
        state.apply_patch(patch)
        assert "mysterious scroll" not in state.characters[1].inventory.unstructured
        scroll = state.characters[1].inventory.find_by_name("mysterious scroll")
        assert scroll is not None
        assert scroll.category == ItemCategory.QUEST

    def test_promote_multiple_items_same_patch(self):
        state = _make_state_with_unstructured()
        patch = {
            "character_updates": {
                "Thorin": {
                    "inventory_promote": [
                        {"name": "worn sword", "category": "weapon"},
                        {"name": "torch", "category": "tool"},
                    ],
                },
            },
        }
        state.apply_patch(patch)
        assert state.characters[0].inventory.find_by_name("worn sword") is not None
        assert state.characters[0].inventory.find_by_name("torch") is not None
        assert "worn sword" not in state.characters[0].inventory.unstructured
        assert "torch" not in state.characters[0].inventory.unstructured


# ---------------------------------------------------------------------------
# AC2: Catalog-aware promotion
# ---------------------------------------------------------------------------


class TestCatalogAwarePromotion:
    """When a catalog is available, promotion resolves full item metadata."""

    def test_promote_with_catalog_match(self):
        """Promoting 'worn sword' with catalog fills in all metadata."""
        from sidequest.game.promotion import promote_item

        inv = Inventory(unstructured=["worn sword"])
        catalog = _make_catalog()
        item = promote_item(inv, "worn sword", catalog=catalog)

        assert item is not None
        assert item.name == "Worn Sword"
        assert item.description == "A blade with many notches"
        assert item.category == ItemCategory.WEAPON
        assert item.value == 5
        assert item.weight == 2.0
        assert "melee" in item.tags
        assert item.lore == "Seen better days, but still sharp enough"

    def test_promote_with_catalog_uses_catalog_id(self):
        from sidequest.game.promotion import promote_item

        inv = Inventory(unstructured=["old key"])
        catalog = _make_catalog()
        item = promote_item(inv, "old key", catalog=catalog)

        assert item is not None
        assert item.id == "old_key"

    def test_promote_no_catalog_match_uses_kwargs(self):
        """If unstructured name doesn't match catalog, use provided kwargs."""
        from sidequest.game.promotion import promote_item

        inv = Inventory(unstructured=["mystery gem"])
        catalog = _make_catalog()
        item = promote_item(
            inv, "mystery gem",
            catalog=catalog,
            category=ItemCategory.TREASURE,
            value=100,
        )

        assert item is not None
        assert item.name == "mystery gem"
        assert item.category == ItemCategory.TREASURE
        assert item.value == 100

    def test_catalog_match_is_case_insensitive(self):
        """Matching 'worn sword' to catalog entry 'Worn Sword'."""
        from sidequest.game.promotion import promote_item

        inv = Inventory(unstructured=["Worn Sword"])
        catalog = _make_catalog()
        item = promote_item(inv, "Worn Sword", catalog=catalog)
        assert item is not None
        assert item.description == "A blade with many notches"


# ---------------------------------------------------------------------------
# AC3: Promotion without catalog
# ---------------------------------------------------------------------------


class TestPromotionWithoutCatalog:
    """Promotion works without a catalog using provided kwargs."""

    def test_promote_with_kwargs_only(self):
        from sidequest.game.promotion import promote_item

        inv = Inventory(unstructured=["rusty dagger"])
        item = promote_item(
            inv, "rusty dagger",
            category=ItemCategory.WEAPON,
            value=2,
            weight=0.5,
            rarity=ItemRarity.COMMON,
        )
        assert item is not None
        assert item.name == "rusty dagger"
        assert item.category == ItemCategory.WEAPON

    def test_promote_minimal_kwargs(self):
        """Promotion with just a name (no extra kwargs) should still work."""
        from sidequest.game.promotion import promote_item

        inv = Inventory(unstructured=["a strange coin"])
        item = promote_item(inv, "a strange coin")
        assert item is not None
        assert item.name == "a strange coin"
        assert item.category == ItemCategory.MISC  # default

    def test_existing_promote_unstructured_still_works(self):
        """The existing Inventory.promote_unstructured() method is unchanged."""
        inv = Inventory(unstructured=["torch"])
        item = inv.promote_unstructured("torch", category=ItemCategory.TOOL)
        assert item is not None
        assert item.name == "torch"
        assert "torch" not in inv.unstructured
        assert item in inv.items


# ---------------------------------------------------------------------------
# AC4: Promoted items gain narrative weight
# ---------------------------------------------------------------------------


class TestPromotionNarrativeWeight:
    """Promoted items get a narrative_weight boost — they became significant."""

    def test_catalog_promotion_preserves_weight(self):
        """Catalog items keep their defined narrative_weight."""
        from sidequest.game.promotion import promote_item

        inv = Inventory(unstructured=["old key"])
        catalog = _make_catalog()
        item = promote_item(inv, "old key", catalog=catalog)
        assert item.narrative_weight == 0.7

    def test_non_catalog_promotion_gets_default_weight(self):
        """Items promoted without catalog get a meaningful default weight."""
        from sidequest.game.promotion import promote_item

        inv = Inventory(unstructured=["mystery gem"])
        item = promote_item(inv, "mystery gem")
        # Promoted items should have > 0 narrative weight
        # (they were promoted because they became narratively significant)
        assert item.narrative_weight > 0.0

    def test_explicit_weight_override(self):
        """Caller can specify narrative_weight directly."""
        from sidequest.game.promotion import promote_item

        inv = Inventory(unstructured=["cursed ring"])
        item = promote_item(inv, "cursed ring", narrative_weight=0.9)
        assert item.narrative_weight == 0.9


# ---------------------------------------------------------------------------
# AC5: Failed promotion handled gracefully
# ---------------------------------------------------------------------------


class TestPromotionFailures:
    """Promotion of items not in unstructured is handled gracefully."""

    def test_promote_nonexistent_item_returns_none(self):
        from sidequest.game.promotion import promote_item

        inv = Inventory(unstructured=["torch"])
        result = promote_item(inv, "phantom blade")
        assert result is None

    def test_promote_nonexistent_leaves_inventory_unchanged(self):
        from sidequest.game.promotion import promote_item

        inv = Inventory(unstructured=["torch", "rope"])
        promote_item(inv, "phantom blade")
        assert inv.unstructured == ["torch", "rope"]

    def test_promote_from_empty_inventory_returns_none(self):
        from sidequest.game.promotion import promote_item

        inv = Inventory()
        result = promote_item(inv, "anything")
        assert result is None

    def test_patch_promote_nonexistent_is_noop(self):
        """State patch with promote for nonexistent item doesn't crash."""
        state = _make_state_with_unstructured()
        patch = {
            "character_updates": {
                "Thorin": {
                    "inventory_promote": [
                        {"name": "ghost item", "category": "misc"},
                    ],
                },
            },
        }
        # Should not raise
        state.apply_patch(patch)
        # Inventory unchanged
        assert len(state.characters[0].inventory.unstructured) == 4


# ---------------------------------------------------------------------------
# AC6: World state agent triggers promotion
# ---------------------------------------------------------------------------


class TestWorldStatePromotionIntegration:
    """World state patches can trigger item promotion."""

    def test_promotion_alongside_other_updates(self):
        """Promotion works alongside other character_updates in same patch."""
        state = _make_state_with_unstructured()
        patch = {
            "character_updates": {
                "Thorin": {
                    "inventory_promote": [
                        {"name": "worn sword", "category": "weapon", "value": 5},
                    ],
                    "emotional_state": "determined",
                    "inventory_add": ["healing herb"],
                },
            },
        }
        state.apply_patch(patch)
        assert state.characters[0].inventory.find_by_name("worn sword") is not None
        assert state.characters[0].narrative_state.emotional_state == "determined"
        assert "healing herb" in state.characters[0].inventory

    def test_promote_and_remove_in_same_patch(self):
        """Can promote one item and remove another in the same patch."""
        state = _make_state_with_unstructured()
        patch = {
            "character_updates": {
                "Thorin": {
                    "inventory_promote": [
                        {"name": "worn sword", "category": "weapon"},
                    ],
                    "inventory_remove": ["rations"],
                },
            },
        }
        state.apply_patch(patch)
        assert state.characters[0].inventory.find_by_name("worn sword") is not None
        assert "rations" not in state.characters[0].inventory

    def test_promote_preserves_other_unstructured(self):
        """Promoting one item doesn't affect other unstructured items."""
        state = _make_state_with_unstructured()
        patch = {
            "character_updates": {
                "Thorin": {
                    "inventory_promote": [
                        {"name": "worn sword", "category": "weapon"},
                    ],
                },
            },
        }
        state.apply_patch(patch)
        assert "old key" in state.characters[0].inventory.unstructured
        assert "torch" in state.characters[0].inventory.unstructured
        assert "rations" in state.characters[0].inventory.unstructured


# ---------------------------------------------------------------------------
# AC7: Round-trip persistence
# ---------------------------------------------------------------------------


class TestPromotionPersistence:
    """Promoted items survive save/load round-trips."""

    def test_promoted_item_survives_round_trip(self, tmp_path):
        state = _make_state_with_unstructured()
        state.apply_patch({
            "character_updates": {
                "Thorin": {
                    "inventory_promote": [
                        {"name": "worn sword", "category": "weapon", "value": 5},
                    ],
                },
            },
        })

        save_path = tmp_path / "state.json"
        state.save(save_path)
        loaded = GameState.load(save_path)

        sword = loaded.characters[0].inventory.find_by_name("worn sword")
        assert sword is not None
        assert isinstance(sword, Item)
        assert sword.category == ItemCategory.WEAPON
        assert "worn sword" not in loaded.characters[0].inventory.unstructured

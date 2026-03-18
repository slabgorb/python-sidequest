"""Tests for the Item model and Inventory container.

Story 17-1: Item model and Inventory container
RED phase — these tests define the Item, ItemCategory, ItemRarity, and Inventory models.

The thin item model supports genre-configurable inventory with:
  - Structured items (name, category, value, weight, rarity, power_level, tags, lore)
  - narrative_weight field (0.0=coal, 1.0=diamond) per SOUL.md "Diamonds and Coal"
  - Inventory container with structured items, unstructured strings, and gold
  - Coal-to-diamond promotion: unstructured string → full Item

Acceptance criteria:
  AC1: Item model with all fields (id auto-gen, name, description, category, value,
       weight, rarity, power_level, tags, lore, narrative_weight)
  AC2: ItemCategory enum (weapon, armor, consumable, tool, treasure, quest, misc)
  AC3: ItemRarity enum (common, uncommon, rare, legendary)
  AC4: Inventory model with items list, unstructured list, gold
  AC5: Inventory helper methods (add_item, remove_item, find_by_name, find_by_tag,
       promote_unstructured, total_weight, items_by_category)
  AC6: Inventory.promote_unstructured(name, **kwargs) moves string to full Item
  AC7: All Pydantic with ConfigDict(extra="allow")
"""

import json


from sidequest.game.item import Item, ItemCategory, ItemRarity, Inventory


# ---------------------------------------------------------------------------
# AC1: Item model with all fields
# ---------------------------------------------------------------------------


class TestItemModel:
    """AC1: Item has all required fields with sensible defaults."""

    def test_item_minimal_creation(self):
        """Item requires only a name."""
        item = Item(name="Rusty Sword")
        assert item.name == "Rusty Sword"

    def test_item_id_auto_generated(self):
        """Item.id is auto-generated as a non-empty string (uuid)."""
        item = Item(name="Dagger")
        assert item.id != ""
        assert isinstance(item.id, str)

    def test_item_ids_are_unique(self):
        """Each item gets a unique id."""
        item1 = Item(name="Sword")
        item2 = Item(name="Sword")
        assert item1.id != item2.id

    def test_item_explicit_id(self):
        """Item accepts an explicit id, overriding auto-gen."""
        item = Item(id="custom-123", name="Named Blade")
        assert item.id == "custom-123"

    def test_item_default_fields(self):
        """Item defaults are sensible for a generic item."""
        item = Item(name="Rock")
        assert item.description == ""
        assert item.category == ItemCategory.MISC
        assert item.value == 0
        assert item.weight == 0.0
        assert item.rarity == ItemRarity.COMMON
        assert item.power_level == 0
        assert item.tags == []
        assert item.lore == ""
        assert item.narrative_weight == 0.0

    def test_item_all_fields(self):
        """Item accepts all fields."""
        item = Item(
            name="Grandfather's Sword",
            description="A well-worn longsword with a notched blade",
            category=ItemCategory.WEAPON,
            value=150,
            weight=3.0,
            rarity=ItemRarity.RARE,
            power_level=5,
            tags=["melee", "heirloom", "steel"],
            lore="Carried by three generations of Ashford soldiers",
            narrative_weight=0.9,
        )
        assert item.name == "Grandfather's Sword"
        assert item.description == "A well-worn longsword with a notched blade"
        assert item.category == ItemCategory.WEAPON
        assert item.value == 150
        assert item.weight == 3.0
        assert item.rarity == ItemRarity.RARE
        assert item.power_level == 5
        assert item.tags == ["melee", "heirloom", "steel"]
        assert item.lore == "Carried by three generations of Ashford soldiers"
        assert item.narrative_weight == 0.9

    def test_item_power_level_range(self):
        """power_level 0-10 is valid (genre defines meaning)."""
        low = Item(name="Stick", power_level=0)
        high = Item(name="Godslayer", power_level=10)
        assert low.power_level == 0
        assert high.power_level == 10

    def test_item_narrative_weight_range(self):
        """narrative_weight 0.0-1.0: coal to diamond."""
        coal = Item(name="Pebble", narrative_weight=0.0)
        diamond = Item(name="The One Ring", narrative_weight=1.0)
        assert coal.narrative_weight == 0.0
        assert diamond.narrative_weight == 1.0


# ---------------------------------------------------------------------------
# AC2: ItemCategory enum
# ---------------------------------------------------------------------------


class TestItemCategory:
    """AC2: ItemCategory has all required values."""

    def test_category_values(self):
        expected = {
            "weapon",
            "armor",
            "consumable",
            "tool",
            "treasure",
            "quest",
            "misc",
        }
        actual = {c.value for c in ItemCategory}
        assert actual == expected

    def test_category_is_string_enum(self):
        """Categories are string enums for JSON serialization."""
        assert ItemCategory.WEAPON == "weapon"
        assert isinstance(ItemCategory.WEAPON, str)


# ---------------------------------------------------------------------------
# AC3: ItemRarity enum
# ---------------------------------------------------------------------------


class TestItemRarity:
    """AC3: ItemRarity has all required values."""

    def test_rarity_values(self):
        expected = {"common", "uncommon", "rare", "legendary"}
        actual = {r.value for r in ItemRarity}
        assert actual == expected

    def test_rarity_is_string_enum(self):
        assert ItemRarity.COMMON == "common"
        assert isinstance(ItemRarity.COMMON, str)


# ---------------------------------------------------------------------------
# AC4: Inventory model
# ---------------------------------------------------------------------------


class TestInventoryModel:
    """AC4: Inventory has items, unstructured, and gold."""

    def test_inventory_empty_by_default(self):
        inv = Inventory()
        assert inv.items == []
        assert inv.unstructured == []
        assert inv.gold == 0

    def test_inventory_with_items(self):
        sword = Item(name="Iron Sword", category=ItemCategory.WEAPON)
        inv = Inventory(items=[sword], gold=50)
        assert len(inv.items) == 1
        assert inv.items[0].name == "Iron Sword"
        assert inv.gold == 50

    def test_inventory_with_unstructured(self):
        """Unstructured strings are bare items not yet promoted."""
        inv = Inventory(unstructured=["rusty nail", "scrap of cloth", "odd stone"])
        assert len(inv.unstructured) == 3
        assert "rusty nail" in inv.unstructured

    def test_inventory_mixed(self):
        """Inventory can hold both structured items and bare strings."""
        sword = Item(name="Fine Blade", category=ItemCategory.WEAPON)
        inv = Inventory(
            items=[sword],
            unstructured=["mysterious key"],
            gold=100,
        )
        assert len(inv.items) == 1
        assert len(inv.unstructured) == 1
        assert inv.gold == 100


# ---------------------------------------------------------------------------
# AC5: Inventory helper methods
# ---------------------------------------------------------------------------


class TestInventoryAddRemove:
    """AC5: add_item and remove_item."""

    def test_add_item(self):
        inv = Inventory()
        sword = Item(name="Sword")
        inv.add_item(sword)
        assert len(inv.items) == 1
        assert inv.items[0].name == "Sword"

    def test_add_multiple_items(self):
        inv = Inventory()
        inv.add_item(Item(name="Sword"))
        inv.add_item(Item(name="Shield"))
        assert len(inv.items) == 2

    def test_remove_item_by_name(self):
        inv = Inventory()
        inv.add_item(Item(name="Sword"))
        inv.add_item(Item(name="Shield"))
        removed = inv.remove_item("Sword")
        assert removed is not None
        assert removed.name == "Sword"
        assert len(inv.items) == 1

    def test_remove_item_not_found(self):
        inv = Inventory()
        inv.add_item(Item(name="Sword"))
        removed = inv.remove_item("Nonexistent")
        assert removed is None
        assert len(inv.items) == 1

    def test_remove_item_by_id(self):
        """Remove by id when multiple items share a name."""
        inv = Inventory()
        sword1 = Item(name="Sword")
        sword2 = Item(name="Sword")
        inv.add_item(sword1)
        inv.add_item(sword2)
        removed = inv.remove_item(sword1.id)
        assert removed is not None
        assert removed.id == sword1.id
        assert len(inv.items) == 1


class TestInventoryFinders:
    """AC5: find_by_name, find_by_tag, items_by_category."""

    def test_find_by_name(self):
        inv = Inventory()
        inv.add_item(Item(name="Iron Sword", category=ItemCategory.WEAPON))
        inv.add_item(Item(name="Health Potion", category=ItemCategory.CONSUMABLE))
        result = inv.find_by_name("Iron Sword")
        assert result is not None
        assert result.name == "Iron Sword"

    def test_find_by_name_not_found(self):
        inv = Inventory()
        assert inv.find_by_name("Ghost Blade") is None

    def test_find_by_name_case_sensitive(self):
        """Find is case-sensitive — items are proper nouns."""
        inv = Inventory()
        inv.add_item(Item(name="Iron Sword"))
        assert inv.find_by_name("iron sword") is None

    def test_find_by_tag(self):
        inv = Inventory()
        inv.add_item(Item(name="Flaming Sword", tags=["melee", "fire"]))
        inv.add_item(Item(name="Ice Staff", tags=["ranged", "ice"]))
        inv.add_item(Item(name="Fire Shield", tags=["shield", "fire"]))
        results = inv.find_by_tag("fire")
        assert len(results) == 2
        names = {item.name for item in results}
        assert names == {"Flaming Sword", "Fire Shield"}

    def test_find_by_tag_no_matches(self):
        inv = Inventory()
        inv.add_item(Item(name="Sword", tags=["melee"]))
        assert inv.find_by_tag("magic") == []

    def test_items_by_category(self):
        inv = Inventory()
        inv.add_item(Item(name="Sword", category=ItemCategory.WEAPON))
        inv.add_item(Item(name="Potion", category=ItemCategory.CONSUMABLE))
        inv.add_item(Item(name="Axe", category=ItemCategory.WEAPON))
        weapons = inv.items_by_category(ItemCategory.WEAPON)
        assert len(weapons) == 2
        names = {item.name for item in weapons}
        assert names == {"Sword", "Axe"}

    def test_items_by_category_empty(self):
        inv = Inventory()
        inv.add_item(Item(name="Sword", category=ItemCategory.WEAPON))
        assert inv.items_by_category(ItemCategory.QUEST) == []


class TestInventoryTotalWeight:
    """AC5: total_weight sums all item weights."""

    def test_total_weight_empty(self):
        inv = Inventory()
        assert inv.total_weight() == 0.0

    def test_total_weight_single(self):
        inv = Inventory()
        inv.add_item(Item(name="Sword", weight=3.5))
        assert inv.total_weight() == 3.5

    def test_total_weight_multiple(self):
        inv = Inventory()
        inv.add_item(Item(name="Sword", weight=3.5))
        inv.add_item(Item(name="Shield", weight=6.0))
        inv.add_item(Item(name="Potion", weight=0.5))
        assert inv.total_weight() == 10.0

    def test_total_weight_excludes_unstructured(self):
        """Unstructured strings have no weight (they're just names)."""
        inv = Inventory(unstructured=["heavy rock", "boulder"])
        inv.add_item(Item(name="Sword", weight=3.0))
        assert inv.total_weight() == 3.0


# ---------------------------------------------------------------------------
# AC6: Coal-to-diamond promotion
# ---------------------------------------------------------------------------


class TestPromoteUnstructured:
    """AC6: promote_unstructured moves string from unstructured to structured Item."""

    def test_promote_basic(self):
        inv = Inventory(unstructured=["rusty nail", "old rope"])
        promoted = inv.promote_unstructured("rusty nail", category=ItemCategory.TOOL)
        assert promoted is not None
        assert promoted.name == "rusty nail"
        assert promoted.category == ItemCategory.TOOL
        assert "rusty nail" not in inv.unstructured
        assert any(item.name == "rusty nail" for item in inv.items)

    def test_promote_with_full_kwargs(self):
        inv = Inventory(unstructured=["strange gem"])
        promoted = inv.promote_unstructured(
            "strange gem",
            description="A gem that pulses with inner light",
            category=ItemCategory.TREASURE,
            value=500,
            rarity=ItemRarity.RARE,
            power_level=6,
            narrative_weight=0.8,
            lore="Found in the collapsed mine beneath Thornfield",
        )
        assert promoted is not None
        assert promoted.description == "A gem that pulses with inner light"
        assert promoted.value == 500
        assert promoted.rarity == ItemRarity.RARE
        assert promoted.narrative_weight == 0.8

    def test_promote_not_found(self):
        """Promoting a string that isn't in unstructured returns None."""
        inv = Inventory(unstructured=["rope"])
        result = inv.promote_unstructured("ghost item")
        assert result is None

    def test_promote_assigns_id(self):
        """Promoted items get a unique id."""
        inv = Inventory(unstructured=["key"])
        promoted = inv.promote_unstructured("key")
        assert promoted is not None
        assert promoted.id != ""

    def test_promote_only_removes_first_match(self):
        """If there are duplicate strings, only the first is consumed."""
        inv = Inventory(unstructured=["coin", "coin", "coin"])
        inv.promote_unstructured("coin", category=ItemCategory.TREASURE)
        assert inv.unstructured.count("coin") == 2
        assert len(inv.items) == 1


# ---------------------------------------------------------------------------
# AC7: Pydantic ConfigDict(extra="allow")
# ---------------------------------------------------------------------------


class TestExtraAllow:
    """AC7: Models accept extra fields for genre-pack extensibility."""

    def test_item_extra_fields(self):
        item = Item(name="Cursed Amulet", curse_level=5, bound_to="Thorin")
        assert item.curse_level == 5  # type: ignore[attr-defined]
        assert item.bound_to == "Thorin"  # type: ignore[attr-defined]

    def test_inventory_extra_fields(self):
        inv = Inventory(encumbrance_level="overburdened")
        assert inv.encumbrance_level == "overburdened"  # type: ignore[attr-defined]


# ---------------------------------------------------------------------------
# Serialization round-trips
# ---------------------------------------------------------------------------


class TestSerialization:
    """Items and Inventory must survive JSON round-trips."""

    def test_item_json_roundtrip(self):
        item = Item(
            name="Silver Dagger",
            category=ItemCategory.WEAPON,
            rarity=ItemRarity.UNCOMMON,
            power_level=3,
            tags=["melee", "silver"],
            narrative_weight=0.5,
        )
        data = json.loads(item.model_dump_json())
        restored = Item.model_validate(data)
        assert restored.name == item.name
        assert restored.id == item.id
        assert restored.category == ItemCategory.WEAPON
        assert restored.rarity == ItemRarity.UNCOMMON
        assert restored.tags == ["melee", "silver"]

    def test_inventory_json_roundtrip(self):
        inv = Inventory(
            items=[
                Item(name="Sword", category=ItemCategory.WEAPON, weight=3.0),
                Item(name="Potion", category=ItemCategory.CONSUMABLE, value=25),
            ],
            unstructured=["rope", "torch"],
            gold=150,
        )
        data = json.loads(inv.model_dump_json())
        restored = Inventory.model_validate(data)
        assert len(restored.items) == 2
        assert restored.items[0].name == "Sword"
        assert restored.unstructured == ["rope", "torch"]
        assert restored.gold == 150

    def test_item_extra_fields_survive_roundtrip(self):
        """Extra fields (genre extensions) persist through serialization."""
        item = Item(name="Gem", enchantment="glow")
        data = json.loads(item.model_dump_json())
        restored = Item.model_validate(data)
        assert restored.enchantment == "glow"  # type: ignore[attr-defined]


# ---------------------------------------------------------------------------
# Edge cases — because I took the liberty of examining that parrot
# ---------------------------------------------------------------------------


class TestEdgeCases:
    """Edge cases that would make this parrot fall off its perch."""

    def test_item_empty_name_still_works(self):
        """Item doesn't validate name (unlike Character). Bare minimum."""
        item = Item(name="")
        assert item.name == ""

    def test_inventory_add_duplicate_names(self):
        """Multiple items with the same name are allowed (they have different ids)."""
        inv = Inventory()
        inv.add_item(Item(name="Arrow"))
        inv.add_item(Item(name="Arrow"))
        assert len(inv.items) == 2
        assert inv.items[0].id != inv.items[1].id

    def test_inventory_gold_can_be_negative(self):
        """Gold can go negative (debt is a genre decision, not a model decision)."""
        inv = Inventory(gold=-50)
        assert inv.gold == -50

    def test_find_by_name_returns_first_match(self):
        """When multiple items share a name, find_by_name returns the first."""
        inv = Inventory()
        first = Item(name="Arrow")
        second = Item(name="Arrow")
        inv.add_item(first)
        inv.add_item(second)
        found = inv.find_by_name("Arrow")
        assert found is not None
        assert found.id == first.id

    def test_total_weight_with_zero_weight_items(self):
        inv = Inventory()
        inv.add_item(Item(name="Feather", weight=0.0))
        inv.add_item(Item(name="Sword", weight=3.0))
        assert inv.total_weight() == 3.0

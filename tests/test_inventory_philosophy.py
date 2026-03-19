"""Tests for inventory philosophy enforcement.

Story 17-9: Inventory philosophy enforcement (2 pts)
TDD RED — all tests should fail until implementation exists.

The genre pack's InventoryPhilosophy defines carry limits, restricted categories,
and progression gates. This story enforces those rules at the Inventory level
so violations produce clear errors instead of silent corruption.

Acceptance criteria:
  AC1: Carry limit enforcement — adding items that exceed weight limit is rejected
  AC2: Restricted category enforcement — items of restricted categories are blocked
  AC3: Progression gates — gated items require conditions to be met
  AC4: Clear error messages on violations
  AC5: Item removal maintains inventory integrity (weight, currency totals)
"""

import pytest

from sidequest.game.item import Inventory, Item, ItemCategory, ItemRarity
from sidequest.game.inventory_rules import (
    CarryLimitExceededError,
    RestrictedCategoryError,
    ProgressionGateError,
    InventoryRules,
)
from sidequest.genre.models import (
    InventoryPhilosophy,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_sword(weight: float = 3.0) -> Item:
    return Item(
        id="iron_sword",
        name="Iron Sword",
        category=ItemCategory.WEAPON,
        value=50,
        weight=weight,
        rarity=ItemRarity.COMMON,
        power_level=2,
    )


def _make_armor(weight: float = 15.0) -> Item:
    return Item(
        id="plate_armor",
        name="Plate Armor",
        category=ItemCategory.ARMOR,
        value=200,
        weight=weight,
        rarity=ItemRarity.UNCOMMON,
        power_level=5,
    )


def _make_quest_item() -> Item:
    return Item(
        id="cursed_amulet",
        name="Cursed Amulet",
        category=ItemCategory.QUEST,
        value=0,
        weight=0.1,
        rarity=ItemRarity.RARE,
        power_level=0,
    )


def _make_treasure() -> Item:
    return Item(
        id="gold_idol",
        name="Gold Idol",
        category=ItemCategory.TREASURE,
        value=500,
        weight=5.0,
        rarity=ItemRarity.LEGENDARY,
        power_level=0,
    )


def _make_rules(
    carry_limit: int | None = 30,
    restricted_categories: list[str] | None = None,
    progression_gates: dict[str, str] | None = None,
) -> InventoryRules:
    philosophy = InventoryPhilosophy(
        carry_limit=carry_limit,
        restricted_categories=restricted_categories or [],
        progression_gates=progression_gates or {},
    )
    return InventoryRules(philosophy)


# ---------------------------------------------------------------------------
# AC1: Carry limit enforcement
# ---------------------------------------------------------------------------


class TestCarryLimitEnforcement:
    """Adding items that would exceed carry_limit is rejected."""

    def test_add_item_within_limit(self):
        rules = _make_rules(carry_limit=30)
        inv = Inventory()
        sword = _make_sword(weight=3.0)
        rules.validate_add(inv, sword)  # Should not raise

    def test_add_item_exceeding_limit_raises(self):
        rules = _make_rules(carry_limit=10)
        inv = Inventory(items=[_make_sword(weight=8.0)])
        armor = _make_armor(weight=15.0)
        with pytest.raises(CarryLimitExceededError):
            rules.validate_add(inv, armor)

    def test_add_item_exactly_at_limit(self):
        """Item that brings total weight to exactly the limit is allowed."""
        rules = _make_rules(carry_limit=10)
        inv = Inventory(items=[_make_sword(weight=5.0)])
        item = Item(id="x", name="X", weight=5.0, category=ItemCategory.MISC)
        rules.validate_add(inv, item)  # Should not raise

    def test_unlimited_carry_allows_anything(self):
        """carry_limit=None means no weight restriction."""
        rules = _make_rules(carry_limit=None)
        inv = Inventory(items=[_make_armor(weight=100.0)])
        rules.validate_add(inv, _make_armor(weight=200.0))  # Should not raise

    def test_error_message_includes_weight_details(self):
        rules = _make_rules(carry_limit=10)
        inv = Inventory(items=[_make_sword(weight=8.0)])
        armor = _make_armor(weight=5.0)
        with pytest.raises(CarryLimitExceededError, match="10"):
            rules.validate_add(inv, armor)

    def test_zero_weight_item_always_allowed(self):
        """Zero-weight items should always be allowed."""
        rules = _make_rules(carry_limit=1)
        inv = Inventory(items=[_make_sword(weight=1.0)])
        item = Item(id="note", name="Note", weight=0.0, category=ItemCategory.MISC)
        rules.validate_add(inv, item)  # Should not raise


# ---------------------------------------------------------------------------
# AC2: Restricted category enforcement
# ---------------------------------------------------------------------------


class TestRestrictedCategoryEnforcement:
    """Items of restricted categories cannot be added."""

    def test_add_restricted_category_raises(self):
        rules = _make_rules(restricted_categories=["quest"])
        inv = Inventory()
        with pytest.raises(RestrictedCategoryError):
            rules.validate_add(inv, _make_quest_item())

    def test_add_non_restricted_category_allowed(self):
        rules = _make_rules(restricted_categories=["quest"])
        inv = Inventory()
        rules.validate_add(inv, _make_sword())  # Should not raise

    def test_multiple_restricted_categories(self):
        rules = _make_rules(restricted_categories=["quest", "treasure"])
        inv = Inventory()
        with pytest.raises(RestrictedCategoryError):
            rules.validate_add(inv, _make_quest_item())
        with pytest.raises(RestrictedCategoryError):
            rules.validate_add(inv, _make_treasure())

    def test_no_restricted_categories_allows_all(self):
        rules = _make_rules(restricted_categories=[])
        inv = Inventory()
        rules.validate_add(inv, _make_quest_item())  # Should not raise

    def test_error_message_names_category(self):
        rules = _make_rules(restricted_categories=["treasure"])
        inv = Inventory()
        with pytest.raises(RestrictedCategoryError, match="treasure"):
            rules.validate_add(inv, _make_treasure())


# ---------------------------------------------------------------------------
# AC3: Progression gates
# ---------------------------------------------------------------------------


class TestProgressionGates:
    """Gated items require conditions to be met before adding."""

    def test_gated_item_without_condition_raises(self):
        rules = _make_rules(
            progression_gates={"cursed_amulet": "defeated_lich"}
        )
        inv = Inventory()
        with pytest.raises(ProgressionGateError):
            rules.validate_add(inv, _make_quest_item(), fulfilled_gates=set())

    def test_gated_item_with_condition_met_allowed(self):
        rules = _make_rules(
            progression_gates={"cursed_amulet": "defeated_lich"}
        )
        inv = Inventory()
        rules.validate_add(
            inv, _make_quest_item(), fulfilled_gates={"defeated_lich"}
        )  # Should not raise

    def test_ungated_item_always_allowed(self):
        rules = _make_rules(
            progression_gates={"cursed_amulet": "defeated_lich"}
        )
        inv = Inventory()
        rules.validate_add(inv, _make_sword(), fulfilled_gates=set())  # Should not raise

    def test_error_message_names_gate_condition(self):
        rules = _make_rules(
            progression_gates={"cursed_amulet": "defeated_lich"}
        )
        inv = Inventory()
        with pytest.raises(ProgressionGateError, match="defeated_lich"):
            rules.validate_add(inv, _make_quest_item(), fulfilled_gates=set())

    def test_empty_gates_allows_all(self):
        rules = _make_rules(progression_gates={})
        inv = Inventory()
        rules.validate_add(inv, _make_quest_item())  # Should not raise


# ---------------------------------------------------------------------------
# AC4: Clear error messages
# ---------------------------------------------------------------------------


class TestErrorMessages:
    """Violation errors provide actionable information."""

    def test_carry_limit_error_includes_current_weight(self):
        rules = _make_rules(carry_limit=10)
        inv = Inventory(items=[_make_sword(weight=8.0)])
        try:
            rules.validate_add(inv, _make_armor(weight=5.0))
        except CarryLimitExceededError as e:
            msg = str(e)
            assert "8" in msg or "current" in msg.lower()
            assert "10" in msg or "limit" in msg.lower()
        else:
            pytest.fail("Expected CarryLimitExceededError")

    def test_restricted_error_includes_item_name(self):
        rules = _make_rules(restricted_categories=["quest"])
        inv = Inventory()
        try:
            rules.validate_add(inv, _make_quest_item())
        except RestrictedCategoryError as e:
            msg = str(e)
            assert "quest" in msg.lower()

    def test_gate_error_includes_condition(self):
        rules = _make_rules(
            progression_gates={"cursed_amulet": "defeated_lich"}
        )
        inv = Inventory()
        try:
            rules.validate_add(inv, _make_quest_item(), fulfilled_gates=set())
        except ProgressionGateError as e:
            msg = str(e)
            assert "defeated_lich" in msg


# ---------------------------------------------------------------------------
# AC5: Item removal maintains integrity
# ---------------------------------------------------------------------------


class TestRemovalIntegrity:
    """Removing items correctly updates weight and totals."""

    def test_weight_decreases_on_removal(self):
        inv = Inventory(items=[_make_sword(weight=3.0), _make_armor(weight=15.0)])
        assert inv.total_weight() == 18.0
        inv.remove_item("Iron Sword")
        assert inv.total_weight() == 15.0

    def test_gold_unchanged_on_item_removal(self):
        inv = Inventory(items=[_make_sword()], gold=50)
        inv.remove_item("Iron Sword")
        assert inv.gold == 50

    def test_remove_restores_carry_capacity(self):
        """After removing an item, previously blocked items should fit."""
        rules = _make_rules(carry_limit=10)
        inv = Inventory(items=[_make_sword(weight=8.0)])
        heavy = _make_armor(weight=5.0)

        # Can't add — over limit
        with pytest.raises(CarryLimitExceededError):
            rules.validate_add(inv, heavy)

        # Remove sword → now it fits
        inv.remove_item("Iron Sword")
        rules.validate_add(inv, heavy)  # Should not raise

    def test_len_decreases_on_removal(self):
        inv = Inventory(
            items=[_make_sword(), _make_armor()],
            unstructured=["torch"],
        )
        assert len(inv) == 3
        inv.remove_item("Iron Sword")
        assert len(inv) == 2

    def test_contains_false_after_removal(self):
        inv = Inventory(items=[_make_sword()])
        assert "Iron Sword" in inv
        inv.remove_item("Iron Sword")
        assert "Iron Sword" not in inv


# ---------------------------------------------------------------------------
# Combined enforcement: multiple rules at once
# ---------------------------------------------------------------------------


class TestCombinedEnforcement:
    """Multiple philosophy rules enforced simultaneously."""

    def test_both_weight_and_category_checked(self):
        """Even if weight is fine, restricted category still blocks."""
        rules = _make_rules(
            carry_limit=100,
            restricted_categories=["quest"],
        )
        inv = Inventory()
        with pytest.raises(RestrictedCategoryError):
            rules.validate_add(inv, _make_quest_item())

    def test_category_checked_before_weight(self):
        """Category restriction should fail before weight check."""
        rules = _make_rules(
            carry_limit=1,
            restricted_categories=["quest"],
        )
        inv = Inventory()
        with pytest.raises(RestrictedCategoryError):
            rules.validate_add(inv, _make_quest_item())

    def test_all_rules_pass(self):
        """Item that passes all rules is allowed."""
        rules = _make_rules(
            carry_limit=50,
            restricted_categories=["quest"],
            progression_gates={"gold_idol": "cleared_temple"},
        )
        inv = Inventory()
        rules.validate_add(inv, _make_sword())  # Should not raise

    def test_no_philosophy_means_no_restrictions(self):
        """Default philosophy (no limits) should allow everything."""
        rules = InventoryRules(InventoryPhilosophy())
        inv = Inventory(items=[_make_armor(weight=100.0)])
        rules.validate_add(inv, _make_armor(weight=200.0))  # Should not raise

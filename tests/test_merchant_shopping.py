"""Tests for merchant shopping flow.

Story 17-8: Merchant shopping flow (5 pts)
TDD RED — all tests should fail until implementation exists.

Shopping happens as dialogue with merchant NPCs. The NPC agent presents wares,
negotiates prices, and executes buy/sell transactions that produce state patches.
This bridges the NPC agent, world state agent, and inventory system.

Acceptance criteria:
  AC1: MerchantTransaction model validates buy/sell operations
  AC2: Buy: player pays gold, receives item; merchant inventory updated
  AC3: Sell: player gives item, receives gold
  AC4: Price calculation respects NPC disposition (friendly = discount, hostile = markup)
  AC5: Transactions produce WorldStatePatch for state integration
  AC6: format_merchant_context() shows NPC wares for the NPC agent
  AC7: Validation: insufficient gold, item not in stock, item not owned
  AC8: Shopping works with both structured Items and unstructured strings
"""

import pytest

from sidequest.game.character import Character
from sidequest.game.item import Inventory, Item, ItemCategory, ItemRarity
from sidequest.game.npc import NPC
from sidequest.game.state import GameState
from sidequest.game.shopping import (
    MerchantTransaction,
    TransactionType,
    execute_transaction,
    format_merchant_context,
    calculate_price,
    InsufficientGoldError,
    ItemNotFoundError,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_sword_item() -> Item:
    return Item(
        id="iron_sword",
        name="Iron Sword",
        description="A sturdy iron blade",
        category=ItemCategory.WEAPON,
        value=50,
        weight=3.0,
        rarity=ItemRarity.COMMON,
        power_level=2,
        tags=["melee", "blade"],
        lore="Standard militia issue",
        narrative_weight=0.2,
    )


def _make_potion_item() -> Item:
    return Item(
        id="healing_potion",
        name="Healing Potion",
        description="A small red vial",
        category=ItemCategory.CONSUMABLE,
        value=25,
        weight=0.3,
        rarity=ItemRarity.COMMON,
        power_level=0,
        tags=["healing"],
        lore="Brewed by hedge witches",
        narrative_weight=0.05,
    )


def _make_merchant(disposition: int = 15) -> NPC:
    return NPC(
        name="Old Marta",
        role="merchant",
        description="A stout trader",
        disposition=disposition,
        inventory=Inventory(
            items=[_make_sword_item(), _make_potion_item()],
            gold=200,
        ),
    )


def _make_player(gold: int = 100) -> Character:
    return Character(
        name="Thorin",
        char_class="Fighter",
        inventory=Inventory(
            items=[
                Item(
                    id="old_shield",
                    name="Old Shield",
                    description="A battered shield",
                    category=ItemCategory.ARMOR,
                    value=15,
                    weight=4.0,
                    rarity=ItemRarity.COMMON,
                    power_level=1,
                    tags=["defense"],
                    narrative_weight=0.1,
                ),
            ],
            unstructured=["torch", "rope"],
            gold=gold,
        ),
    )


def _make_state(gold: int = 100, merchant_disposition: int = 15) -> GameState:
    return GameState(
        characters=[_make_player(gold=gold)],
        npc_registry=__import__(
            "sidequest.game.npc", fromlist=["NPCRegistry"]
        ).NPCRegistry(npcs=[_make_merchant(disposition=merchant_disposition)]),
    )


# ---------------------------------------------------------------------------
# AC1: MerchantTransaction model
# ---------------------------------------------------------------------------


class TestMerchantTransactionModel:
    """MerchantTransaction validates buy/sell operations."""

    def test_buy_transaction(self):
        tx = MerchantTransaction(
            type=TransactionType.BUY,
            item_id="iron_sword",
            item_name="Iron Sword",
            price=50,
            buyer="Thorin",
            seller="Old Marta",
        )
        assert tx.type == TransactionType.BUY
        assert tx.price == 50

    def test_sell_transaction(self):
        tx = MerchantTransaction(
            type=TransactionType.SELL,
            item_id="old_shield",
            item_name="Old Shield",
            price=10,
            buyer="Old Marta",
            seller="Thorin",
        )
        assert tx.type == TransactionType.SELL

    def test_transaction_requires_positive_price(self):
        with pytest.raises(Exception):
            MerchantTransaction(
                type=TransactionType.BUY,
                item_id="x",
                item_name="X",
                price=-5,
                buyer="A",
                seller="B",
            )

    def test_transaction_type_enum(self):
        assert TransactionType.BUY.value == "buy"
        assert TransactionType.SELL.value == "sell"


# ---------------------------------------------------------------------------
# AC2: Buy — player pays gold, receives item
# ---------------------------------------------------------------------------


class TestBuyTransaction:
    """Player buys an item from a merchant."""

    def test_buy_deducts_player_gold(self):
        state = _make_state(gold=100)
        merchant = state.npc_registry.npcs[0]
        tx = MerchantTransaction(
            type=TransactionType.BUY,
            item_id="healing_potion",
            item_name="Healing Potion",
            price=25,
            buyer="Thorin",
            seller="Old Marta",
        )
        execute_transaction(tx, state)
        assert state.characters[0].inventory.gold == 75

    def test_buy_adds_item_to_player(self):
        state = _make_state(gold=100)
        tx = MerchantTransaction(
            type=TransactionType.BUY,
            item_id="healing_potion",
            item_name="Healing Potion",
            price=25,
            buyer="Thorin",
            seller="Old Marta",
        )
        execute_transaction(tx, state)
        assert "Healing Potion" in state.characters[0].inventory

    def test_buy_removes_item_from_merchant(self):
        state = _make_state(gold=100)
        tx = MerchantTransaction(
            type=TransactionType.BUY,
            item_id="healing_potion",
            item_name="Healing Potion",
            price=25,
            buyer="Thorin",
            seller="Old Marta",
        )
        execute_transaction(tx, state)
        merchant = state.npc_registry.npcs[0]
        assert merchant.inventory.find_by_name("Healing Potion") is None

    def test_buy_adds_gold_to_merchant(self):
        state = _make_state(gold=100)
        tx = MerchantTransaction(
            type=TransactionType.BUY,
            item_id="healing_potion",
            item_name="Healing Potion",
            price=25,
            buyer="Thorin",
            seller="Old Marta",
        )
        execute_transaction(tx, state)
        merchant = state.npc_registry.npcs[0]
        assert merchant.inventory.gold == 225

    def test_buy_structured_item_stays_structured(self):
        """Bought structured item should remain a structured Item, not unstructured."""
        state = _make_state(gold=100)
        tx = MerchantTransaction(
            type=TransactionType.BUY,
            item_id="iron_sword",
            item_name="Iron Sword",
            price=50,
            buyer="Thorin",
            seller="Old Marta",
        )
        execute_transaction(tx, state)
        sword = state.characters[0].inventory.find_by_name("Iron Sword")
        assert sword is not None
        assert isinstance(sword, Item)
        assert sword.category == ItemCategory.WEAPON


# ---------------------------------------------------------------------------
# AC3: Sell — player gives item, receives gold
# ---------------------------------------------------------------------------


class TestSellTransaction:
    """Player sells an item to a merchant."""

    def test_sell_adds_gold_to_player(self):
        state = _make_state(gold=50)
        tx = MerchantTransaction(
            type=TransactionType.SELL,
            item_id="old_shield",
            item_name="Old Shield",
            price=10,
            buyer="Old Marta",
            seller="Thorin",
        )
        execute_transaction(tx, state)
        assert state.characters[0].inventory.gold == 60

    def test_sell_removes_item_from_player(self):
        state = _make_state(gold=50)
        tx = MerchantTransaction(
            type=TransactionType.SELL,
            item_id="old_shield",
            item_name="Old Shield",
            price=10,
            buyer="Old Marta",
            seller="Thorin",
        )
        execute_transaction(tx, state)
        assert state.characters[0].inventory.find_by_name("Old Shield") is None

    def test_sell_adds_item_to_merchant(self):
        state = _make_state(gold=50)
        tx = MerchantTransaction(
            type=TransactionType.SELL,
            item_id="old_shield",
            item_name="Old Shield",
            price=10,
            buyer="Old Marta",
            seller="Thorin",
        )
        execute_transaction(tx, state)
        merchant = state.npc_registry.npcs[0]
        assert merchant.inventory.find_by_name("Old Shield") is not None

    def test_sell_deducts_gold_from_merchant(self):
        state = _make_state(gold=50)
        tx = MerchantTransaction(
            type=TransactionType.SELL,
            item_id="old_shield",
            item_name="Old Shield",
            price=10,
            buyer="Old Marta",
            seller="Thorin",
        )
        execute_transaction(tx, state)
        merchant = state.npc_registry.npcs[0]
        assert merchant.inventory.gold == 190


# ---------------------------------------------------------------------------
# AC4: Price calculation respects NPC disposition
# ---------------------------------------------------------------------------


class TestPriceCalculation:
    """Prices vary based on merchant disposition toward the player."""

    def test_neutral_price_equals_base_value(self):
        """Disposition 0 → base price (no markup or discount)."""
        price = calculate_price(base_value=50, disposition=0)
        assert price == 50

    def test_friendly_merchant_gives_discount(self):
        """Positive disposition → lower price."""
        price = calculate_price(base_value=50, disposition=15)
        assert price < 50

    def test_hostile_merchant_charges_markup(self):
        """Negative disposition → higher price."""
        price = calculate_price(base_value=50, disposition=-15)
        assert price > 50

    def test_price_never_below_one(self):
        """Even very friendly merchants don't give items for free."""
        price = calculate_price(base_value=1, disposition=100)
        assert price >= 1

    def test_price_is_integer(self):
        """Prices should be whole numbers."""
        price = calculate_price(base_value=50, disposition=7)
        assert isinstance(price, int)

    def test_sell_price_lower_than_buy_price(self):
        """Selling price should be lower than buying price for same item."""
        buy_price = calculate_price(base_value=50, disposition=0, is_selling=False)
        sell_price = calculate_price(base_value=50, disposition=0, is_selling=True)
        assert sell_price < buy_price


# ---------------------------------------------------------------------------
# AC5: Transactions produce WorldStatePatch
# ---------------------------------------------------------------------------


class TestTransactionPatch:
    """Transactions can be converted to WorldStatePatch for state integration."""

    def test_buy_produces_patch(self):
        tx = MerchantTransaction(
            type=TransactionType.BUY,
            item_id="iron_sword",
            item_name="Iron Sword",
            price=50,
            buyer="Thorin",
            seller="Old Marta",
        )
        patch = tx.to_patch()
        assert isinstance(patch, dict)
        assert "character_updates" in patch

    def test_buy_patch_has_inventory_add(self):
        tx = MerchantTransaction(
            type=TransactionType.BUY,
            item_id="iron_sword",
            item_name="Iron Sword",
            price=50,
            buyer="Thorin",
            seller="Old Marta",
        )
        patch = tx.to_patch()
        thorin_updates = patch["character_updates"]["Thorin"]
        assert "inventory_add" in thorin_updates
        assert "Iron Sword" in thorin_updates["inventory_add"]

    def test_sell_patch_has_inventory_remove(self):
        tx = MerchantTransaction(
            type=TransactionType.SELL,
            item_id="old_shield",
            item_name="Old Shield",
            price=10,
            buyer="Old Marta",
            seller="Thorin",
        )
        patch = tx.to_patch()
        thorin_updates = patch["character_updates"]["Thorin"]
        assert "inventory_remove" in thorin_updates
        assert "Old Shield" in thorin_updates["inventory_remove"]


# ---------------------------------------------------------------------------
# AC6: format_merchant_context() shows NPC wares
# ---------------------------------------------------------------------------


class TestFormatMerchantContext:
    """format_merchant_context produces a wares list for the NPC agent."""

    def test_shows_merchant_items(self):
        merchant = _make_merchant()
        context = format_merchant_context(merchant)
        assert "Iron Sword" in context
        assert "Healing Potion" in context

    def test_shows_item_prices(self):
        merchant = _make_merchant()
        context = format_merchant_context(merchant)
        # Should show values/prices
        assert "50" in context or "gold" in context.lower()

    def test_shows_item_categories(self):
        merchant = _make_merchant()
        context = format_merchant_context(merchant)
        assert "weapon" in context.lower() or "consumable" in context.lower()

    def test_shows_merchant_gold(self):
        merchant = _make_merchant()
        context = format_merchant_context(merchant)
        assert "200" in context

    def test_empty_inventory_merchant(self):
        merchant = NPC(
            name="Broke Bob",
            role="merchant",
            description="Has nothing",
            inventory=Inventory(),
        )
        context = format_merchant_context(merchant)
        assert "empty" in context.lower() or context == "" or "nothing" in context.lower()

    def test_unstructured_wares_shown(self):
        """Merchant with unstructured items still shows them."""
        merchant = NPC(
            name="Junk Dealer",
            role="merchant",
            description="Sells odds and ends",
            inventory=Inventory(
                unstructured=["old rope", "bent nails", "cracked lantern"],
                gold=10,
            ),
        )
        context = format_merchant_context(merchant)
        assert "old rope" in context


# ---------------------------------------------------------------------------
# AC7: Validation errors
# ---------------------------------------------------------------------------


class TestTransactionValidation:
    """Transactions validate preconditions before executing."""

    def test_buy_insufficient_gold_raises(self):
        state = _make_state(gold=10)
        tx = MerchantTransaction(
            type=TransactionType.BUY,
            item_id="iron_sword",
            item_name="Iron Sword",
            price=50,
            buyer="Thorin",
            seller="Old Marta",
        )
        with pytest.raises(InsufficientGoldError):
            execute_transaction(tx, state)

    def test_buy_item_not_in_merchant_stock_raises(self):
        state = _make_state(gold=100)
        tx = MerchantTransaction(
            type=TransactionType.BUY,
            item_id="phantom_blade",
            item_name="Phantom Blade",
            price=50,
            buyer="Thorin",
            seller="Old Marta",
        )
        with pytest.raises(ItemNotFoundError):
            execute_transaction(tx, state)

    def test_sell_item_not_in_player_inventory_raises(self):
        state = _make_state(gold=100)
        tx = MerchantTransaction(
            type=TransactionType.SELL,
            item_id="nonexistent",
            item_name="Nonexistent Item",
            price=10,
            buyer="Old Marta",
            seller="Thorin",
        )
        with pytest.raises(ItemNotFoundError):
            execute_transaction(tx, state)

    def test_buy_unknown_merchant_raises(self):
        state = _make_state(gold=100)
        tx = MerchantTransaction(
            type=TransactionType.BUY,
            item_id="iron_sword",
            item_name="Iron Sword",
            price=50,
            buyer="Thorin",
            seller="Ghost Merchant",
        )
        with pytest.raises(Exception):
            execute_transaction(tx, state)

    def test_buy_unknown_player_raises(self):
        state = _make_state(gold=100)
        tx = MerchantTransaction(
            type=TransactionType.BUY,
            item_id="iron_sword",
            item_name="Iron Sword",
            price=50,
            buyer="Gandalf",
            seller="Old Marta",
        )
        with pytest.raises(Exception):
            execute_transaction(tx, state)

    def test_gold_unchanged_on_failed_transaction(self):
        """Failed transaction should not modify any gold amounts."""
        state = _make_state(gold=10)
        tx = MerchantTransaction(
            type=TransactionType.BUY,
            item_id="iron_sword",
            item_name="Iron Sword",
            price=50,
            buyer="Thorin",
            seller="Old Marta",
        )
        with pytest.raises(InsufficientGoldError):
            execute_transaction(tx, state)
        assert state.characters[0].inventory.gold == 10
        merchant = state.npc_registry.npcs[0]
        assert merchant.inventory.gold == 200


# ---------------------------------------------------------------------------
# AC8: Shopping with unstructured items
# ---------------------------------------------------------------------------


class TestUnstructuredItemShopping:
    """Shopping works with unstructured string items too."""

    def test_sell_unstructured_item(self):
        """Player can sell an unstructured item (bare string)."""
        state = _make_state(gold=50)
        tx = MerchantTransaction(
            type=TransactionType.SELL,
            item_id="torch",
            item_name="torch",
            price=2,
            buyer="Old Marta",
            seller="Thorin",
        )
        execute_transaction(tx, state)
        assert "torch" not in state.characters[0].inventory
        assert state.characters[0].inventory.gold == 52

    def test_buy_unstructured_from_merchant(self):
        """Buying an unstructured item from merchant."""
        merchant = NPC(
            name="Junk Dealer",
            role="merchant",
            description="Sells junk",
            inventory=Inventory(unstructured=["old rope"], gold=10),
        )
        state = GameState(
            characters=[_make_player(gold=50)],
            npc_registry=__import__(
                "sidequest.game.npc", fromlist=["NPCRegistry"]
            ).NPCRegistry(npcs=[merchant]),
        )
        tx = MerchantTransaction(
            type=TransactionType.BUY,
            item_id="old rope",
            item_name="old rope",
            price=3,
            buyer="Thorin",
            seller="Junk Dealer",
        )
        execute_transaction(tx, state)
        assert "old rope" in state.characters[0].inventory
        assert state.characters[0].inventory.gold == 47

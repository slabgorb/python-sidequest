"""Merchant shopping flow — buy/sell transactions between players and NPC merchants."""

from __future__ import annotations

from enum import Enum
from typing import Any, TYPE_CHECKING

from pydantic import BaseModel, Field

if TYPE_CHECKING:
    from sidequest.game.npc import NPC
    from sidequest.game.state import GameState


class TransactionType(str, Enum):
    BUY = "buy"
    SELL = "sell"


class InsufficientGoldError(Exception):
    """Raised when a buyer doesn't have enough gold."""


class ItemNotFoundError(Exception):
    """Raised when an item is not found in the expected inventory."""


class MerchantTransaction(BaseModel):
    """A buy/sell transaction between a player and an NPC merchant."""

    type: TransactionType
    item_id: str
    item_name: str
    price: int = Field(gt=0)
    buyer: str
    seller: str

    def to_patch(self) -> dict[str, Any]:
        """Convert this transaction to a WorldStatePatch-compatible dict."""
        if self.type == TransactionType.BUY:
            # Player buys: add item to buyer, remove from seller
            return {
                "character_updates": {
                    self.buyer: {
                        "inventory_add": [self.item_name],
                    },
                },
            }
        else:
            # Player sells: remove item from seller (player)
            return {
                "character_updates": {
                    self.seller: {
                        "inventory_remove": [self.item_name],
                    },
                },
            }


def calculate_price(
    base_value: int,
    disposition: int,
    *,
    is_selling: bool = False,
) -> int:
    """Calculate transaction price based on base value and merchant disposition.

    Positive disposition → discount for buying, better price for selling.
    Negative disposition → markup for buying, worse price for selling.
    Selling always yields less than buying (merchant margin).
    """
    # Disposition modifier: each point = 1% change, capped at ±50%
    modifier = max(-0.5, min(0.5, disposition / 100.0))

    if is_selling:
        # Sell price: base * 0.5 (merchant margin), improved by disposition
        price = base_value * (0.5 + modifier * 0.5)
    else:
        # Buy price: base value, reduced by friendly disposition
        price = base_value * (1.0 - modifier)

    return max(1, int(round(price)))


def _find_merchant(state: GameState, name: str) -> NPC:
    """Find an NPC merchant by name in the game state."""
    for npc in state.npc_registry.npcs:
        if npc.name == name:
            return npc
    raise ValueError(f"Merchant '{name}' not found in NPC registry")


def _find_player(state: GameState, name: str):
    """Find a player character by name in the game state."""
    for char in state.characters:
        if char.name == name:
            return char
    raise ValueError(f"Character '{name}' not found")


def execute_transaction(tx: MerchantTransaction, state: GameState) -> None:
    """Execute a buy/sell transaction, modifying inventories and gold."""
    if tx.type == TransactionType.BUY:
        player = _find_player(state, tx.buyer)
        merchant = _find_merchant(state, tx.seller)

        # Validate gold
        if player.inventory.gold < tx.price:
            raise InsufficientGoldError(
                f"{tx.buyer} has {player.inventory.gold} gold but needs {tx.price}"
            )

        # Validate merchant has the item (structured or unstructured)
        structured_item = merchant.inventory.find_by_name(tx.item_name)
        if structured_item is None and tx.item_name not in merchant.inventory.unstructured:
            raise ItemNotFoundError(
                f"'{tx.item_name}' not found in {tx.seller}'s inventory"
            )

        # Execute: transfer gold
        player.inventory.gold -= tx.price
        merchant.inventory.gold += tx.price

        # Transfer item
        if structured_item is not None:
            merchant.inventory.remove_item(tx.item_name)
            player.inventory.add_item(structured_item)
        else:
            merchant.inventory.unstructured.remove(tx.item_name)
            player.inventory.unstructured.append(tx.item_name)

    else:  # SELL
        player = _find_player(state, tx.seller)
        merchant = _find_merchant(state, tx.buyer)

        # Validate player has the item
        structured_item = player.inventory.find_by_name(tx.item_name)
        if structured_item is None and tx.item_name not in player.inventory.unstructured:
            raise ItemNotFoundError(
                f"'{tx.item_name}' not found in {tx.seller}'s inventory"
            )

        # Execute: transfer gold
        player.inventory.gold += tx.price
        merchant.inventory.gold -= tx.price

        # Transfer item
        if structured_item is not None:
            player.inventory.remove_item(tx.item_name)
            merchant.inventory.add_item(structured_item)
        else:
            player.inventory.unstructured.remove(tx.item_name)
            merchant.inventory.unstructured.append(tx.item_name)


def format_merchant_context(merchant: NPC) -> str:
    """Format a merchant's wares for the NPC agent prompt context."""
    if not merchant.inventory.items and not merchant.inventory.unstructured and merchant.inventory.gold == 0:
        return "Merchant has nothing for sale."

    lines = [f"## {merchant.name}'s Wares"]

    for item in merchant.inventory.items:
        lines.append(f"- {item.name} ({item.category.value}) — {item.value} gold")

    if merchant.inventory.unstructured:
        for name in merchant.inventory.unstructured:
            lines.append(f"- {name}")

    lines.append(f"\nMerchant's gold: {merchant.inventory.gold}")

    return "\n".join(lines)

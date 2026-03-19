"""Discord /shop command — merchant shopping with interactive embeds and buttons."""

from __future__ import annotations

import logging

import nextcord

from sidequest.game.inventory_rules import CarryLimitExceededError, InventoryRules
from sidequest.game.shopping import (
    InsufficientGoldError,
    ItemNotFoundError,
    MerchantTransaction,
    TransactionType,
    calculate_price,
    execute_transaction,
)
from sidequest.game.state import GameState

logger = logging.getLogger(__name__)

# Default value for unstructured items that have no base value
_UNSTRUCTURED_DEFAULT_VALUE = 10


def _find_merchant(state: GameState, name: str):
    """Find an NPC merchant by name in the game state."""
    for npc in state.npc_registry.npcs:
        if npc.name == name:
            return npc
    return None


def _find_player_by_discord_name(state: GameState, player_name: str):
    """Find a player character by Discord username."""
    for char in state.characters:
        if char.player_name == player_name:
            return char
    return None


def _build_merchant_embed(
    merchant,
    player,
    disposition: int,
) -> nextcord.Embed:
    """Build the merchant shop embed with items, prices, and player gold."""
    embed = nextcord.Embed(
        title=f"{merchant.name}'s Shop",
        color=0xD4A017,
    )

    if not merchant.inventory.items and not merchant.inventory.unstructured:
        embed.description = "This merchant has nothing for sale."
        embed.set_footer(text=f"Your gold: {player.inventory.gold}")
        return embed

    lines = []
    for item in merchant.inventory.items:
        price = calculate_price(item.value, disposition)
        lines.append(f"{item.name} — {price} gold")

    for name in merchant.inventory.unstructured:
        price = calculate_price(_UNSTRUCTURED_DEFAULT_VALUE, disposition)
        lines.append(f"{name} — {price} gold")

    embed.add_field(
        name="Wares",
        value="\n".join(lines),
        inline=False,
    )

    embed.set_footer(text=f"Your gold: {player.inventory.gold}")
    return embed


async def shop_command(
    interaction,
    *,
    state: GameState | None,
    merchant_name: str,
) -> None:
    """Display the merchant shop as an ephemeral embed with buy/sell buttons."""
    if state is None:
        await interaction.response.send_message(
            "No active game session. Use /start to begin.",
            ephemeral=True,
        )
        return

    player_name = interaction.user.name
    player = _find_player_by_discord_name(state, player_name)
    if player is None:
        await interaction.response.send_message(
            "You don't have an active character in this session.",
            ephemeral=True,
        )
        return

    merchant = _find_merchant(state, merchant_name)
    if merchant is None:
        await interaction.response.send_message(
            f"Merchant not found: '{merchant_name}'",
            ephemeral=True,
        )
        return

    if not merchant.inventory.items and not merchant.inventory.unstructured:
        await interaction.response.send_message(
            f"{merchant.name} has nothing for sale.",
            ephemeral=True,
        )
        return

    embed = _build_merchant_embed(merchant, player, merchant.disposition)
    view = nextcord.ui.View(timeout=120)

    for idx, item in enumerate(merchant.inventory.items):
        price = calculate_price(item.value, merchant.disposition)
        button = nextcord.ui.Button(
            label=f"Buy {item.name} ({price}g)",
            custom_id=f"shop_buy:{idx}",
            style=nextcord.ButtonStyle.primary,
        )
        view.add_item(button)

    await interaction.response.send_message(
        embed=embed,
        view=view,
        ephemeral=True,
    )


async def handle_buy(
    interaction,
    *,
    state: GameState,
    merchant_name: str,
    item_name: str,
) -> None:
    """Handle a buy button interaction."""
    player_name = interaction.user.name
    player = _find_player_by_discord_name(state, player_name)
    merchant = _find_merchant(state, merchant_name)

    if player is None or merchant is None:
        await interaction.response.send_message(
            "Could not find your character or the merchant.",
            ephemeral=True,
        )
        return

    # Find the item and calculate price
    structured_item = merchant.inventory.find_by_name(item_name)
    if structured_item is not None:
        price = calculate_price(structured_item.value, merchant.disposition)
    elif item_name in merchant.inventory.unstructured:
        price = calculate_price(_UNSTRUCTURED_DEFAULT_VALUE, merchant.disposition)
    else:
        await interaction.response.send_message(
            f"Item not found: '{item_name}'",
            ephemeral=True,
        )
        return

    # Check gold
    if player.inventory.gold < price:
        await interaction.response.send_message(
            f"Not enough gold! {item_name} costs {price} gold, "
            f"but you only have {player.inventory.gold}.",
            ephemeral=True,
        )
        return

    # Check carry limit (only for structured items when player is under limit)
    philosophy = state.inventory_philosophy
    if (
        structured_item is not None
        and philosophy.carry_limit is not None
    ):
        current_weight = player.inventory.total_weight()
        if current_weight <= philosophy.carry_limit:
            rules = InventoryRules(philosophy)
            try:
                rules.validate_add(player.inventory, structured_item)
            except CarryLimitExceededError:
                remaining = philosophy.carry_limit - current_weight
                await interaction.response.send_message(
                    f"\u26a0\ufe0f **Too heavy!** You're carrying "
                    f"{current_weight:g} kg out of your "
                    f"{philosophy.carry_limit} kg limit. "
                    f"The {item_name} weighs {structured_item.weight:g} kg, "
                    f"but you only have {remaining:g} kg of capacity remaining. "
                    f"Try selling or dropping items to lighten your load.",
                    ephemeral=True,
                )
                return

    tx = MerchantTransaction(
        type=TransactionType.BUY,
        item_id=item_name,
        item_name=item_name,
        price=price,
        buyer=player.name,
        seller=merchant.name,
    )

    try:
        execute_transaction(tx, state)
    except InsufficientGoldError:
        await interaction.response.send_message(
            f"Not enough gold for {item_name}.",
            ephemeral=True,
        )
        return
    except ItemNotFoundError:
        await interaction.response.send_message(
            f"Item not found: '{item_name}'",
            ephemeral=True,
        )
        return

    await interaction.response.send_message(
        f"Purchased **{item_name}** for {price} gold. "
        f"Remaining gold: {player.inventory.gold}",
        ephemeral=True,
    )


async def handle_sell(
    interaction,
    *,
    state: GameState,
    merchant_name: str,
    item_name: str,
) -> None:
    """Handle a sell button interaction."""
    player_name = interaction.user.name
    player = _find_player_by_discord_name(state, player_name)
    merchant = _find_merchant(state, merchant_name)

    if player is None or merchant is None:
        await interaction.response.send_message(
            "Could not find your character or the merchant.",
            ephemeral=True,
        )
        return

    # Find the item in player inventory
    structured_item = player.inventory.find_by_name(item_name)
    if structured_item is not None:
        price = calculate_price(
            structured_item.value, merchant.disposition, is_selling=True
        )
    elif item_name in player.inventory.unstructured:
        price = calculate_price(
            _UNSTRUCTURED_DEFAULT_VALUE, merchant.disposition, is_selling=True
        )
    else:
        await interaction.response.send_message(
            f"Item not found in your inventory: '{item_name}'",
            ephemeral=True,
        )
        return

    tx = MerchantTransaction(
        type=TransactionType.SELL,
        item_id=item_name,
        item_name=item_name,
        price=price,
        buyer=merchant.name,
        seller=player.name,
    )

    try:
        execute_transaction(tx, state)
    except ItemNotFoundError:
        await interaction.response.send_message(
            f"Item not found: '{item_name}'",
            ephemeral=True,
        )
        return

    await interaction.response.send_message(
        f"Sold **{item_name}** for {price} gold. "
        f"New balance: {player.inventory.gold}",
        ephemeral=True,
    )

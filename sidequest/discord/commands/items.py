"""Discord /equip, /use, /drop commands — item management slash commands."""

from __future__ import annotations

import logging

from sidequest.game.item import ItemCategory
from sidequest.game.state import GameState

logger = logging.getLogger(__name__)

_EQUIPPABLE = {ItemCategory.WEAPON, ItemCategory.ARMOR}
_USABLE = {ItemCategory.CONSUMABLE, ItemCategory.TOOL}


def _find_player(state: GameState, player_name: str):
    """Find a player character by Discord username."""
    for char in state.characters:
        if char.player_name == player_name:
            return char
    return None


async def equip_command(
    interaction,
    *,
    state: GameState | None,
    item_name: str,
) -> None:
    """Handle /equip — equip a weapon or armor item."""
    if state is None:
        await interaction.response.send_message(
            "No active game session. Use /start to begin.",
            ephemeral=True,
        )
        return

    player = _find_player(state, interaction.user.name)
    if player is None:
        await interaction.response.send_message(
            "You don't have an active character in this session.",
            ephemeral=True,
        )
        return

    item = player.inventory.find_by_name(item_name)
    if item is None:
        await interaction.response.send_message(
            f"Item not found in your inventory: '{item_name}'",
            ephemeral=True,
        )
        return

    if item.category not in _EQUIPPABLE:
        await interaction.response.send_message(
            f"You can't equip **{item_name}** — only weapons and armor can be equipped.",
            ephemeral=True,
        )
        return

    logger.debug("Player %s equipped %s", getattr(interaction.user, "name", "?"), item_name)
    await interaction.response.send_message(
        f"Equipped **{item_name}**.",
        ephemeral=True,
    )


async def use_command(
    interaction,
    *,
    state: GameState | None,
    item_name: str,
) -> None:
    """Handle /use — use or consume an item."""
    if state is None:
        await interaction.response.send_message(
            "No active game session. Use /start to begin.",
            ephemeral=True,
        )
        return

    player = _find_player(state, interaction.user.name)
    if player is None:
        await interaction.response.send_message(
            "You don't have an active character in this session.",
            ephemeral=True,
        )
        return

    item = player.inventory.find_by_name(item_name)
    if item is None:
        await interaction.response.send_message(
            f"Item not found in your inventory: '{item_name}'",
            ephemeral=True,
        )
        return

    if item.category not in _USABLE:
        await interaction.response.send_message(
            f"You cannot use **{item_name}** — try /equip for weapons and armor.",
            ephemeral=True,
        )
        return

    if item.category == ItemCategory.CONSUMABLE:
        player.inventory.remove_item(item_name)
        logger.debug("Player %s consumed %s", getattr(interaction.user, "name", "?"), item_name)
        await interaction.response.send_message(
            f"Used **{item_name}**. It has been consumed.",
            ephemeral=True,
        )
    else:
        logger.debug("Player %s used %s", getattr(interaction.user, "name", "?"), item_name)
        await interaction.response.send_message(
            f"Used **{item_name}**.",
            ephemeral=True,
        )


async def drop_command(
    interaction,
    *,
    state: GameState | None,
    item_name: str,
) -> None:
    """Handle /drop — drop an item from inventory."""
    if state is None:
        await interaction.response.send_message(
            "No active game session. Use /start to begin.",
            ephemeral=True,
        )
        return

    player = _find_player(state, interaction.user.name)
    if player is None:
        await interaction.response.send_message(
            "You don't have an active character in this session.",
            ephemeral=True,
        )
        return

    # Try structured items first
    removed = player.inventory.remove_item(item_name)
    if removed is not None:
        logger.debug("Player %s dropped %s", getattr(interaction.user, "name", "?"), item_name)
        await interaction.response.send_message(
            f"Dropped **{item_name}**.",
            ephemeral=True,
        )
        return

    # Try unstructured items
    if item_name in player.inventory.unstructured:
        player.inventory.unstructured.remove(item_name)
        logger.debug("Player %s dropped %s", getattr(interaction.user, "name", "?"), item_name)
        await interaction.response.send_message(
            f"Dropped **{item_name}**.",
            ephemeral=True,
        )
        return

    await interaction.response.send_message(
        f"Item not found in your inventory: '{item_name}'",
        ephemeral=True,
    )

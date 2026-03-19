"""Discord /inventory command — show character items, equipment, and currency."""

from __future__ import annotations

import logging

import nextcord

from sidequest.game.item import ItemCategory
from sidequest.game.state import GameState

logger = logging.getLogger(__name__)


async def inventory_command(
    interaction,
    *,
    state: GameState | None,
) -> None:
    """Display the requesting player's inventory as an ephemeral embed."""
    logger.debug(
        "inventory command invoked by %s",
        getattr(interaction.user, "name", "?"),
    )

    if state is None:
        await interaction.response.send_message(
            "No active game session. Use /start to begin.",
            ephemeral=True,
        )
        return

    # Find the character matching the Discord user's name
    player_name = interaction.user.name
    character = None
    for char in state.characters:
        if char.player_name == player_name:
            character = char
            break

    if character is None:
        await interaction.response.send_message(
            "You don't have an active character in this session.",
            ephemeral=True,
        )
        return

    inv = character.inventory

    embed = nextcord.Embed(
        title=f"{character.name}'s Inventory",
        color=0x3498DB,
    )

    # Equipment section — weapons and armor
    weapons = inv.items_by_category(ItemCategory.WEAPON)
    armor = inv.items_by_category(ItemCategory.ARMOR)
    if weapons or armor:
        equip_lines = []
        for item in weapons:
            equip_lines.append(f"Weapon: {item.name}")
        for item in armor:
            equip_lines.append(f"Armor: {item.name}")
        embed.add_field(
            name="Equipment",
            value="\n".join(equip_lines),
            inline=False,
        )

    # Items section — non-equipment structured items
    other_items = [
        item
        for item in inv.items
        if item.category not in (ItemCategory.WEAPON, ItemCategory.ARMOR)
    ]
    if other_items:
        item_lines = [item.name for item in other_items]
        embed.add_field(
            name="Items",
            value="\n".join(item_lines),
            inline=False,
        )

    # Unstructured items
    if inv.unstructured:
        embed.add_field(
            name="Other",
            value="\n".join(inv.unstructured),
            inline=False,
        )

    # Carry Weight (before currency)
    carry_limit = state.inventory_philosophy.carry_limit if state else None
    if carry_limit is not None:
        current_weight = inv.total_weight()
        embed.add_field(
            name="Carry Weight",
            value=f"{current_weight:g} / {carry_limit} kg",
            inline=False,
        )
        # Warning when approaching limit (>80% but not already over)
        if current_weight > 0 and current_weight <= carry_limit:
            percentage = int(current_weight / carry_limit * 100)
            if percentage > 80:
                embed.add_field(
                    name="\u26a0\ufe0f Encumbered",
                    value=(
                        f"\u26a0\ufe0f You're carrying {percentage}% of your "
                        f"maximum. Consider dropping items."
                    ),
                    inline=False,
                )

    # Currency
    if inv.gold > 0:
        embed.add_field(
            name="Currency",
            value=f"{inv.gold} gold",
            inline=False,
        )

    # If inventory is completely empty, note it
    if not inv.items and not inv.unstructured and inv.gold == 0:
        embed.description = "Your pack is empty."

    await interaction.response.send_message(
        f"{character.name}'s Inventory", embed=embed, ephemeral=True
    )

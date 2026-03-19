"""Discord /character command — show character sheet as a rich embed."""

from __future__ import annotations

import logging

import nextcord

from sidequest.game.item import ItemCategory
from sidequest.game.state import GameState

logger = logging.getLogger(__name__)


async def character_command(
    interaction,
    *,
    state: GameState | None,
) -> None:
    """Display the requesting player's character sheet as an ephemeral embed."""
    if state is None:
        await interaction.response.send_message(
            "No active game session. Use /start to begin.",
            ephemeral=True,
        )
        return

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

    embed = nextcord.Embed(
        title=f"{character.name}",
        description=f"Level {character.level} {character.race} {character.char_class}",
        color=0x3498DB,
    )

    # HP field
    embed.add_field(
        name="HP",
        value=f"{character.hp}/{character.max_hp}",
        inline=True,
    )

    # AC field
    embed.add_field(
        name="AC",
        value=str(character.ac),
        inline=True,
    )

    # Equipment section — weapons and armor
    inv = character.inventory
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

    # Statuses/abilities
    if character.statuses:
        embed.add_field(
            name="Abilities",
            value=", ".join(character.statuses),
            inline=False,
        )

    await interaction.response.send_message(
        f"{character.name}'s Character Sheet", embed=embed, ephemeral=True
    )

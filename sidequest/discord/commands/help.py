"""Discord /help command — lists commands, tips, and session info."""

from __future__ import annotations

import nextcord

HELP_COLOR = 0x9B59B6

COMMANDS_TEXT = (
    "**/start** — Load a saved game session\n"
    "**/save** — Save the current game\n"
    "**/map** — Show current area map\n"
    "**/turn** — Submit your action for the current turn\n"
    "**/help** — Show this help message"
)

TIPS_TEXT = (
    "Type your action in a DM to submit your turn. "
    "All players submit simultaneously — once everyone has acted, "
    "the Narrator resolves the turn and delivers the story."
)


async def help_command(
    interaction,
    *,
    session_active: bool = False,
    player_count: int = 0,
    turn_number: int = 0,
    location: str | None = None,
) -> None:
    """Send a help embed with commands, tips, and optional session info."""
    embed = nextcord.Embed(
        title="Sidequest Help",
        color=HELP_COLOR,
    )
    embed.add_field(name="Commands", value=COMMANDS_TEXT, inline=False)
    embed.add_field(name="How to Play", value=TIPS_TEXT, inline=False)

    if session_active:
        session_parts = [
            f"Players: {player_count}",
            f"Turn: {turn_number}",
        ]
        if location:
            session_parts.append(f"Location: {location}")
        embed.add_field(
            name="Current Session",
            value="\n".join(session_parts),
            inline=False,
        )
    else:
        embed.set_footer(text="Use /start to begin a new adventure!")

    await interaction.response.send_message(embed=embed)

"""Discord /stats command — display session statistics."""

from __future__ import annotations

from typing import TYPE_CHECKING

import nextcord

if TYPE_CHECKING:
    from sidequest.game.character import Character

STATS_COLOR = 0x3498DB


async def stats_command(
    interaction,
    *,
    stats=None,
    players: dict[str, Character] | None = None,
) -> None:
    """Send a stats embed with session metrics, per-player stats, and highlights."""
    if stats is None:
        await interaction.response.send_message(
            "No active session. Use /start to begin a game."
        )
        return

    summary = stats.get_session_summary()
    highlights = stats.get_highlights()

    embed = nextcord.Embed(
        title="Session Stats",
        color=STATS_COLOR,
    )
    embed.add_field(
        name="Session",
        value=(
            f"Turns: {summary['turn_count']}\n"
            f"Total actions: {summary['total_actions']}\n"
            f"Players: {summary['player_count']}"
        ),
        inline=False,
    )

    if highlights:
        parts = []
        most_active = highlights.get("most_active", {})
        if most_active:
            pid = most_active["player_id"]
            name = _resolve_name(pid, players)
            parts.append(f"Most active: {name} ({most_active['action_count']} actions)")
        longest = highlights.get("longest_action", {})
        if longest and longest.get("action"):
            pid = longest["player_id"]
            name = _resolve_name(pid, players)
            parts.append(f"Longest action: {name}")
        embed.add_field(
            name="Highlights",
            value="\n".join(parts) if parts else "No highlights yet",
            inline=False,
        )

    await interaction.response.send_message(embed=embed)


def _resolve_name(player_id: str, players: dict | None) -> str:
    """Resolve a player ID to a character name if possible."""
    if players and player_id in players:
        return players[player_id].name
    return player_id

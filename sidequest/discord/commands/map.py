"""Discord /map command — display current area and player positions."""

import logging

from sidequest.game.state import GameState

logger = logging.getLogger(__name__)


async def map_command(interaction, *, state: GameState | None) -> None:
    """Display the current area map with player positions."""
    logger.debug("map command invoked by %s", getattr(interaction.user, "name", "?"))

    if state is None:
        await interaction.response.send_message(
            "No active game session. Use /start to begin."
        )
        return

    lines = [f"Current Location: {state.location}"]

    if state.characters:
        lines.append("\nAdventurers present:")
        for char in state.characters:
            lines.append(f"  - {char.name}")

    discovered = [n for n in state.notes if n.lower().startswith("discovered:")]
    if discovered:
        lines.append("\nDiscovered locations:")
        for note in discovered:
            lines.append(f"  {note}")

    map_text = "\n".join(lines)
    await interaction.response.send_message(f"```\n{map_text}\n```")

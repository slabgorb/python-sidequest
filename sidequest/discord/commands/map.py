"""Discord /map command — display current area and player positions."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from sidequest.game.state import GameState
from sidequest.renderer.models import RenderTier, StageCue

if TYPE_CHECKING:
    from sidequest.renderer.queue import RenderQueue

logger = logging.getLogger(__name__)


async def map_command(
    interaction,
    *,
    state: GameState | None,
    render_queue: RenderQueue | None = None,
) -> None:
    """Display the current area map with player positions."""
    logger.debug("map command invoked by %s", getattr(interaction.user, "name", "?"))

    if state is None:
        await interaction.response.send_message(
            "No active game session. Use /start to begin."
        )
        return

    if render_queue is not None:
        cue = StageCue(
            tier=RenderTier.CARTOGRAPHY,
            subject=f"Map of {state.location}",
            location=state.location,
            metadata={
                "source": "map_command",
                "requester": interaction.user.id,
            },
        )
        await render_queue.submit(cue)
        await interaction.response.send_message(
            f"Generating map of {state.location}..."
        )
        return

    # Text fallback when no renderer is available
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

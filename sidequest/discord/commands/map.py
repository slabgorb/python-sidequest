"""Discord /map command — display current area and player positions."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from sidequest.game.state import GameState
from sidequest.genre.models import CartographyConfig
from sidequest.renderer.models import RenderTier, StageCue

if TYPE_CHECKING:
    from sidequest.renderer.queue import RenderQueue

logger = logging.getLogger(__name__)


def _build_region_table(
    state: GameState,
    cartography: CartographyConfig,
) -> str:
    """Build a text table of discovered regions and routes."""
    lines: list[str] = []

    # Region table
    lines.append("**Regions**")
    for region_id, region in cartography.regions.items():
        if region_id in state.discovered_regions:
            marker = "\u2605" if region_id == state.current_region else " "
            lines.append(f"  {marker} {region.name} — {region.description}")
        elif region_id in [
            adj
            for r in cartography.regions.values()
            if r.name in [
                cartography.regions[rid].name
                for rid in state.discovered_regions
                if rid in cartography.regions
            ]
            for adj in (r.adjacent or [])
        ]:
            # Adjacent to a discovered region — show as undiscovered
            lines.append(f"    ??? (undiscovered)")
        # Completely unknown regions are hidden

    # Route table
    lines.append("")
    lines.append("**Routes**")
    for route in cartography.routes:
        if route.name in state.discovered_routes:
            from_name = cartography.regions.get(route.from_id)
            to_name = cartography.regions.get(route.to_id)
            from_label = from_name.name if from_name else route.from_id
            to_label = to_name.name if to_name else route.to_id
            distance = route.distance if route.distance else "unknown"
            danger = route.danger if route.danger else "unknown"
            lines.append(
                f"  {route.name}: {from_label} → {to_label} "
                f"(distance: {distance}, danger: {danger})"
            )

    return "\n".join(lines)


async def map_command(
    interaction,
    *,
    state: GameState | None = None,
    cartography: CartographyConfig | None = None,
    render_queue: "RenderQueue | None" = None,
) -> None:
    """Display the current area map with player positions."""
    logger.debug("map command invoked by %s", getattr(interaction.user, "name", "?"))

    if state is None:
        await interaction.response.send_message(
            "No active game session. Use /start to begin."
        )
        return

    # Cartography-aware table output
    if cartography is not None and state.current_region:
        table_text = _build_region_table(state, cartography)
        await interaction.response.send_message(table_text)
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

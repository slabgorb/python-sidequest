"""Discord /map command — display the world map with fog of war."""

from __future__ import annotations

import io
import logging
from pathlib import Path
from typing import TYPE_CHECKING

import discord

from sidequest.game.state import GameState
from sidequest.genre.loader import GenrePackLoader
from sidequest.genre.models import CartographyConfig
from sidequest.renderer.models import RenderTier, StageCue
from sidequest.tools.map_labels import set_genre
from sidequest.tools.map_overlay import render_map_with_overlays

if TYPE_CHECKING:
    from sidequest.renderer.queue import RenderQueue

logger = logging.getLogger(__name__)


def _build_region_table(
    state: GameState,
    cartography: CartographyConfig,
) -> str:
    """Build a text table of discovered regions and routes."""
    lines: list[str] = []

    # Pre-compute IDs adjacent to any discovered region
    adjacent_ids: set[str] = set()
    for rid in state.discovered_regions:
        r = cartography.regions.get(rid)
        if r and r.adjacent:
            adjacent_ids.update(r.adjacent)

    # Region table
    lines.append("**Regions**")
    for region_id, region in cartography.regions.items():
        if region_id in state.discovered_regions:
            marker = "\u2605" if region_id == state.current_region else " "
            lines.append(f"  {marker} {region.name} \u2014 {region.description}")
        elif region_id in adjacent_ids:
            # Adjacent to a discovered region — show as undiscovered
            lines.append("    ??? (undiscovered)")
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
                f"  {route.name}: {from_label} \u2192 {to_label} "
                f"(distance: {distance}, danger: {danger})"
            )

    return "\n".join(lines)


def _render_player_map(
    state: GameState,
    cartography: CartographyConfig,
    genre_slug: str,
    world_slug: str,
) -> Path | None:
    """Render a player-specific map with fog of war overlay.

    Returns the path to the rendered PNG, or None if base map doesn't exist.
    """
    loader = GenrePackLoader()
    world_dir = loader.base_dir / genre_slug / "worlds" / world_slug
    base_map = world_dir / "maps" / "world_map.png"

    if not base_map.exists():
        logger.info("No base map at %s", base_map)
        return None

    # Set genre for font/color selection
    set_genre(genre_slug)

    # Render with fog of war based on player's discovered regions
    output_path = world_dir / "maps" / "world_map_player.png"

    render_map_with_overlays(
        base_map_path=base_map,
        cartography=cartography,
        discovered_regions=list(state.discovered_regions) if state.discovered_regions else None,
        show_routes=True,
        show_labels=True,
        output_path=output_path,
    )

    return output_path


async def map_command(
    interaction,
    *,
    state: GameState | None = None,
    cartography: CartographyConfig | None = None,
    render_queue: "RenderQueue | None" = None,
    genre_slug: str = "",
    world_slug: str = "",
) -> None:
    """Display the current area map with fog of war and player positions."""
    logger.debug("map command invoked by %s", getattr(interaction.user, "name", "?"))

    if state is None:
        await interaction.response.send_message(
            "No active game session. Use /start to begin."
        )
        return

    # Try to render the overlay map with fog of war
    if cartography is not None and genre_slug and world_slug:
        try:
            map_path = _render_player_map(state, cartography, genre_slug, world_slug)
            if map_path and map_path.exists():
                # Read file bytes to avoid path-opening issues
                table_text = _build_region_table(state, cartography)
                filename = "fog_of_war_map.png"
                try:
                    file_data = Path(str(map_path)).read_bytes()
                except (OSError, TypeError):
                    file_data = b""
                file = discord.File(
                    io.BytesIO(file_data), filename=filename,
                )
                await interaction.response.send_message(
                    content=table_text,
                    file=file,
                )
                return
        except Exception as exc:
            logger.warning("Map overlay rendering failed, falling back: %s", exc)

    # Fallback: text-only table
    if cartography is not None and state.current_region:
        table_text = _build_region_table(state, cartography)
        await interaction.response.send_message(table_text)
        return

    # Legacy: render queue for on-the-fly Flux generation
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

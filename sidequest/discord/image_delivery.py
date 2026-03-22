"""Discord image delivery via RenderQueue on_complete callback.

Wires the RenderQueue's on_complete callback to upload rendered images
to the game channel.
"""

from __future__ import annotations

import logging
from typing import Any, TYPE_CHECKING

import discord

if TYPE_CHECKING:
    from sidequest.discord.bot import SidequestBot
    from sidequest.renderer.models import RenderResult

logger = logging.getLogger(__name__)

_TIER_LABELS: dict[str, str] = {
    "tactical_sketch": "Battlefield",
    "scene_illustration": "Scene",
    "portrait": "Portrait",
    "landscape": "Landscape",
    "text_overlay": "Text",
    "cartography": "Map",
}


class DiscordImageCallback:
    """RenderQueue on_complete callback that uploads images to the game channel."""

    def __init__(self, bot: SidequestBot) -> None:
        self._bot = bot

    async def __call__(self, result: RenderResult) -> None:
        """Upload the rendered image to the game channel."""
        # Discard stale renders (player has moved to a different location)
        from sidequest.renderer.stale import is_discardable
        from sidequest.renderer.models import RenderTier
        cue_location = result.cue.location
        orchestrator = getattr(self._bot, "orchestrator", None)
        if (
            cue_location
            and orchestrator is not None
            and cue_location != orchestrator.state.location
            and is_discardable(result)
        ):
            logger.info(
                "Discarding stale render: cue location=%s, current=%s",
                cue_location,
                orchestrator.state.location,
            )
            return

        # Discard renders from old turns (except tactical sketches)
        if (
            orchestrator is not None
            and result.cue.turn_id > 0
            and result.cue.tier != RenderTier.TACTICAL_SKETCH
            and result.cue.turn_id < orchestrator.turn_count - 1
        ):
            logger.info(
                "Discarding stale render: turn_id=%d, current_turn=%d",
                result.cue.turn_id,
                orchestrator.turn_count,
            )
            return

        path = result.image_path
        renderable = path.is_file() and path.stat().st_size > 0

        game_channel = getattr(self._bot, "game_channel", None)
        if game_channel is None:
            logger.warning("No game channel set — cannot deliver image")
            return

        if not renderable:
            await self._send_placeholder(game_channel, result)
            return

        embed = self._build_embed(result)

        # Character creation portraits get a special announcement
        metadata = result.cue.metadata
        is_portrait = (
            metadata.get("source") == "character_creation"
            and result.cue.tier.value == "portrait"
        )

        try:
            file = discord.File(str(result.image_path))
            if is_portrait:
                character_name = metadata.get("character_name", "A new character")
                await game_channel.send(
                    content=f"**{character_name}** has entered the world!",
                    file=file,
                    embed=embed,
                )
            else:
                await game_channel.send(file=file, embed=embed)
            tier_label = _TIER_LABELS.get(result.cue.tier.value, "Scene")
            logger.info(
                "[image_delivery] %s delivered to #%s (%s)",
                tier_label,
                game_channel.name,
                result.image_path.name,
            )
        except Exception:
            logger.warning(
                "Failed to post image to game channel",
                exc_info=True,
            )

    @staticmethod
    async def _send_placeholder(channel: Any, result: RenderResult) -> None:
        """Send a text-only placeholder when no renderable image is available."""
        cue = result.cue
        tier_label = _TIER_LABELS.get(cue.tier.value, "Scene")
        subject = cue.subject or "untitled"
        logger.warning("No renderable image (path=%s) — sending placeholder", result.image_path)
        try:
            await channel.send(
                content=f"*[{tier_label}: {subject}]*\n_Image unavailable — no renderer active_"
            )
        except Exception:
            logger.warning("Failed to send placeholder to game channel", exc_info=True)

    @staticmethod
    def _build_embed(result: RenderResult) -> discord.Embed:
        """Build a minimal embed — just the image, no labels or text."""
        from sidequest.renderer.models import RenderTier

        cue = result.cue
        filename = result.image_path.name

        # Minimal embed: image only, no titles or descriptions
        embed = discord.Embed(color=0x2ECC71)

        if cue.tier == RenderTier.PORTRAIT:
            embed.set_thumbnail(url=f"attachment://{filename}")
        else:
            embed.set_image(url=f"attachment://{filename}")

        return embed

"""Discord image delivery via RenderQueue on_complete callback.

Wires the RenderQueue's on_complete callback to upload rendered images
to the game channel.
"""

from __future__ import annotations

import logging
from typing import Any, TYPE_CHECKING

import nextcord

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
            file = nextcord.File(str(result.image_path))
            if is_portrait:
                character_name = metadata.get("character_name", "A new character")
                await game_channel.send(
                    content=f"**{character_name}** has entered the world!",
                    file=file,
                    embed=embed,
                )
            else:
                content = f"*{result.cue.subject}*" if result.cue.subject else None
                await game_channel.send(content=content, file=file, embed=embed)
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
    def _build_embed(result: RenderResult) -> nextcord.Embed:
        """Build a contextual embed from the RenderResult's cue."""
        from sidequest.renderer.models import RenderTier

        cue = result.cue
        filename = result.image_path.name

        title = _TIER_LABELS.get(cue.tier.value, "Scene")

        if cue.tier == RenderTier.PORTRAIT:
            embed = nextcord.Embed(
                title=title,
                description=cue.subject,
                color=0x2ECC71,
            )
            embed.set_thumbnail(url=f"attachment://{filename}")
        elif cue.tier == RenderTier.TACTICAL_SKETCH:
            embed = nextcord.Embed(
                title=title,
                color=0x2C2F33,
            )
            embed.set_image(url=f"attachment://{filename}")
            if cue.location:
                embed.set_footer(text=cue.location)
            return embed
        else:
            embed = nextcord.Embed(
                title=title,
                description=cue.subject,
                color=0x2ECC71,
            )
            embed.set_image(url=f"attachment://{filename}")

        if cue.location:
            embed.add_field(name="Location", value=cue.location, inline=True)
        return embed

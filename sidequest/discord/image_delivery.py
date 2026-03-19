"""Discord image delivery via RenderQueue on_complete callback.

Wires the RenderQueue's on_complete callback to upload rendered images
to the game channel.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

import nextcord

if TYPE_CHECKING:
    from sidequest.discord.bot import SidequestBot
    from sidequest.renderer.models import RenderResult

logger = logging.getLogger(__name__)


class DiscordImageCallback:
    """RenderQueue on_complete callback that uploads images to the game channel."""

    def __init__(self, bot: SidequestBot) -> None:
        self._bot = bot

    async def __call__(self, result: RenderResult) -> None:
        """Upload the rendered image to the game channel."""
        if not result.image_path.exists():
            logger.warning(
                "Image file does not exist: %s", result.image_path
            )
            return

        game_channel = getattr(self._bot, "game_channel", None)
        if game_channel is None:
            logger.warning("No game channel set — cannot deliver image")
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
                await game_channel.send(file=file, embed=embed)
        except Exception:
            logger.warning(
                "Failed to post image to game channel",
                exc_info=True,
            )

    async def _post_portrait_to_game_channel(self, result: RenderResult) -> None:
        """Post a character portrait announcement to the game channel."""
        game_channel = getattr(self._bot, "game_channel", None)
        if game_channel is None:
            return
        metadata = result.cue.metadata
        character_name = metadata.get("character_name", "A new character")
        try:
            file = nextcord.File(str(result.image_path))
            await game_channel.send(
                content=f"**{character_name}** has entered the world!",
                file=file,
            )
        except Exception:
            logger.warning(
                "Failed to post portrait to game channel",
                exc_info=True,
            )

    @staticmethod
    def _build_embed(result: RenderResult) -> nextcord.Embed:
        """Build a contextual embed from the RenderResult's cue."""
        from sidequest.renderer.models import RenderTier

        cue = result.cue
        filename = result.image_path.name

        if cue.tier == RenderTier.PORTRAIT:
            embed = nextcord.Embed(
                title=cue.subject,
                description=cue.subject,
                color=0x2ECC71,
            )
            embed.set_thumbnail(url=f"attachment://{filename}")
        else:
            embed = nextcord.Embed(
                description=cue.subject,
                color=0x2ECC71,
            )
            embed.set_image(url=f"attachment://{filename}")

        if cue.location:
            embed.add_field(name="Location", value=cue.location, inline=True)
        return embed

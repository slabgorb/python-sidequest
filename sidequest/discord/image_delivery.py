"""Discord image delivery via RenderQueue on_complete callback.

Wires the RenderQueue's on_complete callback to upload rendered images
to each active player's Discord DM.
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
    """RenderQueue on_complete callback that uploads images to player DMs."""

    def __init__(self, bot: SidequestBot) -> None:
        self._bot = bot

    async def __call__(self, result: RenderResult) -> None:
        """Upload the rendered image to each active player's DM."""
        if not result.image_path.exists():
            logger.warning(
                "Image file does not exist: %s", result.image_path
            )
            return

        embed = self._build_embed(result)

        for player_id in list(self._bot.players):
            try:
                user = self._bot.get_user(player_id)
                if user is None:
                    logger.warning(
                        "Could not find user for player %s", player_id
                    )
                    continue
                dm_channel = await user.create_dm()
                file = nextcord.File(str(result.image_path))
                await dm_channel.send(file=file, embed=embed)
            except Exception:
                logger.warning(
                    "Failed to deliver image to player %s",
                    player_id,
                    exc_info=True,
                )

    @staticmethod
    def _build_embed(result: RenderResult) -> nextcord.Embed:
        """Build a contextual embed from the RenderResult's cue."""
        cue = result.cue
        embed = nextcord.Embed(
            description=cue.subject,
            color=0x2ECC71,
        )
        if cue.location:
            embed.add_field(name="Location", value=cue.location, inline=True)
        return embed

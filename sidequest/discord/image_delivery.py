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
                await dm_channel.send(file=file)
            except Exception:
                logger.warning(
                    "Failed to deliver image to player %s",
                    player_id,
                    exc_info=True,
                )

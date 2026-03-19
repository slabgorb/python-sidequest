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
        recipients = self._get_recipients(result)

        if recipients:
            for player_id in recipients:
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
        else:
            # Single-player channel mode: post to game channel
            logger.warning("No recipients for image delivery — falling back to game channel")
            game_channel = getattr(self._bot, "game_channel", None)
            if game_channel is not None:
                try:
                    file = nextcord.File(str(result.image_path))
                    await game_channel.send(file=file, embed=embed)
                except Exception:
                    logger.warning(
                        "Failed to post image to game channel",
                        exc_info=True,
                    )

        # Post portrait to game channel with character name announcement
        metadata = result.cue.metadata
        if (
            metadata.get("source") == "character_creation"
            and result.cue.tier.value == "portrait"
        ):
            await self._post_portrait_to_game_channel(result)

    def _get_recipients(self, result: RenderResult) -> list[int]:
        """Determine which players should receive this image.

        If the cue has map_command metadata with a requester, deliver only
        to that player. For character_creation portraits, deliver only to
        the creating player. Otherwise, deliver to all players.
        """
        metadata = result.cue.metadata
        if metadata.get("source") == "map_command" and "requester" in metadata:
            return [metadata["requester"]]
        if metadata.get("source") == "character_creation" and "player_id" in metadata:
            return [metadata["player_id"]]
        return list(self._bot.players)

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

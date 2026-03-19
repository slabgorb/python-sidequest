"""Mirror shared narration blocks to a spectator channel."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

import nextcord

if TYPE_CHECKING:
    from nextcord import TextChannel

logger = logging.getLogger(__name__)

# Consistent color for spectator embeds
SPECTATOR_COLOR = 0x9B59B6


class ChannelMirror:
    """Posts shared narration embeds to a spectator-facing mirror channel."""

    def __init__(self, channel: TextChannel | None = None) -> None:
        self._channel = channel

    @property
    def is_enabled(self) -> bool:
        """True when a mirror channel is configured."""
        return self._channel is not None

    async def mirror(self, embed: nextcord.Embed) -> None:
        """Send an embed to the mirror channel. Errors are logged, never raised."""
        if not self.is_enabled:
            return
        try:
            await self._channel.send(embed=embed)
        except Exception:
            logger.warning("Mirror delivery failed for embed: %s", embed.title)

    async def mirror_text(self, text: str, *, turn_number: int) -> None:
        """Build a spectator embed from plain text and mirror it."""
        if not self.is_enabled:
            return
        embed = nextcord.Embed(
            title=f"Turn {turn_number}",
            description=text,
            color=SPECTATOR_COLOR,
        )
        embed.set_footer(text="Spectator mirror")
        try:
            await self._channel.send(embed=embed)
        except Exception:
            logger.warning("Mirror delivery failed for turn %d", turn_number)

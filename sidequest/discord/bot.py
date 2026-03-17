"""Discord bot for Sidequest."""

import logging

import nextcord

logger = logging.getLogger(__name__)


class SidequestBot:
    """Discord bot that runs Sidequest games in Discord channels."""

    def __init__(self, **kwargs):
        self.players: set[int] = set()
        self.join_message_id: int | None = None
        self.user = None
        self.change_presence = self._noop_presence

    async def _noop_presence(self, **kwargs):
        """Default no-op presence setter, overridden when connected to Discord."""

    async def on_ready(self):
        """Handle bot ready event."""
        logger.info("Logged in as %s", self.user.name)
        activity = nextcord.Activity(
            type=nextcord.ActivityType.playing, name="Sidequest"
        )
        await self.change_presence(activity=activity)

    async def post_join_message(self, channel):
        """Post a join message to the channel and add reaction emojis."""
        msg = await channel.send("React with ⚔️ to join the quest!")
        await msg.add_reaction("⚔️")
        self.join_message_id = msg.id
        return msg

    async def on_raw_reaction_add(self, payload):
        """Track players who react to the join message."""
        if payload.message_id != self.join_message_id:
            return
        if payload.member and payload.member.bot:
            return
        self.players.add(payload.user_id)

    async def on_raw_reaction_remove(self, payload):
        """Untrack players who remove their reaction."""
        if payload.message_id != self.join_message_id:
            return
        self.players.discard(payload.user_id)

    def get_player_ids(self) -> set[int]:
        """Return the set of tracked player user IDs."""
        return set(self.players)

    @property
    def player_count(self) -> int:
        """Return the number of tracked players."""
        return len(self.players)


def main():
    """Entry point for sidequest-discord console script."""

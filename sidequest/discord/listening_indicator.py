"""Listening indicator — visual feedback when a player is speaking.

Story 33-9: Posts an ephemeral embed to the text channel when a player
starts speaking, debounced to 0.5s of continuous audio. The indicator
is removed or replaced when the transcript echo appears.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import nextcord

logger = logging.getLogger(__name__)

# Subtle grey for listening indicators
LISTENING_COLOR = 0x95A5A6

# Minimum continuous audio before showing indicator (seconds)
DEBOUNCE_SECONDS = 0.5


class ListeningIndicator:
    """Manages per-player listening indicators in the text channel.

    Args:
        channel: The text channel where indicators appear.
        resolve_character: Callable mapping user_id -> character name.
    """

    def __init__(
        self,
        channel: Any,
        resolve_character: Any,
    ) -> None:
        self._channel = channel
        self._resolve_character = resolve_character
        # Active indicators: user_id -> message object
        self._active_messages: dict[int, Any] = {}
        # Debounce tasks: user_id -> asyncio.Task
        self._debounce_tasks: dict[int, asyncio.Task] = {}
        # Track whether audio is ongoing: user_id -> bool
        self._speaking: dict[int, bool] = {}

    async def on_audio_start(self, user_id: int) -> None:
        """Called when audio starts arriving for a user.

        Starts a debounce timer. If audio continues for DEBOUNCE_SECONDS,
        the listening indicator is posted.

        Args:
            user_id: Discord user ID of the speaking player.
        """
        self._speaking[user_id] = True

        # Don't start a new debounce if one is already running
        if user_id in self._debounce_tasks and not self._debounce_tasks[user_id].done():
            return

        self._debounce_tasks[user_id] = asyncio.create_task(
            self._debounce_and_show(user_id)
        )

    async def on_audio_stop(self, user_id: int) -> None:
        """Called when audio stops for a user.

        Cancels the debounce timer if the indicator hasn't been posted yet.

        Args:
            user_id: Discord user ID.
        """
        self._speaking[user_id] = False

        # Cancel debounce if it hasn't fired yet
        task = self._debounce_tasks.get(user_id)
        if task and not task.done():
            task.cancel()

    async def dismiss(self, user_id: int) -> None:
        """Remove the listening indicator for a user.

        Called when the transcript echo replaces the indicator.

        Args:
            user_id: Discord user ID.
        """
        self._speaking.pop(user_id, None)

        task = self._debounce_tasks.pop(user_id, None)
        if task and not task.done():
            task.cancel()

        message = self._active_messages.pop(user_id, None)
        if message is not None:
            try:
                await message.delete()
            except Exception:
                logger.debug("Failed to delete listening indicator for user %d", user_id)

    def is_showing(self, user_id: int) -> bool:
        """Check if a listening indicator is currently displayed."""
        return user_id in self._active_messages

    def active_count(self) -> int:
        """Number of currently displayed indicators."""
        return len(self._active_messages)

    async def _debounce_and_show(self, user_id: int) -> None:
        """Wait for debounce period, then post the indicator."""
        try:
            await asyncio.sleep(DEBOUNCE_SECONDS)
        except asyncio.CancelledError:
            return

        # Only show if still speaking after debounce
        if not self._speaking.get(user_id, False):
            return

        char_name = self._resolve_character(user_id)
        if char_name is None:
            char_name = f"User {user_id}"

        embed = nextcord.Embed(
            description=f"\U0001f3a7 *Listening to {char_name}...*",
            color=LISTENING_COLOR,
        )

        try:
            message = await self._channel.send(embed=embed)
            self._active_messages[user_id] = message
        except Exception:
            logger.warning("Failed to post listening indicator for %s", char_name)

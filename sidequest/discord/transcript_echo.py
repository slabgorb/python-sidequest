"""Transcript echo with correction window.

Story 33-5: Posts voice transcripts to the text channel as embeds,
with a 10-second correction window allowing players to fix
misheard text before it reaches the orchestrator.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import nextcord

from sidequest.discord.transcript_router import Transcript

logger = logging.getLogger(__name__)

# Muted blue for voice transcript embeds
TRANSCRIPT_COLOR = 0x7289DA

# How long players have to correct a transcript (seconds)
CORRECTION_WINDOW_SECONDS = 10.0


class TranscriptEcho:
    """Echoes voice transcripts to a text channel with a correction window.

    When a transcript arrives, it is posted as an embed in the game channel.
    The player has ``CORRECTION_WINDOW_SECONDS`` to type a correction.
    After the window expires (or a correction is received), the final text
    is forwarded to the callback.

    Args:
        channel: The text channel to post embeds to.
        resolve_character: Callable that maps user_id -> character name.
        on_finalized: Async callback receiving (transcript, final_text).
    """

    def __init__(
        self,
        channel: Any,
        resolve_character: Any,
        on_finalized: Any = None,
    ) -> None:
        self._channel = channel
        self._resolve_character = resolve_character
        self._on_finalized = on_finalized
        # Active correction windows: user_id -> _PendingTranscript
        self._pending: dict[int, _PendingTranscript] = {}

    async def echo(self, transcript: Transcript) -> None:
        """Post a transcript embed and start the correction window.

        Args:
            transcript: The transcription result to echo.
        """
        char_name = self._resolve_character(transcript.user_id)
        if char_name is None:
            char_name = f"User {transcript.user_id}"

        embed = nextcord.Embed(
            description=f"**{char_name}** (voice): {transcript.text}",
            color=TRANSCRIPT_COLOR,
        )
        embed.set_footer(text="Type to correct (10s)")

        message = await self._channel.send(embed=embed)

        pending = _PendingTranscript(
            transcript=transcript,
            message=message,
            original_text=transcript.text,
            final_text=transcript.text,
            char_name=char_name,
        )

        # Cancel any existing pending window for this user
        if transcript.user_id in self._pending:
            old = self._pending[transcript.user_id]
            if old.timer_task and not old.timer_task.done():
                old.timer_task.cancel()

        self._pending[transcript.user_id] = pending

        # Start the correction timer
        pending.timer_task = asyncio.create_task(
            self._correction_timer(transcript.user_id)
        )

    async def handle_correction(self, user_id: int, corrected_text: str) -> bool:
        """Apply a player's correction to their pending transcript.

        Args:
            user_id: The Discord user ID of the correcting player.
            corrected_text: The corrected text.

        Returns:
            True if a correction was applied, False if no pending transcript.
        """
        pending = self._pending.get(user_id)
        if pending is None:
            return False

        pending.final_text = corrected_text

        # Cancel the timer and finalize immediately
        if pending.timer_task and not pending.timer_task.done():
            pending.timer_task.cancel()

        await self._finalize(user_id)
        return True

    def has_pending(self, user_id: int) -> bool:
        """Check if a user has a pending transcript in the correction window."""
        return user_id in self._pending

    async def _correction_timer(self, user_id: int) -> None:
        """Wait for the correction window, then finalize."""
        try:
            await asyncio.sleep(CORRECTION_WINDOW_SECONDS)
        except asyncio.CancelledError:
            return
        await self._finalize(user_id)

    async def _finalize(self, user_id: int) -> None:
        """Finalize the transcript and forward to the callback."""
        pending = self._pending.pop(user_id, None)
        if pending is None:
            return

        logger.info(
            "Transcript finalized for user %d (%s): %s",
            user_id,
            pending.char_name,
            pending.final_text[:80],
        )

        if self._on_finalized is not None:
            await self._on_finalized(pending.transcript, pending.final_text)


class _PendingTranscript:
    """Internal state for a transcript in its correction window."""

    __slots__ = (
        "transcript",
        "message",
        "original_text",
        "final_text",
        "char_name",
        "timer_task",
    )

    def __init__(
        self,
        transcript: Transcript,
        message: Any,
        original_text: str,
        final_text: str,
        char_name: str,
    ) -> None:
        self.transcript = transcript
        self.message = message
        self.original_text = original_text
        self.final_text = final_text
        self.char_name = char_name
        self.timer_task: asyncio.Task | None = None

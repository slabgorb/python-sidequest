"""Transcript routing — maps voice transcripts to characters and routes to orchestrator.

Story 33-4: Bridges the gap between Whisper transcripts (tagged with
Discord user IDs) and the orchestrator (which expects character-named
text input).
"""

from __future__ import annotations

import logging
from typing import Any

from pydantic import BaseModel

logger = logging.getLogger(__name__)


class Transcript(BaseModel):
    """Structured transcription result (re-exported from whisper_transcriber)."""

    text: str
    user_id: int
    duration_ms: float
    confidence: float | None = None


class TranscriptRouter:
    """Routes voice transcripts to the orchestrator with character mapping.

    Args:
        session: A ``MultiplayerSession`` instance with a ``players`` dict
            mapping ``{player_id_str: Character}``.
        orchestrator: The game orchestrator with ``handle_player_input(text)``.
    """

    def __init__(self, session: Any, orchestrator: Any) -> None:
        self._session = session
        self._orchestrator = orchestrator

    def resolve_character(self, user_id: int) -> str | None:
        """Resolve a Discord user ID to a character name.

        Args:
            user_id: Discord user ID.

        Returns:
            Character name, or ``None`` if the user is not in the session.
        """
        character = self._session.players.get(str(user_id))
        if character is None:
            return None
        return character.name

    async def route(self, transcript: Transcript) -> str | None:
        """Route a single transcript to the orchestrator.

        Args:
            transcript: The transcription to route.

        Returns:
            Orchestrator response text, or ``None`` if the user is unknown.
        """
        char_name = self.resolve_character(transcript.user_id)
        if char_name is None:
            logger.warning(
                "Unknown user ID %d — transcript skipped: %s",
                transcript.user_id,
                transcript.text[:50],
            )
            return None

        formatted = f"{char_name}: {transcript.text}"

        if getattr(self._session, "barrier_sync_active", False):
            await self._session.submit_action(
                str(transcript.user_id), transcript.text
            )
            return None

        response = await self._orchestrator.handle_player_input(formatted)
        return response

    async def route_batch(
        self, transcripts: list[Transcript]
    ) -> str | None:
        """Route a batch of transcripts as a single combined input.

        Used after the group debounce window expires. Combines all
        transcripts into a single ``[PARTY ACTIONS]`` block.

        Args:
            transcripts: List of transcripts to route together.

        Returns:
            Orchestrator response text, or ``None`` if all users unknown.
        """
        if not transcripts:
            return None

        lines = []
        for t in transcripts:
            char_name = self.resolve_character(t.user_id)
            if char_name is None:
                logger.warning(
                    "Unknown user ID %d in batch — skipped: %s",
                    t.user_id,
                    t.text[:50],
                )
                continue
            lines.append(f"{char_name}: {t.text}")

        if not lines:
            return None

        combined = "\n".join(lines)
        response = await self._orchestrator.handle_player_input(combined)
        return response

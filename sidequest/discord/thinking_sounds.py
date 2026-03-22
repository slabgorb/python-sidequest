"""Thinking sounds — audio filler while the LLM processes.

Story 33-8: Pre-synthesized thinking phrases ("Hmm...", "Interesting...")
played via the voice adapter to fill dead air during LLM processing.
"""

from __future__ import annotations

import asyncio
import logging
import random
from typing import Any, AsyncIterator

from sidequest.voice.protocol import AudioSegment, VoicePreset

logger = logging.getLogger(__name__)

# Default thinking phrases — can be overridden via constructor
DEFAULT_PHRASES = [
    "Hmm...",
    "Interesting...",
    "Let me see...",
    "Ah...",
    "One moment...",
    "Very well...",
    "Let me think...",
    "Indeed...",
]


class ThinkingSounds:
    """Pre-synthesized thinking sound pool with random playback.

    Args:
        synthesis_engine: A ``SynthesisEngine`` to generate audio segments.
        voice_adapter: A ``DiscordVoiceAdapter`` with ``stream_voice()``.
        voice_preset: The narrator's voice preset for synthesis.
        phrases: Optional custom list of thinking phrases.
    """

    def __init__(
        self,
        synthesis_engine: Any,
        voice_adapter: Any,
        voice_preset: VoicePreset | None = None,
        phrases: list[str] | None = None,
    ) -> None:
        self._engine = synthesis_engine
        self._adapter = voice_adapter
        self._preset = voice_preset or VoicePreset(name="narrator")
        self._phrases = phrases or DEFAULT_PHRASES
        self._pool: list[AudioSegment] = []
        self._last_index: int | None = None
        self._warmed_up: bool = False

    @property
    def pool_size(self) -> int:
        """Number of pre-synthesized thinking sounds in the pool."""
        return len(self._pool)

    @property
    def is_warmed_up(self) -> bool:
        """Whether warm_up() has been called successfully."""
        return self._warmed_up

    async def warm_up(self) -> None:
        """Pre-synthesize all thinking phrases into AudioSegment objects."""
        self._pool = []
        for phrase in self._phrases:
            try:
                segment = await self._engine.synthesize(phrase, self._preset)
                self._pool.append(segment)
            except Exception:
                logger.warning("Failed to synthesize thinking phrase: %s", phrase)

        self._warmed_up = len(self._pool) > 0
        logger.info(
            "ThinkingSounds: warmed up %d/%d phrases",
            len(self._pool),
            len(self._phrases),
        )

    async def play_random(self) -> None:
        """Play a random thinking sound via the voice adapter.

        Fires and returns immediately (non-blocking). Does not repeat
        the same sound back-to-back.
        """
        if not self._pool:
            logger.debug("ThinkingSounds: pool empty, skipping")
            return

        index = self._pick_index()
        segment = self._pool[index]
        self._last_index = index

        asyncio.create_task(self._play_segment(segment))

    def _pick_index(self) -> int:
        """Pick a random index, avoiding the last-played index."""
        if len(self._pool) == 1:
            return 0

        candidates = [i for i in range(len(self._pool)) if i != self._last_index]
        return random.choice(candidates)

    async def _play_segment(self, segment: AudioSegment) -> None:
        """Stream a single segment to the voice adapter."""
        try:
            async def _segment_iter() -> AsyncIterator[AudioSegment]:
                yield segment

            await self._adapter.stream_voice(_segment_iter())
        except Exception:
            logger.warning("ThinkingSounds: playback failed", exc_info=True)

    async def shutdown(self) -> None:
        """Release the pool."""
        self._pool = []
        self._warmed_up = False
        logger.info("ThinkingSounds: shutdown")

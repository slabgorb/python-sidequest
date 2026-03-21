"""Drama-aware narrative delivery modes for the TUI (Story 29-7).

Controls how narrator text is revealed based on the current drama_weight:

  - INSTANT  (< 0.30): Full text appears at once. Punchy, no delay.
  - SENTENCE (0.30-0.70): Text appears sentence by sentence.
  - STREAMING (> 0.70): Text streams word-by-word for cinematic moments.

Usage:
    delivery = NarrativeDelivery(drama_weight=state.combat.drama_weight)
    for chunk in delivery.chunks(narrator_text):
        widget.update(accumulated + chunk)
        await asyncio.sleep(delivery.delay)

PRD: docs/prd-combat-pacing.md §TUI — Streaming Text Sync
"""

from __future__ import annotations

import enum
import re
from collections.abc import Iterator


class DeliveryMode(str, enum.Enum):
    """How narrator text is revealed in the TUI."""

    INSTANT = "instant"
    SENTENCE = "sentence"
    STREAMING = "streaming"


# Sentence boundary pattern — splits after .!? while preserving delimiters
_SENTENCE_RE = re.compile(r"(?<=[.!?])(?=\s|$)")

# Word boundary for streaming — split on whitespace, keeping the space with
# the following word so reconstruction is lossless
_WORD_RE = re.compile(r"(?<=\S)(?=\s)")


class DramaVisual(str, enum.Enum):
    """CSS class applied to narrator messages based on drama_weight."""

    CALM = "drama-calm"
    RISING = "drama-rising"
    INTENSE = "drama-intense"


def drama_class_for(drama_weight: float | None) -> DramaVisual:
    """Map drama_weight to a visual treatment CSS class."""
    if drama_weight is None or drama_weight < 0.30:
        return DramaVisual.CALM
    if drama_weight <= 0.70:
        return DramaVisual.RISING
    return DramaVisual.INTENSE


class NarrativeDelivery:
    """Determines delivery mode and chunks text accordingly."""

    def __init__(self, drama_weight: float | None = None) -> None:
        self._drama_weight = drama_weight
        self._mode = self.mode_for(drama_weight)

    @property
    def mode(self) -> DeliveryMode:
        return self._mode

    @property
    def delay(self) -> float:
        """Inter-chunk delay in seconds."""
        if self._mode == DeliveryMode.INSTANT:
            return 0.0
        if self._mode == DeliveryMode.SENTENCE:
            return 0.4
        # Streaming: higher drama → slightly slower for more tension
        dw = self._drama_weight or 0.75
        base = 0.03
        scale = 0.04 * ((dw - 0.70) / 0.30)  # 0.0 at 0.70, 0.04 at 1.0
        return base + max(scale, 0.0)

    @staticmethod
    def mode_for(drama_weight: float | None) -> DeliveryMode:
        """Map drama_weight to delivery mode."""
        if drama_weight is None or drama_weight < 0.30:
            return DeliveryMode.INSTANT
        if drama_weight <= 0.70:
            return DeliveryMode.SENTENCE
        return DeliveryMode.STREAMING

    def chunks(self, text: str) -> Iterator[str]:
        """Yield text chunks according to the active delivery mode."""
        if self._mode == DeliveryMode.INSTANT:
            yield text
            return

        if self._mode == DeliveryMode.SENTENCE:
            yield from self._sentence_chunks(text)
            return

        yield from self._streaming_chunks(text)

    @staticmethod
    def _sentence_chunks(text: str) -> Iterator[str]:
        """Split text at sentence boundaries (.!?) preserving whitespace."""
        parts = _SENTENCE_RE.split(text)
        if not parts:
            yield text
            return
        # Filter out truly empty strings but keep whitespace-only
        for part in parts:
            if part:
                yield part

    @staticmethod
    def _streaming_chunks(text: str) -> Iterator[str]:
        """Split text into word-sized chunks for character-by-character feel."""
        if not text:
            yield ""
            return
        parts = _WORD_RE.split(text)
        for part in parts:
            if part:
                yield part

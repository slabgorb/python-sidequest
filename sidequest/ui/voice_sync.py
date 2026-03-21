"""Voice-synced text streaming — coordinate text reveal with audio playback (Story 29-9).

When voice synthesis is active, text chunks are paired with audio segment
durations so the TUI reveals each sentence as it's being spoken. When voice
is unavailable, falls back to drama-based NarrativeDelivery chunking.

Usage with voice:
    delivery = VoiceSyncedDelivery.from_segments([
        ("The blade strikes.", audio_segment.duration_ms),
        ("Blood flows.", audio_segment.duration_ms),
    ])
    for chunk in delivery.chunks:
        widget.update(accumulated + chunk.text)
        await asyncio.sleep(chunk.duration_s)

Usage without voice (fallback):
    delivery = VoiceSyncedDelivery.from_text(narration, drama_weight=0.5)

PRD: docs/prd-combat-pacing.md §TUI — Streaming Text Sync
"""

from __future__ import annotations

from dataclasses import dataclass

from sidequest.ui.delivery import NarrativeDelivery


@dataclass(frozen=True)
class SyncedChunk:
    """A text fragment paired with its display duration in milliseconds."""

    text: str
    duration_ms: float

    @property
    def duration_s(self) -> float:
        """Duration in seconds."""
        return self.duration_ms / 1000.0


class VoiceSyncedDelivery:
    """Coordinates text chunk reveal with voice playback timing."""

    def __init__(
        self,
        chunks: list[SyncedChunk],
        *,
        is_voice_synced: bool = False,
    ) -> None:
        self._chunks = chunks
        self._is_voice_synced = is_voice_synced

    @property
    def chunks(self) -> list[SyncedChunk]:
        return self._chunks

    @property
    def is_voice_synced(self) -> bool:
        """True if chunks are timed to audio segments, False for fallback."""
        return self._is_voice_synced

    @property
    def total_duration_ms(self) -> float:
        """Sum of all chunk durations."""
        return sum(c.duration_ms for c in self._chunks)

    def cumulative_ms_at(self, index: int) -> float:
        """Elapsed milliseconds before chunk at index starts playing."""
        return sum(self._chunks[i].duration_ms for i in range(index))

    @classmethod
    def from_segments(
        cls, segments: list[tuple[str, float]]
    ) -> VoiceSyncedDelivery:
        """Build from (text, duration_ms) pairs from the synthesis pipeline."""
        chunks = [
            SyncedChunk(text=text, duration_ms=duration)
            for text, duration in segments
        ]
        return cls(chunks, is_voice_synced=len(chunks) > 0)

    @classmethod
    def from_text(
        cls, text: str, *, drama_weight: float | None = None
    ) -> VoiceSyncedDelivery:
        """Fallback: chunk text using NarrativeDelivery without voice timing."""
        delivery = NarrativeDelivery(drama_weight=drama_weight)
        delay_ms = delivery.delay * 1000.0
        chunks = [
            SyncedChunk(text=chunk, duration_ms=delay_ms)
            for chunk in delivery.chunks(text)
        ]
        return cls(chunks, is_voice_synced=False)

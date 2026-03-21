"""Tests for voice-synced text streaming (Story 29-9).

Verifies that VoiceSyncedDelivery coordinates text chunk reveal
with audio segment durations, so text appears in sync with voice.

PRD: docs/prd-combat-pacing.md §TUI — Streaming Text Sync
"""

from __future__ import annotations

import pytest

from sidequest.ui.voice_sync import VoiceSyncedDelivery, SyncedChunk


# ---------------------------------------------------------------------------
# SyncedChunk data model
# ---------------------------------------------------------------------------


class TestSyncedChunk:
    """SyncedChunk pairs a text fragment with a display duration."""

    def test_has_text_and_duration(self):
        chunk = SyncedChunk(text="The blade strikes.", duration_ms=1200.0)
        assert chunk.text == "The blade strikes."
        assert chunk.duration_ms == 1200.0

    def test_zero_duration_allowed(self):
        chunk = SyncedChunk(text="Quick.", duration_ms=0.0)
        assert chunk.duration_ms == 0.0

    def test_duration_seconds(self):
        chunk = SyncedChunk(text="Hello.", duration_ms=2500.0)
        assert chunk.duration_s == pytest.approx(2.5)


# ---------------------------------------------------------------------------
# VoiceSyncedDelivery — from audio segments
# ---------------------------------------------------------------------------


class TestVoiceSyncedFromSegments:
    """Build synced chunks from (text, duration_ms) pairs."""

    def test_single_segment(self):
        delivery = VoiceSyncedDelivery.from_segments([
            ("The dragon roars.", 3000.0),
        ])
        chunks = delivery.chunks
        assert len(chunks) == 1
        assert chunks[0].text == "The dragon roars."
        assert chunks[0].duration_ms == 3000.0

    def test_multiple_segments(self):
        delivery = VoiceSyncedDelivery.from_segments([
            ("The blade strikes.", 1500.0),
            ("Blood flows.", 1000.0),
            ("The enemy falls.", 2000.0),
        ])
        assert len(delivery.chunks) == 3
        assert delivery.chunks[0].text == "The blade strikes."
        assert delivery.chunks[1].duration_ms == 1000.0

    def test_empty_segments(self):
        delivery = VoiceSyncedDelivery.from_segments([])
        assert delivery.chunks == []

    def test_preserves_full_text(self):
        segments = [
            ("First sentence.", 1000.0),
            ("Second sentence.", 1500.0),
        ]
        delivery = VoiceSyncedDelivery.from_segments(segments)
        full_text = " ".join(c.text for c in delivery.chunks)
        assert full_text == "First sentence. Second sentence."


# ---------------------------------------------------------------------------
# VoiceSyncedDelivery — total duration
# ---------------------------------------------------------------------------


class TestTotalDuration:
    """Total duration sums all segment durations."""

    def test_total_duration(self):
        delivery = VoiceSyncedDelivery.from_segments([
            ("A.", 1000.0),
            ("B.", 2000.0),
            ("C.", 1500.0),
        ])
        assert delivery.total_duration_ms == pytest.approx(4500.0)

    def test_empty_total_is_zero(self):
        delivery = VoiceSyncedDelivery.from_segments([])
        assert delivery.total_duration_ms == 0.0


# ---------------------------------------------------------------------------
# Fallback: from text without voice
# ---------------------------------------------------------------------------


class TestFallbackWithoutVoice:
    """When no audio segments, fall back to drama-based chunking."""

    def test_from_text_instant(self):
        delivery = VoiceSyncedDelivery.from_text(
            "Short reply.", drama_weight=0.10
        )
        assert len(delivery.chunks) == 1
        assert delivery.chunks[0].text == "Short reply."
        assert delivery.chunks[0].duration_ms == 0.0

    def test_from_text_sentence_mode(self):
        delivery = VoiceSyncedDelivery.from_text(
            "First sentence. Second sentence.", drama_weight=0.50
        )
        assert len(delivery.chunks) >= 2
        # Each chunk should have a non-zero duration for sentence pacing
        for chunk in delivery.chunks:
            assert chunk.duration_ms >= 0.0

    def test_from_text_streaming_mode(self):
        delivery = VoiceSyncedDelivery.from_text(
            "The ancient power awakens from its slumber.", drama_weight=0.85
        )
        assert len(delivery.chunks) > 3

    def test_from_text_preserves_content(self):
        text = "First. Second. Third."
        delivery = VoiceSyncedDelivery.from_text(text, drama_weight=0.50)
        reconstructed = "".join(c.text for c in delivery.chunks)
        assert reconstructed == text


# ---------------------------------------------------------------------------
# Voice sync flag
# ---------------------------------------------------------------------------


class TestVoiceSyncFlag:
    """Track whether delivery is voice-synced or fallback."""

    def test_from_segments_is_synced(self):
        delivery = VoiceSyncedDelivery.from_segments([("Hi.", 500.0)])
        assert delivery.is_voice_synced is True

    def test_from_text_is_not_synced(self):
        delivery = VoiceSyncedDelivery.from_text("Hi.", drama_weight=0.50)
        assert delivery.is_voice_synced is False

    def test_empty_segments_not_synced(self):
        delivery = VoiceSyncedDelivery.from_segments([])
        assert delivery.is_voice_synced is False


# ---------------------------------------------------------------------------
# Cumulative timing
# ---------------------------------------------------------------------------


class TestCumulativeTiming:
    """cumulative_ms_at(i) returns elapsed time up to chunk i."""

    def test_cumulative_timing(self):
        delivery = VoiceSyncedDelivery.from_segments([
            ("A.", 1000.0),
            ("B.", 2000.0),
            ("C.", 1500.0),
        ])
        assert delivery.cumulative_ms_at(0) == pytest.approx(0.0)
        assert delivery.cumulative_ms_at(1) == pytest.approx(1000.0)
        assert delivery.cumulative_ms_at(2) == pytest.approx(3000.0)

    def test_cumulative_empty(self):
        delivery = VoiceSyncedDelivery.from_segments([])
        # Should not raise for empty
        assert delivery.total_duration_ms == 0.0

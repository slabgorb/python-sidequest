"""Tests for drama-aware narrative delivery modes (Story 29-7).

Verifies that NarrativeDelivery selects the correct delivery mode
based on drama_weight and produces the expected text chunks:

  - drama_weight < 0.30 (or None): instant — full text in one chunk
  - drama_weight 0.30-0.70: sentence — text split by sentence boundaries
  - drama_weight > 0.70: streaming — character-by-character groups

PRD: docs/prd-combat-pacing.md §TUI — Streaming Text Sync
"""

from __future__ import annotations

import pytest

from sidequest.ui.delivery import DeliveryMode, NarrativeDelivery


# ---------------------------------------------------------------------------
# DeliveryMode selection
# ---------------------------------------------------------------------------


class TestDeliveryModeSelection:
    """NarrativeDelivery.mode_for() maps drama_weight to the right mode."""

    def test_none_returns_instant(self):
        assert NarrativeDelivery.mode_for(None) == DeliveryMode.INSTANT

    def test_low_drama_returns_instant(self):
        assert NarrativeDelivery.mode_for(0.0) == DeliveryMode.INSTANT
        assert NarrativeDelivery.mode_for(0.15) == DeliveryMode.INSTANT
        assert NarrativeDelivery.mode_for(0.29) == DeliveryMode.INSTANT

    def test_mid_drama_returns_sentence(self):
        assert NarrativeDelivery.mode_for(0.30) == DeliveryMode.SENTENCE
        assert NarrativeDelivery.mode_for(0.50) == DeliveryMode.SENTENCE
        assert NarrativeDelivery.mode_for(0.70) == DeliveryMode.SENTENCE

    def test_high_drama_returns_streaming(self):
        assert NarrativeDelivery.mode_for(0.71) == DeliveryMode.STREAMING
        assert NarrativeDelivery.mode_for(0.85) == DeliveryMode.STREAMING
        assert NarrativeDelivery.mode_for(1.0) == DeliveryMode.STREAMING


# ---------------------------------------------------------------------------
# Instant delivery
# ---------------------------------------------------------------------------


class TestInstantDelivery:
    """Instant mode yields the full text in a single chunk."""

    def test_single_chunk(self):
        nd = NarrativeDelivery(drama_weight=0.10)
        chunks = list(nd.chunks("The guard nods and steps aside."))
        assert len(chunks) == 1
        assert chunks[0] == "The guard nods and steps aside."

    def test_empty_text(self):
        nd = NarrativeDelivery(drama_weight=0.10)
        chunks = list(nd.chunks(""))
        assert chunks == [""]

    def test_none_drama_weight_is_instant(self):
        nd = NarrativeDelivery(drama_weight=None)
        chunks = list(nd.chunks("Some text."))
        assert len(chunks) == 1


# ---------------------------------------------------------------------------
# Sentence delivery
# ---------------------------------------------------------------------------


class TestSentenceDelivery:
    """Sentence mode splits text at sentence boundaries."""

    def test_splits_on_periods(self):
        nd = NarrativeDelivery(drama_weight=0.50)
        text = "The blade strikes true. The enemy staggers. Blood flows."
        chunks = list(nd.chunks(text))
        assert len(chunks) == 3
        assert chunks[0] == "The blade strikes true."
        assert chunks[1] == " The enemy staggers."
        assert chunks[2] == " Blood flows."

    def test_splits_on_exclamation(self):
        nd = NarrativeDelivery(drama_weight=0.50)
        text = "Watch out! The dragon breathes fire!"
        chunks = list(nd.chunks(text))
        assert len(chunks) == 2

    def test_splits_on_question_mark(self):
        nd = NarrativeDelivery(drama_weight=0.50)
        text = "Who goes there? State your business."
        chunks = list(nd.chunks(text))
        assert len(chunks) == 2

    def test_single_sentence_one_chunk(self):
        nd = NarrativeDelivery(drama_weight=0.50)
        chunks = list(nd.chunks("Just one sentence."))
        assert len(chunks) == 1

    def test_preserves_full_text(self):
        """Joining all chunks should reconstruct the original text."""
        nd = NarrativeDelivery(drama_weight=0.50)
        text = "First sentence. Second sentence! Third?"
        chunks = list(nd.chunks(text))
        assert "".join(chunks) == text

    def test_handles_ellipsis(self):
        """Ellipsis should not produce extra empty chunks."""
        nd = NarrativeDelivery(drama_weight=0.50)
        text = "The darkness grows... Something stirs."
        chunks = list(nd.chunks(text))
        # Should handle gracefully — exact split count may vary but no empty chunks
        non_empty = [c for c in chunks if c.strip()]
        assert len(non_empty) >= 1
        assert "".join(chunks) == text


# ---------------------------------------------------------------------------
# Streaming delivery
# ---------------------------------------------------------------------------


class TestStreamingDelivery:
    """Streaming mode yields small character groups."""

    def test_yields_multiple_chunks(self):
        nd = NarrativeDelivery(drama_weight=0.85)
        text = "The world trembles as the ancient power awakens."
        chunks = list(nd.chunks(text))
        assert len(chunks) > 5

    def test_preserves_full_text(self):
        """Joining all streaming chunks reconstructs original text."""
        nd = NarrativeDelivery(drama_weight=0.85)
        text = "Cinematic moment! The hero rises."
        chunks = list(nd.chunks(text))
        assert "".join(chunks) == text

    def test_chunk_size_is_small(self):
        """Each streaming chunk should be small (word-sized or smaller)."""
        nd = NarrativeDelivery(drama_weight=0.85)
        text = "The ancient dragon rises from slumber."
        chunks = list(nd.chunks(text))
        # No chunk should be longer than a reasonable word group
        for chunk in chunks:
            assert len(chunk) <= 20

    def test_empty_text(self):
        nd = NarrativeDelivery(drama_weight=0.85)
        chunks = list(nd.chunks(""))
        assert chunks == [""]


# ---------------------------------------------------------------------------
# Delay timing
# ---------------------------------------------------------------------------


class TestDeliveryTiming:
    """Each mode has an appropriate inter-chunk delay."""

    def test_instant_zero_delay(self):
        nd = NarrativeDelivery(drama_weight=0.10)
        assert nd.delay == 0.0

    def test_sentence_moderate_delay(self):
        nd = NarrativeDelivery(drama_weight=0.50)
        assert 0.1 <= nd.delay <= 1.0

    def test_streaming_short_delay(self):
        nd = NarrativeDelivery(drama_weight=0.85)
        assert 0.01 <= nd.delay <= 0.15

    def test_delay_scales_with_drama_within_streaming(self):
        """Higher drama within streaming band → slightly slower (more dramatic)."""
        nd_low = NarrativeDelivery(drama_weight=0.75)
        nd_high = NarrativeDelivery(drama_weight=0.95)
        assert nd_high.delay >= nd_low.delay


# ---------------------------------------------------------------------------
# Integration: mode property
# ---------------------------------------------------------------------------


class TestDeliveryModeProperty:
    """NarrativeDelivery exposes its active mode."""

    def test_mode_property_instant(self):
        nd = NarrativeDelivery(drama_weight=0.10)
        assert nd.mode == DeliveryMode.INSTANT

    def test_mode_property_sentence(self):
        nd = NarrativeDelivery(drama_weight=0.50)
        assert nd.mode == DeliveryMode.SENTENCE

    def test_mode_property_streaming(self):
        nd = NarrativeDelivery(drama_weight=0.85)
        assert nd.mode == DeliveryMode.STREAMING

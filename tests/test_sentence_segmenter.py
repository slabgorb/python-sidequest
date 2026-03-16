"""Tests for sentence segmenter — split narrative text into sentence-level chunks.

Story 6-5: Streaming synthesis — sentence-level text and audio streaming
RED phase — these tests define the sentence segmentation layer.

Acceptance criteria covered:
  AC1: Sentence Segmenter — split on sentence boundaries, preserve punctuation,
       handle ellipses, abbreviations, quoted passages.
"""

import pytest


# ---------------------------------------------------------------------------
# AC1: SentenceSegmenter — import and basic interface
# ---------------------------------------------------------------------------


class TestSentenceSegmenterImport:
    """AC1: SentenceSegmenter can be imported and instantiated."""

    def test_import(self):
        from sidequest.voice.segmenter import SentenceSegmenter  # noqa: F401

    def test_instantiate(self):
        from sidequest.voice.segmenter import SentenceSegmenter

        seg = SentenceSegmenter()
        assert seg is not None

    def test_segment_returns_list_of_strings(self):
        from sidequest.voice.segmenter import SentenceSegmenter

        seg = SentenceSegmenter()
        result = seg.segment("Hello world.")
        assert isinstance(result, list)
        assert all(isinstance(s, str) for s in result)


# ---------------------------------------------------------------------------
# AC1: Basic sentence splitting
# ---------------------------------------------------------------------------


class TestBasicSentenceSplitting:
    """AC1: Split text on sentence boundaries (period, exclamation, question mark)."""

    def test_single_sentence(self):
        from sidequest.voice.segmenter import SentenceSegmenter

        seg = SentenceSegmenter()
        result = seg.segment("The forest was dark.")
        assert result == ["The forest was dark."]

    def test_two_sentences_period(self):
        from sidequest.voice.segmenter import SentenceSegmenter

        seg = SentenceSegmenter()
        result = seg.segment("The forest was dark. Rain began to fall.")
        assert result == ["The forest was dark.", "Rain began to fall."]

    def test_three_sentences_mixed_punctuation(self):
        from sidequest.voice.segmenter import SentenceSegmenter

        seg = SentenceSegmenter()
        result = seg.segment("The door opened. Who goes there? Run!")
        assert result == ["The door opened.", "Who goes there?", "Run!"]

    def test_exclamation_mark_splits(self):
        from sidequest.voice.segmenter import SentenceSegmenter

        seg = SentenceSegmenter()
        result = seg.segment("Watch out! The bridge is collapsing!")
        assert result == ["Watch out!", "The bridge is collapsing!"]

    def test_question_mark_splits(self):
        from sidequest.voice.segmenter import SentenceSegmenter

        seg = SentenceSegmenter()
        result = seg.segment("Where are we? What happened?")
        assert result == ["Where are we?", "What happened?"]


# ---------------------------------------------------------------------------
# AC1: Punctuation preservation
# ---------------------------------------------------------------------------


class TestPunctuationPreservation:
    """AC1: Preserve punctuation and spacing in segmented output."""

    def test_preserves_trailing_period(self):
        from sidequest.voice.segmenter import SentenceSegmenter

        seg = SentenceSegmenter()
        result = seg.segment("The wind howled.")
        assert result[0].endswith(".")

    def test_preserves_trailing_exclamation(self):
        from sidequest.voice.segmenter import SentenceSegmenter

        seg = SentenceSegmenter()
        result = seg.segment("Stop right there!")
        assert result[0].endswith("!")

    def test_preserves_trailing_question(self):
        from sidequest.voice.segmenter import SentenceSegmenter

        seg = SentenceSegmenter()
        result = seg.segment("Do you hear that?")
        assert result[0].endswith("?")

    def test_no_leading_whitespace_on_segments(self):
        """Segments should be stripped of leading whitespace."""
        from sidequest.voice.segmenter import SentenceSegmenter

        seg = SentenceSegmenter()
        result = seg.segment("First sentence. Second sentence.")
        for s in result:
            assert s == s.lstrip(), f"Segment has leading whitespace: {s!r}"

    def test_no_trailing_whitespace_on_segments(self):
        """Segments should be stripped of trailing whitespace."""
        from sidequest.voice.segmenter import SentenceSegmenter

        seg = SentenceSegmenter()
        result = seg.segment("First sentence. Second sentence.")
        for s in result:
            assert s == s.rstrip(), f"Segment has trailing whitespace: {s!r}"


# ---------------------------------------------------------------------------
# AC1: Ellipses handling
# ---------------------------------------------------------------------------


class TestEllipsesHandling:
    """AC1: Handle ellipses without false splits."""

    def test_ellipsis_mid_sentence(self):
        """Ellipsis within a sentence should not cause a split."""
        from sidequest.voice.segmenter import SentenceSegmenter

        seg = SentenceSegmenter()
        result = seg.segment("The cave was... unsettling.")
        assert len(result) == 1
        assert result[0] == "The cave was... unsettling."

    def test_ellipsis_at_end(self):
        """Trailing ellipsis is a valid sentence terminator."""
        from sidequest.voice.segmenter import SentenceSegmenter

        seg = SentenceSegmenter()
        result = seg.segment("The voice faded... The room was empty.")
        assert len(result) == 2
        assert result[0] == "The voice faded..."
        assert result[1] == "The room was empty."

    def test_unicode_ellipsis(self):
        """Handle the Unicode ellipsis character (U+2026)."""
        from sidequest.voice.segmenter import SentenceSegmenter

        seg = SentenceSegmenter()
        result = seg.segment("The cave was\u2026 unsettling.")
        assert len(result) == 1
        assert "\u2026" in result[0] or "..." in result[0]


# ---------------------------------------------------------------------------
# AC1: Abbreviation handling
# ---------------------------------------------------------------------------


class TestAbbreviationHandling:
    """AC1: Don't split on abbreviation periods."""

    def test_mr_abbreviation(self):
        from sidequest.voice.segmenter import SentenceSegmenter

        seg = SentenceSegmenter()
        result = seg.segment("Mr. Smith entered the room.")
        assert len(result) == 1

    def test_dr_abbreviation(self):
        from sidequest.voice.segmenter import SentenceSegmenter

        seg = SentenceSegmenter()
        result = seg.segment("Dr. Aldric examined the wound.")
        assert len(result) == 1

    def test_mrs_abbreviation(self):
        from sidequest.voice.segmenter import SentenceSegmenter

        seg = SentenceSegmenter()
        result = seg.segment("Mrs. Thornwood spoke first.")
        assert len(result) == 1

    def test_etc_abbreviation(self):
        from sidequest.voice.segmenter import SentenceSegmenter

        seg = SentenceSegmenter()
        result = seg.segment("Swords, shields, etc. were laid out.")
        assert len(result) == 1

    def test_abbreviation_followed_by_sentence(self):
        from sidequest.voice.segmenter import SentenceSegmenter

        seg = SentenceSegmenter()
        result = seg.segment("Mr. Smith entered the room. The door closed.")
        assert len(result) == 2
        assert result[0] == "Mr. Smith entered the room."
        assert result[1] == "The door closed."


# ---------------------------------------------------------------------------
# AC1: Quoted passages
# ---------------------------------------------------------------------------


class TestQuotedPassages:
    """AC1: Handle quoted dialogue within sentences."""

    def test_quoted_sentence_inside(self):
        """A sentence containing a quote is one segment."""
        from sidequest.voice.segmenter import SentenceSegmenter

        seg = SentenceSegmenter()
        result = seg.segment('"Follow me," said Aldric.')
        assert len(result) == 1

    def test_multiple_quoted_sentences(self):
        """Multiple sentences with quotes split correctly."""
        from sidequest.voice.segmenter import SentenceSegmenter

        seg = SentenceSegmenter()
        text = '"Watch out!" Aldric shouted. "The bridge is collapsing!"'
        result = seg.segment(text)
        assert len(result) == 2
        assert "Watch out" in result[0]
        assert "bridge" in result[1]

    def test_quote_with_period_inside(self):
        """Period inside quotes followed by dialogue tag is one sentence."""
        from sidequest.voice.segmenter import SentenceSegmenter

        seg = SentenceSegmenter()
        result = seg.segment('"I understand." She nodded.')
        assert len(result) == 2

    def test_preserves_quote_marks(self):
        """Quote marks are preserved in output."""
        from sidequest.voice.segmenter import SentenceSegmenter

        seg = SentenceSegmenter()
        result = seg.segment('"Hello," said the wizard.')
        assert '"' in result[0] or "\u201c" in result[0]


# ---------------------------------------------------------------------------
# AC1: Edge cases
# ---------------------------------------------------------------------------


class TestEdgeCases:
    """AC1: Edge cases for sentence segmentation."""

    def test_empty_string(self):
        from sidequest.voice.segmenter import SentenceSegmenter

        seg = SentenceSegmenter()
        assert seg.segment("") == []

    def test_whitespace_only(self):
        from sidequest.voice.segmenter import SentenceSegmenter

        seg = SentenceSegmenter()
        assert seg.segment("   ") == []

    def test_no_terminal_punctuation(self):
        """Text without terminal punctuation still returns as a segment."""
        from sidequest.voice.segmenter import SentenceSegmenter

        seg = SentenceSegmenter()
        result = seg.segment("The road stretches onward")
        assert len(result) == 1
        assert result[0] == "The road stretches onward"

    def test_multiple_spaces_between_sentences(self):
        """Extra spaces between sentences should be handled cleanly."""
        from sidequest.voice.segmenter import SentenceSegmenter

        seg = SentenceSegmenter()
        result = seg.segment("First sentence.   Second sentence.")
        assert len(result) == 2
        assert result[0] == "First sentence."
        assert result[1] == "Second sentence."

    def test_newlines_between_sentences(self):
        """Newlines should be treated as whitespace between sentences."""
        from sidequest.voice.segmenter import SentenceSegmenter

        seg = SentenceSegmenter()
        result = seg.segment("First sentence.\nSecond sentence.")
        assert len(result) == 2

    def test_single_word(self):
        from sidequest.voice.segmenter import SentenceSegmenter

        seg = SentenceSegmenter()
        result = seg.segment("Run!")
        assert result == ["Run!"]

    def test_long_narrative_paragraph(self):
        """A realistic narrative paragraph segments correctly."""
        from sidequest.voice.segmenter import SentenceSegmenter

        seg = SentenceSegmenter()
        text = (
            "The ancient oak creaked in the wind. "
            "Its branches stretched like gnarled fingers. "
            "Beneath its roots, something stirred."
        )
        result = seg.segment(text)
        assert len(result) == 3

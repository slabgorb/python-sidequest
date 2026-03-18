"""Tests for Discord message splitting — 2000-char limit.

Story 10-6: Message splitting for Discord 2000-char limit
RED phase — tests for split_message() utility.

Covers:
  - Message under limit returns single-element list
  - Message over limit splits at paragraph boundaries (\\n\\n)
  - Paragraph over limit splits at sentence boundaries (. )
  - Sentence over limit splits at word boundaries
  - Empty string handling
  - Exactly-at-limit is not split
  - Never splits mid-word
"""

from __future__ import annotations

import pytest

from sidequest.discord.message_splitter import split_message


class TestUnderLimit:
    """Messages under the limit should not be split."""

    def test_short_message_returns_single_element(self):
        result = split_message("Hello, adventurers!")
        assert result == ["Hello, adventurers!"]

    def test_exactly_at_limit_not_split(self):
        msg = "a" * 2000
        result = split_message(msg)
        assert len(result) == 1
        assert result[0] == msg

    def test_one_char_over_limit_is_split(self):
        msg = "a" * 2001
        result = split_message(msg)
        assert len(result) > 1
        assert "".join(result) == msg


class TestParagraphSplitting:
    """Messages over the limit should split at paragraph boundaries first."""

    def test_splits_at_paragraph_boundary(self):
        para1 = "A" * 1000
        para2 = "B" * 1000
        para3 = "C" * 500
        msg = f"{para1}\n\n{para2}\n\n{para3}"
        result = split_message(msg)
        assert len(result) >= 2
        # First chunk should contain para1
        assert "A" * 1000 in result[0]

    def test_paragraphs_under_limit_grouped_together(self):
        """Short paragraphs that fit together should stay in one message."""
        paragraphs = ["Short paragraph."] * 10
        msg = "\n\n".join(paragraphs)
        assert len(msg) < 2000
        result = split_message(msg)
        assert len(result) == 1

    def test_preserves_paragraph_breaks_in_output(self):
        """Paragraph breaks should be preserved within chunks."""
        para1 = "First paragraph."
        para2 = "Second paragraph."
        msg = f"{para1}\n\n{para2}"
        result = split_message(msg)
        assert len(result) == 1
        assert "\n\n" in result[0]


class TestSentenceSplitting:
    """When a paragraph exceeds the limit, split at sentence boundaries."""

    def test_long_paragraph_splits_at_sentences(self):
        # Create a paragraph with many sentences that exceeds 2000 chars
        sentences = ["This is a moderately long sentence that takes up space. "] * 50
        msg = "".join(sentences)
        assert len(msg) > 2000
        result = split_message(msg)
        assert len(result) > 1
        # Each chunk should be under the limit
        for chunk in result:
            assert len(chunk) <= 2000

    def test_sentence_boundaries_preserved(self):
        """Splits should happen between sentences, not mid-sentence."""
        sentences = ["Sentence one. ", "Sentence two. ", "Sentence three. "]
        msg = "".join(sentences)
        # Use a tiny limit to force splitting
        result = split_message(msg, limit=30)
        for chunk in result:
            assert len(chunk) <= 30


class TestWordSplitting:
    """When sentences exceed the limit, split at word boundaries."""

    def test_long_sentence_splits_at_words(self):
        words = ["word"] * 600
        msg = " ".join(words)
        assert len(msg) > 2000
        result = split_message(msg)
        assert len(result) > 1
        for chunk in result:
            assert len(chunk) <= 2000

    def test_never_splits_mid_word(self):
        """No chunk should start or end with a partial word."""
        msg = "supercalifragilistic " * 150
        result = split_message(msg)
        for chunk in result:
            assert len(chunk) <= 2000
            # Each chunk should contain only complete words
            words = chunk.strip().split()
            for word in words:
                assert word == "supercalifragilistic"


class TestEdgeCases:
    """Edge cases and boundary conditions."""

    def test_empty_string(self):
        result = split_message("")
        assert result == [""]

    def test_custom_limit(self):
        msg = "Hello world, this is a test message."
        result = split_message(msg, limit=15)
        assert len(result) > 1
        for chunk in result:
            assert len(chunk) <= 15

    def test_single_word_over_limit(self):
        """A single word longer than the limit must still be returned."""
        word = "a" * 2500
        result = split_message(word)
        # Must return the word even though it exceeds limit — can't split mid-word
        full = "".join(result)
        assert full == word

    def test_all_chunks_reconstruct_original(self):
        """Joining all chunks (with appropriate separators) should approximate the original."""
        para1 = "A" * 1500
        para2 = "B" * 1500
        msg = f"{para1}\n\n{para2}"
        result = split_message(msg)
        # All content should be present across chunks
        full = "".join(result)
        assert "A" * 1500 in full
        assert "B" * 1500 in full

    def test_unicode_not_broken(self):
        """Unicode characters should not be split."""
        msg = "🎲" * 1500
        result = split_message(msg, limit=2000)
        for chunk in result:
            # Each emoji should be intact
            assert all(c == "🎲" for c in chunk)

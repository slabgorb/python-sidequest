"""Tests for NarrationSegment structured output model with audience tags.

Story 44-2: NarrationSegment structured output model
RED phase — failing tests for audience-tagged narration segments.

Covers:
  AC1: NarrationSegment Pydantic model (text, audience, target_player, tags)
  AC2: Audience enum (ALL, SPECIFIC_PLAYER, NPC_ONLY)
  AC4: PerceptionRewriter filters by audience
  AC6: Model validation and serialization
  AC7: Backwards compatibility (from_text factory)
"""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from sidequest.game.narration_segment import Audience, NarrationSegment


# ── AC1 + AC2: Model and Enum ────────────────────────────────────────


class TestAudienceEnum:
    """Audience enum with three values."""

    def test_all_value(self) -> None:
        assert Audience.ALL == "all"

    def test_specific_player_value(self) -> None:
        assert Audience.SPECIFIC_PLAYER == "player"

    def test_npc_only_value(self) -> None:
        assert Audience.NPC_ONLY == "npc_only"

    def test_exactly_three_members(self) -> None:
        assert len(Audience) == 3


class TestNarrationSegmentModel:
    """NarrationSegment Pydantic model structure."""

    def test_create_all_audience(self) -> None:
        seg = NarrationSegment(
            text="The torch flickers in the wind.",
            audience=Audience.ALL,
        )
        assert seg.text == "The torch flickers in the wind."
        assert seg.audience == Audience.ALL
        assert seg.target_player is None
        assert seg.tags == set()

    def test_create_specific_player(self) -> None:
        seg = NarrationSegment(
            text="You notice a hidden door behind the tapestry.",
            audience=Audience.SPECIFIC_PLAYER,
            target_player="eldara",
        )
        assert seg.audience == Audience.SPECIFIC_PLAYER
        assert seg.target_player == "eldara"

    def test_create_npc_only(self) -> None:
        seg = NarrationSegment(
            text="The shopkeeper plans to raise prices tomorrow.",
            audience=Audience.NPC_ONLY,
        )
        assert seg.audience == Audience.NPC_ONLY

    def test_tags_default_empty_set(self) -> None:
        seg = NarrationSegment(text="Hello", audience=Audience.ALL)
        assert seg.tags == set()

    def test_tags_accepts_set(self) -> None:
        seg = NarrationSegment(
            text="*whispers* The guard is asleep.",
            audience=Audience.SPECIFIC_PLAYER,
            target_player="boroghir",
            tags={"whisper", "stealth"},
        )
        assert "whisper" in seg.tags
        assert "stealth" in seg.tags

    def test_is_pydantic_model(self) -> None:
        seg = NarrationSegment(text="Test", audience=Audience.ALL)
        data = seg.model_dump()
        assert isinstance(data, dict)
        assert data["text"] == "Test"
        assert data["audience"] == "all"

    def test_target_player_optional(self) -> None:
        seg = NarrationSegment(text="Test", audience=Audience.ALL)
        assert seg.target_player is None


# ── AC6: Validation and Serialization ─────────────────────────────────


class TestNarrationSegmentValidation:
    """Pydantic validation and round-trip serialization."""

    def test_round_trip_serialization(self) -> None:
        seg = NarrationSegment(
            text="A secret message.",
            audience=Audience.SPECIFIC_PLAYER,
            target_player="keith",
            tags={"whisper"},
        )
        data = seg.model_dump()
        restored = NarrationSegment(**data)
        assert restored.text == seg.text
        assert restored.audience == seg.audience
        assert restored.target_player == seg.target_player
        assert restored.tags == seg.tags

    def test_rejects_empty_text(self) -> None:
        with pytest.raises(Exception):
            NarrationSegment(text="", audience=Audience.ALL)

    def test_audience_from_string(self) -> None:
        """Audience enum should accept string values."""
        seg = NarrationSegment(text="Test", audience="all")
        assert seg.audience == Audience.ALL

    def test_invalid_audience_rejected(self) -> None:
        with pytest.raises(Exception):
            NarrationSegment(text="Test", audience="invalid_audience")

    def test_serialization_list(self) -> None:
        """A list of segments serializes correctly."""
        segments = [
            NarrationSegment(text="Everyone sees this.", audience=Audience.ALL),
            NarrationSegment(
                text="Only you see this.",
                audience=Audience.SPECIFIC_PLAYER,
                target_player="eldara",
                tags={"whisper"},
            ),
        ]
        data = [s.model_dump() for s in segments]
        assert len(data) == 2
        assert data[0]["audience"] == "all"
        assert data[1]["target_player"] == "eldara"


# ── AC7: Backwards Compatibility ──────────────────────────────────────


class TestBackwardsCompatibility:
    """from_text factory for flat text → NarrationSegment conversion."""

    def test_from_text_creates_all_audience(self) -> None:
        seg = NarrationSegment.from_text("The dragon roars.")
        assert seg.text == "The dragon roars."
        assert seg.audience == Audience.ALL
        assert seg.target_player is None
        assert seg.tags == set()

    def test_from_text_preserves_full_text(self) -> None:
        long_text = "First paragraph.\n\nSecond paragraph.\n\nThird."
        seg = NarrationSegment.from_text(long_text)
        assert seg.text == long_text

    def test_from_text_list(self) -> None:
        """Convert flat text to a single-element segment list."""
        segments = NarrationSegment.from_text_to_list("The story continues.")
        assert isinstance(segments, list)
        assert len(segments) == 1
        assert segments[0].audience == Audience.ALL


# ── AC4: PerceptionRewriter audience filtering ────────────────────────


class TestPerceptionRewriterFiltering:
    """PerceptionRewriter respects audience tags when filtering segments."""

    def test_filter_segments_for_player_all(self) -> None:
        """ALL segments are included for every player."""
        from sidequest.game.narration_segment import filter_segments_for_player

        segments = [
            NarrationSegment(text="Everyone sees this.", audience=Audience.ALL),
            NarrationSegment(text="Also for everyone.", audience=Audience.ALL),
        ]
        result = filter_segments_for_player(segments, "boroghir")
        assert len(result) == 2

    def test_filter_segments_specific_player_included(self) -> None:
        """SPECIFIC_PLAYER segments included for the target player."""
        from sidequest.game.narration_segment import filter_segments_for_player

        segments = [
            NarrationSegment(text="Public.", audience=Audience.ALL),
            NarrationSegment(
                text="Secret for Eldara.",
                audience=Audience.SPECIFIC_PLAYER,
                target_player="eldara",
            ),
        ]
        result = filter_segments_for_player(segments, "eldara")
        assert len(result) == 2
        assert result[1].text == "Secret for Eldara."

    def test_filter_segments_specific_player_excluded(self) -> None:
        """SPECIFIC_PLAYER segments excluded for other players."""
        from sidequest.game.narration_segment import filter_segments_for_player

        segments = [
            NarrationSegment(text="Public.", audience=Audience.ALL),
            NarrationSegment(
                text="Secret for Eldara.",
                audience=Audience.SPECIFIC_PLAYER,
                target_player="eldara",
            ),
        ]
        result = filter_segments_for_player(segments, "boroghir")
        assert len(result) == 1
        assert result[0].text == "Public."

    def test_filter_segments_npc_only_excluded(self) -> None:
        """NPC_ONLY segments never sent to any player."""
        from sidequest.game.narration_segment import filter_segments_for_player

        segments = [
            NarrationSegment(text="Public.", audience=Audience.ALL),
            NarrationSegment(
                text="NPC internal state.",
                audience=Audience.NPC_ONLY,
            ),
        ]
        result = filter_segments_for_player(segments, "boroghir")
        assert len(result) == 1
        assert result[0].text == "Public."

    def test_filter_mixed_segments(self) -> None:
        """Complex mix of audiences filtered correctly."""
        from sidequest.game.narration_segment import filter_segments_for_player

        segments = [
            NarrationSegment(text="Scene description.", audience=Audience.ALL),
            NarrationSegment(
                text="Whisper to Eldara.",
                audience=Audience.SPECIFIC_PLAYER,
                target_player="eldara",
                tags={"whisper"},
            ),
            NarrationSegment(
                text="Whisper to Boroghir.",
                audience=Audience.SPECIFIC_PLAYER,
                target_player="boroghir",
                tags={"whisper"},
            ),
            NarrationSegment(text="NPC plans.", audience=Audience.NPC_ONLY),
            NarrationSegment(text="More public text.", audience=Audience.ALL),
        ]

        eldara_result = filter_segments_for_player(segments, "eldara")
        assert len(eldara_result) == 3  # scene + whisper to eldara + more public
        assert any("Whisper to Eldara" in s.text for s in eldara_result)
        assert not any("Whisper to Boroghir" in s.text for s in eldara_result)
        assert not any("NPC plans" in s.text for s in eldara_result)

        boroghir_result = filter_segments_for_player(segments, "boroghir")
        assert len(boroghir_result) == 3  # scene + whisper to boroghir + more public
        assert any("Whisper to Boroghir" in s.text for s in boroghir_result)

    def test_segments_to_text(self) -> None:
        """Filtered segments can be joined back into narration text."""
        from sidequest.game.narration_segment import segments_to_text

        segments = [
            NarrationSegment(text="The torch flickers.", audience=Audience.ALL),
            NarrationSegment(text="You smell smoke.", audience=Audience.ALL),
        ]
        text = segments_to_text(segments)
        assert "torch flickers" in text
        assert "smell smoke" in text

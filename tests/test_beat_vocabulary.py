"""Tests for beat vocabulary per genre — cinematic flavor library (Story 59-9).

Validates:
  - BeatVocabulary, ChaseObstacle, ChaseEventFlavor Pydantic models
  - Genre pack YAML loading of beat_vocabulary.yaml
  - Chase agent context formatting with beat vocabulary injection
  - PromptExtensions.chase field
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from sidequest.genre.models import (
    BeatVocabulary,
    ChaseEventFlavor,
    ChaseObstacle,
    PromptExtensions,
)


# ---------------------------------------------------------------------------
# Model validation
# ---------------------------------------------------------------------------


class TestChaseObstacle:
    def test_minimal(self):
        obs = ChaseObstacle(name="Oil slick")
        assert obs.name == "Oil slick"
        assert obs.stat_check == ""
        assert obs.failure_penalty == ""
        assert obs.tags == []

    def test_full(self):
        obs = ChaseObstacle(
            name="Oil slick",
            description="Spilled fuel",
            stat_check="Grip",
            failure_penalty="Speed -2",
            tags=["road", "hazard"],
        )
        assert obs.stat_check == "Grip"
        assert obs.failure_penalty == "Speed -2"
        assert obs.tags == ["road", "hazard"]

    def test_empty_name_rejected(self):
        with pytest.raises(ValueError, match="not be empty"):
            ChaseObstacle(name="  ")


class TestChaseEventFlavor:
    def test_minimal(self):
        ef = ChaseEventFlavor(event="gap_widens")
        assert ef.event == "gap_widens"
        assert ef.descriptions == []

    def test_with_descriptions(self):
        ef = ChaseEventFlavor(
            event="gap_widens",
            descriptions=["The road opens up", "Dust settles behind"],
        )
        assert len(ef.descriptions) == 2

    def test_empty_event_rejected(self):
        with pytest.raises(ValueError, match="not be empty"):
            ChaseEventFlavor(event="")


class TestBeatVocabulary:
    def test_empty(self):
        vocab = BeatVocabulary()
        assert vocab.obstacles == []
        assert vocab.event_flavor == []
        assert vocab.decision_framings == []
        assert vocab.chase_modes == []

    def test_full(self):
        vocab = BeatVocabulary(
            obstacles=[ChaseObstacle(name="Oil slick", stat_check="Grip")],
            event_flavor=[
                ChaseEventFlavor(event="gap_widens", descriptions=["Gone!"])
            ],
            decision_framings=["Fork in the road"],
            chase_modes=["vehicular", "foot"],
        )
        assert len(vocab.obstacles) == 1
        assert len(vocab.event_flavor) == 1
        assert vocab.chase_modes == ["vehicular", "foot"]


# ---------------------------------------------------------------------------
# PromptExtensions.chase field
# ---------------------------------------------------------------------------


class TestPromptExtensionsChase:
    def test_chase_field_exists(self):
        pe = PromptExtensions()
        assert pe.chase == ""

    def test_chase_field_set(self):
        pe = PromptExtensions(chase="Chases are vehicular and cinematic.")
        assert "vehicular" in pe.chase


# ---------------------------------------------------------------------------
# Genre pack YAML loading
# ---------------------------------------------------------------------------


class TestBeatVocabularyYaml:
    @pytest.fixture
    def road_warrior_vocab(self) -> BeatVocabulary:
        path = Path("genre_packs/road_warrior/beat_vocabulary.yaml")
        if not path.exists():
            pytest.skip("road_warrior beat_vocabulary.yaml not found")
        with open(path) as f:
            data = yaml.safe_load(f)
        return BeatVocabulary(**data)

    @pytest.fixture
    def low_fantasy_vocab(self) -> BeatVocabulary:
        path = Path("genre_packs/low_fantasy/beat_vocabulary.yaml")
        if not path.exists():
            pytest.skip("low_fantasy beat_vocabulary.yaml not found")
        with open(path) as f:
            data = yaml.safe_load(f)
        return BeatVocabulary(**data)

    def test_road_warrior_has_obstacles(self, road_warrior_vocab: BeatVocabulary):
        assert len(road_warrior_vocab.obstacles) >= 5
        names = [o.name for o in road_warrior_vocab.obstacles]
        assert "Oil slick" in names

    def test_road_warrior_obstacles_have_stat_checks(
        self, road_warrior_vocab: BeatVocabulary
    ):
        """Most obstacles should carry stat checks — they're mechanical, not just flavor."""
        with_checks = [o for o in road_warrior_vocab.obstacles if o.stat_check]
        assert len(with_checks) >= len(road_warrior_vocab.obstacles) // 2

    def test_road_warrior_has_event_flavor(self, road_warrior_vocab: BeatVocabulary):
        assert len(road_warrior_vocab.event_flavor) >= 4
        events = [ef.event for ef in road_warrior_vocab.event_flavor]
        assert "gap_widens" in events
        assert "near_catch" in events

    def test_road_warrior_event_flavor_has_descriptions(
        self, road_warrior_vocab: BeatVocabulary
    ):
        for ef in road_warrior_vocab.event_flavor:
            assert len(ef.descriptions) >= 2, f"{ef.event} needs >= 2 descriptions"

    def test_road_warrior_has_decision_framings(
        self, road_warrior_vocab: BeatVocabulary
    ):
        assert len(road_warrior_vocab.decision_framings) >= 3

    def test_road_warrior_has_vehicular_mode(self, road_warrior_vocab: BeatVocabulary):
        assert "vehicular" in road_warrior_vocab.chase_modes

    def test_low_fantasy_has_obstacles(self, low_fantasy_vocab: BeatVocabulary):
        assert len(low_fantasy_vocab.obstacles) >= 5
        names = [o.name for o in low_fantasy_vocab.obstacles]
        assert "Fallen tree" in names

    def test_low_fantasy_has_foot_mode(self, low_fantasy_vocab: BeatVocabulary):
        assert "foot" in low_fantasy_vocab.chase_modes

    def test_low_fantasy_no_vehicular(self, low_fantasy_vocab: BeatVocabulary):
        assert "vehicular" not in low_fantasy_vocab.chase_modes


# ---------------------------------------------------------------------------
# Chase agent context formatting
# ---------------------------------------------------------------------------


class TestFormatBeatVocabularyContext:
    def test_none_returns_empty(self):
        from sidequest.agents.chase import format_beat_vocabulary_context

        assert format_beat_vocabulary_context(None) == ""

    def test_empty_vocab_returns_empty(self):
        from sidequest.agents.chase import format_beat_vocabulary_context

        assert format_beat_vocabulary_context(BeatVocabulary()) == ""

    def test_obstacles_formatted(self):
        from sidequest.agents.chase import format_beat_vocabulary_context

        vocab = BeatVocabulary(
            obstacles=[
                ChaseObstacle(
                    name="Oil slick",
                    stat_check="Grip",
                    failure_penalty="Speed -2",
                    description="Fuel on the road",
                )
            ]
        )
        ctx = format_beat_vocabulary_context(vocab)
        assert "Oil slick" in ctx
        assert "Grip" in ctx
        assert "Speed -2" in ctx
        assert "Genre Obstacles" in ctx

    def test_event_flavor_formatted(self):
        from sidequest.agents.chase import format_beat_vocabulary_context

        vocab = BeatVocabulary(
            event_flavor=[
                ChaseEventFlavor(
                    event="gap_widens",
                    descriptions=["The road opens up", "Dust settles behind"],
                )
            ]
        )
        ctx = format_beat_vocabulary_context(vocab)
        assert "gap_widens" in ctx
        assert "The road opens up" in ctx

    def test_decision_framings_formatted(self):
        from sidequest.agents.chase import format_beat_vocabulary_context

        vocab = BeatVocabulary(decision_framings=["Fork in the road"])
        ctx = format_beat_vocabulary_context(vocab)
        assert "Fork in the road" in ctx

    def test_chase_modes_formatted(self):
        from sidequest.agents.chase import format_beat_vocabulary_context

        vocab = BeatVocabulary(chase_modes=["vehicular", "foot"])
        ctx = format_beat_vocabulary_context(vocab)
        assert "vehicular" in ctx
        assert "foot" in ctx


# ---------------------------------------------------------------------------
# GenrePack.beat_vocabulary field
# ---------------------------------------------------------------------------


class TestGenrePackBeatVocabulary:
    def test_genre_pack_has_beat_vocabulary_field(self):
        from sidequest.genre.models import GenrePack

        fields = GenrePack.model_fields
        assert "beat_vocabulary" in fields

    def test_genre_pack_beat_vocabulary_defaults_none(self):
        """beat_vocabulary is optional — genre packs without it get None."""
        from sidequest.genre.models import GenrePack

        field = GenrePack.model_fields["beat_vocabulary"]
        assert field.default is None


# ---------------------------------------------------------------------------
# Loader integration
# ---------------------------------------------------------------------------


class TestBeatVocabularyLoader:
    def test_beat_vocabulary_in_file_map(self):
        from sidequest.genre.loader import _FILE_MAP

        assert "beat_vocabulary.yaml" in _FILE_MAP
        model_class, field_name, is_required, is_list, item_class = _FILE_MAP[
            "beat_vocabulary.yaml"
        ]
        assert field_name == "beat_vocabulary"
        assert is_required is False
        assert is_list is False

"""Tests for progression models — AffinityState, ProgressionState on Character.

Story 24-1: Core progression models
TDD RED phase — these tests should FAIL until implementation is complete.

Acceptance criteria:
  AC1: AffinityState model exists with correct fields and defaults
  AC2: ProgressionState model exists with correct fields and defaults
  AC3: Character.progression field is present with a safe default
  AC4: ProgressionState serializes and deserializes correctly
  AC5: GameState save/load preserves progression data end-to-end
"""

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from sidequest.game.character import AffinityState, Character, ProgressionState
from sidequest.game.state import GameState


# ---------------------------------------------------------------------------
# AC1: AffinityState model exists with correct fields and defaults
# ---------------------------------------------------------------------------


class TestAffinityState:
    """AC1: AffinityState is a BaseModel with name, tier, progress."""

    def test_minimal_construction_defaults(self):
        """name is required; tier and progress default to 0."""
        aff = AffinityState(name="Shadow")
        assert aff.name == "Shadow"
        assert aff.tier == 0
        assert aff.progress == 0

    def test_full_construction(self):
        """All fields can be set explicitly."""
        aff = AffinityState(name="Iron", tier=2, progress=5)
        assert aff.name == "Iron"
        assert aff.tier == 2
        assert aff.progress == 5

    def test_model_dump_matches_expected_shape(self):
        """model_dump returns the exact dict shape downstream stories expect."""
        aff = AffinityState(name="Shadow")
        dumped = aff.model_dump()
        assert dumped == {"name": "Shadow", "tier": 0, "progress": 0}

    def test_name_is_required(self):
        """AffinityState without name raises ValidationError."""
        with pytest.raises(ValidationError):
            AffinityState()  # type: ignore[call-arg]

    def test_tier_zero_is_valid(self):
        """0 must not be falsy-filtered — it means Unawakened."""
        aff = AffinityState(name="Wild", tier=0)
        assert aff.tier == 0

    def test_progress_zero_is_valid(self):
        """0 progress is a valid starting state."""
        aff = AffinityState(name="Lore", progress=0)
        assert aff.progress == 0

    def test_affinity_name_accepts_any_string(self):
        """No enum constraint — genre packs define valid names."""
        aff = AffinityState(name="Silver Tongue")
        assert aff.name == "Silver Tongue"

    def test_affinity_is_basemodel(self):
        """Must be a Pydantic BaseModel, not a dataclass or dict."""
        from pydantic import BaseModel

        assert issubclass(AffinityState, BaseModel)


# ---------------------------------------------------------------------------
# AC2: ProgressionState model exists with correct fields and defaults
# ---------------------------------------------------------------------------


class TestProgressionState:
    """AC2: ProgressionState is a BaseModel with affinities, milestones, milestone_count."""

    def test_empty_construction_defaults(self):
        """All fields default to empty/zero."""
        prog = ProgressionState()
        assert prog.affinities == []
        assert prog.milestones == []
        assert prog.milestone_count == 0

    def test_full_construction(self):
        """All fields can be set explicitly."""
        prog = ProgressionState(
            affinities=[AffinityState(name="Wild", tier=1, progress=3)],
            milestones=["survival:first kill"],
            milestone_count=1,
        )
        assert len(prog.affinities) == 1
        assert prog.affinities[0].name == "Wild"
        assert prog.affinities[0].tier == 1
        assert prog.affinities[0].progress == 3
        assert prog.milestones == ["survival:first kill"]
        assert prog.milestone_count == 1

    def test_model_dump_matches_expected_shape(self):
        """model_dump returns the exact dict shape for serialization."""
        prog = ProgressionState()
        dumped = prog.model_dump()
        assert dumped == {"affinities": [], "milestones": [], "milestone_count": 0}

    def test_milestones_are_raw_strings(self):
        """No format validation — agents enforce the category:label convention."""
        prog = ProgressionState(milestones=["anything goes", "no colon needed"])
        assert len(prog.milestones) == 2

    def test_milestone_count_can_diverge_from_len_milestones(self):
        """milestone_count is a counter that resets on level-up; milestones is full history."""
        prog = ProgressionState(
            milestones=["a", "b", "c", "d"],
            milestone_count=1,  # reset after a level-up
        )
        assert len(prog.milestones) == 4
        assert prog.milestone_count == 1

    def test_multiple_affinities(self):
        """Can hold many affinities at different tiers."""
        affs = [
            AffinityState(name="Iron", tier=3, progress=0),
            AffinityState(name="Shadow", tier=1, progress=7),
            AffinityState(name="Lore", tier=0, progress=2),
        ]
        prog = ProgressionState(affinities=affs)
        assert len(prog.affinities) == 3
        assert prog.affinities[0].tier == 3
        assert prog.affinities[1].progress == 7

    def test_progression_is_basemodel(self):
        """Must be a Pydantic BaseModel, not a dataclass or dict."""
        from pydantic import BaseModel

        assert issubclass(ProgressionState, BaseModel)


# ---------------------------------------------------------------------------
# AC3: Character.progression field is present with a safe default
# ---------------------------------------------------------------------------


class TestCharacterProgressionField:
    """AC3: Character has a progression field that defaults safely."""

    def test_default_progression_on_minimal_character(self):
        """Character(name='X') gets a default empty ProgressionState."""
        char = Character(name="Elara")
        assert isinstance(char.progression, ProgressionState)
        assert char.progression.affinities == []
        assert char.progression.milestones == []
        assert char.progression.milestone_count == 0

    def test_explicit_progression(self):
        """Can set progression at construction time."""
        prog = ProgressionState(
            affinities=[AffinityState(name="Iron", tier=1, progress=4)],
        )
        char = Character(name="Kael", progression=prog)
        assert char.progression.affinities[0].name == "Iron"
        assert char.progression.affinities[0].tier == 1

    def test_progression_is_not_none(self):
        """progression is a ProgressionState instance, never None."""
        char = Character(name="Test")
        assert char.progression is not None
        assert isinstance(char.progression, ProgressionState)

    def test_independent_default_instances(self):
        """Two characters get independent ProgressionState instances (default_factory)."""
        char1 = Character(name="Alpha")
        char2 = Character(name="Beta")
        char1.progression.milestone_count = 5
        assert char2.progression.milestone_count == 0

    def test_existing_character_construction_unaffected(self):
        """Existing Character(name=..., char_class=...) patterns still work."""
        char = Character(
            name="Kael",
            char_class="Ranger",
            race="Elf",
            level=3,
            hp=24,
            max_hp=30,
            ac=14,
        )
        assert char.name == "Kael"
        assert char.char_class == "Ranger"
        assert isinstance(char.progression, ProgressionState)


# ---------------------------------------------------------------------------
# AC4: ProgressionState serializes and deserializes correctly
# ---------------------------------------------------------------------------


class TestProgressionSerialization:
    """AC4: JSON round-trip through model_dump_json / model_validate_json."""

    def test_character_round_trip_with_populated_progression(self):
        """Full round-trip preserves all progression data."""
        prog = ProgressionState(
            affinities=[
                AffinityState(name="Iron", tier=2, progress=5),
                AffinityState(name="Shadow", tier=1, progress=3),
            ],
            milestones=["survival:bridge ambush", "discovery:ancient rune"],
            milestone_count=2,
        )
        char = Character(name="Kael", progression=prog)
        restored = Character.model_validate_json(char.model_dump_json())
        assert restored == char

    def test_serialized_json_has_progression_key(self):
        """The serialized JSON contains the progression structure."""
        char = Character(
            name="Test",
            progression=ProgressionState(
                affinities=[AffinityState(name="Wild", tier=1, progress=2)],
                milestones=["growth:inner peace"],
                milestone_count=1,
            ),
        )
        data = json.loads(char.model_dump_json())
        assert "progression" in data
        assert "affinities" in data["progression"]
        assert "milestones" in data["progression"]
        assert "milestone_count" in data["progression"]

    def test_serialized_affinity_has_all_keys(self):
        """Each affinity in JSON has name, tier, and progress."""
        char = Character(
            name="Test",
            progression=ProgressionState(
                affinities=[AffinityState(name="Craft", tier=0, progress=1)]
            ),
        )
        data = json.loads(char.model_dump_json())
        aff = data["progression"]["affinities"][0]
        assert set(aff.keys()) == {"name", "tier", "progress"}

    def test_empty_progression_round_trip(self):
        """Default empty ProgressionState survives round-trip."""
        char = Character(name="Empty")
        restored = Character.model_validate_json(char.model_dump_json())
        assert restored.progression == ProgressionState()

    def test_empty_progression_present_in_json(self):
        """progression key is in JSON even when empty — not omitted."""
        char = Character(name="Empty")
        data = json.loads(char.model_dump_json())
        assert "progression" in data

    def test_old_save_without_progression_loads_with_default(self):
        """Pre-progression save files (no 'progression' key) load with defaults."""
        old_json = '{"name": "Elara", "char_class": "Fighter"}'
        char = Character.model_validate_json(old_json)
        assert isinstance(char.progression, ProgressionState)
        assert char.progression == ProgressionState()


# ---------------------------------------------------------------------------
# AC5: GameState save/load preserves progression data end-to-end
# ---------------------------------------------------------------------------


class TestGameStateProgressionPersistence:
    """AC5: GameState containing characters with progression survives save/load."""

    def test_save_load_preserves_affinities(self, tmp_path: Path):
        """Affinity tiers and progress survive GameState save/load."""
        char = Character(
            name="Kael",
            progression=ProgressionState(
                affinities=[
                    AffinityState(name="Iron", tier=2, progress=7),
                    AffinityState(name="Shadow", tier=1, progress=3),
                ],
            ),
        )
        state = GameState(characters=[char])
        save_path = tmp_path / "state.json"
        state.save(save_path)
        restored = GameState.load(save_path)
        prog = restored.characters[0].progression
        assert len(prog.affinities) == 2
        assert prog.affinities[0].name == "Iron"
        assert prog.affinities[0].tier == 2
        assert prog.affinities[0].progress == 7
        assert prog.affinities[1].name == "Shadow"

    def test_save_load_preserves_milestones(self, tmp_path: Path):
        """Milestone list and count survive GameState save/load."""
        char = Character(
            name="Mira",
            progression=ProgressionState(
                milestones=[
                    "survival:bridge ambush",
                    "connection:befriended the blacksmith",
                ],
                milestone_count=2,
            ),
        )
        state = GameState(characters=[char])
        save_path = tmp_path / "state.json"
        state.save(save_path)
        restored = GameState.load(save_path)
        prog = restored.characters[0].progression
        assert prog.milestones == [
            "survival:bridge ambush",
            "connection:befriended the blacksmith",
        ]
        assert prog.milestone_count == 2

    def test_save_load_empty_progression(self, tmp_path: Path):
        """Characters with default empty progression survive save/load."""
        char = Character(name="NewPlayer")
        state = GameState(characters=[char])
        save_path = tmp_path / "state.json"
        state.save(save_path)
        restored = GameState.load(save_path)
        prog = restored.characters[0].progression
        assert isinstance(prog, ProgressionState)
        assert prog.affinities == []
        assert prog.milestones == []
        assert prog.milestone_count == 0

    def test_save_load_multiple_characters_independent_progression(
        self, tmp_path: Path
    ):
        """Each character's progression is independent after save/load."""
        char1 = Character(
            name="Fighter",
            progression=ProgressionState(
                affinities=[AffinityState(name="Iron", tier=3)],
                milestone_count=5,
            ),
        )
        char2 = Character(
            name="Rogue",
            progression=ProgressionState(
                affinities=[AffinityState(name="Shadow", tier=2)],
                milestone_count=2,
            ),
        )
        state = GameState(characters=[char1, char2])
        save_path = tmp_path / "state.json"
        state.save(save_path)
        restored = GameState.load(save_path)
        assert restored.characters[0].progression.affinities[0].name == "Iron"
        assert restored.characters[0].progression.affinities[0].tier == 3
        assert restored.characters[1].progression.affinities[0].name == "Shadow"
        assert restored.characters[1].progression.affinities[0].tier == 2

"""Tests for mode selection UI — creation mode prompt before first scene.

Story 18-10: Mode selection UI (2pts)
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: Mode selection step exists — CharacterBuilder presents mode choice before first scene
  AC2: Default is Quick Start — CharacterBuilder(genre_pack) without mode defaults to QUICK_START
  AC3: Mode stored on builder — after selection, builder.mode is set and accessible
  AC4: Guided and Freeform stub gracefully — selecting unimplemented modes falls back to
       QUICK_START with a message
"""

import pytest

from sidequest.game.character_builder import (
    BuilderState,
    CharacterBuilder,
    InvalidChoiceError,
)
from sidequest.genre.models import (
    CharCreationChoice,
    CharCreationScene,
    GenrePack,
    Lore,
    PackMeta,
    PromptExtensions,
    RulesConfig,
    StatGenMethod,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _make_genre_pack(
    *,
    scenes: list[CharCreationScene] | None = None,
) -> GenrePack:
    """Build a minimal GenrePack for testing mode selection."""
    if scenes is None:
        scenes = [
            CharCreationScene(
                id="race",
                title="Choose Your Heritage",
                narration="The world awaits your origin.",
                prompt="Choose your race",
                choices=[
                    CharCreationChoice(
                        label="Human",
                        description="A versatile race",
                        mechanical_effects={"race_hint": "Human"},
                    ),
                    CharCreationChoice(
                        label="Dwarf",
                        description="A sturdy race",
                        mechanical_effects={"race_hint": "Dwarf"},
                    ),
                ],
            ),
            CharCreationScene(
                id="class",
                title="Choose Your Path",
                narration="Your calling beckons.",
                prompt="Choose your class",
                choices=[
                    CharCreationChoice(
                        label="Fighter",
                        description="A warrior",
                        mechanical_effects={"class_hint": "Fighter"},
                    ),
                ],
            ),
        ]

    return GenrePack(
        meta=PackMeta(
            name="test_pack",
            version="1.0.0",
            description="Test genre pack",
        ),
        lore=Lore(world_name="Testland"),
        rules=RulesConfig(
            stat_generation=StatGenMethod.POINT_BUY,
            point_buy_budget=27,
            allowed_classes=["Fighter"],
            allowed_races=["Human", "Dwarf"],
            default_class="Fighter",
            default_race="Human",
            default_hp=10,
            default_ac=10,
            class_hp_bases={"Fighter": 10},
            ability_score_names=["STR", "DEX", "CON", "INT", "WIS", "CHA"],
        ),
        prompts=PromptExtensions(),
        char_creation=scenes,
    )


@pytest.fixture
def genre_pack() -> GenrePack:
    return _make_genre_pack()


@pytest.fixture
def builder(genre_pack: GenrePack) -> CharacterBuilder:
    return CharacterBuilder(genre_pack)


# ---------------------------------------------------------------------------
# AC1: CreationMode enum exists with three modes
# ---------------------------------------------------------------------------


class TestCreationModeEnum:
    """CreationMode enum is importable and has the expected values."""

    def test_creation_mode_importable(self):
        """CreationMode can be imported from character_builder."""
        from sidequest.game.character_builder import CreationMode

        assert CreationMode is not None

    def test_creation_mode_has_quick_start(self):
        """CreationMode.QUICK_START exists."""
        from sidequest.game.character_builder import CreationMode

        assert CreationMode.QUICK_START.value == "quick_start"

    def test_creation_mode_has_guided(self):
        """CreationMode.GUIDED exists."""
        from sidequest.game.character_builder import CreationMode

        assert CreationMode.GUIDED.value == "guided"

    def test_creation_mode_has_freeform(self):
        """CreationMode.FREEFORM exists."""
        from sidequest.game.character_builder import CreationMode

        assert CreationMode.FREEFORM.value == "freeform"

    def test_creation_mode_is_str_enum(self):
        """CreationMode is a string enum for serialization."""
        from sidequest.game.character_builder import CreationMode

        assert isinstance(CreationMode.QUICK_START, str)
        assert CreationMode.QUICK_START == "quick_start"


# ---------------------------------------------------------------------------
# AC1: SELECTING_MODE state in BuilderState
# ---------------------------------------------------------------------------


class TestSelectingModeState:
    """BuilderState includes SELECTING_MODE before IN_PROGRESS."""

    def test_selecting_mode_state_exists(self):
        """BuilderState.SELECTING_MODE is a valid state."""
        assert hasattr(BuilderState, "SELECTING_MODE")
        assert BuilderState.SELECTING_MODE.value == "selecting_mode"


# ---------------------------------------------------------------------------
# AC2: Default is Quick Start
# ---------------------------------------------------------------------------


class TestDefaultMode:
    """CharacterBuilder defaults to QUICK_START when no mode specified."""

    def test_default_mode_is_quick_start(self, builder: CharacterBuilder):
        """Builder without explicit mode defaults to QUICK_START."""
        from sidequest.game.character_builder import CreationMode

        assert builder.mode == CreationMode.QUICK_START

    def test_default_starts_normally(self, builder: CharacterBuilder):
        """Default mode builder starts and returns first scene."""
        scene = builder.start()
        assert scene is not None
        assert builder.state == BuilderState.IN_PROGRESS
        assert scene.id == "race"


# ---------------------------------------------------------------------------
# AC3: Mode stored on builder and accessible
# ---------------------------------------------------------------------------


class TestModeStorage:
    """After construction, builder.mode reflects the chosen creation mode."""

    def test_explicit_quick_start(self, genre_pack: GenrePack):
        """Explicit QUICK_START mode is stored."""
        from sidequest.game.character_builder import CreationMode

        builder = CharacterBuilder(genre_pack, mode=CreationMode.QUICK_START)
        assert builder.mode == CreationMode.QUICK_START

    def test_explicit_guided(self, genre_pack: GenrePack):
        """Explicit GUIDED mode is stored."""
        from sidequest.game.character_builder import CreationMode

        builder = CharacterBuilder(genre_pack, mode=CreationMode.GUIDED)
        assert builder.mode == CreationMode.GUIDED

    def test_explicit_freeform(self, genre_pack: GenrePack):
        """Explicit FREEFORM mode is stored."""
        from sidequest.game.character_builder import CreationMode

        builder = CharacterBuilder(genre_pack, mode=CreationMode.FREEFORM)
        assert builder.mode == CreationMode.FREEFORM

    def test_mode_persists_after_start(self, genre_pack: GenrePack):
        """Mode doesn't change when builder transitions to IN_PROGRESS."""
        from sidequest.game.character_builder import CreationMode

        builder = CharacterBuilder(genre_pack, mode=CreationMode.FREEFORM)
        builder.start()
        assert builder.mode == CreationMode.FREEFORM


# ---------------------------------------------------------------------------
# AC4: Guided and Freeform stub gracefully
# ---------------------------------------------------------------------------


class TestUnimplementedModeStub:
    """Selecting unimplemented modes falls back to QUICK_START with a message."""

    def test_guided_falls_back_to_quick_start(self, genre_pack: GenrePack):
        """GUIDED mode start() behaves like QUICK_START (scenes still work)."""
        from sidequest.game.character_builder import CreationMode

        builder = CharacterBuilder(genre_pack, mode=CreationMode.GUIDED)
        scene = builder.start()
        # Should still return first scene — falls back to quick start behavior
        assert scene is not None
        assert builder.state == BuilderState.IN_PROGRESS

    def test_freeform_falls_back_to_quick_start(self, genre_pack: GenrePack):
        """FREEFORM mode start() behaves like QUICK_START (scenes still work)."""
        from sidequest.game.character_builder import CreationMode

        builder = CharacterBuilder(genre_pack, mode=CreationMode.FREEFORM)
        scene = builder.start()
        assert scene is not None
        assert builder.state == BuilderState.IN_PROGRESS

    def test_stub_returns_fallback_message(self, genre_pack: GenrePack):
        """Unimplemented mode start() returns a fallback message indicating stub."""
        from sidequest.game.character_builder import CreationMode

        builder = CharacterBuilder(genre_pack, mode=CreationMode.GUIDED)
        result = builder.start()
        # The builder should indicate this mode is stubbed — check for
        # a fallback_message attribute or similar mechanism
        assert builder.fallback_message is not None
        assert "coming soon" in builder.fallback_message.lower()

    def test_quick_start_has_no_fallback_message(self, genre_pack: GenrePack):
        """QUICK_START is implemented — no fallback message."""
        from sidequest.game.character_builder import CreationMode

        builder = CharacterBuilder(genre_pack, mode=CreationMode.QUICK_START)
        builder.start()
        assert builder.fallback_message is None


# ---------------------------------------------------------------------------
# Serialization roundtrip — mode persists through to_dict/from_dict
# ---------------------------------------------------------------------------


class TestModeSerialization:
    """CreationMode survives serialization roundtrip."""

    def test_mode_in_to_dict(self, genre_pack: GenrePack):
        """to_dict includes the creation mode."""
        from sidequest.game.character_builder import CreationMode

        builder = CharacterBuilder(genre_pack, mode=CreationMode.FREEFORM)
        data = builder.to_dict()
        assert "mode" in data
        assert data["mode"] == "freeform"

    def test_mode_restored_from_dict(self, genre_pack: GenrePack):
        """from_dict restores the creation mode."""
        from sidequest.game.character_builder import CreationMode

        builder = CharacterBuilder(genre_pack, mode=CreationMode.GUIDED)
        data = builder.to_dict()
        restored = CharacterBuilder.from_dict(data, genre_pack)
        assert restored.mode == CreationMode.GUIDED



# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


class TestModeEdgeCases:
    """Edge cases for mode selection."""

    def test_invalid_mode_value_rejected(self, genre_pack: GenrePack):
        """Passing an invalid string as mode raises an error."""
        with pytest.raises((ValueError, KeyError)):
            CharacterBuilder(genre_pack, mode="invalid_mode")

    def test_mode_immutable_after_start(self, genre_pack: GenrePack):
        """Mode cannot be changed after builder has started."""
        from sidequest.game.character_builder import CreationMode

        builder = CharacterBuilder(genre_pack, mode=CreationMode.QUICK_START)
        builder.start()
        # Attempting to set mode after start should raise or be rejected
        with pytest.raises((AttributeError, InvalidChoiceError)):
            builder.mode = CreationMode.FREEFORM

    def test_empty_scenes_with_mode(self, genre_pack: GenrePack):
        """Builder with no scenes still respects mode selection."""
        from sidequest.game.character_builder import CreationMode

        empty_pack = _make_genre_pack(scenes=[])
        builder = CharacterBuilder(empty_pack, mode=CreationMode.GUIDED)
        assert builder.mode == CreationMode.GUIDED
        result = builder.start()
        # Empty scenes → goes to CONFIRMATION
        assert result is None
        assert builder.state == BuilderState.CONFIRMATION

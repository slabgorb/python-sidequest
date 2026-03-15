"""Tests for Character Creation Scene Definitions — Low Fantasy.

Story 2-5: char_creation.yaml has full scene definitions (3pts, TDD RED).

Acceptance criteria:
  AC1: char_creation.yaml contains 5 scenes: Origins, Crucible, Companion, The Road, Confirmation
  AC2: Each scene has id, title, narration (2-4 paragraphs), choices (3-4), allows_freeform: true
  AC3: Each choice has label, description, mechanical_effects with specific mappings
  AC4: Origins -> race_hint + background; Crucible -> class_hint + personality_trait
  AC5: Companion -> relationship + personality_trait; The Road -> goals + emotional_state
  AC6: Confirmation has no choices — narrative summary template
  AC7: All mechanical effects use values from rules.yaml allowed_classes/allowed_races only
  AC8: YAML validates against CharCreationScene schema from E2-1
"""

import pytest

from sidequest.genre.loader import GenrePackLoader
from sidequest.genre.models import CharCreationScene, GenrePack
from sidequest.game.character_builder import CharacterBuilder, BuilderState


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def genre_pack() -> GenrePack:
    """Load the real low_fantasy genre pack."""
    loader = GenrePackLoader()
    return loader.load("low_fantasy")


@pytest.fixture(scope="module")
def scenes(genre_pack: GenrePack) -> list[CharCreationScene]:
    return genre_pack.char_creation


@pytest.fixture(scope="module")
def scenes_by_id(scenes: list[CharCreationScene]) -> dict[str, CharCreationScene]:
    return {s.id: s for s in scenes}


@pytest.fixture(scope="module")
def allowed_classes(genre_pack: GenrePack) -> list[str]:
    return genre_pack.rules.allowed_classes


@pytest.fixture(scope="module")
def allowed_races(genre_pack: GenrePack) -> list[str]:
    return genre_pack.rules.allowed_races


# ---------------------------------------------------------------------------
# AC1: 5 scenes with correct IDs
# ---------------------------------------------------------------------------


EXPECTED_SCENE_IDS = ["origins", "crucible", "companion", "the_road", "confirmation"]


class TestSceneCount:
    def test_pack_has_five_scenes(self, scenes):
        assert len(scenes) == 5, f"Expected 5 scenes, got {len(scenes)}: {[s.id for s in scenes]}"

    def test_scene_ids_match_spec(self, scenes):
        actual_ids = [s.id for s in scenes]
        assert actual_ids == EXPECTED_SCENE_IDS, (
            f"Expected scene IDs {EXPECTED_SCENE_IDS}, got {actual_ids}"
        )

    def test_each_scene_has_title(self, scenes):
        for scene in scenes:
            assert scene.title, f"Scene '{scene.id}' has empty title"


# ---------------------------------------------------------------------------
# AC2: Each scene has narration (2-4 paragraphs), choices, allows_freeform
# ---------------------------------------------------------------------------


class TestSceneStructure:
    """Every non-confirmation scene must have rich narration, choices, and freeform."""

    @pytest.mark.parametrize("scene_id", ["origins", "crucible", "companion", "the_road"])
    def test_scene_has_narration(self, scenes_by_id, scene_id):
        scene = scenes_by_id[scene_id]
        assert scene.narration, f"Scene '{scene_id}' has empty narration"

    @pytest.mark.parametrize("scene_id", ["origins", "crucible", "companion", "the_road"])
    def test_narration_is_multiline(self, scenes_by_id, scene_id):
        """Narration should be 2-4 paragraphs of evocative prose, not a single line."""
        scene = scenes_by_id[scene_id]
        # At least 2 paragraphs means at least one double-newline or substantial text
        paragraphs = [p.strip() for p in scene.narration.split("\n\n") if p.strip()]
        assert len(paragraphs) >= 2, (
            f"Scene '{scene_id}' narration has {len(paragraphs)} paragraph(s), expected >= 2"
        )

    @pytest.mark.parametrize("scene_id", ["origins", "crucible", "companion", "the_road"])
    def test_scene_has_choices(self, scenes_by_id, scene_id):
        scene = scenes_by_id[scene_id]
        assert len(scene.choices) >= 3, (
            f"Scene '{scene_id}' has {len(scene.choices)} choices, expected >= 3"
        )

    @pytest.mark.parametrize("scene_id", ["origins", "crucible", "companion", "the_road"])
    def test_scene_has_at_most_four_choices(self, scenes_by_id, scene_id):
        scene = scenes_by_id[scene_id]
        assert len(scene.choices) <= 4, (
            f"Scene '{scene_id}' has {len(scene.choices)} choices, expected <= 4"
        )

    @pytest.mark.parametrize("scene_id", ["origins", "crucible", "companion", "the_road"])
    def test_scene_allows_freeform(self, scenes_by_id, scene_id):
        scene = scenes_by_id[scene_id]
        assert scene.allows_freeform is True, (
            f"Scene '{scene_id}' should allow freeform input"
        )


# ---------------------------------------------------------------------------
# AC3: Each choice has label, description, and mechanical_effects
# ---------------------------------------------------------------------------


class TestChoiceStructure:
    """Every choice must have label, description (1-2 sentences), and effects."""

    @pytest.mark.parametrize("scene_id", ["origins", "crucible", "companion", "the_road"])
    def test_choices_have_labels(self, scenes_by_id, scene_id):
        scene = scenes_by_id[scene_id]
        for i, choice in enumerate(scene.choices):
            assert choice.label, (
                f"Scene '{scene_id}', choice {i} has empty label"
            )

    @pytest.mark.parametrize("scene_id", ["origins", "crucible", "companion", "the_road"])
    def test_choices_have_descriptions(self, scenes_by_id, scene_id):
        scene = scenes_by_id[scene_id]
        for i, choice in enumerate(scene.choices):
            assert choice.description, (
                f"Scene '{scene_id}', choice {i} has empty description"
            )

    @pytest.mark.parametrize("scene_id", ["origins", "crucible", "companion", "the_road"])
    def test_choices_have_mechanical_effects(self, scenes_by_id, scene_id):
        scene = scenes_by_id[scene_id]
        for i, choice in enumerate(scene.choices):
            assert choice.mechanical_effects, (
                f"Scene '{scene_id}', choice {i} has empty mechanical_effects"
            )


# ---------------------------------------------------------------------------
# AC4: Origins -> race_hint + background; Crucible -> class_hint + personality_trait
# ---------------------------------------------------------------------------


class TestOriginsEffects:
    """Origins scene choices must map to race_hint and background."""

    def test_origins_choices_have_race_hint(self, scenes_by_id):
        scene = scenes_by_id["origins"]
        for i, choice in enumerate(scene.choices):
            assert "race_hint" in choice.mechanical_effects, (
                f"Origins choice {i} ('{choice.label}') missing 'race_hint'"
            )

    def test_origins_choices_have_background(self, scenes_by_id):
        scene = scenes_by_id["origins"]
        for i, choice in enumerate(scene.choices):
            assert "background" in choice.mechanical_effects, (
                f"Origins choice {i} ('{choice.label}') missing 'background'"
            )


class TestCrucibleEffects:
    """Crucible scene choices must map to class_hint and personality_trait."""

    def test_crucible_choices_have_class_hint(self, scenes_by_id):
        scene = scenes_by_id["crucible"]
        for i, choice in enumerate(scene.choices):
            assert "class_hint" in choice.mechanical_effects, (
                f"Crucible choice {i} ('{choice.label}') missing 'class_hint'"
            )

    def test_crucible_choices_have_personality_trait(self, scenes_by_id):
        scene = scenes_by_id["crucible"]
        for i, choice in enumerate(scene.choices):
            assert "personality_trait" in choice.mechanical_effects, (
                f"Crucible choice {i} ('{choice.label}') missing 'personality_trait'"
            )


# ---------------------------------------------------------------------------
# AC5: Companion -> relationship + personality_trait; The Road -> goals + emotional_state
# ---------------------------------------------------------------------------


class TestCompanionEffects:
    """Companion scene choices must create a relationship entry and personality_trait."""

    def test_companion_choices_have_relationship(self, scenes_by_id):
        scene = scenes_by_id["companion"]
        for i, choice in enumerate(scene.choices):
            assert "relationship" in choice.mechanical_effects, (
                f"Companion choice {i} ('{choice.label}') missing 'relationship'"
            )

    def test_companion_choices_have_personality_trait(self, scenes_by_id):
        scene = scenes_by_id["companion"]
        for i, choice in enumerate(scene.choices):
            assert "personality_trait" in choice.mechanical_effects, (
                f"Companion choice {i} ('{choice.label}') missing 'personality_trait'"
            )


class TestTheRoadEffects:
    """The Road scene choices must set goals and emotional_state."""

    def test_the_road_choices_have_goals(self, scenes_by_id):
        scene = scenes_by_id["the_road"]
        for i, choice in enumerate(scene.choices):
            assert "goals" in choice.mechanical_effects, (
                f"The Road choice {i} ('{choice.label}') missing 'goals'"
            )

    def test_the_road_choices_have_emotional_state(self, scenes_by_id):
        scene = scenes_by_id["the_road"]
        for i, choice in enumerate(scene.choices):
            assert "emotional_state" in choice.mechanical_effects, (
                f"The Road choice {i} ('{choice.label}') missing 'emotional_state'"
            )


# ---------------------------------------------------------------------------
# AC6: Confirmation scene has no choices — narrative summary template
# ---------------------------------------------------------------------------


class TestConfirmationScene:
    def test_confirmation_has_no_choices(self, scenes_by_id):
        scene = scenes_by_id["confirmation"]
        assert scene.choices == [], (
            f"Confirmation scene should have no choices, got {len(scene.choices)}"
        )

    def test_confirmation_has_narration_template(self, scenes_by_id):
        """Confirmation narration should be a template with placeholders."""
        scene = scenes_by_id["confirmation"]
        assert scene.narration, "Confirmation scene has empty narration"
        # Should contain template placeholders like {name}, {race}, {class}
        assert "{name}" in scene.narration or "{race}" in scene.narration or "{class}" in scene.narration, (
            "Confirmation narration should contain template placeholders ({name}, {race}, {class})"
        )

    def test_confirmation_is_last_scene(self, scenes):
        assert scenes[-1].id == "confirmation"


# ---------------------------------------------------------------------------
# AC7: Mechanical effects use allowed values from rules.yaml only
# ---------------------------------------------------------------------------


class TestMechanicalEffectsValidation:
    """All race_hint and class_hint values must come from rules.yaml."""

    def test_all_race_hints_are_allowed(self, scenes, allowed_races):
        for scene in scenes:
            for choice in scene.choices:
                race_hint = choice.mechanical_effects.get("race_hint")
                if race_hint:
                    assert race_hint in allowed_races, (
                        f"Scene '{scene.id}', choice '{choice.label}': "
                        f"race_hint '{race_hint}' not in allowed_races {allowed_races}"
                    )

    def test_all_class_hints_are_allowed(self, scenes, allowed_classes):
        for scene in scenes:
            for choice in scene.choices:
                class_hint = choice.mechanical_effects.get("class_hint")
                if class_hint:
                    assert class_hint in allowed_classes, (
                        f"Scene '{scene.id}', choice '{choice.label}': "
                        f"class_hint '{class_hint}' not in allowed_classes {allowed_classes}"
                    )


# ---------------------------------------------------------------------------
# AC8: YAML validates against CharCreationScene schema
# ---------------------------------------------------------------------------


class TestSchemaValidation:
    """The loaded scenes must be valid CharCreationScene instances."""

    def test_all_scenes_are_char_creation_scene_instances(self, scenes):
        for scene in scenes:
            assert isinstance(scene, CharCreationScene), (
                f"Scene '{scene.id}' is {type(scene)}, expected CharCreationScene"
            )

    def test_all_scene_ids_are_strings(self, scenes):
        for scene in scenes:
            assert isinstance(scene.id, str) and scene.id.strip(), (
                f"Scene id must be a non-empty string, got '{scene.id}'"
            )


# ---------------------------------------------------------------------------
# Integration: CharacterBuilder consumes the full scene definitions
# ---------------------------------------------------------------------------


class TestBuilderIntegration:
    """The CharacterBuilder should be able to walk through all 5 scenes."""

    def test_builder_loads_all_five_scenes(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        assert len(builder.scenes) == 5

    def test_builder_walks_through_all_scenes_with_choices(self, genre_pack):
        """Pick choice 0 for each scene, verify builder reaches confirmation."""
        builder = CharacterBuilder(genre_pack)
        builder.start()

        # Walk through the 4 content scenes (origins, crucible, companion, the_road)
        for i in range(4):
            scene = builder.current_scene
            assert scene is not None, f"Expected scene at index {i}, got None"
            assert len(scene.choices) >= 1, (
                f"Scene '{scene.id}' has no choices to pick from"
            )
            builder.apply_choice(0)

        # Should now be at confirmation
        assert builder.state == BuilderState.CONFIRMATION

    def test_builder_produces_character_from_full_scenes(self, genre_pack):
        """Full walkthrough: choices through all scenes, build a character."""
        builder = CharacterBuilder(genre_pack)
        builder.set_name("Aldric")
        builder.start()

        # Walk all content scenes
        for _ in range(4):
            builder.apply_choice(0)

        builder.generate_stats()
        character = builder.build()

        assert character.name == "Aldric"
        assert builder.state == BuilderState.COMPLETE

    def test_builder_accumulates_effects_from_scenes(self, genre_pack):
        """After walking through all scenes, builder should have race and class set."""
        builder = CharacterBuilder(genre_pack)
        builder.start()

        for _ in range(4):
            builder.apply_choice(0)

        # Origins should have set race, crucible should have set class
        assert builder.race, "Builder should have race set from origins scene"
        assert builder.char_class, "Builder should have char_class set from crucible scene"

    def test_builder_freeform_through_all_scenes(self, genre_pack):
        """Using freeform input for every scene should also work."""
        builder = CharacterBuilder(genre_pack)
        builder.start()

        for _ in range(4):
            scene = builder.current_scene
            assert scene is not None
            assert scene.allows_freeform, f"Scene '{scene.id}' should allow freeform"
            builder.apply_freeform("A tale of adventure")

        assert builder.state == BuilderState.CONFIRMATION

        builder.set_name("Kael")
        builder.generate_stats()
        character = builder.build()
        assert character.name == "Kael"

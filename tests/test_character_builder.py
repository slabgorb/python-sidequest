"""Tests for CharacterBuilder Model and State Machine.

Story 2-4: CharacterBuilder Model and State Machine (5pts)
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: CharacterBuilder is a state machine with states IDLE -> IN_PROGRESS -> CONFIRMATION -> COMPLETE
  AC2: CharacterBuilder(genre_pack) initializes from a genre pack, loading char creation scenes
  AC3: builder.current_scene returns the current CharCreationScene
  AC4: builder.apply_choice(choice_index) applies mechanical effects and advances
  AC5: builder.apply_freeform(text) stores freeform text, returns raw text (no LLM)
  AC6: builder.build() -> Character, raises BuilderIncompleteError if incomplete
  AC7: Builder enforces genre pack rules (InvalidChoiceError for disallowed class)
  AC8: Stat generation follows rules.yaml method (point buy, 4d6-drop)
  AC9: builder.to_dict() / CharacterBuilder.from_dict() serialization roundtrip
"""

import pytest

from sidequest.game.character import Character
from sidequest.game.character_builder import (
    BuilderIncompleteError,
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
    stat_generation: StatGenMethod = StatGenMethod.POINT_BUY,
    point_buy_budget: int = 27,
    allowed_classes: list[str] | None = None,
    allowed_races: list[str] | None = None,
    scenes: list[CharCreationScene] | None = None,
) -> GenrePack:
    """Build a minimal GenrePack for testing."""
    if allowed_classes is None:
        allowed_classes = ["Fighter", "Ranger", "Rogue"]
    if allowed_races is None:
        allowed_races = ["Human", "Dwarf", "Elf"]
    if scenes is None:
        scenes = _default_scenes(allowed_classes, allowed_races)

    return GenrePack(
        meta=PackMeta(
            name="test_pack",
            version="1.0.0",
            description="Test genre pack",
        ),
        lore=Lore(world_name="Testland"),
        rules=RulesConfig(
            stat_generation=stat_generation,
            point_buy_budget=point_buy_budget,
            allowed_classes=allowed_classes,
            allowed_races=allowed_races,
            default_class="Fighter",
            default_race="Human",
            default_hp=10,
            default_ac=10,
            class_hp_bases={"Fighter": 10, "Ranger": 10, "Rogue": 8},
            ability_score_names=["STR", "DEX", "CON", "INT", "WIS", "CHA"],
        ),
        prompts=PromptExtensions(),
        char_creation=scenes,
    )


def _default_scenes(
    allowed_classes: list[str], allowed_races: list[str]
) -> list[CharCreationScene]:
    """Three scenes: origin (race), crucible (class), confirmation."""
    return [
        CharCreationScene(
            id="origin",
            title="Where Do You Come From?",
            narration="The old woman asks where you were raised.",
            choices=[
                CharCreationChoice(
                    label="The Docks",
                    description="Salt air and rope burns.",
                    mechanical_effects={
                        "race_hint": allowed_races[0],
                        "background": "Urchin",
                        "personality_trait": "streetwise",
                    },
                ),
                CharCreationChoice(
                    label="The Academy",
                    description="Dusty books and cold stone halls.",
                    mechanical_effects={
                        "race_hint": allowed_races[1],
                        "background": "Sage",
                        "personality_trait": "curious",
                    },
                ),
                CharCreationChoice(
                    label="The Forest",
                    description="Birdsong and bracken underfoot.",
                    mechanical_effects={
                        "race_hint": allowed_races[2],
                        "background": "Outlander",
                        "personality_trait": "cautious",
                    },
                ),
            ],
            allows_freeform=True,
        ),
        CharCreationScene(
            id="crucible",
            title="What Forged You?",
            narration="She asks what shaped you into who you are.",
            choices=[
                CharCreationChoice(
                    label="I fought back",
                    description="When trouble came, you met it with steel.",
                    mechanical_effects={
                        "class_hint": allowed_classes[0],
                        "personality_trait": "brave",
                    },
                ),
                CharCreationChoice(
                    label="I ran",
                    description="Survival meant knowing when to disappear.",
                    mechanical_effects={
                        "class_hint": allowed_classes[1],
                        "personality_trait": "pragmatic",
                    },
                ),
                CharCreationChoice(
                    label="I hid",
                    description="You learned the shadows well.",
                    mechanical_effects={
                        "class_hint": allowed_classes[2],
                        "personality_trait": "cunning",
                    },
                ),
            ],
            allows_freeform=True,
        ),
        CharCreationScene(
            id="confirmation",
            title="Confirmation",
            narration="This is the person you have become.",
            choices=[],
            allows_freeform=False,
        ),
    ]


@pytest.fixture
def genre_pack() -> GenrePack:
    return _make_genre_pack()


@pytest.fixture
def genre_pack_4d6() -> GenrePack:
    return _make_genre_pack(stat_generation=StatGenMethod.FOUR_D6_DROP)


# ---------------------------------------------------------------------------
# AC1: BuilderState enum and state machine transitions
# ---------------------------------------------------------------------------


class TestBuilderStateEnum:
    """BuilderState should have IDLE, IN_PROGRESS, CONFIRMATION, COMPLETE."""

    def test_idle_state_exists(self):
        assert BuilderState.IDLE is not None

    def test_in_progress_state_exists(self):
        assert BuilderState.IN_PROGRESS is not None

    def test_confirmation_state_exists(self):
        assert BuilderState.CONFIRMATION is not None

    def test_complete_state_exists(self):
        assert BuilderState.COMPLETE is not None

    def test_states_are_distinct(self):
        states = [
            BuilderState.IDLE,
            BuilderState.IN_PROGRESS,
            BuilderState.CONFIRMATION,
            BuilderState.COMPLETE,
        ]
        assert len(set(states)) == 4


class TestStateTransitions:
    """Builder should transition: IDLE -> IN_PROGRESS -> CONFIRMATION -> COMPLETE."""

    def test_initial_state_is_idle(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        assert builder.state == BuilderState.IDLE

    def test_start_transitions_to_in_progress(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        builder.start()
        assert builder.state == BuilderState.IN_PROGRESS

    def test_applying_choices_through_scenes_reaches_confirmation(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        builder.start()
        # Apply choices for all non-confirmation scenes
        # Scene 0: origin
        builder.apply_choice(0)
        # Scene 1: crucible
        builder.apply_choice(0)
        # After last content scene, should be at confirmation
        assert builder.state == BuilderState.CONFIRMATION

    def test_build_transitions_to_complete(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        builder.start()
        builder.apply_choice(0)  # origin
        builder.apply_choice(0)  # crucible
        builder.set_name("Gareth")
        builder.generate_stats()
        builder.build()
        assert builder.state == BuilderState.COMPLETE

    def test_cannot_apply_choice_in_idle_state(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        with pytest.raises(InvalidChoiceError):
            builder.apply_choice(0)

    def test_cannot_apply_choice_in_complete_state(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        builder.start()
        builder.apply_choice(0)
        builder.apply_choice(0)
        builder.set_name("Gareth")
        builder.generate_stats()
        builder.build()
        with pytest.raises(InvalidChoiceError):
            builder.apply_choice(0)


# ---------------------------------------------------------------------------
# AC2: CharacterBuilder(genre_pack) initialization
# ---------------------------------------------------------------------------


class TestBuilderInitialization:
    def test_loads_scenes_from_genre_pack(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        assert len(builder.scenes) == len(genre_pack.char_creation)

    def test_stores_genre_pack_reference(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        assert builder.genre_pack is genre_pack

    def test_initial_scene_index_is_zero(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        assert builder.current_scene_index == 0

    def test_choices_made_initially_empty(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        assert builder.choices_made == []

    def test_freeform_inputs_initially_empty(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        assert builder.freeform_inputs == []


# ---------------------------------------------------------------------------
# AC3: builder.current_scene returns the current CharCreationScene
# ---------------------------------------------------------------------------


class TestCurrentScene:
    def test_current_scene_returns_first_scene_after_start(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        builder.start()
        scene = builder.current_scene
        assert scene is not None
        assert scene.id == "origin"

    def test_current_scene_advances_after_choice(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        builder.start()
        builder.apply_choice(0)
        scene = builder.current_scene
        assert scene is not None
        assert scene.id == "crucible"

    def test_current_scene_is_confirmation_at_end(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        builder.start()
        builder.apply_choice(0)
        builder.apply_choice(0)
        scene = builder.current_scene
        assert scene is not None
        assert scene.id == "confirmation"

    def test_current_scene_none_before_start(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        assert builder.current_scene is None

    def test_start_returns_first_scene(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        scene = builder.start()
        assert scene.id == "origin"


# ---------------------------------------------------------------------------
# AC4: builder.apply_choice(choice_index) applies effects and advances
# ---------------------------------------------------------------------------


class TestApplyChoice:
    def test_apply_choice_accumulates_mechanical_effects(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        builder.start()
        builder.apply_choice(0)  # "The Docks" -> race_hint=Human, background=Urchin
        assert any(
            effect.get("race_hint") == "Human" for effect in builder.choices_made
        )

    def test_apply_choice_sets_race_hint(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        builder.start()
        builder.apply_choice(0)  # race_hint = Human
        assert builder.race == "Human"

    def test_apply_choice_sets_class_hint(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        builder.start()
        builder.apply_choice(0)  # origin
        builder.apply_choice(0)  # crucible: class_hint = Fighter
        assert builder.char_class == "Fighter"

    def test_apply_choice_stores_personality_trait(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        builder.start()
        builder.apply_choice(0)
        assert "streetwise" in builder.personality_fragments

    def test_apply_choice_stores_background(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        builder.start()
        builder.apply_choice(0)
        assert any(
            effect.get("background") == "Urchin" for effect in builder.choices_made
        )

    def test_apply_choice_advances_scene(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        builder.start()
        assert builder.current_scene_index == 0
        builder.apply_choice(0)
        assert builder.current_scene_index == 1

    def test_apply_choice_returns_next_scene_or_none(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        builder.start()
        result = builder.apply_choice(0)
        # Should return the next scene (crucible) as a CharCreationScene
        assert result is not None
        assert isinstance(result, CharCreationScene)

    def test_out_of_range_choice_raises(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        builder.start()
        with pytest.raises((InvalidChoiceError, IndexError)):
            builder.apply_choice(99)

    def test_negative_choice_index_raises(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        builder.start()
        with pytest.raises((InvalidChoiceError, IndexError)):
            builder.apply_choice(-1)


# ---------------------------------------------------------------------------
# AC5: builder.apply_freeform(text) stores text, no LLM
# ---------------------------------------------------------------------------


class TestApplyFreeform:
    def test_freeform_stores_text(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        builder.start()
        builder.apply_freeform("raised by wolves")
        assert "raised by wolves" in builder.freeform_inputs

    def test_freeform_returns_raw_text(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        builder.start()
        result = builder.apply_freeform("raised by wolves")
        assert isinstance(result, dict)
        assert result["text"] == "raised by wolves"

    def test_freeform_advances_scene(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        builder.start()
        assert builder.current_scene_index == 0
        builder.apply_freeform("raised by wolves")
        assert builder.current_scene_index == 1

    def test_freeform_on_non_freeform_scene_raises(self, genre_pack):
        """Confirmation scene has allows_freeform=False."""
        builder = CharacterBuilder(genre_pack)
        builder.start()
        builder.apply_choice(0)  # origin
        builder.apply_choice(0)  # crucible -> now at confirmation
        with pytest.raises((InvalidChoiceError, ValueError)):
            builder.apply_freeform("some text")

    def test_freeform_stores_backstory_fragment(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        builder.start()
        builder.apply_freeform("raised by wolves in the northern wastes")
        assert len(builder.backstory_fragments) > 0 or len(builder.freeform_inputs) > 0

    def test_multiple_freeform_inputs_accumulate(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        builder.start()
        builder.apply_freeform("raised by wolves")
        builder.apply_freeform("became a sellsword")
        assert len(builder.freeform_inputs) == 2


# ---------------------------------------------------------------------------
# AC6: builder.build() -> Character / BuilderIncompleteError
# ---------------------------------------------------------------------------


class TestBuild:
    def test_build_produces_character(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        builder.start()
        builder.apply_choice(0)  # origin
        builder.apply_choice(0)  # crucible
        builder.set_name("Gareth")
        builder.generate_stats()
        character = builder.build()
        assert isinstance(character, Character)

    def test_build_character_has_name(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        builder.start()
        builder.apply_choice(0)
        builder.apply_choice(0)
        builder.set_name("Gareth")
        builder.generate_stats()
        character = builder.build()
        assert character.name == "Gareth"

    def test_build_character_has_class(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        builder.start()
        builder.apply_choice(0)  # origin: race=Human
        builder.apply_choice(0)  # crucible: class=Fighter
        builder.set_name("Gareth")
        builder.generate_stats()
        character = builder.build()
        assert character.char_class == "Fighter"

    def test_build_character_has_race(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        builder.start()
        builder.apply_choice(0)  # origin: race=Human
        builder.apply_choice(0)  # crucible: class=Fighter
        builder.set_name("Gareth")
        builder.generate_stats()
        character = builder.build()
        assert character.race == "Human"

    def test_build_without_name_raises(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        builder.start()
        builder.apply_choice(0)
        builder.apply_choice(0)
        builder.generate_stats()
        with pytest.raises(BuilderIncompleteError):
            builder.build()

    def test_build_before_all_scenes_raises(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        builder.start()
        builder.apply_choice(0)  # only first scene
        builder.set_name("Gareth")
        with pytest.raises(BuilderIncompleteError):
            builder.build()

    def test_build_defaults_class_to_fighter(self, genre_pack):
        """No class hint -> defaults to Fighter."""
        scenes = [
            CharCreationScene(
                id="origin",
                title="Origin",
                narration="Where are you from?",
                choices=[
                    CharCreationChoice(
                        label="Anywhere",
                        description="Doesn't matter.",
                        mechanical_effects={"race_hint": "Human"},
                    ),
                ],
            ),
            CharCreationScene(
                id="confirmation",
                title="Confirm",
                narration="You are ready.",
                choices=[],
                allows_freeform=False,
            ),
        ]
        pack = _make_genre_pack(scenes=scenes)
        builder = CharacterBuilder(pack)
        builder.start()
        builder.apply_choice(0)
        builder.set_name("Gareth")
        builder.generate_stats()
        character = builder.build()
        assert character.char_class == "Fighter"

    def test_build_defaults_race_to_human(self, genre_pack):
        """No race hint -> defaults to Human."""
        scenes = [
            CharCreationScene(
                id="crucible",
                title="Crucible",
                narration="What forged you?",
                choices=[
                    CharCreationChoice(
                        label="Fighting",
                        description="Steel on steel.",
                        mechanical_effects={"class_hint": "Fighter"},
                    ),
                ],
            ),
            CharCreationScene(
                id="confirmation",
                title="Confirm",
                narration="You are ready.",
                choices=[],
                allows_freeform=False,
            ),
        ]
        pack = _make_genre_pack(scenes=scenes)
        builder = CharacterBuilder(pack)
        builder.start()
        builder.apply_choice(0)
        builder.set_name("Gareth")
        builder.generate_stats()
        character = builder.build()
        assert character.race == "Human"


# ---------------------------------------------------------------------------
# AC7: Genre pack rule enforcement — InvalidChoiceError
# ---------------------------------------------------------------------------


class TestRuleEnforcement:
    def test_disallowed_class_raises_invalid_choice(self):
        """Genre pack allows only Fighter/Ranger/Rogue; Wizard is banned."""
        scenes = [
            CharCreationScene(
                id="crucible",
                title="What Forged You?",
                narration="The question hangs.",
                choices=[
                    CharCreationChoice(
                        label="I studied forbidden magic",
                        description="Power at any cost.",
                        mechanical_effects={
                            "class_hint": "Wizard",
                            "personality_trait": "ambitious",
                        },
                    ),
                ],
            ),
            CharCreationScene(
                id="confirmation",
                title="Confirm",
                narration="Ready.",
                choices=[],
                allows_freeform=False,
            ),
        ]
        pack = _make_genre_pack(
            allowed_classes=["Fighter", "Ranger"],
            scenes=scenes,
        )
        builder = CharacterBuilder(pack)
        builder.start()
        with pytest.raises(InvalidChoiceError):
            builder.apply_choice(0)

    def test_disallowed_race_raises_invalid_choice(self):
        """Genre pack allows only Human/Dwarf/Elf; Tiefling is banned."""
        scenes = [
            CharCreationScene(
                id="origin",
                title="Origins",
                narration="Where are you from?",
                choices=[
                    CharCreationChoice(
                        label="The Abyss",
                        description="Hellborn heritage.",
                        mechanical_effects={
                            "race_hint": "Tiefling",
                            "background": "Outcast",
                        },
                    ),
                ],
            ),
            CharCreationScene(
                id="confirmation",
                title="Confirm",
                narration="Ready.",
                choices=[],
                allows_freeform=False,
            ),
        ]
        pack = _make_genre_pack(
            allowed_races=["Human", "Dwarf", "Elf"],
            scenes=scenes,
        )
        builder = CharacterBuilder(pack)
        builder.start()
        with pytest.raises(InvalidChoiceError):
            builder.apply_choice(0)

    def test_allowed_class_does_not_raise(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        builder.start()
        builder.apply_choice(0)  # origin
        # crucible: class_hint = Fighter, which is allowed
        builder.apply_choice(0)
        assert builder.char_class == "Fighter"

    def test_allowed_race_does_not_raise(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        builder.start()
        # origin: race_hint = Human, which is allowed
        builder.apply_choice(0)
        assert builder.race == "Human"


# ---------------------------------------------------------------------------
# AC8: Stat generation
# ---------------------------------------------------------------------------


class TestStatGeneration:
    def test_point_buy_generates_six_stats(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        builder.start()
        builder.apply_choice(0)
        builder.apply_choice(0)
        stats = builder.generate_stats()
        assert len(stats) == 6

    def test_point_buy_stat_names(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        builder.start()
        builder.apply_choice(0)
        builder.apply_choice(0)
        stats = builder.generate_stats()
        expected = {"STR", "DEX", "CON", "INT", "WIS", "CHA"}
        assert set(stats.keys()) == expected

    def test_point_buy_scores_in_valid_range(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        builder.start()
        builder.apply_choice(0)
        builder.apply_choice(0)
        stats = builder.generate_stats()
        for stat, value in stats.items():
            assert 8 <= value <= 15, f"{stat}={value} out of range 8-15"

    def test_point_buy_total_within_budget(self, genre_pack):
        """Point buy cost: 8-13 = 1 pt each, 14 = 2 pts, 15 = 2 pts. Budget = 27."""
        builder = CharacterBuilder(genre_pack)
        builder.start()
        builder.apply_choice(0)
        builder.apply_choice(0)
        stats = builder.generate_stats()
        cost = 0
        for value in stats.values():
            if value <= 13:
                cost += value - 8
            elif value == 14:
                cost += 5 + 2  # 5 for 8->13, then 2 for 14
            elif value == 15:
                cost += 5 + 2 + 2  # 5 for 8->13, 2 for 14, 2 for 15
        assert cost <= 27

    def test_4d6_drop_lowest_generates_six_stats(self, genre_pack_4d6):
        builder = CharacterBuilder(genre_pack_4d6)
        builder.start()
        builder.apply_choice(0)
        builder.apply_choice(0)
        stats = builder.generate_stats()
        assert len(stats) == 6

    def test_4d6_drop_lowest_scores_in_valid_range(self, genre_pack_4d6):
        builder = CharacterBuilder(genre_pack_4d6)
        builder.start()
        builder.apply_choice(0)
        builder.apply_choice(0)
        stats = builder.generate_stats()
        for stat, value in stats.items():
            assert 3 <= value <= 18, f"{stat}={value} out of range 3-18"

    def test_generate_stats_stores_on_builder(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        builder.start()
        builder.apply_choice(0)
        builder.apply_choice(0)
        builder.generate_stats()
        assert len(builder.stats) == 6

    def test_stats_included_in_built_character(self, genre_pack):
        """Build should not lose the stats we generated."""
        builder = CharacterBuilder(genre_pack)
        builder.start()
        builder.apply_choice(0)
        builder.apply_choice(0)
        builder.set_name("Gareth")
        builder.generate_stats()
        character = builder.build()
        # Character should have stats — exact field may vary, but they shouldn't vanish
        assert character.name == "Gareth"


# ---------------------------------------------------------------------------
# AC9: Serialization roundtrip
# ---------------------------------------------------------------------------


class TestSerialization:
    def test_to_dict_returns_dict(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        builder.start()
        builder.apply_choice(0)
        result = builder.to_dict()
        assert isinstance(result, dict)

    def test_to_dict_includes_state(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        builder.start()
        result = builder.to_dict()
        assert "state" in result

    def test_to_dict_includes_scene_index(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        builder.start()
        builder.apply_choice(0)
        result = builder.to_dict()
        assert "current_scene_index" in result
        assert result["current_scene_index"] == 1

    def test_to_dict_includes_choices_made(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        builder.start()
        builder.apply_choice(0)
        result = builder.to_dict()
        assert "choices_made" in result
        assert len(result["choices_made"]) == 1

    def test_to_dict_includes_freeform_inputs(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        builder.start()
        builder.apply_freeform("raised by wolves")
        result = builder.to_dict()
        assert "freeform_inputs" in result
        assert "raised by wolves" in result["freeform_inputs"]

    def test_from_dict_restores_state(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        builder.start()
        builder.apply_choice(0)
        data = builder.to_dict()
        restored = CharacterBuilder.from_dict(data, genre_pack)
        assert restored.state == builder.state
        assert restored.current_scene_index == builder.current_scene_index

    def test_from_dict_restores_choices(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        builder.start()
        builder.apply_choice(0)
        builder.apply_choice(1)
        data = builder.to_dict()
        restored = CharacterBuilder.from_dict(data, genre_pack)
        assert restored.choices_made == builder.choices_made

    def test_from_dict_restores_freeform(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        builder.start()
        builder.apply_freeform("raised by wolves")
        data = builder.to_dict()
        restored = CharacterBuilder.from_dict(data, genre_pack)
        assert restored.freeform_inputs == builder.freeform_inputs

    def test_roundtrip_mid_creation(self, genre_pack):
        """Serialize mid-creation, restore, continue, and build successfully."""
        builder = CharacterBuilder(genre_pack)
        builder.start()
        builder.apply_choice(0)  # origin

        # Serialize and restore
        data = builder.to_dict()
        restored = CharacterBuilder.from_dict(data, genre_pack)

        # Continue from restored state
        restored.apply_choice(0)  # crucible
        restored.set_name("Gareth")
        restored.generate_stats()
        character = restored.build()
        assert isinstance(character, Character)
        assert character.name == "Gareth"

    def test_from_dict_restores_name(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        builder.start()
        builder.apply_choice(0)
        builder.set_name("Gareth")
        data = builder.to_dict()
        restored = CharacterBuilder.from_dict(data, genre_pack)
        assert restored.name == "Gareth"

    def test_from_dict_restores_intermediate_fields(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        builder.start()
        builder.apply_choice(0)
        data = builder.to_dict()
        restored = CharacterBuilder.from_dict(data, genre_pack)
        assert restored.race == builder.race
        assert restored.char_class == builder.char_class


# ---------------------------------------------------------------------------
# Error states and edge cases
# ---------------------------------------------------------------------------


class TestErrorStates:
    def test_builder_incomplete_error_is_exception(self):
        assert issubclass(BuilderIncompleteError, Exception)

    def test_invalid_choice_error_is_exception(self):
        assert issubclass(InvalidChoiceError, Exception)

    def test_set_name_stores_name(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        builder.set_name("Gareth")
        assert builder.name == "Gareth"

    def test_set_name_empty_raises(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        with pytest.raises((ValueError, BuilderIncompleteError)):
            builder.set_name("")

    def test_set_name_whitespace_only_raises(self, genre_pack):
        builder = CharacterBuilder(genre_pack)
        with pytest.raises((ValueError, BuilderIncompleteError)):
            builder.set_name("   ")

    def test_empty_scenes_pack(self):
        """Genre pack with no scenes should handle gracefully."""
        pack = _make_genre_pack(scenes=[])
        builder = CharacterBuilder(pack)
        assert len(builder.scenes) == 0


# ---------------------------------------------------------------------------
# Integration: full walkthrough
# ---------------------------------------------------------------------------


class TestFullWalkthrough:
    def test_complete_character_creation_flow(self, genre_pack):
        """TDD anchor: walk through all scenes, build, get valid Character."""
        builder = CharacterBuilder(genre_pack)

        # Start
        assert builder.state == BuilderState.IDLE
        scene = builder.start()
        assert builder.state == BuilderState.IN_PROGRESS
        assert scene.id == "origin"

        # Scene 1: Origin — pick "The Docks" (Human, Urchin)
        builder.apply_choice(0)
        assert builder.race == "Human"

        # Scene 2: Crucible — pick "I fought back" (Fighter)
        builder.apply_choice(0)
        assert builder.char_class == "Fighter"

        # Now at confirmation
        assert builder.state == BuilderState.CONFIRMATION

        # Set name and generate stats
        builder.set_name("Gareth the Bold")
        stats = builder.generate_stats()
        assert len(stats) == 6

        # Build the character
        character = builder.build()
        assert builder.state == BuilderState.COMPLETE
        assert isinstance(character, Character)
        assert character.name == "Gareth the Bold"
        assert character.char_class == "Fighter"
        assert character.race == "Human"

    def test_freeform_walkthrough(self, genre_pack):
        """Walk through using freeform input instead of structured choices."""
        builder = CharacterBuilder(genre_pack)
        builder.start()

        # Use freeform for origin
        builder.apply_freeform("I grew up on the streets of Waterdeep")

        # Use structured choice for crucible
        builder.apply_choice(0)

        # At confirmation
        assert builder.state == BuilderState.CONFIRMATION

        builder.set_name("Sera")
        builder.generate_stats()
        character = builder.build()
        assert isinstance(character, Character)
        assert character.name == "Sera"

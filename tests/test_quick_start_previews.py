"""Tests for Quick Start Previews — mechanical transparency for menu choices.

Story 18-11: Add optional preview field to CharCreationChoice showing what
each option produces mechanically (archetype, stat tendency, key abilities).
Client displays preview on request.

TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: CharCreationChoice has an optional `preview` field (ChoicePreview model)
  AC2: ChoicePreview has archetype, stat_tendency, key_abilities fields
  AC3: Choices without preview remain valid (backward compatible)
  AC4: Genre pack YAML with preview fields loads correctly
  AC5: Server payload includes preview data when present
  AC6: Serialization roundtrip preserves preview through builder
  AC7: Preview field validates (rejects bad types, empty archetype with abilities)
"""

import pytest

from sidequest.genre.models import (
    CharCreationChoice,
    CharCreationScene,
    ChoicePreview,
    GenrePack,
    Lore,
    PackMeta,
    PromptExtensions,
    RulesConfig,
    StatGenMethod,
)
from sidequest.game.character_builder import CharacterBuilder, BuilderState


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_preview(
    *,
    archetype: str = "Warrior",
    stat_tendency: str = "High STR, moderate CON",
    key_abilities: list[str] | None = None,
) -> "ChoicePreview":
    """Build a ChoicePreview for testing."""
    return ChoicePreview(
        archetype=archetype,
        stat_tendency=stat_tendency,
        key_abilities=key_abilities or ["Power Attack", "Shield Bash"],
    )


def _make_choice_with_preview(
    *,
    label: str = "The Arena",
    description: str = "Blood and sand shaped you.",
    effects: dict | None = None,
    preview: "ChoicePreview | None" = None,
) -> CharCreationChoice:
    """Build a CharCreationChoice with an optional preview."""
    return CharCreationChoice(
        label=label,
        description=description,
        mechanical_effects=effects or {"class_hint": "Fighter", "personality_trait": "brave"},
        preview=preview or _make_preview(),
    )


def _make_genre_pack(
    *,
    scenes: list[CharCreationScene] | None = None,
) -> GenrePack:
    """Build a minimal GenrePack for testing."""
    allowed_classes = ["Fighter", "Ranger", "Rogue"]
    allowed_races = ["Human", "Dwarf", "Elf"]
    if scenes is None:
        scenes = _default_scenes_with_previews(allowed_classes, allowed_races)

    return GenrePack(
        meta=PackMeta(name="test_pack", version="1.0.0", description="Test"),
        lore=Lore(world_name="Testland"),
        rules=RulesConfig(
            stat_generation=StatGenMethod.POINT_BUY,
            point_buy_budget=27,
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


def _default_scenes_with_previews(
    allowed_classes: list[str], allowed_races: list[str]
) -> list[CharCreationScene]:
    """Scenes with preview data on choices."""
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
                    preview=ChoicePreview(
                        archetype="Street Survivor",
                        stat_tendency="High DEX, moderate CHA",
                        key_abilities=["Quick Reflexes", "Street Smarts"],
                    ),
                ),
                CharCreationChoice(
                    label="The Academy",
                    description="Dusty books and cold stone halls.",
                    mechanical_effects={
                        "race_hint": allowed_races[1],
                        "background": "Sage",
                        "personality_trait": "curious",
                    },
                    preview=ChoicePreview(
                        archetype="Scholar",
                        stat_tendency="High INT, moderate WIS",
                        key_abilities=["Arcane Knowledge", "Research"],
                    ),
                ),
                CharCreationChoice(
                    label="The Forest",
                    description="Birdsong and bracken underfoot.",
                    mechanical_effects={
                        "race_hint": allowed_races[2],
                        "background": "Outlander",
                        "personality_trait": "cautious",
                    },
                    preview=ChoicePreview(
                        archetype="Wilderness Scout",
                        stat_tendency="High WIS, moderate DEX",
                        key_abilities=["Tracking", "Nature Lore"],
                    ),
                ),
            ],
            allows_freeform=True,
        ),
        CharCreationScene(
            id="crucible",
            title="What Forged You?",
            narration="She asks what shaped you.",
            choices=[
                CharCreationChoice(
                    label="I fought back",
                    description="When trouble came, you met it with steel.",
                    mechanical_effects={
                        "class_hint": allowed_classes[0],
                        "personality_trait": "brave",
                    },
                    preview=ChoicePreview(
                        archetype="Warrior",
                        stat_tendency="High STR, moderate CON",
                        key_abilities=["Power Attack", "Shield Bash"],
                    ),
                ),
                CharCreationChoice(
                    label="I ran",
                    description="Survival meant knowing when to disappear.",
                    mechanical_effects={
                        "class_hint": allowed_classes[1],
                        "personality_trait": "pragmatic",
                    },
                    preview=ChoicePreview(
                        archetype="Ranger",
                        stat_tendency="High DEX, moderate WIS",
                        key_abilities=["Precise Shot", "Wilderness Stride"],
                    ),
                ),
                CharCreationChoice(
                    label="I hid",
                    description="You learned the shadows well.",
                    mechanical_effects={
                        "class_hint": allowed_classes[2],
                        "personality_trait": "cunning",
                    },
                    preview=ChoicePreview(
                        archetype="Shadow",
                        stat_tendency="High DEX, moderate INT",
                        key_abilities=["Sneak Attack", "Lockpicking"],
                    ),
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


# ---------------------------------------------------------------------------
# AC1: CharCreationChoice has an optional `preview` field
# ---------------------------------------------------------------------------


class TestChoicePreviewFieldExists:
    """ChoicePreview must be importable and usable as a field on CharCreationChoice."""

    def test_choice_preview_importable(self):
        """ChoicePreview should be importable from genre.models."""
        # Import at top of file; if it fails, this test fails with ImportError
        assert ChoicePreview is not None

    def test_choice_has_preview_attribute(self):
        """CharCreationChoice must have a `preview` field."""
        choice = _make_choice_with_preview()
        assert hasattr(choice, "preview")
        assert choice.preview is not None

    def test_preview_field_is_choice_preview_instance(self):
        """The preview field must be a ChoicePreview instance."""
        choice = _make_choice_with_preview()
        assert isinstance(choice.preview, ChoicePreview)

    def test_preview_field_is_optional(self):
        """Choices without preview should default to None."""
        choice = CharCreationChoice(
            label="Plain",
            description="No preview here.",
            mechanical_effects={"class_hint": "Fighter"},
        )
        assert choice.preview is None


# ---------------------------------------------------------------------------
# AC2: ChoicePreview has archetype, stat_tendency, key_abilities
# ---------------------------------------------------------------------------


class TestChoicePreviewStructure:
    """ChoicePreview model must have the right fields."""

    def test_preview_has_archetype(self):
        preview = _make_preview(archetype="Berserker")
        assert preview.archetype == "Berserker"

    def test_preview_has_stat_tendency(self):
        preview = _make_preview(stat_tendency="High STR, low INT")
        assert preview.stat_tendency == "High STR, low INT"

    def test_preview_has_key_abilities(self):
        preview = _make_preview(key_abilities=["Rage", "Reckless Attack"])
        assert preview.key_abilities == ["Rage", "Reckless Attack"]

    def test_preview_key_abilities_defaults_to_empty_list(self):
        """key_abilities should default to an empty list if omitted."""
        preview = ChoicePreview(archetype="Scout", stat_tendency="High DEX")
        assert preview.key_abilities == []

    def test_preview_stat_tendency_defaults_to_empty_string(self):
        """stat_tendency should default to empty string if omitted."""
        preview = ChoicePreview(archetype="Scout")
        assert preview.stat_tendency == ""

    def test_preview_archetype_is_required(self):
        """archetype is the one required field — omitting it should raise."""
        with pytest.raises(Exception):
            ChoicePreview(stat_tendency="High DEX")  # type: ignore[call-arg]

    def test_preview_model_dump_keys(self):
        """model_dump should include all three fields."""
        preview = _make_preview()
        data = preview.model_dump()
        assert "archetype" in data
        assert "stat_tendency" in data
        assert "key_abilities" in data


# ---------------------------------------------------------------------------
# AC3: Backward compatibility — choices without preview still work
# ---------------------------------------------------------------------------


class TestBackwardCompatibility:
    """Existing choices without preview must continue to validate."""

    def test_existing_choice_without_preview_valid(self):
        """A choice with no preview field should be valid."""
        choice = CharCreationChoice(
            label="The Docks",
            description="Salt air.",
            mechanical_effects={"race_hint": "Human"},
        )
        assert choice.label == "The Docks"
        assert choice.preview is None

    def test_existing_scene_without_previews_valid(self):
        """Scenes with choices that lack previews should load fine."""
        scene = CharCreationScene(
            id="origin",
            title="Origins",
            narration="Where are you from?",
            choices=[
                CharCreationChoice(
                    label="The Docks",
                    description="Salt air.",
                    mechanical_effects={"race_hint": "Human"},
                ),
            ],
        )
        assert len(scene.choices) == 1
        assert scene.choices[0].preview is None

    def test_mixed_preview_and_no_preview_choices(self):
        """A scene can have some choices with previews and some without."""
        scene = CharCreationScene(
            id="origin",
            title="Origins",
            narration="Where are you from?",
            choices=[
                CharCreationChoice(
                    label="The Docks",
                    description="Salt air.",
                    mechanical_effects={"race_hint": "Human"},
                    preview=_make_preview(archetype="Street Rat"),
                ),
                CharCreationChoice(
                    label="The Farm",
                    description="Honest work.",
                    mechanical_effects={"race_hint": "Human"},
                    # No preview
                ),
            ],
        )
        assert scene.choices[0].preview is not None
        assert scene.choices[1].preview is None


# ---------------------------------------------------------------------------
# AC4: Genre pack YAML with preview fields loads correctly
# ---------------------------------------------------------------------------


class TestGenrePackWithPreviews:
    """Genre pack loading must handle preview data in char_creation YAML."""

    def test_genre_pack_loads_with_previews(self, genre_pack):
        """Pack with preview-bearing choices should load without errors."""
        assert len(genre_pack.char_creation) > 0

    def test_loaded_choices_have_preview(self, genre_pack):
        """Choices in loaded pack should have ChoicePreview instances."""
        origin = genre_pack.char_creation[0]
        for choice in origin.choices:
            assert choice.preview is not None
            assert isinstance(choice.preview, ChoicePreview)

    def test_loaded_preview_has_archetype(self, genre_pack):
        """Preview archetype should be a non-empty string."""
        origin = genre_pack.char_creation[0]
        for choice in origin.choices:
            assert choice.preview is not None
            assert choice.preview.archetype
            assert isinstance(choice.preview.archetype, str)

    def test_loaded_preview_has_key_abilities(self, genre_pack):
        """Preview key_abilities should be a list of strings."""
        origin = genre_pack.char_creation[0]
        for choice in origin.choices:
            assert choice.preview is not None
            assert isinstance(choice.preview.key_abilities, list)
            assert len(choice.preview.key_abilities) > 0


# ---------------------------------------------------------------------------
# AC5: Server payload includes preview when present
# ---------------------------------------------------------------------------


class TestServerPayloadPreview:
    """The server-side choice payload must include preview data."""

    def test_choice_model_dump_includes_preview(self):
        """CharCreationChoice.model_dump() must include preview when set."""
        choice = _make_choice_with_preview()
        data = choice.model_dump()
        assert "preview" in data
        assert data["preview"] is not None
        assert data["preview"]["archetype"] == "Warrior"

    def test_choice_model_dump_preview_none_when_absent(self):
        """model_dump() should have preview=None when not set."""
        choice = CharCreationChoice(
            label="Plain",
            description="No preview.",
            mechanical_effects={"class_hint": "Fighter"},
        )
        data = choice.model_dump()
        assert "preview" in data
        assert data["preview"] is None

    def test_choice_payload_preview_has_all_fields(self):
        """The dumped preview should include archetype, stat_tendency, key_abilities."""
        choice = _make_choice_with_preview(
            preview=ChoicePreview(
                archetype="Shadow",
                stat_tendency="High DEX, moderate INT",
                key_abilities=["Sneak Attack", "Evasion"],
            ),
        )
        data = choice.model_dump()
        preview = data["preview"]
        assert preview["archetype"] == "Shadow"
        assert preview["stat_tendency"] == "High DEX, moderate INT"
        assert preview["key_abilities"] == ["Sneak Attack", "Evasion"]

    def test_scene_choices_preserve_preview_in_payload(self, genre_pack):
        """When building the WS payload from a scene, preview data survives."""
        scene = genre_pack.char_creation[0]
        # Simulate what the server does: build choice dicts
        payload_choices = [
            {
                "label": c.label,
                "description": c.description,
                "preview": c.preview.model_dump() if c.preview else None,
            }
            for c in scene.choices
        ]
        for pc in payload_choices:
            assert pc["preview"] is not None
            assert "archetype" in pc["preview"]
            assert "key_abilities" in pc["preview"]


# ---------------------------------------------------------------------------
# AC6: Serialization roundtrip preserves preview through builder
# ---------------------------------------------------------------------------


class TestBuilderSerializationWithPreview:
    """Builder to_dict/from_dict must preserve preview on scene choices."""

    def test_builder_scenes_have_previews(self, genre_pack):
        """Builder should load scenes that include previews."""
        builder = CharacterBuilder(genre_pack)
        builder.start()
        scene = builder.current_scene
        assert scene is not None
        for choice in scene.choices:
            assert choice.preview is not None

    def test_builder_roundtrip_preserves_scene_previews(self, genre_pack):
        """Serialize mid-creation, restore, and verify previews still exist."""
        builder = CharacterBuilder(genre_pack)
        builder.start()
        builder.apply_choice(0)

        data = builder.to_dict()
        restored = CharacterBuilder.from_dict(data, genre_pack)

        scene = restored.current_scene
        assert scene is not None
        # Crucible scene choices should still have previews
        for choice in scene.choices:
            assert choice.preview is not None
            assert isinstance(choice.preview, ChoicePreview)

    def test_full_walkthrough_with_previews(self, genre_pack):
        """Full creation with preview-bearing choices produces valid character."""
        builder = CharacterBuilder(genre_pack)
        builder.start()
        builder.apply_choice(0)  # origin
        builder.apply_choice(0)  # crucible
        builder.set_name("Aldric")
        builder.generate_stats()
        character = builder.build()
        assert character.name == "Aldric"
        assert builder.state == BuilderState.COMPLETE


# ---------------------------------------------------------------------------
# AC7: Preview field validation
# ---------------------------------------------------------------------------


class TestPreviewValidation:
    """ChoicePreview must reject invalid input."""

    def test_preview_rejects_non_string_archetype(self):
        """archetype must be a string."""
        with pytest.raises(Exception):
            ChoicePreview(archetype=123, stat_tendency="High STR")  # type: ignore[arg-type]

    def test_preview_rejects_non_list_key_abilities(self):
        """key_abilities must be a list."""
        with pytest.raises(Exception):
            ChoicePreview(
                archetype="Warrior",
                key_abilities="Power Attack",  # type: ignore[arg-type]
            )

    def test_preview_from_dict(self):
        """ChoicePreview should be constructable from a dict (YAML load path)."""
        data = {
            "archetype": "Healer",
            "stat_tendency": "High WIS, moderate CHA",
            "key_abilities": ["Healing Word", "Sanctuary"],
        }
        preview = ChoicePreview(**data)
        assert preview.archetype == "Healer"
        assert preview.key_abilities == ["Healing Word", "Sanctuary"]

    def test_preview_from_partial_dict(self):
        """ChoicePreview from dict with only archetype should fill defaults."""
        data = {"archetype": "Scout"}
        preview = ChoicePreview(**data)
        assert preview.archetype == "Scout"
        assert preview.stat_tendency == ""
        assert preview.key_abilities == []


# ---------------------------------------------------------------------------
# Edge cases: empty and null preview scenarios
# ---------------------------------------------------------------------------


class TestPreviewEdgeCases:
    """Edge cases around preview presence and absence."""

    def test_choice_with_explicit_none_preview(self):
        """Explicitly passing preview=None should work."""
        choice = CharCreationChoice(
            label="Wanderer",
            description="No fixed path.",
            mechanical_effects={"background": "Nomad"},
            preview=None,
        )
        assert choice.preview is None

    def test_all_choices_in_scene_can_have_previews(self):
        """Every choice in a scene can carry a preview."""
        scene = CharCreationScene(
            id="test",
            title="Test Scene",
            narration="Testing previews.",
            choices=[
                CharCreationChoice(
                    label=f"Option {i}",
                    description=f"Description {i}",
                    mechanical_effects={"personality_trait": f"trait_{i}"},
                    preview=ChoicePreview(
                        archetype=f"Archetype {i}",
                        stat_tendency=f"Tendency {i}",
                        key_abilities=[f"Ability {i}"],
                    ),
                )
                for i in range(4)
            ],
        )
        assert all(c.preview is not None for c in scene.choices)
        assert len(scene.choices) == 4

    def test_preview_key_abilities_can_be_empty(self):
        """A preview with no key abilities is valid — the archetype alone is useful."""
        preview = ChoicePreview(archetype="Wanderer")
        assert preview.key_abilities == []

    def test_preview_model_dump_roundtrip(self):
        """model_dump -> ChoicePreview(**data) should be lossless."""
        original = _make_preview(
            archetype="Shadow Dancer",
            stat_tendency="High DEX, high CHA",
            key_abilities=["Vanish", "Charm", "Misdirect"],
        )
        data = original.model_dump()
        restored = ChoicePreview(**data)
        assert restored.archetype == original.archetype
        assert restored.stat_tendency == original.stat_tendency
        assert restored.key_abilities == original.key_abilities

"""Tests for CharacterBuilder hook extraction from freeform input.

Story 21-3: CharacterBuilder hook extraction from freeform input (3pts)

Acceptance criteria:
  AC1: Scene hook_type field — CharCreationScene gets optional hook_type field
  AC2: Freeform hook extraction — apply_freeform creates hooks when hook_type set
  AC3: Backward compatibility — scenes without hook_type behave as before
  AC4: Serialization — freeform hooks round-trip through to_dict/from_dict
  AC5: Revert support — revert_last_scene correctly removes freeform hooks
"""

import pytest

from sidequest.game.character import Character, HookType, NarrativeHook
from sidequest.game.character_builder import (
    BuilderState,
    CharacterBuilder,
)
from sidequest.genre.models import (
    CharCreationChoice,
    CharCreationScene,
    GenrePack,
    Lore,
    PackMeta,
    PromptExtensions,
    RulesConfig,
)


# ---------------------------------------------------------------------------
# Fixtures — scenes with hook_type for freeform hook testing
# ---------------------------------------------------------------------------


def _freeform_hook_genre_pack(
    scenes: list[CharCreationScene] | None = None,
) -> GenrePack:
    """Build a genre pack with scenes designed for freeform hook testing."""
    if scenes is None:
        scenes = _freeform_hook_scenes()
    return GenrePack(
        meta=PackMeta(
            name="freeform_hook_test", version="1.0.0", description="Freeform hook test pack"
        ),
        lore=Lore(world_name="Hookland"),
        rules=RulesConfig(
            allowed_classes=["Fighter", "Ranger"],
            allowed_races=["Human", "Dwarf"],
        ),
        prompts=PromptExtensions(),
        char_creation=scenes,
    )


def _freeform_hook_scenes() -> list[CharCreationScene]:
    """Scenes that use hook_type for freeform input."""
    return [
        # Scene 1: structured choice (no hook_type needed — uses _extract_hooks)
        CharCreationScene(
            id="origins",
            title="Where Do You Come From?",
            narration="The old woman asks about your past.",
            choices=[
                CharCreationChoice(
                    label="The Hearthlands",
                    description="You grew up among rolling farmsteads.",
                    mechanical_effects={"race_hint": "Human"},
                ),
            ],
            allows_freeform=True,
        ),
        # Scene 2: freeform with hook_type — should produce a hook
        CharCreationScene(
            id="wound",
            title="What Haunts You?",
            narration="Tell me about the scar that doesn't show.",
            choices=[],
            allows_freeform=True,
            hook_type="wound",
        ),
        # Scene 3: freeform WITHOUT hook_type — backward compatible
        CharCreationScene(
            id="backstory",
            title="Tell Your Story",
            narration="Speak freely.",
            choices=[],
            allows_freeform=True,
        ),
        # Scene 4: freeform with different hook_type
        CharCreationScene(
            id="secret",
            title="What Do You Hide?",
            narration="Everyone has a secret.",
            choices=[],
            allows_freeform=True,
            hook_type="secret",
        ),
        # Confirmation scene
        CharCreationScene(
            id="confirmation",
            title="The Story So Far",
            narration="You step out into the night.",
            choices=[],
            allows_freeform=False,
        ),
    ]


@pytest.fixture
def freeform_pack() -> GenrePack:
    return _freeform_hook_genre_pack()


# ---------------------------------------------------------------------------
# AC1: Scene hook_type field
# ---------------------------------------------------------------------------


class TestSceneHookTypeField:
    """CharCreationScene should accept an optional hook_type field."""

    def test_scene_accepts_hook_type_string(self) -> None:
        """CharCreationScene should accept a hook_type string."""
        scene = CharCreationScene(
            id="test",
            title="Test",
            narration="Test.",
            hook_type="origin",
        )
        assert scene.hook_type == "origin"

    def test_scene_hook_type_defaults_to_none(self) -> None:
        """hook_type should default to None when not specified."""
        scene = CharCreationScene(
            id="test",
            title="Test",
            narration="Test.",
        )
        assert scene.hook_type is None

    def test_scene_accepts_all_hook_type_values(self) -> None:
        """All HookType enum string values should be accepted."""
        for hook_type in HookType:
            scene = CharCreationScene(
                id="test",
                title="Test",
                narration="Test.",
                hook_type=hook_type.value,
            )
            assert scene.hook_type == hook_type.value

    def test_scene_with_hook_type_serializes_in_genre_pack(self) -> None:
        """Genre pack with hook_type scenes should load without errors."""
        pack = _freeform_hook_genre_pack()
        wound_scene = next(s for s in pack.char_creation if s.id == "wound")
        assert wound_scene.hook_type == "wound"

    def test_scene_without_hook_type_in_existing_yaml(self) -> None:
        """Existing genre packs without hook_type should still load."""
        scene = CharCreationScene(
            id="legacy",
            title="Legacy Scene",
            narration="No hook_type field.",
            choices=[
                CharCreationChoice(
                    label="Option A",
                    description="First option.",
                    mechanical_effects={"race_hint": "Human"},
                ),
            ],
        )
        assert scene.hook_type is None


# ---------------------------------------------------------------------------
# AC2: Freeform hook extraction
# ---------------------------------------------------------------------------


class TestFreeformHookExtraction:
    """apply_freeform() should create a NarrativeHook when scene has hook_type."""

    def test_freeform_with_hook_type_creates_hook(self, freeform_pack: GenrePack) -> None:
        """Freeform on a scene with hook_type should create a hook."""
        builder = CharacterBuilder(freeform_pack)
        builder.start()
        builder.apply_choice(0)  # origins — structured choice
        hooks_before = len(builder.hooks)
        builder.apply_freeform("I lost my family in the fire.")  # wound scene with hook_type
        assert len(builder.hooks) == hooks_before + 1

    def test_freeform_hook_type_is_correct(self, freeform_pack: GenrePack) -> None:
        """Hook type should match the scene's hook_type field."""
        builder = CharacterBuilder(freeform_pack)
        builder.start()
        builder.apply_choice(0)  # origins
        builder.apply_freeform("I lost my family in the fire.")  # wound scene
        freeform_hooks = [h for h in builder.hooks if h.mechanical_key == "freeform"]
        assert len(freeform_hooks) == 1
        assert freeform_hooks[0].type == HookType.WOUND

    def test_freeform_hook_text_is_player_input(self, freeform_pack: GenrePack) -> None:
        """Hook text should be the player's freeform input verbatim."""
        builder = CharacterBuilder(freeform_pack)
        builder.start()
        builder.apply_choice(0)
        player_text = "I lost my family in the fire."
        builder.apply_freeform(player_text)
        freeform_hooks = [h for h in builder.hooks if h.mechanical_key == "freeform"]
        assert freeform_hooks[0].text == player_text

    def test_freeform_hook_source_scene_is_scene_id(self, freeform_pack: GenrePack) -> None:
        """Hook source_scene should be the scene's id."""
        builder = CharacterBuilder(freeform_pack)
        builder.start()
        builder.apply_choice(0)
        builder.apply_freeform("Some text.")
        freeform_hooks = [h for h in builder.hooks if h.mechanical_key == "freeform"]
        assert freeform_hooks[0].source_scene == "wound"

    def test_freeform_hook_mechanical_key_is_freeform(self, freeform_pack: GenrePack) -> None:
        """mechanical_key should be 'freeform' to distinguish from structured hooks."""
        builder = CharacterBuilder(freeform_pack)
        builder.start()
        builder.apply_choice(0)
        builder.apply_freeform("Something deeply personal.")
        freeform_hooks = [h for h in builder.hooks if h.mechanical_key == "freeform"]
        assert len(freeform_hooks) == 1
        assert freeform_hooks[0].mechanical_key == "freeform"

    def test_freeform_hook_is_narrative_hook_instance(self, freeform_pack: GenrePack) -> None:
        """Freeform hooks should be NarrativeHook instances."""
        builder = CharacterBuilder(freeform_pack)
        builder.start()
        builder.apply_choice(0)
        builder.apply_freeform("My story.")
        freeform_hooks = [h for h in builder.hooks if h.mechanical_key == "freeform"]
        assert all(isinstance(h, NarrativeHook) for h in freeform_hooks)

    def test_scene_hook_counts_is_1_when_freeform_hook_created(
        self, freeform_pack: GenrePack
    ) -> None:
        """_scene_hook_counts should append 1 when freeform creates a hook."""
        builder = CharacterBuilder(freeform_pack)
        builder.start()
        builder.apply_choice(0)  # origins — structured hooks
        builder.apply_freeform("Wound text.")  # wound scene with hook_type
        # Last entry in _scene_hook_counts should be 1 (freeform hook)
        assert builder._scene_hook_counts[-1] == 1

    def test_different_hook_types_from_different_scenes(self, freeform_pack: GenrePack) -> None:
        """Multiple freeform scenes with different hook_types produce correct types."""
        builder = CharacterBuilder(freeform_pack)
        builder.start()
        builder.apply_choice(0)  # origins
        builder.apply_freeform("A scar from the war.")  # wound scene
        builder.apply_freeform("Just passing through.")  # backstory (no hook_type)
        builder.apply_freeform("I killed a man once.")  # secret scene
        freeform_hooks = [h for h in builder.hooks if h.mechanical_key == "freeform"]
        hook_types = {h.type for h in freeform_hooks}
        assert HookType.WOUND in hook_types
        assert HookType.SECRET in hook_types
        assert len(freeform_hooks) == 2  # backstory scene has no hook_type → no hook


# ---------------------------------------------------------------------------
# AC3: Backward compatibility
# ---------------------------------------------------------------------------


class TestFreeformBackwardCompat:
    """Scenes without hook_type should behave exactly as before."""

    def test_freeform_without_hook_type_creates_no_hook(self, freeform_pack: GenrePack) -> None:
        """apply_freeform on a scene without hook_type should not create a hook."""
        # Build a pack with only no-hook_type scenes
        scenes = [
            CharCreationScene(
                id="plain_freeform",
                title="Tell Your Story",
                narration="Speak freely.",
                choices=[],
                allows_freeform=True,
                # No hook_type — backward compatible
            ),
            CharCreationScene(
                id="confirmation",
                title="Done",
                narration="Done.",
                choices=[],
                allows_freeform=False,
            ),
        ]
        pack = _freeform_hook_genre_pack(scenes=scenes)
        builder = CharacterBuilder(pack)
        builder.start()
        builder.apply_freeform("Some backstory text.")
        assert len(builder.hooks) == 0

    def test_scene_hook_counts_is_0_without_hook_type(self) -> None:
        """_scene_hook_counts should append 0 when scene has no hook_type."""
        scenes = [
            CharCreationScene(
                id="no_hook",
                title="No Hook",
                narration="No hook.",
                choices=[],
                allows_freeform=True,
            ),
            CharCreationScene(
                id="confirmation",
                title="Done",
                narration="Done.",
                choices=[],
                allows_freeform=False,
            ),
        ]
        pack = _freeform_hook_genre_pack(scenes=scenes)
        builder = CharacterBuilder(pack)
        builder.start()
        builder.apply_freeform("Text.")
        assert builder._scene_hook_counts[-1] == 0

    def test_existing_genre_pack_loads_without_hook_type(self) -> None:
        """The low_fantasy genre pack should still load without hook_type fields."""
        from sidequest.genre.loader import GenrePackLoader

        loader = GenrePackLoader()
        pack = loader.load("low_fantasy")
        # All existing scenes should have hook_type=None
        for scene in pack.char_creation:
            assert scene.hook_type is None

    def test_freeform_still_stores_text_and_backstory(self, freeform_pack: GenrePack) -> None:
        """apply_freeform should still append to freeform_inputs and backstory_fragments."""
        builder = CharacterBuilder(freeform_pack)
        builder.start()
        builder.apply_choice(0)  # origins
        builder.apply_freeform("My wound story.")  # wound scene with hook_type
        assert "My wound story." in builder.freeform_inputs
        assert "My wound story." in builder.backstory_fragments


# ---------------------------------------------------------------------------
# AC4: Serialization round-trip
# ---------------------------------------------------------------------------


class TestFreeformHookSerialization:
    """Freeform hooks should round-trip through to_dict/from_dict."""

    def test_freeform_hook_in_to_dict(self, freeform_pack: GenrePack) -> None:
        """to_dict should include freeform hooks in the hooks list."""
        builder = CharacterBuilder(freeform_pack)
        builder.start()
        builder.apply_choice(0)
        builder.apply_freeform("Wound text.")
        data = builder.to_dict()
        freeform_hooks = [h for h in data["hooks"] if h.get("mechanical_key") == "freeform"]
        assert len(freeform_hooks) == 1
        assert freeform_hooks[0]["type"] == "wound"

    def test_freeform_hook_roundtrip(self, freeform_pack: GenrePack) -> None:
        """from_dict should restore freeform hooks correctly."""
        builder = CharacterBuilder(freeform_pack)
        builder.start()
        builder.apply_choice(0)
        builder.apply_freeform("My wound.")
        data = builder.to_dict()

        restored = CharacterBuilder.from_dict(data, freeform_pack)
        freeform_hooks = [h for h in restored.hooks if h.mechanical_key == "freeform"]
        assert len(freeform_hooks) == 1
        assert freeform_hooks[0].type == HookType.WOUND
        assert freeform_hooks[0].text == "My wound."
        assert freeform_hooks[0].source_scene == "wound"

    def test_scene_hook_counts_roundtrip_with_freeform(self, freeform_pack: GenrePack) -> None:
        """_scene_hook_counts should round-trip correctly for freeform hooks."""
        builder = CharacterBuilder(freeform_pack)
        builder.start()
        builder.apply_choice(0)  # origins
        builder.apply_freeform("Wound text.")  # wound (hook_type=wound → count=1)
        builder.apply_freeform("Plain text.")  # backstory (no hook_type → count=0)
        original_counts = list(builder._scene_hook_counts)
        data = builder.to_dict()

        restored = CharacterBuilder.from_dict(data, freeform_pack)
        assert restored._scene_hook_counts == original_counts


# ---------------------------------------------------------------------------
# AC5: Revert support
# ---------------------------------------------------------------------------


class TestFreeformHookRevert:
    """revert_last_scene should correctly remove freeform hooks."""

    def test_revert_freeform_with_hook_removes_hook(self, freeform_pack: GenrePack) -> None:
        """Reverting a freeform scene that created a hook should remove it."""
        builder = CharacterBuilder(freeform_pack)
        builder.start()
        builder.apply_choice(0)  # origins
        hooks_before = len(builder.hooks)
        builder.apply_freeform("Wound text.")  # wound scene → creates hook
        assert len(builder.hooks) == hooks_before + 1

        builder.revert_last_scene()
        assert len(builder.hooks) == hooks_before

    def test_revert_freeform_without_hook_preserves_earlier_hooks(
        self, freeform_pack: GenrePack
    ) -> None:
        """Reverting a freeform scene without hook_type should not touch earlier hooks."""
        builder = CharacterBuilder(freeform_pack)
        builder.start()
        builder.apply_choice(0)  # origins → structured hooks
        builder.apply_freeform("Wound text.")  # wound → freeform hook
        hooks_after_wound = len(builder.hooks)
        builder.apply_freeform("Plain backstory.")  # backstory → no hook
        assert len(builder.hooks) == hooks_after_wound  # no new hook

        builder.revert_last_scene()  # revert backstory
        assert len(builder.hooks) == hooks_after_wound  # wound hook still there

    def test_revert_freeform_then_rechose_creates_new_hook(
        self, freeform_pack: GenrePack
    ) -> None:
        """Reverting and re-applying freeform should create a fresh hook."""
        builder = CharacterBuilder(freeform_pack)
        builder.start()
        builder.apply_choice(0)
        builder.apply_freeform("First version.")
        builder.revert_last_scene()
        builder.apply_freeform("Second version.")
        freeform_hooks = [h for h in builder.hooks if h.mechanical_key == "freeform"]
        assert len(freeform_hooks) == 1
        assert freeform_hooks[0].text == "Second version."

    def test_revert_preserves_structured_hooks_across_freeform_reverts(
        self, freeform_pack: GenrePack
    ) -> None:
        """Structured hooks from earlier scenes survive freeform reverts."""
        builder = CharacterBuilder(freeform_pack)
        builder.start()
        builder.apply_choice(0)  # origins → structured hooks
        structured_hooks = [h for h in builder.hooks if h.mechanical_key != "freeform"]
        structured_count = len(structured_hooks)
        assert structured_count >= 1

        builder.apply_freeform("Wound text.")  # wound scene
        builder.revert_last_scene()  # revert wound

        remaining_structured = [h for h in builder.hooks if h.mechanical_key != "freeform"]
        assert len(remaining_structured) == structured_count


# ---------------------------------------------------------------------------
# Build integration
# ---------------------------------------------------------------------------


class TestFreeformHookBuild:
    """Freeform hooks should appear in the final Character."""

    def test_build_includes_freeform_hooks(self, freeform_pack: GenrePack) -> None:
        """build() should transfer freeform hooks to Character.hooks."""
        builder = CharacterBuilder(freeform_pack)
        builder.start()
        builder.apply_choice(0)  # origins
        builder.apply_freeform("I was wounded long ago.")  # wound (hook_type)
        builder.apply_freeform("Just backstory.")  # no hook_type
        builder.apply_freeform("I have a dark secret.")  # secret (hook_type)
        builder.set_name("TestChar")
        builder.generate_stats()
        char = builder.build()

        freeform_hooks = [h for h in char.hooks if h.mechanical_key == "freeform"]
        assert len(freeform_hooks) == 2
        hook_types = {h.type for h in freeform_hooks}
        assert HookType.WOUND in hook_types
        assert HookType.SECRET in hook_types

    def test_build_preserves_freeform_hook_text(self, freeform_pack: GenrePack) -> None:
        """Player's freeform text should be preserved in the Character's hooks."""
        builder = CharacterBuilder(freeform_pack)
        builder.start()
        builder.apply_choice(0)
        builder.apply_freeform("The fire took everything from me.")
        builder.apply_freeform("Passing through.")
        builder.apply_freeform("I buried the evidence.")
        builder.set_name("TestChar")
        builder.generate_stats()
        char = builder.build()

        freeform_hooks = [h for h in char.hooks if h.mechanical_key == "freeform"]
        texts = {h.text for h in freeform_hooks}
        assert "The fire took everything from me." in texts
        assert "I buried the evidence." in texts


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


class TestFreeformHookEdgeCases:
    """Edge cases for freeform hook extraction."""

    def test_empty_freeform_text_with_hook_type_still_creates_hook(self) -> None:
        """Even empty freeform text should create a hook if scene has hook_type."""
        scenes = [
            CharCreationScene(
                id="wound",
                title="What Haunts You?",
                narration="Speak.",
                choices=[],
                allows_freeform=True,
                hook_type="wound",
            ),
            CharCreationScene(
                id="confirmation",
                title="Done",
                narration="Done.",
                choices=[],
                allows_freeform=False,
            ),
        ]
        pack = _freeform_hook_genre_pack(scenes=scenes)
        builder = CharacterBuilder(pack)
        builder.start()
        builder.apply_freeform("   ")  # whitespace-only
        freeform_hooks = [h for h in builder.hooks if h.mechanical_key == "freeform"]
        assert len(freeform_hooks) == 1
        assert freeform_hooks[0].text == "   "  # verbatim, no trimming

    def test_mixed_choice_and_freeform_hooks_coexist(self, freeform_pack: GenrePack) -> None:
        """Structured and freeform hooks should both appear in hooks list."""
        builder = CharacterBuilder(freeform_pack)
        builder.start()
        builder.apply_choice(0)  # origins → structured hook
        builder.apply_freeform("My wound.")  # wound → freeform hook
        structured = [h for h in builder.hooks if h.mechanical_key != "freeform"]
        freeform = [h for h in builder.hooks if h.mechanical_key == "freeform"]
        assert len(structured) >= 1
        assert len(freeform) == 1

    def test_all_hook_types_work_as_scene_hook_type(self) -> None:
        """Every HookType value should work as a scene hook_type."""
        for hook_type in HookType:
            scenes = [
                CharCreationScene(
                    id=f"scene_{hook_type.value}",
                    title=f"Test {hook_type.value}",
                    narration="Test.",
                    choices=[],
                    allows_freeform=True,
                    hook_type=hook_type.value,
                ),
                CharCreationScene(
                    id="confirmation",
                    title="Done",
                    narration="Done.",
                    choices=[],
                    allows_freeform=False,
                ),
            ]
            pack = _freeform_hook_genre_pack(scenes=scenes)
            builder = CharacterBuilder(pack)
            builder.start()
            builder.apply_freeform("Test text.")
            assert len(builder.hooks) == 1
            assert builder.hooks[0].type == hook_type


# ---------------------------------------------------------------------------
# Rule coverage
# ---------------------------------------------------------------------------


class TestFreeformRuleCoverage:
    """Tests for project rules compliance."""

    def test_hook_type_field_not_shared_across_scenes(self) -> None:
        """hook_type should be per-scene, not a shared class attribute."""
        scene_with = CharCreationScene(
            id="with", title="W", narration="W.", hook_type="wound"
        )
        scene_without = CharCreationScene(
            id="without", title="WO", narration="WO."
        )
        assert scene_with.hook_type == "wound"
        assert scene_without.hook_type is None

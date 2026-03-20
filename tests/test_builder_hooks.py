"""Tests for CharacterBuilder hook extraction from structured choices.

Story 21-2: CharacterBuilder hook extraction from structured choices (3pts)

Acceptance criteria:
  AC1: Hook Type Mapping — mechanical_effects fields map to HookType enum values
  AC2: Hook Accumulation — CharacterBuilder tracks hooks during choice application
  AC3: Hook Preservation — hooks persisted through lifecycle (revert, serialize, build)
  AC4: Test Coverage — full TDD red-green cycle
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
# Fixtures — scenes with known mechanical_effects for hook testing
# ---------------------------------------------------------------------------


def _hook_test_genre_pack(
    scenes: list[CharCreationScene] | None = None,
) -> GenrePack:
    """Build a genre pack with scenes designed for hook extraction testing."""
    if scenes is None:
        scenes = _hook_test_scenes()
    return GenrePack(
        meta=PackMeta(name="hook_test", version="1.0.0", description="Hook test pack"),
        lore=Lore(world_name="Hookland"),
        rules=RulesConfig(
            allowed_classes=["Fighter", "Ranger", "Rogue", "Cleric"],
            allowed_races=["Human", "Dwarf", "Elf", "Halfling"],
        ),
        prompts=PromptExtensions(),
        char_creation=scenes,
    )


def _hook_test_scenes() -> list[CharCreationScene]:
    """Four content scenes + confirmation, covering all major hook-producing effects."""
    return [
        CharCreationScene(
            id="origins",
            title="Where Do You Come From?",
            narration="The old woman asks about your past.",
            choices=[
                CharCreationChoice(
                    label="The Hearthlands",
                    description="You grew up among rolling farmsteads and market towns.",
                    mechanical_effects={"race_hint": "Human", "background": "Farmer"},
                ),
                CharCreationChoice(
                    label="The Stone Halls",
                    description="You were raised beneath the mountain.",
                    mechanical_effects={"race_hint": "Dwarf", "background": "Smith"},
                ),
            ],
            allows_freeform=True,
        ),
        CharCreationScene(
            id="crucible",
            title="What Forged You?",
            narration="What shaped you?",
            choices=[
                CharCreationChoice(
                    label="The Blade",
                    description="You were forged in conflict.",
                    mechanical_effects={
                        "class_hint": "Fighter",
                        "personality_trait": "Disciplined",
                    },
                ),
                CharCreationChoice(
                    label="The Wild",
                    description="You survived alone in the untamed places.",
                    mechanical_effects={
                        "class_hint": "Ranger",
                        "personality_trait": "Self-reliant",
                    },
                ),
            ],
            allows_freeform=True,
        ),
        CharCreationScene(
            id="companion",
            title="Who Walks With You?",
            narration="Tell me about who matters most.",
            choices=[
                CharCreationChoice(
                    label="A Sworn Companion",
                    description="A fellow traveler bound by shared hardship.",
                    mechanical_effects={
                        "relationship": "sworn_companion",
                        "personality_trait": "Loyal",
                    },
                ),
                CharCreationChoice(
                    label="A Mentor Now Gone",
                    description="Someone older and wiser who taught you what mattered.",
                    mechanical_effects={
                        "relationship": "lost_mentor",
                        "personality_trait": "Reflective",
                    },
                ),
            ],
            allows_freeform=True,
        ),
        CharCreationScene(
            id="the_road",
            title="Where Does the Road Lead?",
            narration="What keeps your feet moving?",
            choices=[
                CharCreationChoice(
                    label="A Debt Unpaid",
                    description="Someone did you a kindness you can never repay.",
                    mechanical_effects={
                        "goals": "settle_a_debt",
                        "emotional_state": "Determined",
                    },
                ),
                CharCreationChoice(
                    label="Something Lost",
                    description="Something was taken from you.",
                    mechanical_effects={
                        "goals": "recover_what_was_lost",
                        "emotional_state": "Haunted",
                    },
                ),
            ],
            allows_freeform=True,
        ),
        CharCreationScene(
            id="confirmation",
            title="The Story So Far",
            narration="You step out into the night.",
            choices=[],
            allows_freeform=False,
        ),
    ]


@pytest.fixture
def hook_pack() -> GenrePack:
    return _hook_test_genre_pack()


def _build_through_all_scenes(
    builder: CharacterBuilder,
    choices: list[int] | None = None,
) -> None:
    """Helper: start and apply choices through all content scenes."""
    builder.start()
    if choices is None:
        # Default: pick first choice for each content scene
        choices = [0] * (len(builder.scenes) - 1)  # -1 for confirmation
    for idx in choices:
        builder.apply_choice(idx)


# ---------------------------------------------------------------------------
# AC1: Hook Type Mapping
# ---------------------------------------------------------------------------


class TestHookTypeMapping:
    """mechanical_effects keys should map to correct HookType enum values."""

    def test_race_hint_produces_origin_hook(self, hook_pack: GenrePack) -> None:
        """race_hint in origins scene → HookType.ORIGIN."""
        builder = CharacterBuilder(hook_pack)
        builder.start()
        builder.apply_choice(0)  # origins: race_hint=Human
        origin_hooks = [h for h in builder.hooks if h.type == HookType.ORIGIN]
        assert len(origin_hooks) >= 1
        assert origin_hooks[0].source_scene == "origins"

    def test_class_hint_produces_trait_hook(self, hook_pack: GenrePack) -> None:
        """class_hint → HookType.TRAIT (class is core identity)."""
        builder = CharacterBuilder(hook_pack)
        builder.start()
        builder.apply_choice(0)  # origins
        builder.apply_choice(0)  # crucible: class_hint=Fighter
        trait_hooks = [h for h in builder.hooks if h.type == HookType.TRAIT]
        assert len(trait_hooks) >= 1
        assert trait_hooks[0].source_scene == "crucible"

    def test_relationship_produces_relationship_hook(self, hook_pack: GenrePack) -> None:
        """relationship effect → HookType.RELATIONSHIP."""
        builder = CharacterBuilder(hook_pack)
        builder.start()
        builder.apply_choice(0)  # origins
        builder.apply_choice(0)  # crucible
        builder.apply_choice(0)  # companion: relationship=sworn_companion
        rel_hooks = [h for h in builder.hooks if h.type == HookType.RELATIONSHIP]
        assert len(rel_hooks) >= 1
        assert rel_hooks[0].source_scene == "companion"

    def test_goals_produces_goal_hook(self, hook_pack: GenrePack) -> None:
        """goals effect → HookType.GOAL."""
        builder = CharacterBuilder(hook_pack)
        builder.start()
        builder.apply_choice(0)  # origins
        builder.apply_choice(0)  # crucible
        builder.apply_choice(0)  # companion
        builder.apply_choice(0)  # the_road: goals=settle_a_debt
        goal_hooks = [h for h in builder.hooks if h.type == HookType.GOAL]
        assert len(goal_hooks) >= 1
        assert goal_hooks[0].source_scene == "the_road"

    def test_equipment_hints_produces_possession_hook(self) -> None:
        """equipment_hints → HookType.POSSESSION."""
        scenes = [
            CharCreationScene(
                id="gear",
                title="Your Equipment",
                narration="What do you carry?",
                choices=[
                    CharCreationChoice(
                        label="A Family Blade",
                        description="An old sword passed down through generations.",
                        mechanical_effects={
                            "equipment_hints": ["family_sword"],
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
        pack = _hook_test_genre_pack(scenes=scenes)
        builder = CharacterBuilder(pack)
        builder.start()
        builder.apply_choice(0)
        possession_hooks = [h for h in builder.hooks if h.type == HookType.POSSESSION]
        assert len(possession_hooks) >= 1
        assert possession_hooks[0].source_scene == "gear"

    def test_all_four_scenes_produce_distinct_hook_types(self, hook_pack: GenrePack) -> None:
        """Walking through all scenes produces hooks of different types."""
        builder = CharacterBuilder(hook_pack)
        _build_through_all_scenes(builder)
        hook_types = {h.type for h in builder.hooks}
        # Should have at least ORIGIN, TRAIT, RELATIONSHIP, GOAL
        assert HookType.ORIGIN in hook_types
        assert HookType.TRAIT in hook_types
        assert HookType.RELATIONSHIP in hook_types
        assert HookType.GOAL in hook_types

    def test_second_choice_variant_maps_correctly(self, hook_pack: GenrePack) -> None:
        """Picking the second choice should still produce the right hook type."""
        builder = CharacterBuilder(hook_pack)
        builder.start()
        builder.apply_choice(1)  # origins: Dwarf
        origin_hooks = [h for h in builder.hooks if h.type == HookType.ORIGIN]
        assert len(origin_hooks) >= 1
        # Text should come from choice description
        assert "mountain" in origin_hooks[0].text.lower()


# ---------------------------------------------------------------------------
# AC2: Hook Accumulation
# ---------------------------------------------------------------------------


class TestHookAccumulation:
    """CharacterBuilder should track hooks during choice application."""

    def test_builder_has_hooks_field(self, hook_pack: GenrePack) -> None:
        """CharacterBuilder should have a hooks list attribute."""
        builder = CharacterBuilder(hook_pack)
        assert hasattr(builder, "hooks")
        assert isinstance(builder.hooks, list)

    def test_hooks_initially_empty(self, hook_pack: GenrePack) -> None:
        """hooks list starts empty on a fresh builder."""
        builder = CharacterBuilder(hook_pack)
        assert builder.hooks == []

    def test_apply_choice_creates_hook(self, hook_pack: GenrePack) -> None:
        """Each apply_choice() with mechanical_effects creates a hook."""
        builder = CharacterBuilder(hook_pack)
        builder.start()
        builder.apply_choice(0)  # origins — has mechanical_effects
        assert len(builder.hooks) >= 1

    def test_hook_is_narrative_hook_instance(self, hook_pack: GenrePack) -> None:
        """Accumulated hooks should be NarrativeHook instances."""
        builder = CharacterBuilder(hook_pack)
        builder.start()
        builder.apply_choice(0)
        assert all(isinstance(h, NarrativeHook) for h in builder.hooks)

    def test_hook_text_from_choice_description(self, hook_pack: GenrePack) -> None:
        """Hook text should be pulled from the choice's description field."""
        builder = CharacterBuilder(hook_pack)
        builder.start()
        builder.apply_choice(0)  # "You grew up among rolling farmsteads and market towns."
        hook = builder.hooks[0]
        assert hook.text == "You grew up among rolling farmsteads and market towns."

    def test_hook_source_scene_matches_scene_id(self, hook_pack: GenrePack) -> None:
        """source_scene should match the CharCreationScene.id."""
        builder = CharacterBuilder(hook_pack)
        builder.start()
        builder.apply_choice(0)
        hook = builder.hooks[0]
        assert hook.source_scene == "origins"

    def test_hook_mechanical_key_is_first_effect_key(self, hook_pack: GenrePack) -> None:
        """mechanical_key should be set to the first key in mechanical_effects dict."""
        builder = CharacterBuilder(hook_pack)
        builder.start()
        builder.apply_choice(0)  # mechanical_effects: {race_hint: Human, background: Farmer}
        hook = next(h for h in builder.hooks if h.type == HookType.ORIGIN)
        assert hook.mechanical_key == "race_hint"

    def test_multiple_choices_accumulate_hooks(self, hook_pack: GenrePack) -> None:
        """Making choices across scenes accumulates hooks."""
        builder = CharacterBuilder(hook_pack)
        _build_through_all_scenes(builder)
        # 4 content scenes with choices → at least 4 hooks
        assert len(builder.hooks) >= 4

    def test_no_hook_for_empty_mechanical_effects(self) -> None:
        """A choice with empty mechanical_effects should not produce a hook."""
        scenes = [
            CharCreationScene(
                id="empty_scene",
                title="A Scene",
                narration="Nothing happens.",
                choices=[
                    CharCreationChoice(
                        label="Boring",
                        description="Nothing special.",
                        mechanical_effects={},
                    ),
                ],
            ),
            CharCreationScene(
                id="confirmation",
                title="Confirm",
                narration="Done.",
                choices=[],
                allows_freeform=False,
            ),
        ]
        pack = _hook_test_genre_pack(scenes=scenes)
        builder = CharacterBuilder(pack)
        builder.start()
        builder.apply_choice(0)
        assert len(builder.hooks) == 0

    def test_freeform_does_not_create_hook(self, hook_pack: GenrePack) -> None:
        """apply_freeform() should NOT create hooks (that's story 21-3)."""
        builder = CharacterBuilder(hook_pack)
        builder.start()
        builder.apply_freeform("I was born under a bad sign")
        assert len(builder.hooks) == 0


# ---------------------------------------------------------------------------
# AC3: Hook Preservation — revert, serialize, build
# ---------------------------------------------------------------------------


class TestHookRevert:
    """Hooks should be properly rolled back on revert_last_scene()."""

    def test_revert_removes_hook_from_reverted_scene(self, hook_pack: GenrePack) -> None:
        """Reverting a scene should remove the hook that was added by that scene."""
        builder = CharacterBuilder(hook_pack)
        builder.start()
        builder.apply_choice(0)  # origins → adds hook
        assert len(builder.hooks) >= 1
        builder.revert_last_scene()
        assert len(builder.hooks) == 0

    def test_revert_preserves_earlier_hooks(self, hook_pack: GenrePack) -> None:
        """Reverting second scene should keep hooks from first scene."""
        builder = CharacterBuilder(hook_pack)
        builder.start()
        builder.apply_choice(0)  # origins
        hooks_after_first = len(builder.hooks)
        builder.apply_choice(0)  # crucible
        hooks_after_second = len(builder.hooks)
        assert hooks_after_second > hooks_after_first

        builder.revert_last_scene()
        assert len(builder.hooks) == hooks_after_first

    def test_revert_then_different_choice_replaces_hook(self, hook_pack: GenrePack) -> None:
        """Revert and re-choose should produce hook from the new choice."""
        builder = CharacterBuilder(hook_pack)
        builder.start()
        builder.apply_choice(0)  # origins: Human
        builder.revert_last_scene()
        builder.apply_choice(1)  # origins: Dwarf
        origin_hooks = [h for h in builder.hooks if h.type == HookType.ORIGIN]
        assert len(origin_hooks) == 1
        assert "mountain" in origin_hooks[0].text.lower()


    def test_revert_after_freeform_preserves_earlier_hooks(
        self, hook_pack: GenrePack
    ) -> None:
        """choice→freeform→revert(freeform) must not destroy choice's hooks."""
        builder = CharacterBuilder(hook_pack)
        builder.start()
        builder.apply_choice(0)  # origins → adds hook(s)
        hooks_after_choice = len(builder.hooks)
        assert hooks_after_choice >= 1

        # Scene 2 (crucible) allows freeform — use it instead of a structured choice
        builder.apply_freeform("I was forged by hardship.")
        assert len(builder.hooks) == hooks_after_choice  # freeform adds no hooks

        builder.revert_last_scene()  # revert the freeform scene
        # Hooks from the choice scene must survive
        assert len(builder.hooks) == hooks_after_choice


class TestHookSerialization:
    """to_dict()/from_dict() should include and restore hooks."""

    def test_to_dict_includes_hooks(self, hook_pack: GenrePack) -> None:
        """Serialized builder state should include hooks list."""
        builder = CharacterBuilder(hook_pack)
        builder.start()
        builder.apply_choice(0)
        data = builder.to_dict()
        assert "hooks" in data

    def test_to_dict_hooks_are_serializable(self, hook_pack: GenrePack) -> None:
        """Hooks in to_dict() should be plain dicts (JSON-compatible)."""
        builder = CharacterBuilder(hook_pack)
        builder.start()
        builder.apply_choice(0)
        data = builder.to_dict()
        assert isinstance(data["hooks"], list)
        for hook_data in data["hooks"]:
            assert isinstance(hook_data, dict)
            assert "type" in hook_data
            assert "source_scene" in hook_data
            assert "text" in hook_data

    def test_from_dict_restores_hooks(self, hook_pack: GenrePack) -> None:
        """Deserialized builder should have the same hooks."""
        builder = CharacterBuilder(hook_pack)
        builder.start()
        builder.apply_choice(0)  # origins
        builder.apply_choice(0)  # crucible
        original_hooks = list(builder.hooks)
        data = builder.to_dict()
        restored = CharacterBuilder.from_dict(data, hook_pack)
        assert len(restored.hooks) == len(original_hooks)
        for orig, rest in zip(original_hooks, restored.hooks):
            assert orig.type == rest.type
            assert orig.source_scene == rest.source_scene
            assert orig.text == rest.text
            assert orig.mechanical_key == rest.mechanical_key

    def test_from_dict_without_hooks_key_defaults_empty(self, hook_pack: GenrePack) -> None:
        """Backward compat: old serialized data without 'hooks' key → empty list."""
        builder = CharacterBuilder(hook_pack)
        builder.start()
        data = builder.to_dict()
        # Simulate old data without hooks
        data.pop("hooks", None)
        restored = CharacterBuilder.from_dict(data, hook_pack)
        assert restored.hooks == []

    def test_roundtrip_hooks_mid_creation(self, hook_pack: GenrePack) -> None:
        """Serialize/restore mid-creation, continue, and hooks survive."""
        builder = CharacterBuilder(hook_pack)
        builder.start()
        builder.apply_choice(0)  # origins
        builder.apply_choice(0)  # crucible

        data = builder.to_dict()
        restored = CharacterBuilder.from_dict(data, hook_pack)

        # Continue from restored state
        restored.apply_choice(0)  # companion
        restored.apply_choice(0)  # the_road

        # Should have hooks from all 4 scenes
        assert len(restored.hooks) >= 4
        hook_types = {h.type for h in restored.hooks}
        assert HookType.ORIGIN in hook_types
        assert HookType.TRAIT in hook_types
        assert HookType.RELATIONSHIP in hook_types
        assert HookType.GOAL in hook_types


class TestHookBuild:
    """build() should transfer hooks to the Character object."""

    def test_build_transfers_hooks_to_character(self, hook_pack: GenrePack) -> None:
        """Character produced by build() should have hooks from the builder."""
        builder = CharacterBuilder(hook_pack)
        _build_through_all_scenes(builder)
        builder.set_name("Gareth")
        builder.generate_stats()
        character = builder.build()
        assert len(character.hooks) >= 4

    def test_built_character_hooks_are_narrative_hook_instances(
        self, hook_pack: GenrePack
    ) -> None:
        """Character.hooks should contain NarrativeHook instances."""
        builder = CharacterBuilder(hook_pack)
        _build_through_all_scenes(builder)
        builder.set_name("Gareth")
        builder.generate_stats()
        character = builder.build()
        assert all(isinstance(h, NarrativeHook) for h in character.hooks)

    def test_built_character_hook_types_match_builder(
        self, hook_pack: GenrePack
    ) -> None:
        """Hook types on Character should match what the builder extracted."""
        builder = CharacterBuilder(hook_pack)
        _build_through_all_scenes(builder)
        builder.set_name("Gareth")
        builder.generate_stats()
        builder_hook_types = {h.type for h in builder.hooks}
        character = builder.build()
        character_hook_types = {h.type for h in character.hooks}
        assert character_hook_types == builder_hook_types

    def test_built_character_hook_text_preserved(self, hook_pack: GenrePack) -> None:
        """Hook text on Character should match the builder's hooks."""
        builder = CharacterBuilder(hook_pack)
        builder.start()
        builder.apply_choice(0)  # origins: "You grew up among rolling farmsteads..."
        builder.apply_choice(0)  # crucible
        builder.apply_choice(0)  # companion
        builder.apply_choice(0)  # the_road
        builder.set_name("Gareth")
        builder.generate_stats()
        character = builder.build()
        origin_hooks = [h for h in character.hooks if h.type == HookType.ORIGIN]
        assert len(origin_hooks) >= 1
        assert "farmsteads" in origin_hooks[0].text.lower()

    def test_build_with_no_hooks_produces_empty_hooks_list(self) -> None:
        """A character built with no mechanical_effects choices has empty hooks."""
        scenes = [
            CharCreationScene(
                id="empty",
                title="Nothing",
                narration="Blank.",
                choices=[
                    CharCreationChoice(
                        label="Skip",
                        description="Nothing happens.",
                        mechanical_effects={},
                    ),
                ],
            ),
            CharCreationScene(
                id="confirmation",
                title="Confirm",
                narration="Done.",
                choices=[],
                allows_freeform=False,
            ),
        ]
        pack = _hook_test_genre_pack(scenes=scenes)
        builder = CharacterBuilder(pack)
        builder.start()
        builder.apply_choice(0)
        builder.set_name("Nobody")
        builder.generate_stats()
        character = builder.build()
        assert character.hooks == []


# ---------------------------------------------------------------------------
# Rule Coverage: Python review checklist enforcement
# ---------------------------------------------------------------------------


class TestRuleCoverage:
    """Tests enforcing Python review checklist rules on the hook implementation."""

    def test_hooks_not_shared_across_instances(self, hook_pack: GenrePack) -> None:
        """Rule #2 (mutable defaults): hooks list must not be shared between builders."""
        builder1 = CharacterBuilder(hook_pack)
        builder2 = CharacterBuilder(hook_pack)
        builder1.start()
        builder1.apply_choice(0)
        # builder2 should still have empty hooks
        assert builder2.hooks == []
        assert builder1.hooks is not builder2.hooks

    def test_hook_type_values_are_strings(self) -> None:
        """Rule #3 (type annotations): HookType values used in mapping should be valid."""
        for ht in HookType:
            assert isinstance(ht.value, str)
            assert len(ht.value) > 0

    def test_hooks_list_is_new_instance_per_builder(self, hook_pack: GenrePack) -> None:
        """Rule #2: Verify hooks list identity is unique per builder instance."""
        b1 = CharacterBuilder(hook_pack)
        b2 = CharacterBuilder(hook_pack)
        assert b1.hooks is not b2.hooks


# ---------------------------------------------------------------------------
# Edge Cases
# ---------------------------------------------------------------------------


class TestHookEdgeCases:
    """Edge cases for hook extraction."""

    def test_choice_with_only_personality_trait(self) -> None:
        """A choice with only personality_trait should still map to a hook type."""
        scenes = [
            CharCreationScene(
                id="personality",
                title="Personality",
                narration="Who are you?",
                choices=[
                    CharCreationChoice(
                        label="Kind Soul",
                        description="You always help others first.",
                        mechanical_effects={"personality_trait": "Kind"},
                    ),
                ],
            ),
            CharCreationScene(
                id="confirmation",
                title="Confirm",
                narration="Done.",
                choices=[],
                allows_freeform=False,
            ),
        ]
        pack = _hook_test_genre_pack(scenes=scenes)
        builder = CharacterBuilder(pack)
        builder.start()
        builder.apply_choice(0)
        # personality_trait should map to TRAIT
        assert len(builder.hooks) >= 1
        assert builder.hooks[0].type == HookType.TRAIT

    def test_choice_with_unknown_effect_still_produces_hook(self) -> None:
        """An effect key not in the known mapping should still produce a hook."""
        scenes = [
            CharCreationScene(
                id="mystery",
                title="Mystery",
                narration="Something strange.",
                choices=[
                    CharCreationChoice(
                        label="Strange Power",
                        description="You discovered an otherworldly ability.",
                        mechanical_effects={"magical_affinity": "shadow"},
                    ),
                ],
            ),
            CharCreationScene(
                id="confirmation",
                title="Confirm",
                narration="Done.",
                choices=[],
                allows_freeform=False,
            ),
        ]
        pack = _hook_test_genre_pack(scenes=scenes)
        builder = CharacterBuilder(pack)
        builder.start()
        builder.apply_choice(0)
        # Unknown effects should still produce a hook with TRAIT fallback
        assert len(builder.hooks) == 1
        assert builder.hooks[0].type == HookType.TRAIT
        assert builder.hooks[0].mechanical_key == "magical_affinity"

    def test_multiple_hooks_from_single_choice_with_multiple_mappable_effects(
        self,
    ) -> None:
        """A choice with both race_hint and relationship should produce multiple hooks."""
        scenes = [
            CharCreationScene(
                id="complex",
                title="Complex Scene",
                narration="Many things happened.",
                choices=[
                    CharCreationChoice(
                        label="Complex Choice",
                        description="You are a dwarf with a sworn companion.",
                        mechanical_effects={
                            "race_hint": "Dwarf",
                            "relationship": "sworn_companion",
                        },
                    ),
                ],
            ),
            CharCreationScene(
                id="confirmation",
                title="Confirm",
                narration="Done.",
                choices=[],
                allows_freeform=False,
            ),
        ]
        pack = _hook_test_genre_pack(scenes=scenes)
        builder = CharacterBuilder(pack)
        builder.start()
        builder.apply_choice(0)
        hook_types = {h.type for h in builder.hooks}
        # Should produce at least ORIGIN (from race_hint) and RELATIONSHIP
        assert HookType.ORIGIN in hook_types
        assert HookType.RELATIONSHIP in hook_types

    def test_revert_from_initial_scene_leaves_hooks_empty(
        self, hook_pack: GenrePack
    ) -> None:
        """Reverting when at the first scene should not crash and hooks stay empty."""
        builder = CharacterBuilder(hook_pack)
        builder.start()
        builder.apply_choice(0)
        builder.revert_last_scene()
        assert builder.hooks == []
        # Reverting again (nothing to revert) should be safe
        builder.revert_last_scene()
        assert builder.hooks == []

"""Tests for deepening prompts — CharacterCreationDM follow-up questions.

Story 21-6: When a scene has a hook_prompt, CharacterCreationDM presents it as
a follow-up after the player's initial choice. The player's answer appends
detail to the existing hook rather than replacing it.

TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: CharacterCreationDM has AWAITING_FOLLOWUP state with proper transitions
  AC2: hook_prompt is presented after player input when scene.hook_prompt exists
  AC3: Player's followup answer updates the hook text (append, preserve original)
  AC4: State transitions are tested (normal flow, followup flow, error cases)
  AC5: Backward compatible — scenes without hook_prompt work as before
"""

from unittest.mock import AsyncMock, MagicMock

import pytest

from sidequest.game.character_builder import BuilderState
from sidequest.game.state import GameState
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
# Helpers
# ---------------------------------------------------------------------------


def _make_genre_pack_with_hook_prompt(
    scenes: list[CharCreationScene] | None = None,
) -> GenrePack:
    """Build a GenrePack where the first scene has a hook_prompt for followup."""
    if scenes is None:
        scenes = [
            CharCreationScene(
                id="origins",
                title="Where Do You Come From?",
                narration="The old woman asks about your origins.",
                choices=[
                    CharCreationChoice(
                        label="The Hearthlands",
                        description="Farmsteads and market towns.",
                        mechanical_effects={"race_hint": "Human"},
                    ),
                    CharCreationChoice(
                        label="The Stone Halls",
                        description="Beneath the mountain.",
                        mechanical_effects={"race_hint": "Dwarf"},
                    ),
                ],
                allows_freeform=True,
                hook_type="origin",
                hook_prompt="What did you leave behind when you departed?",
            ),
            CharCreationScene(
                id="crucible",
                title="What Forged You?",
                narration="She asks what shaped you.",
                choices=[
                    CharCreationChoice(
                        label="The Blade",
                        description="Forged in conflict.",
                        mechanical_effects={
                            "class_hint": "Fighter",
                            "personality_trait": "Disciplined",
                        },
                    ),
                    CharCreationChoice(
                        label="The Shadow",
                        description="Clever and unseen.",
                        mechanical_effects={
                            "class_hint": "Rogue",
                            "personality_trait": "Cunning",
                        },
                    ),
                ],
                allows_freeform=True,
            ),
            CharCreationScene(
                id="confirmation",
                title="The Story So Far",
                narration="Your story begins.",
                choices=[],
                allows_freeform=False,
            ),
        ]

    return GenrePack(
        meta=PackMeta(name="test", version="0.1.0", description="Test genre pack"),
        lore=Lore(world_name="Testworld"),
        rules=RulesConfig(
            allowed_classes=["Fighter", "Rogue"],
            allowed_races=["Human", "Dwarf"],
        ),
        prompts=PromptExtensions(),
        char_creation=scenes,
    )


def _make_genre_pack_no_hook_prompt() -> GenrePack:
    """Build a GenrePack where NO scenes have hook_prompt (backward compat)."""
    scenes = [
        CharCreationScene(
            id="origins",
            title="Where Do You Come From?",
            narration="The old woman asks about your origins.",
            choices=[
                CharCreationChoice(
                    label="The Hearthlands",
                    description="Farmsteads and market towns.",
                    mechanical_effects={"race_hint": "Human"},
                ),
            ],
            allows_freeform=True,
        ),
        CharCreationScene(
            id="confirmation",
            title="The Story So Far",
            narration="Your story begins.",
            choices=[],
            allows_freeform=False,
        ),
    ]

    return GenrePack(
        meta=PackMeta(name="test", version="0.1.0", description="Test genre pack"),
        lore=Lore(world_name="Testworld"),
        rules=RulesConfig(
            allowed_classes=["Fighter", "Rogue"],
            allowed_races=["Human", "Dwarf"],
        ),
        prompts=PromptExtensions(),
        char_creation=scenes,
    )


def _make_genre_pack_multiple_hook_prompts() -> GenrePack:
    """Build a GenrePack where multiple scenes have hook_prompt."""
    scenes = [
        CharCreationScene(
            id="origins",
            title="Where Do You Come From?",
            narration="The old woman asks about your origins.",
            choices=[
                CharCreationChoice(
                    label="The Hearthlands",
                    description="Farmsteads and market towns.",
                    mechanical_effects={"race_hint": "Human"},
                ),
            ],
            allows_freeform=True,
            hook_type="origin",
            hook_prompt="What did you leave behind?",
        ),
        CharCreationScene(
            id="crucible",
            title="What Forged You?",
            narration="She asks what shaped you.",
            choices=[
                CharCreationChoice(
                    label="The Blade",
                    description="Forged in conflict.",
                    mechanical_effects={
                        "class_hint": "Fighter",
                        "personality_trait": "Disciplined",
                    },
                ),
            ],
            allows_freeform=True,
            hook_type="trait",
            hook_prompt="What scar does it leave on your soul?",
        ),
        CharCreationScene(
            id="confirmation",
            title="The Story So Far",
            narration="Your story begins.",
            choices=[],
            allows_freeform=False,
        ),
    ]

    return GenrePack(
        meta=PackMeta(name="test", version="0.1.0", description="Test genre pack"),
        lore=Lore(world_name="Testworld"),
        rules=RulesConfig(
            allowed_classes=["Fighter", "Rogue"],
            allowed_races=["Human", "Dwarf"],
        ),
        prompts=PromptExtensions(),
        char_creation=scenes,
    )


def _mock_discord_user(name: str = "Alice", user_id: int = 1001) -> MagicMock:
    """Create a mock Discord user that supports DMs."""
    user = MagicMock()
    user.name = name
    user.id = user_id
    user.display_name = name
    user.send = AsyncMock()
    return user


def _make_game_state() -> GameState:
    """Create a minimal GameState for testing."""
    return GameState(
        location="The tavern",
        time_of_day="evening",
        characters=[],
    )


# ---------------------------------------------------------------------------
# AC1: AWAITING_FOLLOWUP state with proper transitions
# ---------------------------------------------------------------------------


class TestAwaitingFollowupState:
    """AC1: CharacterCreationDM has AWAITING_FOLLOWUP state."""

    def test_builder_state_has_awaiting_followup(self) -> None:
        """BuilderState enum includes AWAITING_FOLLOWUP."""
        assert hasattr(BuilderState, "AWAITING_FOLLOWUP"), (
            "BuilderState must have AWAITING_FOLLOWUP member"
        )
        assert BuilderState.AWAITING_FOLLOWUP.value == "awaiting_followup", (
            "AWAITING_FOLLOWUP value should be 'awaiting_followup'"
        )

    @pytest.mark.asyncio
    async def test_dm_enters_awaiting_followup_after_choice_with_hook_prompt(
        self,
    ) -> None:
        """After a choice on a scene with hook_prompt, DM enters AWAITING_FOLLOWUP."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack_with_hook_prompt()
        user = _mock_discord_user()
        state = _make_game_state()

        flow = CharacterCreationDM(user=user, genre_pack=genre_pack, state=state)
        await flow.start()

        # Pick choice 1 on origins scene (which has hook_prompt)
        await flow.handle_response("1")

        # Should be in AWAITING_FOLLOWUP, not yet advanced to next scene
        assert flow.builder.state == BuilderState.AWAITING_FOLLOWUP, (
            "Builder should be AWAITING_FOLLOWUP after choice on scene with hook_prompt"
        )

    @pytest.mark.asyncio
    async def test_dm_enters_awaiting_followup_after_freeform_with_hook_prompt(
        self,
    ) -> None:
        """After freeform input on a scene with hook_prompt, DM enters AWAITING_FOLLOWUP."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack_with_hook_prompt()
        user = _mock_discord_user()
        state = _make_game_state()

        flow = CharacterCreationDM(user=user, genre_pack=genre_pack, state=state)
        await flow.start()

        # Freeform input on origins scene (which has hook_prompt)
        await flow.handle_response("I grew up in a fishing village")

        assert flow.builder.state == BuilderState.AWAITING_FOLLOWUP, (
            "Builder should be AWAITING_FOLLOWUP after freeform on scene with hook_prompt"
        )

    @pytest.mark.asyncio
    async def test_scene_index_does_not_advance_during_followup(self) -> None:
        """Scene index stays on the current scene during AWAITING_FOLLOWUP."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack_with_hook_prompt()
        user = _mock_discord_user()
        state = _make_game_state()

        flow = CharacterCreationDM(user=user, genre_pack=genre_pack, state=state)
        await flow.start()

        initial_index = flow.builder.current_scene_index
        await flow.handle_response("1")

        # Scene index should NOT have advanced yet — still on origins
        assert flow.builder.current_scene_index == initial_index, (
            "Scene index should not advance until followup is answered"
        )


# ---------------------------------------------------------------------------
# AC2: hook_prompt is presented after player input
# ---------------------------------------------------------------------------


class TestHookPromptPresentation:
    """AC2: hook_prompt is presented after player input when scene.hook_prompt exists."""

    @pytest.mark.asyncio
    async def test_hook_prompt_sent_after_choice(self) -> None:
        """After a choice on a scene with hook_prompt, the hook_prompt text is sent."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack_with_hook_prompt()
        user = _mock_discord_user()
        state = _make_game_state()

        flow = CharacterCreationDM(user=user, genre_pack=genre_pack, state=state)
        await flow.start()
        user.send.reset_mock()

        await flow.handle_response("1")

        # The hook_prompt should have been sent to the user
        all_dm_text = " ".join(str(c) for c in user.send.call_args_list).lower()
        assert "what did you leave behind" in all_dm_text, (
            "hook_prompt text should be sent to the user after choice"
        )

    @pytest.mark.asyncio
    async def test_hook_prompt_sent_after_freeform(self) -> None:
        """After freeform input on a scene with hook_prompt, the hook_prompt is sent."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack_with_hook_prompt()
        user = _mock_discord_user()
        state = _make_game_state()

        flow = CharacterCreationDM(user=user, genre_pack=genre_pack, state=state)
        await flow.start()
        user.send.reset_mock()

        await flow.handle_response("I grew up in a fishing village")

        all_dm_text = " ".join(str(c) for c in user.send.call_args_list).lower()
        assert "what did you leave behind" in all_dm_text, (
            "hook_prompt text should be sent after freeform input"
        )

    @pytest.mark.asyncio
    async def test_no_hook_prompt_when_scene_lacks_it(self) -> None:
        """When a scene has no hook_prompt, no followup question is asked."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack_with_hook_prompt()
        user = _mock_discord_user()
        state = _make_game_state()

        flow = CharacterCreationDM(user=user, genre_pack=genre_pack, state=state)
        await flow.start()

        # Answer scene 1 (with hook_prompt) + followup
        await flow.handle_response("1")
        await flow.handle_response("My family's farm")
        user.send.reset_mock()

        # Now on scene 2 (crucible — NO hook_prompt)
        await flow.handle_response("1")

        # Should NOT be in AWAITING_FOLLOWUP
        assert flow.builder.state != BuilderState.AWAITING_FOLLOWUP, (
            "Scene without hook_prompt should not trigger AWAITING_FOLLOWUP"
        )


# ---------------------------------------------------------------------------
# AC3: Player's followup answer updates the hook text
# ---------------------------------------------------------------------------


class TestFollowupDeepensHook:
    """AC3: Player's followup answer updates the hook text (append, preserve)."""

    @pytest.mark.asyncio
    async def test_followup_appends_to_hook_text(self) -> None:
        """The followup answer appends detail to the hook, not replaces it."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack_with_hook_prompt()
        user = _mock_discord_user()
        state = _make_game_state()

        flow = CharacterCreationDM(user=user, genre_pack=genre_pack, state=state)
        await flow.start()

        # Pick choice 1 on origins scene (has hook_prompt)
        await flow.handle_response("1")

        # Now in AWAITING_FOLLOWUP — answer the followup
        await flow.handle_response("My family's farm and my mother's lullabies")

        # Find the hook for the origins scene
        origin_hooks = [
            h for h in flow.builder.hooks if h.source_scene == "origins"
        ]
        assert len(origin_hooks) >= 1, "Should have at least one hook from origins scene"

        hook_text = origin_hooks[0].text
        # The followup should be appended, so the hook text should contain
        # both the original context AND the followup answer
        assert "family" in hook_text.lower() or "lullabies" in hook_text.lower(), (
            "Hook text should contain the followup answer content"
        )

    @pytest.mark.asyncio
    async def test_followup_preserves_original_hook(self) -> None:
        """The original hook text is preserved after followup deepening."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack_with_hook_prompt()
        user = _mock_discord_user()
        state = _make_game_state()

        flow = CharacterCreationDM(user=user, genre_pack=genre_pack, state=state)
        await flow.start()

        # Freeform input to get a known initial hook text
        await flow.handle_response("I grew up in a fishing village")

        # Capture the hook text before followup
        origin_hooks_before = [
            h for h in flow.builder.hooks if h.source_scene == "origins"
        ]
        assert len(origin_hooks_before) >= 1, "Should have hook from freeform"
        original_text = origin_hooks_before[0].text

        # Answer the followup
        await flow.handle_response("The smell of salt and my grandfather's boat")

        # Hook text should still contain the original
        origin_hooks_after = [
            h for h in flow.builder.hooks if h.source_scene == "origins"
        ]
        updated_text = origin_hooks_after[0].text

        assert original_text in updated_text or "fishing village" in updated_text.lower(), (
            "Original hook text should be preserved in the deepened hook"
        )
        assert "grandfather" in updated_text.lower() or "salt" in updated_text.lower(), (
            "Followup answer should be appended to the hook text"
        )

    @pytest.mark.asyncio
    async def test_followup_does_not_create_duplicate_hook(self) -> None:
        """Followup deepening modifies the existing hook, not creates a new one."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack_with_hook_prompt()
        user = _mock_discord_user()
        state = _make_game_state()

        flow = CharacterCreationDM(user=user, genre_pack=genre_pack, state=state)
        await flow.start()

        await flow.handle_response("1")

        hooks_before_followup = len(flow.builder.hooks)

        await flow.handle_response("My family's farm")

        hooks_after_followup = len(flow.builder.hooks)

        assert hooks_after_followup == hooks_before_followup, (
            "Followup should deepen existing hook, not add a new one"
        )


# ---------------------------------------------------------------------------
# AC4: State transitions (normal flow, followup flow, error cases)
# ---------------------------------------------------------------------------


class TestFollowupStateTransitions:
    """AC4: State transitions are tested for followup flow."""

    @pytest.mark.asyncio
    async def test_followup_then_advances_to_next_scene(self) -> None:
        """After answering the followup, the flow advances to the next scene."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack_with_hook_prompt()
        user = _mock_discord_user()
        state = _make_game_state()

        flow = CharacterCreationDM(user=user, genre_pack=genre_pack, state=state)
        await flow.start()

        # Pick choice on scene with hook_prompt
        await flow.handle_response("1")
        # Answer the followup
        await flow.handle_response("My family's farm")

        # Should have advanced past origins to crucible
        assert flow.builder.current_scene_index >= 1, (
            "After answering followup, should advance to next scene"
        )
        assert flow.builder.state == BuilderState.IN_PROGRESS, (
            "After answering followup, should be back in IN_PROGRESS"
        )

    @pytest.mark.asyncio
    async def test_next_scene_presented_after_followup(self) -> None:
        """After answering the followup, the next scene is presented."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack_with_hook_prompt()
        user = _mock_discord_user()
        state = _make_game_state()

        flow = CharacterCreationDM(user=user, genre_pack=genre_pack, state=state)
        await flow.start()

        await flow.handle_response("1")
        user.send.reset_mock()

        await flow.handle_response("My family's farm")

        # Should have sent the next scene (crucible)
        all_dm_text = " ".join(str(c) for c in user.send.call_args_list).lower()
        assert "forged" in all_dm_text or "blade" in all_dm_text or "crucible" in all_dm_text, (
            "Next scene should be presented after answering followup"
        )

    @pytest.mark.asyncio
    async def test_full_flow_with_followup_reaches_completion(self) -> None:
        """Full creation flow with a followup scene reaches COMPLETE after name."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack_with_hook_prompt()
        user = _mock_discord_user()
        state = _make_game_state()

        flow = CharacterCreationDM(user=user, genre_pack=genre_pack, state=state)
        await flow.start()

        # Scene 1 (origins, has hook_prompt): pick choice
        await flow.handle_response("1")
        # Answer followup
        await flow.handle_response("My family's farm")
        # Scene 2 (crucible, no hook_prompt): pick choice
        await flow.handle_response("1")
        # Name
        await flow.handle_response("Aldric")

        assert flow.builder.state == BuilderState.COMPLETE, (
            "Full flow with followup should reach COMPLETE"
        )
        assert len(state.characters) == 1, (
            "Character should be added to GameState"
        )
        assert state.characters[0].name == "Aldric", (
            "Character name should match"
        )

    @pytest.mark.asyncio
    async def test_multiple_scenes_with_hook_prompts(self) -> None:
        """Multiple scenes with hook_prompts each trigger their own followup."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack_multiple_hook_prompts()
        user = _mock_discord_user()
        state = _make_game_state()

        flow = CharacterCreationDM(user=user, genre_pack=genre_pack, state=state)
        await flow.start()

        # Scene 1 (origins, has hook_prompt)
        await flow.handle_response("1")
        assert flow.builder.state == BuilderState.AWAITING_FOLLOWUP, (
            "First scene with hook_prompt should trigger AWAITING_FOLLOWUP"
        )
        await flow.handle_response("My family's farm")

        # Scene 2 (crucible, also has hook_prompt)
        await flow.handle_response("1")
        assert flow.builder.state == BuilderState.AWAITING_FOLLOWUP, (
            "Second scene with hook_prompt should also trigger AWAITING_FOLLOWUP"
        )
        await flow.handle_response("A restless anger")

        # Should now be at confirmation
        assert flow.builder.state == BuilderState.CONFIRMATION, (
            "After all scenes with followups, should reach CONFIRMATION"
        )

    @pytest.mark.asyncio
    async def test_empty_followup_answer_rejected(self) -> None:
        """Empty followup answer should be rejected with error message."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack_with_hook_prompt()
        user = _mock_discord_user()
        state = _make_game_state()

        flow = CharacterCreationDM(user=user, genre_pack=genre_pack, state=state)
        await flow.start()

        await flow.handle_response("1")
        user.send.reset_mock()

        # Empty followup
        await flow.handle_response("")

        # Should still be in AWAITING_FOLLOWUP
        assert flow.builder.state == BuilderState.AWAITING_FOLLOWUP, (
            "Empty followup should not advance — still AWAITING_FOLLOWUP"
        )
        assert user.send.called, (
            "Should send error message for empty followup"
        )


# ---------------------------------------------------------------------------
# AC5: Backward compatibility — scenes without hook_prompt
# ---------------------------------------------------------------------------


class TestBackwardCompatibility:
    """AC5: Scenes without hook_prompt work exactly as before."""

    @pytest.mark.asyncio
    async def test_no_hook_prompt_skips_followup(self) -> None:
        """Scenes without hook_prompt advance directly without followup."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack_no_hook_prompt()
        user = _mock_discord_user()
        state = _make_game_state()

        flow = CharacterCreationDM(user=user, genre_pack=genre_pack, state=state)
        await flow.start()

        await flow.handle_response("1")

        # Should go directly to CONFIRMATION (no followup detour)
        assert flow.builder.state == BuilderState.CONFIRMATION, (
            "Scene without hook_prompt should advance directly to next state"
        )

    @pytest.mark.asyncio
    async def test_no_hook_prompt_full_flow_unchanged(self) -> None:
        """Full flow without hook_prompt works identically to pre-21-6 behavior."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack_no_hook_prompt()
        user = _mock_discord_user()
        state = _make_game_state()

        flow = CharacterCreationDM(user=user, genre_pack=genre_pack, state=state)
        await flow.start()

        await flow.handle_response("1")
        await flow.handle_response("Aldric")

        assert flow.builder.state == BuilderState.COMPLETE, (
            "Full flow without hook_prompt should reach COMPLETE"
        )
        assert len(state.characters) == 1, (
            "Character should be added"
        )

    @pytest.mark.asyncio
    async def test_freeform_without_hook_prompt_advances_normally(self) -> None:
        """Freeform input on scene without hook_prompt advances without followup."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack_no_hook_prompt()
        user = _mock_discord_user()
        state = _make_game_state()

        flow = CharacterCreationDM(user=user, genre_pack=genre_pack, state=state)
        await flow.start()

        await flow.handle_response("I grew up in a fishing village")

        # Should advance directly — no AWAITING_FOLLOWUP
        assert flow.builder.state != BuilderState.AWAITING_FOLLOWUP, (
            "Freeform without hook_prompt should not enter AWAITING_FOLLOWUP"
        )


# ---------------------------------------------------------------------------
# Rule enforcement: BuilderState serialization roundtrip
# ---------------------------------------------------------------------------


class TestBuilderStateSerialization:
    """Ensure AWAITING_FOLLOWUP state survives serialization/deserialization."""

    @pytest.mark.asyncio
    async def test_awaiting_followup_survives_serialization(self) -> None:
        """AWAITING_FOLLOWUP state can be serialized and restored via to_dict/from_dict."""
        from sidequest.game.character_builder import CharacterBuilder

        genre_pack = _make_genre_pack_with_hook_prompt()
        builder = CharacterBuilder(genre_pack)
        builder.start()

        # Manually set state to AWAITING_FOLLOWUP to test serialization
        builder.state = BuilderState.AWAITING_FOLLOWUP

        data = builder.to_dict()
        assert data["state"] == "awaiting_followup", (
            "Serialized state should be 'awaiting_followup'"
        )

        restored = CharacterBuilder.from_dict(data, genre_pack)
        assert restored.state == BuilderState.AWAITING_FOLLOWUP, (
            "Deserialized state should be AWAITING_FOLLOWUP"
        )


# ---------------------------------------------------------------------------
# Rule enforcement: Python review checklist
# ---------------------------------------------------------------------------


class TestRuleEnforcement:
    """Tests enforcing Python review checklist rules for the new code."""

    def test_awaiting_followup_is_valid_builder_state_value(self) -> None:
        """Rule #3 (type annotations): AWAITING_FOLLOWUP is a proper enum member."""
        # Ensures the new state follows the str-enum pattern
        state = BuilderState.AWAITING_FOLLOWUP
        assert isinstance(state, str), "BuilderState members should be str"
        assert isinstance(state, BuilderState), "Should be a BuilderState instance"

    @pytest.mark.asyncio
    async def test_handle_response_awaits_properly(self) -> None:
        """Rule #9 (async/await): handle_response during followup is properly awaited."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack_with_hook_prompt()
        user = _mock_discord_user()
        state = _make_game_state()

        flow = CharacterCreationDM(user=user, genre_pack=genre_pack, state=state)
        await flow.start()
        await flow.handle_response("1")

        # Verify the async call completed (no coroutine left un-awaited)
        result = await flow.handle_response("My answer to the followup")
        assert result is None, (
            "handle_response should return None (async completion, not a coroutine object)"
        )


# ---------------------------------------------------------------------------
# Reviewer round-trip: state machine integrity gaps
# ---------------------------------------------------------------------------


class TestStateGuardDuringFollowup:
    """Reviewer HIGH: apply_choice/apply_freeform must reject AWAITING_FOLLOWUP."""

    def test_apply_choice_rejected_during_awaiting_followup(self) -> None:
        """apply_choice raises InvalidChoiceError when state is AWAITING_FOLLOWUP."""
        from sidequest.game.character_builder import CharacterBuilder, InvalidChoiceError

        genre_pack = _make_genre_pack_with_hook_prompt()
        builder = CharacterBuilder(genre_pack)
        builder.start()

        # Apply first choice — enters AWAITING_FOLLOWUP because scene has hook_prompt
        builder.apply_choice(0)
        assert builder.state == BuilderState.AWAITING_FOLLOWUP

        # Trying to apply another choice should be rejected
        with pytest.raises(InvalidChoiceError):
            builder.apply_choice(0)

    def test_apply_freeform_rejected_during_awaiting_followup(self) -> None:
        """apply_freeform raises InvalidChoiceError when state is AWAITING_FOLLOWUP."""
        from sidequest.game.character_builder import CharacterBuilder, InvalidChoiceError

        genre_pack = _make_genre_pack_with_hook_prompt()
        builder = CharacterBuilder(genre_pack)
        builder.start()

        # Apply first choice — enters AWAITING_FOLLOWUP
        builder.apply_choice(0)
        assert builder.state == BuilderState.AWAITING_FOLLOWUP

        # Trying freeform should also be rejected
        with pytest.raises(InvalidChoiceError):
            builder.apply_freeform("some text")

    def test_state_not_corrupted_by_rejected_choice_during_followup(self) -> None:
        """After rejected apply_choice during followup, state remains AWAITING_FOLLOWUP."""
        from sidequest.game.character_builder import CharacterBuilder, InvalidChoiceError

        genre_pack = _make_genre_pack_with_hook_prompt()
        builder = CharacterBuilder(genre_pack)
        builder.start()

        builder.apply_choice(0)
        hooks_before = len(builder.hooks)
        scene_index_before = builder.current_scene_index

        with pytest.raises(InvalidChoiceError):
            builder.apply_choice(0)

        assert builder.state == BuilderState.AWAITING_FOLLOWUP, (
            "State should remain AWAITING_FOLLOWUP after rejected call"
        )
        assert len(builder.hooks) == hooks_before, (
            "Hooks should not be modified by rejected call"
        )
        assert builder.current_scene_index == scene_index_before, (
            "Scene index should not change after rejected call"
        )


class TestFollowupSilentFailure:
    """Reviewer HIGH: apply_followup must not silently discard text."""

    def test_apply_followup_raises_when_no_hook_matches(self) -> None:
        """apply_followup raises error when no hook exists for the current scene."""
        from sidequest.game.character_builder import CharacterBuilder, InvalidChoiceError

        # Create a scene with hook_prompt but NO hook_type (freeform won't create a hook)
        scenes = [
            CharCreationScene(
                id="origins",
                title="Where Do You Come From?",
                narration="The old woman asks about your origins.",
                choices=[],
                allows_freeform=True,
                hook_type=None,  # No hook_type — freeform creates no hook
                hook_prompt="What did you leave behind?",
            ),
            CharCreationScene(
                id="confirmation",
                title="Done",
                narration="Your story begins.",
                choices=[],
                allows_freeform=False,
            ),
        ]
        genre_pack = _make_genre_pack_with_hook_prompt(scenes=scenes)
        builder = CharacterBuilder(genre_pack)
        builder.start()

        # Freeform with no hook_type creates no hook, but hook_prompt triggers followup
        builder.apply_freeform("I grew up in a fishing village")
        assert builder.state == BuilderState.AWAITING_FOLLOWUP

        # No hooks match this scene — followup should raise, not silently discard
        with pytest.raises(InvalidChoiceError):
            builder.apply_followup("My grandmother's stories")

    def test_followup_text_not_silently_lost(self) -> None:
        """When a hook exists, followup text is actually appended (not lost)."""
        from sidequest.game.character_builder import CharacterBuilder

        genre_pack = _make_genre_pack_with_hook_prompt()
        builder = CharacterBuilder(genre_pack)
        builder.start()

        # Choice creates a hook via mechanical_effects
        builder.apply_choice(0)
        assert builder.state == BuilderState.AWAITING_FOLLOWUP

        origin_hooks = [h for h in builder.hooks if h.source_scene == "origins"]
        assert len(origin_hooks) >= 1
        original_text = origin_hooks[0].text

        builder.apply_followup("the sound of my mother's voice")

        updated_hooks = [h for h in builder.hooks if h.source_scene == "origins"]
        assert "mother" in updated_hooks[0].text.lower(), (
            "Followup text must appear in the hook"
        )
        assert original_text in updated_hooks[0].text, (
            "Original text must be preserved"
        )


class TestRevertDuringFollowup:
    """Reviewer MEDIUM: revert_last_scene during AWAITING_FOLLOWUP."""

    def test_revert_from_awaiting_followup_returns_to_in_progress(self) -> None:
        """Reverting from AWAITING_FOLLOWUP should return to IN_PROGRESS on same scene."""
        from sidequest.game.character_builder import CharacterBuilder

        genre_pack = _make_genre_pack_with_hook_prompt()
        builder = CharacterBuilder(genre_pack)
        builder.start()

        # Apply choice → AWAITING_FOLLOWUP
        builder.apply_choice(0)
        assert builder.state == BuilderState.AWAITING_FOLLOWUP

        # Revert should undo the choice and return to IN_PROGRESS
        scene = builder.revert_last_scene()
        assert scene is not None, "Revert should return the current scene"
        assert builder.state == BuilderState.IN_PROGRESS, (
            "After revert from AWAITING_FOLLOWUP, should be IN_PROGRESS"
        )

    def test_revert_from_awaiting_followup_undoes_hooks(self) -> None:
        """Reverting from AWAITING_FOLLOWUP should remove hooks added by that choice."""
        from sidequest.game.character_builder import CharacterBuilder

        genre_pack = _make_genre_pack_with_hook_prompt()
        builder = CharacterBuilder(genre_pack)
        builder.start()

        hooks_before = len(builder.hooks)
        builder.apply_choice(0)
        hooks_after_choice = len(builder.hooks)
        assert hooks_after_choice > hooks_before, "Choice should have added hooks"

        builder.revert_last_scene()
        assert len(builder.hooks) == hooks_before, (
            "Revert should remove hooks added during the choice"
        )

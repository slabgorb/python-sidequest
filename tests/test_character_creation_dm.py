"""Tests for character creation via DM — driving CharacterBuilder state machine.

Story 9-6: Character creation via DM — drive CharacterBuilder state machine
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: "Create new" triggers CharacterBuilder state machine via DM
  AC2: Bot presents each scene's choices to the player
  AC3: Player responses drive state transitions
  AC4: Completed character is added to GameState
  AC5: Error handling for invalid responses
"""

from unittest.mock import AsyncMock, MagicMock

import pytest

from sidequest.game.character import Character
from sidequest.game.character_builder import (
    BuilderState,
    CharacterBuilder,
)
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


def _make_genre_pack(scenes: list[CharCreationScene] | None = None) -> GenrePack:
    """Build a minimal GenrePack for testing character creation DM flow."""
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


def _mock_discord_user(name="Alice", user_id=1001):
    """Create a mock Discord user that supports DMs."""
    user = MagicMock()
    user.name = name
    user.id = user_id
    user.display_name = name
    user.send = AsyncMock()
    return user


def _make_state_with_characters() -> GameState:
    """Create a GameState with a roster of characters."""
    return GameState(
        location="The tavern",
        time_of_day="evening",
        characters=[
            Character(name="Thorin", char_class="Fighter", race="Dwarf"),
        ],
    )


# ---------------------------------------------------------------------------
# AC1: "Create new" triggers CharacterBuilder state machine via DM
# ---------------------------------------------------------------------------


class TestCreateNewTriggersBuilder:
    """AC1: Selecting 'create new' triggers CharacterBuilder via DM."""

    @pytest.mark.asyncio
    async def test_create_new_starts_builder_dm_flow(self):
        """When player selects 'create new', a CharacterBuilder DM flow begins."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack()
        user = _mock_discord_user()
        state = _make_state_with_characters()

        flow = CharacterCreationDM(user=user, genre_pack=genre_pack, state=state)
        assert flow is not None, "CharacterCreationDM should be instantiable"

    @pytest.mark.asyncio
    async def test_start_transitions_builder_to_in_progress(self):
        """Starting the DM flow transitions the internal builder to IN_PROGRESS."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack()
        user = _mock_discord_user()
        state = _make_state_with_characters()

        flow = CharacterCreationDM(user=user, genre_pack=genre_pack, state=state)
        await flow.start()

        assert flow.builder.state == BuilderState.IN_PROGRESS, (
            "Builder should be IN_PROGRESS after start"
        )

    @pytest.mark.asyncio
    async def test_start_sends_first_scene_dm(self):
        """Starting the flow sends the first scene's narration as a DM."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack()
        user = _mock_discord_user()
        state = _make_state_with_characters()

        flow = CharacterCreationDM(user=user, genre_pack=genre_pack, state=state)
        await flow.start()

        assert user.send.called, "User should receive a DM when flow starts"
        dm_content = " ".join(str(c) for c in user.send.call_args_list).lower()
        assert (
            "origins" in dm_content
            or "where" in dm_content
            or "old woman" in dm_content
        ), "First DM should contain the first scene's narration or title"

    @pytest.mark.asyncio
    async def test_selector_create_new_triggers_creation_flow(self):
        """CharacterSelector returning CREATE_NEW triggers the creation DM flow."""
        from sidequest.discord.character_create import start_character_creation_dm

        genre_pack = _make_genre_pack()
        user = _mock_discord_user()
        state = _make_state_with_characters()

        # start_character_creation_dm should be the entry point from selection
        result = await start_character_creation_dm(
            user=user, genre_pack=genre_pack, state=state
        )

        # Should have sent at least one DM (the first scene)
        assert user.send.called, "Creation flow should DM the user"


# ---------------------------------------------------------------------------
# AC2: Bot presents each scene's choices to the player
# ---------------------------------------------------------------------------


class TestScenePresentation:
    """AC2: Bot presents each scene's choices to the player via DM."""

    @pytest.mark.asyncio
    async def test_scene_choices_presented_in_dm(self):
        """Each scene's choices are sent to the player as numbered options."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack()
        user = _mock_discord_user()
        state = _make_state_with_characters()

        flow = CharacterCreationDM(user=user, genre_pack=genre_pack, state=state)
        await flow.start()

        dm_content = " ".join(str(c) for c in user.send.call_args_list).lower()
        # First scene should present "The Hearthlands" and "The Stone Halls"
        assert "hearthlands" in dm_content, "Should present first choice label"
        assert "stone halls" in dm_content, "Should present second choice label"

    @pytest.mark.asyncio
    async def test_scene_narration_included_in_dm(self):
        """Scene narration text is included in the DM message."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack()
        user = _mock_discord_user()
        state = _make_state_with_characters()

        flow = CharacterCreationDM(user=user, genre_pack=genre_pack, state=state)
        await flow.start()

        dm_content = " ".join(str(c) for c in user.send.call_args_list).lower()
        assert "old woman" in dm_content or "origins" in dm_content, (
            "DM should include scene narration"
        )

    @pytest.mark.asyncio
    async def test_choices_are_numbered(self):
        """Choices are presented with numbers so the player can pick by number."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack()
        user = _mock_discord_user()
        state = _make_state_with_characters()

        flow = CharacterCreationDM(user=user, genre_pack=genre_pack, state=state)
        await flow.start()

        dm_content = " ".join(str(c) for c in user.send.call_args_list)
        assert "1." in dm_content or "1)" in dm_content, "Choices should be numbered"

    @pytest.mark.asyncio
    async def test_freeform_hint_shown_when_allowed(self):
        """If a scene allows freeform input, the DM indicates this."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack()
        user = _mock_discord_user()
        state = _make_state_with_characters()

        flow = CharacterCreationDM(user=user, genre_pack=genre_pack, state=state)
        await flow.start()

        dm_content = " ".join(str(c) for c in user.send.call_args_list).lower()
        # Should hint that freeform is available
        assert any(
            word in dm_content
            for word in ["your own", "freeform", "write", "type", "describe"]
        ), "DM should indicate freeform input is allowed when scene supports it"


# ---------------------------------------------------------------------------
# AC3: Player responses drive state transitions
# ---------------------------------------------------------------------------


class TestStateTransitions:
    """AC3: Player responses drive state transitions through scenes."""

    @pytest.mark.asyncio
    async def test_numeric_choice_advances_scene(self):
        """Player responding with a number advances to the next scene."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack()
        user = _mock_discord_user()
        state = _make_state_with_characters()

        flow = CharacterCreationDM(user=user, genre_pack=genre_pack, state=state)
        await flow.start()

        # Player picks choice 1 (The Hearthlands)
        await flow.handle_response("1")

        # Builder should have advanced past scene 0
        assert flow.builder.current_scene_index >= 1, (
            "Choosing '1' should advance to the next scene"
        )

    @pytest.mark.asyncio
    async def test_next_scene_presented_after_choice(self):
        """After a choice, the next scene is presented via DM."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack()
        user = _mock_discord_user()
        state = _make_state_with_characters()

        flow = CharacterCreationDM(user=user, genre_pack=genre_pack, state=state)
        await flow.start()
        user.send.reset_mock()

        await flow.handle_response("1")

        # Should have sent the second scene
        assert user.send.called, "Next scene should be sent after a valid choice"
        dm_content = " ".join(str(c) for c in user.send.call_args_list).lower()
        assert (
            "forged" in dm_content or "blade" in dm_content or "crucible" in dm_content
        ), "Second scene content should appear after advancing"

    @pytest.mark.asyncio
    async def test_freeform_input_advances_scene(self):
        """Freeform text input advances to the next scene."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack()
        user = _mock_discord_user()
        state = _make_state_with_characters()

        flow = CharacterCreationDM(user=user, genre_pack=genre_pack, state=state)
        await flow.start()

        # Player writes freeform instead of picking a number
        await flow.handle_response("I grew up in a fishing village on the coast")

        assert flow.builder.current_scene_index >= 1, (
            "Freeform input should advance to the next scene"
        )

    @pytest.mark.asyncio
    async def test_full_flow_reaches_confirmation(self):
        """Walking through all scenes reaches CONFIRMATION state."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack()
        user = _mock_discord_user()
        state = _make_state_with_characters()

        flow = CharacterCreationDM(user=user, genre_pack=genre_pack, state=state)
        await flow.start()

        # Scene 1: origins — pick choice 1
        await flow.handle_response("1")
        # Scene 2: crucible — pick choice 1
        await flow.handle_response("1")

        # Should be at CONFIRMATION after all scenes
        assert flow.builder.state == BuilderState.CONFIRMATION, (
            "Builder should reach CONFIRMATION after all scenes"
        )

    @pytest.mark.asyncio
    async def test_name_prompt_during_flow(self):
        """The flow prompts the player for a character name."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack()
        user = _mock_discord_user()
        state = _make_state_with_characters()

        flow = CharacterCreationDM(user=user, genre_pack=genre_pack, state=state)
        await flow.start()

        # Walk through scenes
        await flow.handle_response("1")
        await flow.handle_response("1")

        # At confirmation, should ask for name
        dm_content = " ".join(str(c) for c in user.send.call_args_list).lower()
        assert "name" in dm_content, (
            "Flow should prompt the player for a character name"
        )

    @pytest.mark.asyncio
    async def test_name_response_sets_builder_name(self):
        """Providing a name sets it on the builder."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack()
        user = _mock_discord_user()
        state = _make_state_with_characters()

        flow = CharacterCreationDM(user=user, genre_pack=genre_pack, state=state)
        await flow.start()

        await flow.handle_response("1")
        await flow.handle_response("1")
        # Now provide name
        await flow.handle_response("Aldric")

        assert flow.builder.name == "Aldric", (
            "Name response should set the builder's name"
        )


# ---------------------------------------------------------------------------
# AC4: Completed character is added to GameState
# ---------------------------------------------------------------------------


class TestCharacterAddedToState:
    """AC4: Completed character is added to GameState."""

    @pytest.mark.asyncio
    async def test_completed_character_added_to_state(self):
        """After completing creation, the new character appears in GameState."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack()
        user = _mock_discord_user()
        state = _make_state_with_characters()
        original_count = len(state.characters)

        flow = CharacterCreationDM(user=user, genre_pack=genre_pack, state=state)
        await flow.start()

        await flow.handle_response("1")  # origins: Human
        await flow.handle_response("1")  # crucible: Fighter
        await flow.handle_response("Aldric")  # name

        assert len(state.characters) == original_count + 1, (
            "New character should be added to GameState"
        )

    @pytest.mark.asyncio
    async def test_completed_character_has_correct_attributes(self):
        """The created character has the race/class from the player's choices."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack()
        user = _mock_discord_user()
        state = _make_state_with_characters()

        flow = CharacterCreationDM(user=user, genre_pack=genre_pack, state=state)
        await flow.start()

        await flow.handle_response("1")  # origins: Human
        await flow.handle_response("1")  # crucible: Fighter
        await flow.handle_response("Aldric")

        new_char = next(c for c in state.characters if c.name == "Aldric")
        assert new_char.race == "Human", "Character should have chosen race"
        assert new_char.char_class == "Fighter", "Character should have chosen class"

    @pytest.mark.asyncio
    async def test_completed_character_assigned_to_player(self):
        """The new character's player_name is set to the Discord user."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack()
        user = _mock_discord_user("Alice", 1001)
        state = _make_state_with_characters()

        flow = CharacterCreationDM(user=user, genre_pack=genre_pack, state=state)
        await flow.start()

        await flow.handle_response("1")
        await flow.handle_response("1")
        await flow.handle_response("Aldric")

        new_char = next(c for c in state.characters if c.name == "Aldric")
        assert new_char.player_name == "Alice", (
            "New character should be assigned to the creating player"
        )

    @pytest.mark.asyncio
    async def test_builder_state_is_complete_after_build(self):
        """After the character is built, the builder reaches COMPLETE state."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack()
        user = _mock_discord_user()
        state = _make_state_with_characters()

        flow = CharacterCreationDM(user=user, genre_pack=genre_pack, state=state)
        await flow.start()

        await flow.handle_response("1")
        await flow.handle_response("1")
        await flow.handle_response("Aldric")

        assert flow.builder.state == BuilderState.COMPLETE, (
            "Builder should be COMPLETE after character is built"
        )

    @pytest.mark.asyncio
    async def test_confirmation_dm_sent_after_creation(self):
        """Player receives a confirmation DM after character is created."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack()
        user = _mock_discord_user()
        state = _make_state_with_characters()

        flow = CharacterCreationDM(user=user, genre_pack=genre_pack, state=state)
        await flow.start()

        await flow.handle_response("1")
        await flow.handle_response("1")
        await flow.handle_response("Aldric")

        dm_content = " ".join(str(c) for c in user.send.call_args_list).lower()
        assert "aldric" in dm_content, (
            "Confirmation DM should mention the character's name"
        )


# ---------------------------------------------------------------------------
# AC5: Error handling for invalid responses
# ---------------------------------------------------------------------------


class TestErrorHandling:
    """AC5: Error handling for invalid responses during creation flow."""

    @pytest.mark.asyncio
    async def test_invalid_choice_number_sends_error(self):
        """Out-of-range choice number sends an error and does not advance."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack()
        user = _mock_discord_user()
        state = _make_state_with_characters()

        flow = CharacterCreationDM(user=user, genre_pack=genre_pack, state=state)
        await flow.start()
        user.send.reset_mock()

        await flow.handle_response("99")

        # Should remain on scene 0
        assert flow.builder.current_scene_index == 0, (
            "Invalid choice should not advance the scene"
        )
        # Should have sent an error message
        assert user.send.called, "Should send error feedback for invalid choice"

    @pytest.mark.asyncio
    async def test_negative_choice_number_sends_error(self):
        """Negative choice number sends an error and does not advance."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack()
        user = _mock_discord_user()
        state = _make_state_with_characters()

        flow = CharacterCreationDM(user=user, genre_pack=genre_pack, state=state)
        await flow.start()

        await flow.handle_response("-1")

        assert flow.builder.current_scene_index == 0, (
            "Negative choice should not advance the scene"
        )

    @pytest.mark.asyncio
    async def test_empty_name_rejected(self):
        """Empty string for character name is rejected with error message."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack()
        user = _mock_discord_user()
        state = _make_state_with_characters()

        flow = CharacterCreationDM(user=user, genre_pack=genre_pack, state=state)
        await flow.start()

        await flow.handle_response("1")
        await flow.handle_response("1")
        user.send.reset_mock()

        # Empty name
        await flow.handle_response("")

        # Builder should not have a name set
        assert flow.builder.name == "", "Empty name should be rejected"
        assert user.send.called, "Should send error for empty name"

    @pytest.mark.asyncio
    async def test_whitespace_name_rejected(self):
        """Whitespace-only name is rejected."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack()
        user = _mock_discord_user()
        state = _make_state_with_characters()

        flow = CharacterCreationDM(user=user, genre_pack=genre_pack, state=state)
        await flow.start()

        await flow.handle_response("1")
        await flow.handle_response("1")

        await flow.handle_response("   ")

        assert flow.builder.name == "", "Whitespace-only name should be rejected"

    @pytest.mark.asyncio
    async def test_freeform_rejected_when_not_allowed(self):
        """Freeform input on a scene that disallows it falls back to error."""
        from sidequest.discord.character_create import CharacterCreationDM

        # Create a genre pack where the first scene disallows freeform
        scenes = [
            CharCreationScene(
                id="strict_scene",
                title="Choose One",
                narration="Pick one of these options.",
                choices=[
                    CharCreationChoice(
                        label="Option A",
                        description="First option.",
                        mechanical_effects={"race_hint": "Human"},
                    ),
                ],
                allows_freeform=False,
            ),
            CharCreationScene(
                id="confirmation",
                title="Done",
                narration="Your story begins.",
                choices=[],
                allows_freeform=False,
            ),
        ]
        genre_pack = _make_genre_pack(scenes=scenes)
        user = _mock_discord_user()
        state = _make_state_with_characters()

        flow = CharacterCreationDM(user=user, genre_pack=genre_pack, state=state)
        await flow.start()
        user.send.reset_mock()

        # Non-numeric text on a no-freeform scene should fail
        await flow.handle_response("I want to be a pirate")

        assert flow.builder.current_scene_index == 0, (
            "Invalid freeform on strict scene should not advance"
        )
        assert user.send.called, "Should send error for invalid input"

    @pytest.mark.asyncio
    async def test_response_after_complete_is_noop(self):
        """Sending a response after the flow is complete does nothing."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack()
        user = _mock_discord_user()
        state = _make_state_with_characters()

        flow = CharacterCreationDM(user=user, genre_pack=genre_pack, state=state)
        await flow.start()

        await flow.handle_response("1")
        await flow.handle_response("1")
        await flow.handle_response("Aldric")

        char_count = len(state.characters)
        user.send.reset_mock()

        # Extra response after completion
        await flow.handle_response("something extra")

        assert len(state.characters) == char_count, (
            "No additional characters should be created"
        )


# ---------------------------------------------------------------------------
# Integration: module importable
# ---------------------------------------------------------------------------


class TestCharacterCreateModule:
    """The character_create module is importable and has expected exports."""

    def test_module_importable(self):
        """sidequest.discord.character_create is importable."""
        from sidequest.discord import character_create

        assert character_create is not None

    def test_creation_dm_class_exists(self):
        """CharacterCreationDM class exists."""
        from sidequest.discord.character_create import CharacterCreationDM

        assert CharacterCreationDM is not None

    def test_start_function_callable(self):
        """start_character_creation_dm is a callable."""
        from sidequest.discord.character_create import start_character_creation_dm

        assert callable(start_character_creation_dm)

"""Tests for wiring Discord character creation into the bot's DM handler.

Story 19-8: Wire Discord character creation and selection flows.
RED phase — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: Bot's DM handler routes to character creation when no active character
  AC2: CharacterBuilder scenes are delivered via Discord DMs
  AC3: Player responses advance through scenes correctly
  AC4: Character name/race/class captured from scene responses
  AC5: Starting equipment confirmation embed shown after build
  AC6: Completed character added to GameState
  AC7: Full flow testable end-to-end
  AC8: No dead code paths (imports wired, no unused modules)
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import nextcord
import pytest

from sidequest.discord.bot import SidequestBot
from sidequest.discord.character_create import (
    CharacterCreationDM,
    format_starting_equipment_embed,
)
from sidequest.game.character import Character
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
    StatGenMethod,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_genre_pack(
    *,
    scenes: list[CharCreationScene] | None = None,
) -> GenrePack:
    """Build a minimal GenrePack with two creation scenes."""
    if scenes is None:
        scenes = [
            CharCreationScene(
                id="origin",
                title="Where Do You Come From?",
                narration="The old woman asks where you were raised.",
                choices=[
                    CharCreationChoice(
                        label="The Docks",
                        description="Salt air and rope burns.",
                        mechanical_effects={
                            "race_hint": "Human",
                            "background": "Urchin",
                            "personality_trait": "streetwise",
                        },
                    ),
                    CharCreationChoice(
                        label="The Academy",
                        description="Dusty books and cold stone halls.",
                        mechanical_effects={
                            "race_hint": "Dwarf",
                            "background": "Sage",
                            "personality_trait": "curious",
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
                            "class_hint": "Fighter",
                            "personality_trait": "brave",
                        },
                    ),
                    CharCreationChoice(
                        label="I ran",
                        description="Survival meant knowing when to disappear.",
                        mechanical_effects={
                            "class_hint": "Ranger",
                            "personality_trait": "pragmatic",
                        },
                    ),
                ],
                allows_freeform=True,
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
            allowed_classes=["Fighter", "Ranger", "Rogue"],
            allowed_races=["Human", "Dwarf", "Elf"],
        ),
        prompts=PromptExtensions(),
        char_creation=scenes,
    )


def _mock_user(user_id=12345, display_name="TestPlayer"):
    """Create a mock Discord user with DM send capability."""
    user = AsyncMock()
    user.id = user_id
    user.display_name = display_name
    user.send = AsyncMock()
    return user


def _mock_dm_message(content, author_id=12345, display_name="TestPlayer"):
    """Create a mock DM message from a player."""
    msg = MagicMock()
    msg.content = content
    msg.author = MagicMock()
    msg.author.id = author_id
    msg.author.display_name = display_name
    msg.author.bot = False
    msg.channel = MagicMock(spec=nextcord.DMChannel)
    msg.channel.send = AsyncMock()
    return msg


def _make_bot_with_creation(genre_pack=None, state=None):
    """Create a SidequestBot configured for character creation routing.

    Returns (bot, genre_pack, state) — the bot should have a genre_pack
    and state accessible so the DM handler can initiate creation flows.
    """
    gp = genre_pack or _make_genre_pack()
    gs = state or GameState()
    bot = SidequestBot()
    # Wire an orchestrator mock with genre_pack and state
    bot.orchestrator = MagicMock()
    bot.orchestrator.genre_pack = gp
    bot.orchestrator.state = gs
    # Override user to avoid connection issues
    bot_user = MagicMock()
    bot_user.id = 99999
    bot.user = bot_user
    return bot, gp, gs


# ---------------------------------------------------------------------------
# AC1: Bot's DM handler routes to character creation when no active character
# ---------------------------------------------------------------------------


class TestDMRouting:
    """AC1: DM handler detects when a player has no character and routes
    to character creation instead of requiring /turn."""

    @pytest.mark.asyncio
    async def test_dm_without_character_starts_creation(self):
        """When a player DMs the bot and has no active character,
        the bot should initiate character creation."""
        bot, gp, state = _make_bot_with_creation()
        msg = _mock_dm_message("hello")

        await bot.on_message(msg)

        # The bot should have sent a scene prompt (first creation scene)
        msg.channel.send.assert_called()
        sent_text = str(msg.channel.send.call_args)
        # Should contain scene content, not "No session is active"
        assert "No session is active" not in sent_text

    @pytest.mark.asyncio
    async def test_dm_with_active_character_skips_creation(self):
        """When a player already has a character, DMs should NOT
        trigger character creation."""
        bot, gp, state = _make_bot_with_creation()
        # Add a character owned by this player
        char = Character(
            name="Thrain", char_class="Fighter", race="Dwarf",
            player_name="TestPlayer",
        )
        state.characters.append(char)
        msg = _mock_dm_message("hello")

        await bot.on_message(msg)

        # Should NOT have started character creation
        # (exact behavior depends on implementation — but it should not
        # send a creation scene)
        calls = msg.channel.send.call_args_list
        scene_sent = any("Where Do You Come From?" in str(c) for c in calls)
        assert not scene_sent

    @pytest.mark.asyncio
    async def test_dm_routes_creation_not_turn(self):
        """A non-/turn DM from a player without a character should
        enter creation flow, not return 'no session' error."""
        bot, gp, state = _make_bot_with_creation()
        msg = _mock_dm_message("I want to play")

        await bot.on_message(msg)

        calls = [str(c) for c in msg.channel.send.call_args_list]
        all_text = " ".join(calls)
        assert "No session is active" not in all_text


# ---------------------------------------------------------------------------
# AC2: CharacterBuilder scenes delivered via Discord DMs
# ---------------------------------------------------------------------------


class TestSceneDelivery:
    """AC2: CharacterBuilder.start() → first scene presented in DM."""

    @pytest.mark.asyncio
    async def test_first_scene_sent_on_creation_start(self):
        """When character creation starts, the first scene's title and
        narration should be sent to the player's DM."""
        user = _mock_user()
        gp = _make_genre_pack()
        state = GameState()

        dm = CharacterCreationDM(user=user, genre_pack=gp, state=state)
        await dm.start()

        user.send.assert_called()
        sent_text = user.send.call_args[0][0]
        assert "Where Do You Come From?" in sent_text

    @pytest.mark.asyncio
    async def test_scene_choices_displayed(self):
        """Scene choices should be presented as numbered options."""
        user = _mock_user()
        gp = _make_genre_pack()
        state = GameState()

        dm = CharacterCreationDM(user=user, genre_pack=gp, state=state)
        await dm.start()

        sent_text = user.send.call_args[0][0]
        assert "1." in sent_text
        assert "The Docks" in sent_text
        assert "2." in sent_text
        assert "The Academy" in sent_text

    @pytest.mark.asyncio
    async def test_freeform_hint_shown_when_allowed(self):
        """When a scene allows freeform input, a hint should be displayed."""
        user = _mock_user()
        gp = _make_genre_pack()
        state = GameState()

        dm = CharacterCreationDM(user=user, genre_pack=gp, state=state)
        await dm.start()

        sent_text = user.send.call_args[0][0]
        assert "your own" in sent_text.lower() or "freeform" in sent_text.lower()


# ---------------------------------------------------------------------------
# AC3: Player responses advance through scenes correctly
# ---------------------------------------------------------------------------


class TestSceneProgression:
    """AC3: Player choices advance the builder through scenes."""

    @pytest.mark.asyncio
    async def test_numeric_choice_advances_to_next_scene(self):
        """Choosing '1' on the first scene should advance to the second scene."""
        user = _mock_user()
        gp = _make_genre_pack()
        state = GameState()

        dm = CharacterCreationDM(user=user, genre_pack=gp, state=state)
        await dm.start()
        user.send.reset_mock()

        await dm.handle_response("1")

        # Should have sent the second scene
        user.send.assert_called()
        sent_text = user.send.call_args[0][0]
        assert "What Forged You?" in sent_text

    @pytest.mark.asyncio
    async def test_invalid_choice_shows_error(self):
        """An out-of-range number should show an error message."""
        user = _mock_user()
        gp = _make_genre_pack()
        state = GameState()

        dm = CharacterCreationDM(user=user, genre_pack=gp, state=state)
        await dm.start()
        user.send.reset_mock()

        await dm.handle_response("99")

        user.send.assert_called()
        sent_text = user.send.call_args[0][0]
        assert "Invalid" in sent_text or "number between" in sent_text.lower()

    @pytest.mark.asyncio
    async def test_freeform_input_advances_scene(self):
        """Freeform text on a scene that allows it should advance."""
        user = _mock_user()
        gp = _make_genre_pack()
        state = GameState()

        dm = CharacterCreationDM(user=user, genre_pack=gp, state=state)
        await dm.start()
        user.send.reset_mock()

        await dm.handle_response("I grew up on the streets")

        # Should advance to next scene
        user.send.assert_called()

    @pytest.mark.asyncio
    async def test_all_scenes_then_name_prompt(self):
        """After completing all scenes, the bot should ask for a name."""
        user = _mock_user()
        gp = _make_genre_pack()
        state = GameState()

        dm = CharacterCreationDM(user=user, genre_pack=gp, state=state)
        await dm.start()

        # Scene 1: choose option 1
        await dm.handle_response("1")
        # Scene 2: choose option 1
        await dm.handle_response("1")

        # After all scenes, should ask for name
        calls = [str(c) for c in user.send.call_args_list]
        all_text = " ".join(calls).lower()
        assert "name" in all_text


# ---------------------------------------------------------------------------
# AC4: Character name/race/class captured from scene responses
# ---------------------------------------------------------------------------


class TestCharacterCapture:
    """AC4: Mechanical effects from choices are captured in the character."""

    @pytest.mark.asyncio
    async def test_race_captured_from_choice(self):
        """Choosing 'The Docks' (race_hint: Human) should set race."""
        user = _mock_user()
        gp = _make_genre_pack()
        state = GameState()

        dm = CharacterCreationDM(user=user, genre_pack=gp, state=state)
        await dm.start()

        # Scene 1: The Docks (Human)
        await dm.handle_response("1")
        # Scene 2: I fought back (Fighter)
        await dm.handle_response("1")
        # Name
        await dm.handle_response("Aldric")

        assert len(state.characters) == 1
        assert state.characters[0].race == "Human"

    @pytest.mark.asyncio
    async def test_class_captured_from_choice(self):
        """Choosing 'I fought back' (class_hint: Fighter) should set class."""
        user = _mock_user()
        gp = _make_genre_pack()
        state = GameState()

        dm = CharacterCreationDM(user=user, genre_pack=gp, state=state)
        await dm.start()

        await dm.handle_response("1")  # Human
        await dm.handle_response("1")  # Fighter
        await dm.handle_response("Aldric")

        assert state.characters[0].char_class == "Fighter"

    @pytest.mark.asyncio
    async def test_name_captured(self):
        """The character's name should be what the player typed."""
        user = _mock_user()
        gp = _make_genre_pack()
        state = GameState()

        dm = CharacterCreationDM(user=user, genre_pack=gp, state=state)
        await dm.start()

        await dm.handle_response("1")
        await dm.handle_response("1")
        await dm.handle_response("Brynn the Bold")

        assert state.characters[0].name == "Brynn the Bold"


# ---------------------------------------------------------------------------
# AC5: Starting equipment confirmation embed shown after build
# ---------------------------------------------------------------------------


class TestEquipmentEmbed:
    """AC5: format_starting_equipment_embed produces a valid embed."""

    @pytest.mark.asyncio
    async def test_equipment_embed_sent_after_build(self):
        """After naming the character, an equipment embed should be sent."""
        user = _mock_user()
        gp = _make_genre_pack()
        state = GameState()

        dm = CharacterCreationDM(user=user, genre_pack=gp, state=state)
        await dm.start()

        await dm.handle_response("1")
        await dm.handle_response("1")
        await dm.handle_response("Aldric")

        # Check that send was called with an embed kwarg
        embed_calls = [
            c for c in user.send.call_args_list
            if c.kwargs.get("embed") is not None
        ]
        assert len(embed_calls) >= 1, "Equipment embed should be sent after character build"

    @pytest.mark.asyncio
    async def test_equipment_embed_has_character_name(self):
        """The equipment embed should include the character's name."""
        user = _mock_user()
        gp = _make_genre_pack()
        state = GameState()

        dm = CharacterCreationDM(user=user, genre_pack=gp, state=state)
        await dm.start()

        await dm.handle_response("1")
        await dm.handle_response("1")
        await dm.handle_response("Aldric")

        embed_calls = [
            c for c in user.send.call_args_list
            if c.kwargs.get("embed") is not None
        ]
        embed = embed_calls[0].kwargs["embed"]
        assert "Aldric" in embed.title or "Aldric" in (embed.description or "")

    def test_format_starting_equipment_embed_returns_embed(self):
        """format_starting_equipment_embed returns a nextcord.Embed."""
        char = Character(
            name="Thrain", char_class="Fighter", race="Dwarf",
        )
        embed = format_starting_equipment_embed(char)
        assert isinstance(embed, nextcord.Embed)
        assert "Thrain" in embed.title


# ---------------------------------------------------------------------------
# AC6: Completed character added to GameState
# ---------------------------------------------------------------------------


class TestGameStateIntegration:
    """AC6: Completed character is added to GameState."""

    @pytest.mark.asyncio
    async def test_character_added_to_state(self):
        """After completing creation, the character should be in state.characters."""
        user = _mock_user()
        gp = _make_genre_pack()
        state = GameState()
        assert len(state.characters) == 0

        dm = CharacterCreationDM(user=user, genre_pack=gp, state=state)
        await dm.start()

        await dm.handle_response("1")
        await dm.handle_response("1")
        await dm.handle_response("Aldric")

        assert len(state.characters) == 1

    @pytest.mark.asyncio
    async def test_character_has_player_name(self):
        """The completed character should have player_name set."""
        user = _mock_user()
        gp = _make_genre_pack()
        state = GameState()

        dm = CharacterCreationDM(user=user, genre_pack=gp, state=state)
        await dm.start()

        await dm.handle_response("1")
        await dm.handle_response("1")
        await dm.handle_response("Aldric")

        assert state.characters[0].player_name == "TestPlayer"

    @pytest.mark.asyncio
    async def test_builder_state_complete_after_build(self):
        """The builder should be in COMPLETE state after character creation."""
        user = _mock_user()
        gp = _make_genre_pack()
        state = GameState()

        dm = CharacterCreationDM(user=user, genre_pack=gp, state=state)
        await dm.start()

        await dm.handle_response("1")
        await dm.handle_response("1")
        await dm.handle_response("Aldric")

        assert dm.builder.state == BuilderState.COMPLETE


# ---------------------------------------------------------------------------
# AC7: Full end-to-end flow via bot.on_message()
# ---------------------------------------------------------------------------


class TestEndToEnd:
    """AC7: Full flow testable end-to-end through bot's DM handler."""

    @pytest.mark.asyncio
    async def test_full_creation_flow_via_bot(self):
        """A player can create a character entirely through DM messages
        to the bot, from first contact through to completed character."""
        bot, gp, state = _make_bot_with_creation()

        # Step 1: Player sends initial DM → bot starts creation
        msg1 = _mock_dm_message("hello", author_id=12345)
        await bot.on_message(msg1)

        # Should have received the first scene
        assert msg1.channel.send.called
        first_response = str(msg1.channel.send.call_args)
        assert "Where Do You Come From?" in first_response or msg1.channel.send.call_count > 0

        # Step 2: Player chooses option 1 (Human / The Docks)
        msg2 = _mock_dm_message("1", author_id=12345)
        await bot.on_message(msg2)

        # Step 3: Player chooses option 1 (Fighter)
        msg3 = _mock_dm_message("1", author_id=12345)
        await bot.on_message(msg3)

        # Step 4: Player provides name
        msg4 = _mock_dm_message("Aldric", author_id=12345)
        await bot.on_message(msg4)

        # Verify character was created and added to state
        assert len(state.characters) == 1
        char = state.characters[0]
        assert char.name == "Aldric"
        assert char.race == "Human"
        assert char.char_class == "Fighter"

    @pytest.mark.asyncio
    async def test_multiple_players_create_independently(self):
        """Two players can create characters independently via DMs."""
        bot, gp, state = _make_bot_with_creation()

        # Player A starts creation
        msg_a1 = _mock_dm_message("hello", author_id=11111, display_name="Alice")
        await bot.on_message(msg_a1)

        # Player B starts creation
        msg_b1 = _mock_dm_message("hello", author_id=22222, display_name="Bob")
        await bot.on_message(msg_b1)

        # Player A completes
        for text in ["1", "1", "Alice's Hero"]:
            msg = _mock_dm_message(text, author_id=11111, display_name="Alice")
            await bot.on_message(msg)

        # Player B completes
        for text in ["2", "2", "Bob's Champion"]:
            msg = _mock_dm_message(text, author_id=22222, display_name="Bob")
            await bot.on_message(msg)

        # Both characters should exist
        assert len(state.characters) == 2
        names = {c.name for c in state.characters}
        assert "Alice's Hero" in names
        assert "Bob's Champion" in names


# ---------------------------------------------------------------------------
# AC8: No dead code paths — imports wired
# ---------------------------------------------------------------------------


class TestImportsWired:
    """AC8: character_create and character_select are imported and used by bot."""

    def test_character_create_imported_in_bot(self):
        """character_create module should be imported in bot.py."""
        import sidequest.discord.bot as bot_module
        # Check that CharacterCreationDM or start_character_creation_dm
        # is accessible from the bot module (imported or used)
        assert hasattr(bot_module, "CharacterCreationDM") or hasattr(
            bot_module, "_creation_flows"
        ) or "character_create" in dir(bot_module), (
            "character_create.py should be imported in bot.py"
        )

    def test_character_select_imported_in_bot(self):
        """character_select module should be imported in bot.py."""
        import sidequest.discord.bot as bot_module
        assert hasattr(bot_module, "CharacterSelector") or hasattr(
            bot_module, "start_character_selection"
        ) or "character_select" in dir(bot_module), (
            "character_select.py should be imported in bot.py"
        )

    def test_bot_has_creation_flows_tracking(self):
        """Bot should track active creation flows per player."""
        bot = SidequestBot()
        # The bot needs some way to track which players are in creation
        assert hasattr(bot, "_creation_flows") or hasattr(
            bot, "creation_flows"
        ), "Bot should have a dict tracking active creation flows per player"

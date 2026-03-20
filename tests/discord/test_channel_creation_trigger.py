"""Tests for channel-based character creation trigger in on_message().

Story 21-9: Channel messages in bot.py's on_message() handler must check
character existence before handle_player_input(). If no character exists,
start the character creation flow. Track active flows per user ID.

RED phase — all tests should fail until implementation is correct.

Acceptance criteria:
  AC1: on_message() checks character existence before handle_player_input()
  AC2: No character → creation flow triggered (CharacterBuilder initialized)
  AC3: Creation flow tracks active state per user ID
  AC4: Channel messages during creation routed to creation state machine
  AC5: Creation completion signals character ready for narrative input
  AC6: Existing characters bypass creation → go to narrator
  AC7: All paths: new user, existing user, creation in progress, re-creation
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import nextcord
import pytest

from sidequest.discord.bot import SidequestBot, _ChannelUser
from sidequest.discord.character_create import CharacterCreationDM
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
                            "personality_trait": "streetwise",
                        },
                    ),
                    CharCreationChoice(
                        label="The Academy",
                        description="Dusty books and cold stone halls.",
                        mechanical_effects={
                            "race_hint": "Dwarf",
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


def _make_bot_with_channel() -> tuple[SidequestBot, GenrePack, GameState]:
    """Create a SidequestBot with a mock game channel and orchestrator.

    Returns (bot, genre_pack, state).
    """
    gp = _make_genre_pack()
    gs = GameState()
    bot = SidequestBot()

    # Wire orchestrator mock with genre_pack, state, and handle_player_input
    bot.orchestrator = MagicMock()
    bot.orchestrator.genre_pack = gp
    bot.orchestrator.state = gs
    bot.orchestrator.handle_player_input = AsyncMock(
        return_value="The narrator speaks."
    )

    # Set up a mock game channel
    game_channel = MagicMock()
    game_channel.id = 50001
    game_channel.name = "sidequest"
    game_channel.send = AsyncMock()
    game_channel.typing = MagicMock(return_value=AsyncMock(
        __aenter__=AsyncMock(), __aexit__=AsyncMock()
    ))
    bot.game_channel = game_channel

    # Override bot user to avoid connection issues
    bot_user = MagicMock()
    bot_user.id = 99999
    bot.user = bot_user

    return bot, gp, gs


def _mock_channel_message(
    content: str,
    channel_id: int = 50001,
    author_id: int = 12345,
    display_name: str = "TestPlayer",
) -> MagicMock:
    """Create a mock message from the game channel (not a DM)."""
    msg = MagicMock()
    msg.content = content
    msg.author = MagicMock()
    msg.author.id = author_id
    msg.author.display_name = display_name
    msg.author.mention = f"<@{author_id}>"
    msg.author.bot = False
    msg.author.create_dm = AsyncMock(return_value=MagicMock(
        send=AsyncMock(),
    ))
    msg.channel = MagicMock()
    msg.channel.id = channel_id
    msg.channel.send = AsyncMock()
    msg.channel.typing = MagicMock(return_value=AsyncMock(
        __aenter__=AsyncMock(), __aexit__=AsyncMock()
    ))
    return msg


# ---------------------------------------------------------------------------
# AC1: on_message() checks character existence before handle_player_input()
# ---------------------------------------------------------------------------


class TestChannelCharacterCheck:
    """AC1: Channel handler must check if a character exists for the user
    before routing to handle_player_input()."""

    @pytest.mark.asyncio
    async def test_channel_message_without_character_does_not_call_handle_player_input(
        self,
    ):
        """A player with no character should NOT reach handle_player_input()."""
        bot, gp, state = _make_bot_with_channel()
        msg = _mock_channel_message("I explore the cave")

        await bot.on_message(msg)

        bot.orchestrator.handle_player_input.assert_not_called()

    @pytest.mark.asyncio
    async def test_channel_message_with_character_calls_handle_player_input(self):
        """A player with an existing character should reach handle_player_input()."""
        bot, gp, state = _make_bot_with_channel()
        char = Character(
            name="Thrain",
            char_class="Fighter",
            race="Dwarf",
            player_name="TestPlayer",
        )
        state.characters.append(char)

        msg = _mock_channel_message("I explore the cave")
        await bot.on_message(msg)

        bot.orchestrator.handle_player_input.assert_called_once_with(
            "I explore the cave"
        )


# ---------------------------------------------------------------------------
# AC2: No character → creation flow triggered
# ---------------------------------------------------------------------------


class TestChannelCreationTrigger:
    """AC2: When a player sends a channel message with no character,
    the bot should initiate character creation."""

    @pytest.mark.asyncio
    async def test_no_character_triggers_creation_flow(self):
        """First channel message from a player without a character should
        start the creation flow and notify the player."""
        bot, gp, state = _make_bot_with_channel()
        msg = _mock_channel_message("hello")

        await bot.on_message(msg)

        # Bot should have notified the player (e.g., "Check your DMs")
        channel_calls = [str(c) for c in msg.channel.send.call_args_list]
        all_text = " ".join(channel_calls).lower()
        assert "dm" in all_text or "character" in all_text

    @pytest.mark.asyncio
    async def test_creation_flow_stored_in_bot(self):
        """After triggering creation, the bot should track the active flow
        for this user ID."""
        bot, gp, state = _make_bot_with_channel()
        msg = _mock_channel_message("hello", author_id=12345)

        await bot.on_message(msg)

        assert 12345 in bot._creation_flows
        assert isinstance(bot._creation_flows[12345], CharacterCreationDM)

    @pytest.mark.asyncio
    async def test_creation_flow_builder_is_started(self):
        """The CharacterBuilder inside the creation flow should be in
        IN_PROGRESS state after triggering."""
        bot, gp, state = _make_bot_with_channel()
        msg = _mock_channel_message("hello", author_id=12345)

        await bot.on_message(msg)

        flow = bot._creation_flows[12345]
        assert flow.builder.state == BuilderState.IN_PROGRESS

    @pytest.mark.asyncio
    async def test_creation_sends_dm_to_player(self):
        """The bot should DM the player with the first creation scene."""
        bot, gp, state = _make_bot_with_channel()
        msg = _mock_channel_message("hello", author_id=12345)

        await bot.on_message(msg)

        # The DM channel should have been created and sent to
        msg.author.create_dm.assert_called_once()
        dm_channel = await msg.author.create_dm()
        # The scene should have been sent via the DM channel
        assert dm_channel.send.called


# ---------------------------------------------------------------------------
# AC3: Creation flow tracks active state per user ID
# ---------------------------------------------------------------------------


class TestCreationFlowTracking:
    """AC3: Active creation flows are tracked per Discord user ID in the bot."""

    @pytest.mark.asyncio
    async def test_separate_tracking_per_user(self):
        """Two different users should have independent creation flows."""
        bot, gp, state = _make_bot_with_channel()

        msg_alice = _mock_channel_message(
            "hello", author_id=11111, display_name="Alice"
        )
        msg_bob = _mock_channel_message(
            "hello", author_id=22222, display_name="Bob"
        )

        await bot.on_message(msg_alice)
        await bot.on_message(msg_bob)

        assert 11111 in bot._creation_flows
        assert 22222 in bot._creation_flows
        assert bot._creation_flows[11111] is not bot._creation_flows[22222]

    @pytest.mark.asyncio
    async def test_duplicate_trigger_does_not_create_new_flow(self):
        """If a player already has an active creation flow, sending another
        channel message should NOT create a second flow."""
        bot, gp, state = _make_bot_with_channel()

        msg1 = _mock_channel_message("hello", author_id=12345)
        await bot.on_message(msg1)
        first_flow = bot._creation_flows[12345]

        msg2 = _mock_channel_message("hi again", author_id=12345)
        await bot.on_message(msg2)

        # Should still be the same flow object
        assert bot._creation_flows[12345] is first_flow

    @pytest.mark.asyncio
    async def test_creation_flows_dict_starts_empty(self):
        """Bot should initialize with an empty creation flows dict."""
        bot = SidequestBot()
        assert hasattr(bot, "_creation_flows")
        assert bot._creation_flows == {}


# ---------------------------------------------------------------------------
# AC4: Channel messages during creation routed to creation state machine
# ---------------------------------------------------------------------------


class TestChannelCreationRouting:
    """AC4: While a creation flow is active for a user, channel messages
    should be routed to the creation state machine, not handle_player_input."""

    @pytest.mark.asyncio
    async def test_mid_creation_message_routes_to_flow(self):
        """Channel messages during active creation should go to the
        creation flow's handle_response, not handle_player_input."""
        bot, gp, state = _make_bot_with_channel()

        # Start creation
        msg1 = _mock_channel_message("hello", author_id=12345)
        await bot.on_message(msg1)
        assert 12345 in bot._creation_flows

        # Send a choice during creation
        msg2 = _mock_channel_message("1", author_id=12345)
        await bot.on_message(msg2)

        # handle_player_input should NOT have been called
        bot.orchestrator.handle_player_input.assert_not_called()

    @pytest.mark.asyncio
    async def test_mid_creation_advances_builder_state(self):
        """Sending a valid choice during channel creation should advance
        the builder to the next scene."""
        bot, gp, state = _make_bot_with_channel()

        # Start creation
        msg1 = _mock_channel_message("hello", author_id=12345)
        await bot.on_message(msg1)

        flow = bot._creation_flows[12345]
        assert flow.builder.current_scene_index == 0

        # Choose option 1 on scene 1
        msg2 = _mock_channel_message("1", author_id=12345)
        await bot.on_message(msg2)

        # Should have advanced to scene 2
        assert flow.builder.current_scene_index == 1

    @pytest.mark.asyncio
    async def test_other_users_unaffected_during_creation(self):
        """While one user is in creation, another user with a character
        should still reach handle_player_input normally."""
        bot, gp, state = _make_bot_with_channel()

        # Alice starts creation (no character)
        msg_alice = _mock_channel_message(
            "hello", author_id=11111, display_name="Alice"
        )
        await bot.on_message(msg_alice)

        # Bob has a character
        char_bob = Character(
            name="Bob's Hero",
            char_class="Fighter",
            race="Human",
            player_name="Bob",
        )
        state.characters.append(char_bob)

        msg_bob = _mock_channel_message(
            "I attack", author_id=22222, display_name="Bob"
        )
        await bot.on_message(msg_bob)

        # Bob's message should reach the narrator
        bot.orchestrator.handle_player_input.assert_called_once_with("I attack")


# ---------------------------------------------------------------------------
# AC5: Creation completion signals character ready
# ---------------------------------------------------------------------------


class TestCreationCompletion:
    """AC5: When creation completes via channel, the bot should clean up
    the flow and signal the player is ready for narrative input."""

    @pytest.mark.asyncio
    async def test_completed_creation_removes_flow_from_tracking(self):
        """After character creation completes, the user's flow should be
        removed from _creation_flows."""
        bot, gp, state = _make_bot_with_channel()

        # Start creation
        msg1 = _mock_channel_message("hello", author_id=12345)
        await bot.on_message(msg1)
        assert 12345 in bot._creation_flows

        # Complete all scenes: choice 1, choice 1, name
        for text in ["1", "1", "Aldric"]:
            msg = _mock_channel_message(text, author_id=12345)
            await bot.on_message(msg)

        # Flow should be cleaned up
        assert 12345 not in bot._creation_flows

    @pytest.mark.asyncio
    async def test_completed_creation_adds_character_to_state(self):
        """After creation via channel, the character should be in GameState."""
        bot, gp, state = _make_bot_with_channel()

        # Start creation
        msg1 = _mock_channel_message("hello", author_id=12345)
        await bot.on_message(msg1)

        # Complete creation
        for text in ["1", "1", "Aldric"]:
            msg = _mock_channel_message(text, author_id=12345)
            await bot.on_message(msg)

        assert len(state.characters) == 1
        assert state.characters[0].name == "Aldric"

    @pytest.mark.asyncio
    async def test_completion_message_sent_to_channel(self):
        """After creation completes, the bot should announce readiness
        in the game channel."""
        bot, gp, state = _make_bot_with_channel()

        # Start creation
        msg1 = _mock_channel_message("hello", author_id=12345)
        await bot.on_message(msg1)

        # Complete creation
        msgs = []
        for text in ["1", "1", "Aldric"]:
            msg = _mock_channel_message(text, author_id=12345)
            await bot.on_message(msg)
            msgs.append(msg)

        # The last message's channel should have a completion announcement
        last_channel_calls = [
            str(c) for c in msgs[-1].channel.send.call_args_list
        ]
        all_text = " ".join(last_channel_calls).lower()
        assert "character created" in all_text or "adventure" in all_text

    @pytest.mark.asyncio
    async def test_after_creation_next_message_reaches_narrator(self):
        """After creation completes, the player's next message should go
        to handle_player_input (narrator), not creation."""
        bot, gp, state = _make_bot_with_channel()

        # Start and complete creation
        msg1 = _mock_channel_message(
            "hello", author_id=12345, display_name="TestPlayer"
        )
        await bot.on_message(msg1)
        for text in ["1", "1", "Aldric"]:
            msg = _mock_channel_message(
                text, author_id=12345, display_name="TestPlayer"
            )
            await bot.on_message(msg)

        # Now send a narrative message
        bot.orchestrator.handle_player_input.reset_mock()
        msg_play = _mock_channel_message(
            "I look around", author_id=12345, display_name="TestPlayer"
        )
        await bot.on_message(msg_play)

        bot.orchestrator.handle_player_input.assert_called_once_with("I look around")


# ---------------------------------------------------------------------------
# AC6: Existing characters bypass creation → narrator
# ---------------------------------------------------------------------------


class TestExistingCharacterBypass:
    """AC6: Players who already have a character should bypass the creation
    check entirely and go directly to the narrator."""

    @pytest.mark.asyncio
    async def test_existing_character_goes_to_narrator(self):
        """A player with an existing character should have their message
        sent to handle_player_input immediately."""
        bot, gp, state = _make_bot_with_channel()
        char = Character(
            name="Thrain",
            char_class="Fighter",
            race="Dwarf",
            player_name="TestPlayer",
        )
        state.characters.append(char)

        msg = _mock_channel_message("I draw my sword")
        await bot.on_message(msg)

        bot.orchestrator.handle_player_input.assert_called_once_with(
            "I draw my sword"
        )

    @pytest.mark.asyncio
    async def test_existing_character_no_creation_flow_started(self):
        """A player with an existing character should NOT have a creation
        flow started."""
        bot, gp, state = _make_bot_with_channel()
        char = Character(
            name="Thrain",
            char_class="Fighter",
            race="Dwarf",
            player_name="TestPlayer",
        )
        state.characters.append(char)

        msg = _mock_channel_message("I draw my sword", author_id=12345)
        await bot.on_message(msg)

        assert 12345 not in bot._creation_flows

    @pytest.mark.asyncio
    async def test_narrator_response_embedded_in_channel(self):
        """The narrator's response should be sent as an embed in the channel."""
        bot, gp, state = _make_bot_with_channel()
        char = Character(
            name="Thrain",
            char_class="Fighter",
            race="Dwarf",
            player_name="TestPlayer",
        )
        state.characters.append(char)

        msg = _mock_channel_message("I draw my sword")
        await bot.on_message(msg)

        # Should have sent an embed response
        msg.channel.send.assert_called()
        embed_calls = [
            c
            for c in msg.channel.send.call_args_list
            if c.kwargs.get("embed") is not None
        ]
        assert len(embed_calls) >= 1


# ---------------------------------------------------------------------------
# AC7: Edge cases — re-creation, error handling, ChannelUser adapter
# ---------------------------------------------------------------------------


class TestReCreationScenario:
    """AC7 (partial): A player who already has a character should be able
    to trigger re-creation. Per spec: 'allow re-creation'."""

    @pytest.mark.asyncio
    async def test_channel_user_adapter_wraps_channel_and_author(self):
        """_ChannelUser should adapt a channel + author for CharacterCreationDM."""
        channel = MagicMock()
        channel.send = AsyncMock()
        author = MagicMock()
        author.id = 12345
        author.display_name = "TestPlayer"

        user = _ChannelUser(channel, author)

        assert user.id == 12345
        assert user.display_name == "TestPlayer"
        assert user.send is channel.send


class TestErrorHandling:
    """AC7 (partial): Error handling for channel-based creation."""

    @pytest.mark.asyncio
    async def test_dm_creation_failure_notifies_channel(self):
        """If DM creation fails (e.g., user has DMs closed), the bot should
        notify the game channel with a helpful message."""
        bot, gp, state = _make_bot_with_channel()
        msg = _mock_channel_message("hello", author_id=12345)
        # Make create_dm raise an exception
        msg.author.create_dm = AsyncMock(side_effect=Exception("Cannot send DMs"))

        await bot.on_message(msg)

        # Should have sent an error message to the channel
        channel_calls = [str(c) for c in msg.channel.send.call_args_list]
        all_text = " ".join(channel_calls).lower()
        assert "dm" in all_text or "character creation" in all_text

    @pytest.mark.asyncio
    async def test_dm_creation_failure_does_not_crash_bot(self):
        """A failure during creation start should not raise to the caller."""
        bot, gp, state = _make_bot_with_channel()
        msg = _mock_channel_message("hello", author_id=12345)
        msg.author.create_dm = AsyncMock(side_effect=Exception("Cannot send DMs"))

        # Should not raise
        await bot.on_message(msg)


class TestFullChannelFlow:
    """AC7: End-to-end channel-based creation flow with multiple players."""

    @pytest.mark.asyncio
    async def test_two_players_create_via_channel_independently(self):
        """Two players sending channel messages should get independent
        creation flows and produce separate characters."""
        bot, gp, state = _make_bot_with_channel()

        # Alice starts
        msg_a1 = _mock_channel_message(
            "hello", author_id=11111, display_name="Alice"
        )
        await bot.on_message(msg_a1)

        # Bob starts
        msg_b1 = _mock_channel_message(
            "hello", author_id=22222, display_name="Bob"
        )
        await bot.on_message(msg_b1)

        # Alice completes
        for text in ["1", "1", "Alice's Hero"]:
            msg = _mock_channel_message(
                text, author_id=11111, display_name="Alice"
            )
            await bot.on_message(msg)

        # Bob completes
        for text in ["2", "2", "Bob's Champion"]:
            msg = _mock_channel_message(
                text, author_id=22222, display_name="Bob"
            )
            await bot.on_message(msg)

        assert len(state.characters) == 2
        names = {c.name for c in state.characters}
        assert "Alice's Hero" in names
        assert "Bob's Champion" in names

        # Both flows should be cleaned up
        assert 11111 not in bot._creation_flows
        assert 22222 not in bot._creation_flows

    @pytest.mark.asyncio
    async def test_player_creation_then_play_full_cycle(self):
        """Full cycle: player has no character → creation → play."""
        bot, gp, state = _make_bot_with_channel()

        # Step 1: First message triggers creation
        msg1 = _mock_channel_message(
            "hello", author_id=12345, display_name="TestPlayer"
        )
        await bot.on_message(msg1)
        assert 12345 in bot._creation_flows
        bot.orchestrator.handle_player_input.assert_not_called()

        # Step 2: Complete creation
        for text in ["1", "1", "Aldric"]:
            msg = _mock_channel_message(
                text, author_id=12345, display_name="TestPlayer"
            )
            await bot.on_message(msg)

        assert len(state.characters) == 1
        assert 12345 not in bot._creation_flows

        # Step 3: Now play — message should reach narrator
        msg_play = _mock_channel_message(
            "I look around the tavern",
            author_id=12345,
            display_name="TestPlayer",
        )
        await bot.on_message(msg_play)

        bot.orchestrator.handle_player_input.assert_called_with(
            "I look around the tavern"
        )

"""Tests for wiring MultiplayerSession to DiscordBot — DM input collection and narration delivery.

Story 10-4: Wire MultiplayerSession to DiscordBot
RED phase — all tests should FAIL until implementation exists.

This is the critical integration story that makes the Discord bot interactive:
players submit actions via DM, the bot collects them through MultiplayerSession,
and delivers narration back to DMs and the party channel.

Acceptance criteria covered:
  AC1: DiscordBot accepts /turn <action> command from all party DMs
  AC2: Actions collected and passed to MultiplayerSession
  AC3: Turn resolution proceeds only when all DMs have submitted actions
  AC4: Narration is delivered to both DMs and party channel
  AC5: Missing DM actions time out after 60 seconds (configurable)
  AC6: Errors in message delivery are logged and don't crash the session

Architecture (from epic-10 context):
  - DiscordBot.on_message in DM channel detects /turn commands
  - Delegates to MultiplayerSession.submit_action()
  - On WAITING: sends acknowledgment to the player's DM
  - On RESOLVED: delivers narration to each player's DM + party channel
  - Timeout mechanism for players who don't submit
  - Delivery errors are caught, logged, and do not crash the session
"""

from __future__ import annotations

import asyncio
import logging
from unittest.mock import AsyncMock, MagicMock

import pytest

from sidequest.game.character import Character


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

PLAYER_IDS = ["1001", "1002", "1003"]

CHARACTERS = {
    "1001": Character(name="Kael", char_class="Fighter", player_name="Alice"),
    "1002": Character(name="Sera", char_class="Rogue", player_name="Bob"),
    "1003": Character(name="Brennan", char_class="Cleric", player_name="Charlie"),
}

MOCK_NARRATION = (
    "Kael charges forward with a mighty swing. Sera darts to the chest "
    "and works the lock. Brennan raises his hands in prayer and a golden "
    "shield envelops Kael."
)


def _make_bot():
    """Create a SidequestBot instance for testing."""
    from sidequest.discord.bot import SidequestBot

    return SidequestBot()


def _mock_dm_channel(channel_id=80001):
    """Create a mock Discord DM channel."""
    import nextcord

    channel = AsyncMock()
    channel.id = channel_id
    channel.type = nextcord.ChannelType.private
    # Make isinstance check work for DMChannel
    channel.__class__ = nextcord.DMChannel
    channel.send = AsyncMock()
    return channel


def _mock_text_channel(channel_id=99999, name="dnd-general"):
    """Create a mock Discord text channel for the party."""
    channel = AsyncMock()
    channel.id = channel_id
    channel.name = name
    channel.send = AsyncMock()
    return channel


def _mock_user(name="TestUser", user_id=1001, bot=False):
    """Create a mock Discord user."""
    user = MagicMock()
    user.name = name
    user.id = user_id
    user.bot = bot
    user.display_name = name
    # create_dm returns a DM channel
    dm_channel = _mock_dm_channel(channel_id=80000 + user_id)
    user.create_dm = AsyncMock(return_value=dm_channel)
    return user


def _mock_dm_message(user, content, channel=None):
    """Create a mock Discord DM message."""
    import nextcord

    message = MagicMock()
    message.author = user
    message.content = content
    message.channel = channel or _mock_dm_channel()
    message.channel.send = AsyncMock()
    # Mark as DM
    message.channel.__class__ = nextcord.DMChannel
    return message


def _make_mock_orchestrator(narration=MOCK_NARRATION):
    """Create a mock orchestrator."""
    mock = AsyncMock()
    mock.handle_player_input = AsyncMock(return_value=narration)
    return mock


def _setup_bot_with_session(bot, orchestrator=None, players=None, party_channel=None):
    """Wire a MultiplayerSession into the bot for testing.

    This helper calls the method that 10-4 will implement to attach
    a MultiplayerSession to the bot.
    """
    orch = orchestrator or _make_mock_orchestrator()
    chars = players or CHARACTERS
    channel = party_channel or _mock_text_channel()
    bot.setup_multiplayer_session(
        orchestrator=orch,
        players=chars,
        party_channel=channel,
    )
    return bot


# ---------------------------------------------------------------------------
# AC1: DiscordBot accepts /turn <action> command from all party DMs
# ---------------------------------------------------------------------------


class TestTurnCommandAcceptance:
    """AC1: DiscordBot accepts /turn <action> from party DMs."""

    def test_bot_has_setup_multiplayer_session_method(self):
        """SidequestBot must have a setup_multiplayer_session method."""
        bot = _make_bot()
        assert hasattr(bot, "setup_multiplayer_session"), (
            "SidequestBot must have setup_multiplayer_session to wire MultiplayerSession"
        )
        assert callable(bot.setup_multiplayer_session)

    def test_bot_has_multiplayer_session_attribute_after_setup(self):
        """After setup, bot should have a multiplayer_session attribute."""
        bot = _make_bot()
        _setup_bot_with_session(bot)
        assert hasattr(bot, "multiplayer_session"), (
            "Bot must store the MultiplayerSession after setup"
        )
        assert bot.multiplayer_session is not None

    def test_bot_has_party_channel_after_setup(self):
        """After setup, bot should have a party_channel for narration delivery."""
        bot = _make_bot()
        channel = _mock_text_channel(name="dnd-general")
        _setup_bot_with_session(bot, party_channel=channel)
        assert hasattr(bot, "party_channel")
        assert bot.party_channel is channel

    @pytest.mark.asyncio
    async def test_dm_message_with_turn_prefix_is_recognized(self):
        """A DM message starting with /turn should be handled as a turn action."""
        bot = _make_bot()
        _setup_bot_with_session(bot)
        user = _mock_user(name="Alice", user_id=1001)
        message = _mock_dm_message(user, "/turn I attack the goblin")

        # Should not raise — the bot should recognize and handle /turn
        await bot.on_message(message)

        # The DM channel should receive an acknowledgment or response
        assert message.channel.send.called, "Bot should respond to /turn command in DM"

    @pytest.mark.asyncio
    async def test_turn_command_extracts_action_text(self):
        """The action text after /turn is extracted and passed to the session."""
        bot = _make_bot()
        orch = _make_mock_orchestrator()
        _setup_bot_with_session(bot, orchestrator=orch)
        user = _mock_user(name="Alice", user_id=1001)
        message = _mock_dm_message(user, "/turn I charge the goblin with my sword")

        await bot.on_message(message)

        # The session should have received the action without the /turn prefix
        assert bot.multiplayer_session.turn_manager.actions.get("1001") == (
            "I charge the goblin with my sword"
        )

    @pytest.mark.asyncio
    async def test_turn_command_case_insensitive(self):
        """The /turn prefix should be case-insensitive."""
        bot = _make_bot()
        _setup_bot_with_session(bot)
        user = _mock_user(name="Alice", user_id=1001)
        message = _mock_dm_message(user, "/Turn I sneak past the guard")

        await bot.on_message(message)

        assert message.channel.send.called, (
            "Bot should handle /Turn (capital T) as a turn command"
        )

    @pytest.mark.asyncio
    async def test_non_turn_dm_message_ignored(self):
        """DM messages that don't start with /turn should not be treated as actions."""
        bot = _make_bot()
        _setup_bot_with_session(bot)
        user = _mock_user(name="Alice", user_id=1001)
        message = _mock_dm_message(user, "Hey, how do I play?")

        await bot.on_message(message)

        # Should NOT have recorded an action
        assert "1001" not in bot.multiplayer_session.turn_manager.actions

    @pytest.mark.asyncio
    async def test_non_player_turn_command_rejected(self):
        """A /turn from a user not in the player list should be rejected."""
        bot = _make_bot()
        _setup_bot_with_session(bot)
        user = _mock_user(name="Spectator", user_id=9999)
        message = _mock_dm_message(user, "/turn I try to join the fight")

        await bot.on_message(message)

        # Bot should send an error message
        assert message.channel.send.called
        sent_text = str(message.channel.send.call_args)
        assert any(
            word in sent_text.lower() for word in ["not in", "not a player", "not part"]
        ), f"Non-player should get rejection message, got: {sent_text}"

    @pytest.mark.asyncio
    async def test_turn_command_without_action_text_rejected(self):
        """A /turn with no action text should be rejected."""
        bot = _make_bot()
        _setup_bot_with_session(bot)
        user = _mock_user(name="Alice", user_id=1001)
        message = _mock_dm_message(user, "/turn")

        await bot.on_message(message)

        assert message.channel.send.called
        sent_text = str(message.channel.send.call_args)
        assert any(
            word in sent_text.lower() for word in ["action", "what do you do", "empty"]
        ), f"Empty /turn should get helpful error, got: {sent_text}"

    @pytest.mark.asyncio
    async def test_turn_command_strips_whitespace(self):
        """Extra whitespace in /turn command should be stripped."""
        bot = _make_bot()
        _setup_bot_with_session(bot)
        user = _mock_user(name="Alice", user_id=1001)
        message = _mock_dm_message(user, "/turn   I attack the goblin  ")

        await bot.on_message(message)

        assert bot.multiplayer_session.turn_manager.actions.get("1001") == (
            "I attack the goblin"
        )

    @pytest.mark.asyncio
    async def test_bot_ignores_own_messages(self):
        """Bot should not process its own DM messages."""
        bot = _make_bot()
        _setup_bot_with_session(bot)
        bot_user = _mock_user(name="SidequestBot", user_id=5555, bot=True)
        bot.user = bot_user
        message = _mock_dm_message(bot_user, "/turn I do something")

        await bot.on_message(message)

        assert "5555" not in bot.multiplayer_session.turn_manager.actions


# ---------------------------------------------------------------------------
# AC2: Actions collected and passed to MultiplayerSession
# ---------------------------------------------------------------------------


class TestActionCollection:
    """AC2: Actions are collected and passed to MultiplayerSession."""

    @pytest.mark.asyncio
    async def test_action_stored_in_session_turn_manager(self):
        """Submitted action is stored in the session's TurnManager."""
        bot = _make_bot()
        _setup_bot_with_session(bot)
        user = _mock_user(name="Alice", user_id=1001)
        message = _mock_dm_message(user, "/turn I search the room")

        await bot.on_message(message)

        assert "1001" in bot.multiplayer_session.turn_manager.actions
        assert (
            bot.multiplayer_session.turn_manager.actions["1001"] == "I search the room"
        )

    @pytest.mark.asyncio
    async def test_multiple_players_actions_collected(self):
        """Actions from multiple players are all collected and sent to orchestrator."""
        bot = _make_bot()
        orch = _make_mock_orchestrator()
        _setup_bot_with_session(bot, orchestrator=orch)

        for uid, action in [(1001, "attack"), (1002, "sneak"), (1003, "heal")]:
            user = _mock_user(user_id=uid)
            msg = _mock_dm_message(user, f"/turn {action}")
            await bot.on_message(msg)

        # After all 3 submit, barrier-sync resolves and resets actions.
        # Verify all actions were collected by checking the composed prompt
        # sent to the orchestrator (which captures character-named actions).
        prompt = orch.handle_player_input.call_args[0][0]
        assert "attack" in prompt
        assert "sneak" in prompt
        assert "heal" in prompt

    @pytest.mark.asyncio
    async def test_player_id_is_string_form_of_discord_user_id(self):
        """Player IDs passed to session are string representations of Discord user IDs."""
        bot = _make_bot()
        _setup_bot_with_session(bot)
        user = _mock_user(name="Alice", user_id=1001)
        message = _mock_dm_message(user, "/turn I look around")

        await bot.on_message(message)

        # The key in actions should be a string, not an int
        action_keys = list(bot.multiplayer_session.turn_manager.actions.keys())
        assert "1001" in action_keys
        assert all(isinstance(k, str) for k in action_keys)

    @pytest.mark.asyncio
    async def test_waiting_acknowledgment_sent_to_player(self):
        """When action is submitted but turn isn't complete, player gets an acknowledgment."""
        bot = _make_bot()
        _setup_bot_with_session(bot)
        user = _mock_user(name="Alice", user_id=1001)
        message = _mock_dm_message(user, "/turn I attack the goblin")

        await bot.on_message(message)

        assert message.channel.send.called
        sent_text = str(message.channel.send.call_args)
        assert any(
            word in sent_text.lower() for word in ["received", "waiting", "submitted"]
        ), f"Player should get waiting acknowledgment, got: {sent_text}"

    @pytest.mark.asyncio
    async def test_waiting_acknowledgment_mentions_pending_count(self):
        """Waiting acknowledgment should mention how many players are still pending."""
        bot = _make_bot()
        _setup_bot_with_session(bot)
        user = _mock_user(name="Alice", user_id=1001)
        message = _mock_dm_message(user, "/turn I attack")

        await bot.on_message(message)

        sent_text = str(message.channel.send.call_args)
        # Should mention 2 remaining or similar
        assert any(char in sent_text for char in ["2", "two"]), (
            f"Acknowledgment should mention pending player count, got: {sent_text}"
        )

    @pytest.mark.asyncio
    async def test_duplicate_submission_sends_error(self):
        """If a player tries to submit twice, they get an error message."""
        bot = _make_bot()
        _setup_bot_with_session(bot)
        user = _mock_user(name="Alice", user_id=1001)

        msg1 = _mock_dm_message(user, "/turn I attack")
        await bot.on_message(msg1)

        msg2 = _mock_dm_message(user, "/turn Actually, I dodge")
        await bot.on_message(msg2)

        sent_text = str(msg2.channel.send.call_args)
        assert any(
            word in sent_text.lower() for word in ["already", "submitted", "once"]
        ), f"Duplicate submission should get error, got: {sent_text}"


# ---------------------------------------------------------------------------
# AC3: Turn resolution when all DMs submit
# ---------------------------------------------------------------------------


class TestTurnResolution:
    """AC3: Turn resolution proceeds only when all DMs have submitted actions."""

    @pytest.mark.asyncio
    async def test_turn_resolves_when_all_players_submit(self):
        """Orchestrator is called when all players have submitted."""
        bot = _make_bot()
        orch = _make_mock_orchestrator()
        _setup_bot_with_session(bot, orchestrator=orch)

        for uid, action in [(1001, "attack"), (1002, "sneak"), (1003, "heal")]:
            user = _mock_user(user_id=uid)
            msg = _mock_dm_message(user, f"/turn {action}")
            await bot.on_message(msg)

        orch.handle_player_input.assert_called_once()

    @pytest.mark.asyncio
    async def test_orchestrator_not_called_before_all_submit(self):
        """Orchestrator is NOT called until all players have submitted."""
        bot = _make_bot()
        orch = _make_mock_orchestrator()
        _setup_bot_with_session(bot, orchestrator=orch)

        # Only 2 of 3 submit
        for uid, action in [(1001, "attack"), (1002, "sneak")]:
            user = _mock_user(user_id=uid)
            msg = _mock_dm_message(user, f"/turn {action}")
            await bot.on_message(msg)

        orch.handle_player_input.assert_not_called()

    @pytest.mark.asyncio
    async def test_composed_prompt_sent_to_orchestrator(self):
        """The composed [PARTY ACTIONS] prompt is sent to the orchestrator."""
        bot = _make_bot()
        orch = _make_mock_orchestrator()
        _setup_bot_with_session(bot, orchestrator=orch)

        for uid, action in [(1001, "attack"), (1002, "sneak"), (1003, "heal")]:
            user = _mock_user(user_id=uid)
            msg = _mock_dm_message(user, f"/turn {action}")
            await bot.on_message(msg)

        prompt = orch.handle_player_input.call_args[0][0]
        assert "[PARTY ACTIONS]" in prompt
        # Uses character names, not player IDs
        assert "Kael" in prompt
        assert "Sera" in prompt
        assert "Brennan" in prompt

    @pytest.mark.asyncio
    async def test_turn_manager_resets_after_resolution(self):
        """After turn resolution, the TurnManager is reset for the next turn."""
        bot = _make_bot()
        _setup_bot_with_session(bot)

        for uid, action in [(1001, "attack"), (1002, "sneak"), (1003, "heal")]:
            user = _mock_user(user_id=uid)
            msg = _mock_dm_message(user, f"/turn {action}")
            await bot.on_message(msg)

        # TurnManager should be reset
        assert bot.multiplayer_session.turn_manager.actions == {}

    @pytest.mark.asyncio
    async def test_second_turn_cycle_works_after_first(self):
        """A second full turn cycle works after the first completes."""
        bot = _make_bot()
        orch = _make_mock_orchestrator()
        _setup_bot_with_session(bot, orchestrator=orch)

        # First turn
        for uid, action in [(1001, "attack"), (1002, "sneak"), (1003, "heal")]:
            user = _mock_user(user_id=uid)
            msg = _mock_dm_message(user, f"/turn {action}")
            await bot.on_message(msg)

        # Second turn
        for uid, action in [(1001, "loot"), (1002, "search"), (1003, "pray")]:
            user = _mock_user(user_id=uid)
            msg = _mock_dm_message(user, f"/turn {action}")
            await bot.on_message(msg)

        assert orch.handle_player_input.call_count == 2

    @pytest.mark.asyncio
    async def test_single_player_resolves_immediately(self):
        """With a single player, the turn resolves immediately."""
        bot = _make_bot()
        orch = _make_mock_orchestrator()
        solo_players = {"1001": CHARACTERS["1001"]}
        _setup_bot_with_session(bot, orchestrator=orch, players=solo_players)

        user = _mock_user(user_id=1001)
        msg = _mock_dm_message(user, "/turn I look around")
        await bot.on_message(msg)

        orch.handle_player_input.assert_called_once()


# ---------------------------------------------------------------------------
# AC4: Narration delivered to DMs and party channel
# ---------------------------------------------------------------------------


class TestNarrationDelivery:
    """AC4: Narration is delivered to both DMs and party channel."""

    @pytest.mark.asyncio
    async def test_narration_sent_to_each_player_dm(self):
        """After resolution, each player receives narration in their DM."""
        bot = _make_bot()
        _setup_bot_with_session(bot)

        # Set up get_user to return mock users with DM channels
        users = {}
        for uid in [1001, 1002, 1003]:
            u = _mock_user(user_id=uid)
            users[uid] = u
        bot.get_user = MagicMock(side_effect=lambda uid: users.get(uid))

        dm_channels = {}
        for uid, user in users.items():
            dm_channels[uid] = user.create_dm.return_value

        for uid, action in [(1001, "attack"), (1002, "sneak"), (1003, "heal")]:
            msg = _mock_dm_message(users[uid], f"/turn {action}")
            await bot.on_message(msg)

        # Each player's DM channel should have received the narration
        for uid in [1001, 1002, 1003]:
            dm_ch = dm_channels[uid]
            assert dm_ch.send.called, (
                f"Player {uid} should receive narration in their DM"
            )

    @pytest.mark.asyncio
    async def test_narration_sent_to_party_channel(self):
        """After resolution, narration is also sent to the party text channel."""
        bot = _make_bot()
        party_channel = _mock_text_channel(name="dnd-general")
        _setup_bot_with_session(bot, party_channel=party_channel)

        users = {}
        for uid in [1001, 1002, 1003]:
            u = _mock_user(user_id=uid)
            users[uid] = u
        bot.get_user = MagicMock(side_effect=lambda uid: users.get(uid))

        for uid, action in [(1001, "attack"), (1002, "sneak"), (1003, "heal")]:
            msg = _mock_dm_message(users[uid], f"/turn {action}")
            await bot.on_message(msg)

        assert party_channel.send.called, (
            "Narration should be sent to the party channel"
        )

    @pytest.mark.asyncio
    async def test_narration_content_matches_orchestrator_response(self):
        """The delivered narration should contain the orchestrator's response text."""
        bot = _make_bot()
        party_channel = _mock_text_channel()
        orch = _make_mock_orchestrator(narration="The heroes triumph!")
        _setup_bot_with_session(bot, orchestrator=orch, party_channel=party_channel)

        users = {}
        for uid in [1001, 1002, 1003]:
            u = _mock_user(user_id=uid)
            users[uid] = u
        bot.get_user = MagicMock(side_effect=lambda uid: users.get(uid))

        for uid, action in [(1001, "attack"), (1002, "sneak"), (1003, "heal")]:
            msg = _mock_dm_message(users[uid], f"/turn {action}")
            await bot.on_message(msg)

        # Party channel should have received an embed containing the narration
        call_kwargs = party_channel.send.call_args
        embed = call_kwargs.kwargs.get("embed")
        assert embed is not None, "Party channel should receive an embed"
        assert "The heroes triumph!" in embed.description

    @pytest.mark.asyncio
    async def test_narration_uses_discord_embed_for_party(self):
        """Party channel narration should use a Discord embed for rich formatting."""
        bot = _make_bot()
        party_channel = _mock_text_channel()
        _setup_bot_with_session(bot, party_channel=party_channel)

        users = {}
        for uid in [1001, 1002, 1003]:
            u = _mock_user(user_id=uid)
            users[uid] = u
        bot.get_user = MagicMock(side_effect=lambda uid: users.get(uid))

        for uid, action in [(1001, "attack"), (1002, "sneak"), (1003, "heal")]:
            msg = _mock_dm_message(users[uid], f"/turn {action}")
            await bot.on_message(msg)

        # Check that an embed was used
        call_kwargs = party_channel.send.call_args
        assert call_kwargs is not None
        call_str = str(call_kwargs)
        assert "embed" in call_str.lower(), (
            f"Party channel narration should use a Discord embed, got: {call_str}"
        )

    @pytest.mark.asyncio
    async def test_dm_narration_includes_turn_number(self):
        """DM narration should include the turn number for context."""
        bot = _make_bot()
        _setup_bot_with_session(bot)

        users = {}
        for uid in [1001, 1002, 1003]:
            u = _mock_user(user_id=uid)
            users[uid] = u
        bot.get_user = MagicMock(side_effect=lambda uid: users.get(uid))

        for uid, action in [(1001, "attack"), (1002, "sneak"), (1003, "heal")]:
            msg = _mock_dm_message(users[uid], f"/turn {action}")
            await bot.on_message(msg)

        # At least one DM should contain turn number reference
        for uid in [1001, 1002, 1003]:
            dm_ch = users[uid].create_dm.return_value
            if dm_ch.send.called:
                sent_text = str(dm_ch.send.call_args)
                # Should mention turn 1 or "Turn 1" somewhere
                assert "1" in sent_text or "turn" in sent_text.lower(), (
                    f"DM narration should include turn number, got: {sent_text}"
                )
                break


# ---------------------------------------------------------------------------
# AC5: Timeout for missing DM actions
# ---------------------------------------------------------------------------


class TestTurnTimeout:
    """AC5: Missing DM actions time out after 60 seconds (configurable)."""

    def test_bot_has_turn_timeout_attribute(self):
        """Bot should have a configurable turn timeout."""
        bot = _make_bot()
        _setup_bot_with_session(bot)
        assert hasattr(bot, "turn_timeout"), "Bot must have a turn_timeout attribute"

    def test_default_turn_timeout_is_60_seconds(self):
        """Default turn timeout should be 60 seconds per AC."""
        bot = _make_bot()
        _setup_bot_with_session(bot)
        assert bot.turn_timeout == 60, "Default turn timeout should be 60 seconds"

    def test_turn_timeout_is_configurable(self):
        """Turn timeout should be configurable via setup."""
        bot = _make_bot()
        orch = _make_mock_orchestrator()
        channel = _mock_text_channel()
        bot.setup_multiplayer_session(
            orchestrator=orch,
            players=CHARACTERS,
            party_channel=channel,
            turn_timeout=120,
        )
        assert bot.turn_timeout == 120

    @pytest.mark.asyncio
    async def test_timeout_resolves_with_available_actions(self):
        """When timeout fires, the turn resolves with whatever actions were submitted."""
        bot = _make_bot()
        orch = _make_mock_orchestrator()
        _setup_bot_with_session(bot, orchestrator=orch)
        bot.turn_timeout = 0.1  # Very short for testing

        # Only 2 of 3 players submit
        for uid, action in [(1001, "attack"), (1002, "sneak")]:
            user = _mock_user(user_id=uid)
            msg = _mock_dm_message(user, f"/turn {action}")
            await bot.on_message(msg)

        # Trigger the timeout mechanism
        await bot.check_turn_timeout()

        # The turn should have been resolved with available actions
        orch.handle_player_input.assert_called_once()

    @pytest.mark.asyncio
    async def test_timeout_uses_default_action_for_missing_players(self):
        """Players who timed out should have a default 'wait and observe' action."""
        bot = _make_bot()
        orch = _make_mock_orchestrator()
        _setup_bot_with_session(bot, orchestrator=orch)
        bot.turn_timeout = 0.1

        # Only player 1001 submits
        user = _mock_user(user_id=1001)
        msg = _mock_dm_message(user, "/turn I attack")
        await bot.on_message(msg)

        await bot.check_turn_timeout()

        prompt = orch.handle_player_input.call_args[0][0]
        # Missing players should have a default action
        assert "Sera" in prompt  # Player 1002's character
        assert "Brennan" in prompt  # Player 1003's character

    @pytest.mark.asyncio
    async def test_timeout_notifies_timed_out_players(self):
        """Players who timed out should receive a notification in their DM."""
        bot = _make_bot()
        _setup_bot_with_session(bot)
        bot.turn_timeout = 0.1

        users = {}
        for uid in [1001, 1002, 1003]:
            u = _mock_user(user_id=uid)
            users[uid] = u
        bot.get_user = MagicMock(side_effect=lambda uid: users.get(uid))

        # Only player 1001 submits
        msg = _mock_dm_message(users[1001], "/turn I attack")
        await bot.on_message(msg)

        await bot.check_turn_timeout()

        # Timed-out players should have been notified
        for uid in [1002, 1003]:
            dm_ch = users[uid].create_dm.return_value
            assert dm_ch.send.called, (
                f"Timed-out player {uid} should receive a timeout notification"
            )

    @pytest.mark.asyncio
    async def test_timeout_does_not_fire_when_all_submitted(self):
        """Timeout should not fire when all players have already submitted."""
        bot = _make_bot()
        orch = _make_mock_orchestrator()
        _setup_bot_with_session(bot)
        bot.turn_timeout = 0.1

        # All 3 players submit
        for uid, action in [(1001, "attack"), (1002, "sneak"), (1003, "heal")]:
            user = _mock_user(user_id=uid)
            msg = _mock_dm_message(user, f"/turn {action}")
            await bot.on_message(msg)

        # Timeout check should be a no-op (turn already resolved)
        call_count_before = orch.handle_player_input.call_count
        await bot.check_turn_timeout()
        assert orch.handle_player_input.call_count == call_count_before, (
            "Timeout should not trigger another resolution when turn already resolved"
        )

    def test_check_turn_timeout_method_exists(self):
        """Bot must have a check_turn_timeout async method."""
        bot = _make_bot()
        assert hasattr(bot, "check_turn_timeout"), (
            "Bot must have check_turn_timeout method"
        )
        assert asyncio.iscoroutinefunction(bot.check_turn_timeout), (
            "check_turn_timeout must be async"
        )


# ---------------------------------------------------------------------------
# AC6: Error handling for delivery failures
# ---------------------------------------------------------------------------


class TestDeliveryErrorHandling:
    """AC6: Errors in message delivery are logged and don't crash the session."""

    @pytest.mark.asyncio
    async def test_dm_delivery_failure_does_not_crash(self):
        """If sending to a player's DM fails, the session continues."""
        bot = _make_bot()
        _setup_bot_with_session(bot)

        users = {}
        for uid in [1001, 1002, 1003]:
            u = _mock_user(user_id=uid)
            users[uid] = u
        bot.get_user = MagicMock(side_effect=lambda uid: users.get(uid))

        # Make player 1002's DM delivery fail
        dm_ch_1002 = users[1002].create_dm.return_value
        dm_ch_1002.send = AsyncMock(side_effect=Exception("Cannot send DM"))

        # All 3 submit — resolution should not crash
        for uid, action in [(1001, "attack"), (1002, "sneak"), (1003, "heal")]:
            msg = _mock_dm_message(users[uid], f"/turn {action}")
            await bot.on_message(msg)

        # Session should still be functional
        assert bot.multiplayer_session.turn_manager.actions == {}, (
            "TurnManager should have reset despite delivery failure"
        )

    @pytest.mark.asyncio
    async def test_dm_delivery_failure_is_logged(self, caplog):
        """When DM delivery fails, the error is logged."""
        bot = _make_bot()
        _setup_bot_with_session(bot)

        users = {}
        for uid in [1001, 1002, 1003]:
            u = _mock_user(user_id=uid)
            users[uid] = u
        bot.get_user = MagicMock(side_effect=lambda uid: users.get(uid))

        # Make player 1002's DM delivery fail
        dm_ch_1002 = users[1002].create_dm.return_value
        dm_ch_1002.send = AsyncMock(side_effect=Exception("Cannot send DM"))

        with caplog.at_level(logging.WARNING):
            for uid, action in [(1001, "attack"), (1002, "sneak"), (1003, "heal")]:
                msg = _mock_dm_message(users[uid], f"/turn {action}")
                await bot.on_message(msg)

        log_text = " ".join(r.message for r in caplog.records).lower()
        assert any(word in log_text for word in ["error", "fail", "deliver", "dm"]), (
            f"Delivery failure should be logged, got: {log_text}"
        )

    @pytest.mark.asyncio
    async def test_party_channel_failure_does_not_crash(self):
        """If sending to the party channel fails, the session continues."""
        bot = _make_bot()
        party_channel = _mock_text_channel()
        party_channel.send = AsyncMock(side_effect=Exception("Channel unavailable"))
        _setup_bot_with_session(bot, party_channel=party_channel)

        users = {}
        for uid in [1001, 1002, 1003]:
            u = _mock_user(user_id=uid)
            users[uid] = u
        bot.get_user = MagicMock(side_effect=lambda uid: users.get(uid))

        # Should not crash
        for uid, action in [(1001, "attack"), (1002, "sneak"), (1003, "heal")]:
            msg = _mock_dm_message(users[uid], f"/turn {action}")
            await bot.on_message(msg)

        # Session should still be functional
        assert bot.multiplayer_session.turn_manager.actions == {}

    @pytest.mark.asyncio
    async def test_party_channel_failure_is_logged(self, caplog):
        """When party channel delivery fails, the error is logged."""
        bot = _make_bot()
        party_channel = _mock_text_channel()
        party_channel.send = AsyncMock(side_effect=Exception("Channel unavailable"))
        _setup_bot_with_session(bot, party_channel=party_channel)

        users = {}
        for uid in [1001, 1002, 1003]:
            u = _mock_user(user_id=uid)
            users[uid] = u
        bot.get_user = MagicMock(side_effect=lambda uid: users.get(uid))

        with caplog.at_level(logging.WARNING):
            for uid, action in [(1001, "attack"), (1002, "sneak"), (1003, "heal")]:
                msg = _mock_dm_message(users[uid], f"/turn {action}")
                await bot.on_message(msg)

        log_text = " ".join(r.message for r in caplog.records).lower()
        assert any(
            word in log_text for word in ["error", "fail", "channel", "party"]
        ), f"Party channel failure should be logged, got: {log_text}"

    @pytest.mark.asyncio
    async def test_other_players_still_get_narration_when_one_fails(self):
        """If DM delivery fails for one player, others still get their narration."""
        bot = _make_bot()
        _setup_bot_with_session(bot)

        users = {}
        for uid in [1001, 1002, 1003]:
            u = _mock_user(user_id=uid)
            users[uid] = u
        bot.get_user = MagicMock(side_effect=lambda uid: users.get(uid))

        # Make player 1002's DM delivery fail
        dm_ch_1002 = users[1002].create_dm.return_value
        dm_ch_1002.send = AsyncMock(side_effect=Exception("Cannot send DM"))

        for uid, action in [(1001, "attack"), (1002, "sneak"), (1003, "heal")]:
            msg = _mock_dm_message(users[uid], f"/turn {action}")
            await bot.on_message(msg)

        # Players 1001 and 1003 should still have received narration
        for uid in [1001, 1003]:
            dm_ch = users[uid].create_dm.return_value
            assert dm_ch.send.called, (
                f"Player {uid} should still receive narration when 1002 fails"
            )

    @pytest.mark.asyncio
    async def test_session_recoverable_after_delivery_error(self):
        """After delivery failures, the session accepts new turns normally."""
        bot = _make_bot()
        orch = _make_mock_orchestrator()
        _setup_bot_with_session(bot, orchestrator=orch)

        users = {}
        for uid in [1001, 1002, 1003]:
            u = _mock_user(user_id=uid)
            users[uid] = u
        bot.get_user = MagicMock(side_effect=lambda uid: users.get(uid))

        # First turn: delivery fails for player 1002
        dm_ch_1002 = users[1002].create_dm.return_value
        dm_ch_1002.send = AsyncMock(side_effect=Exception("Cannot send DM"))

        for uid, action in [(1001, "attack"), (1002, "sneak"), (1003, "heal")]:
            msg = _mock_dm_message(users[uid], f"/turn {action}")
            await bot.on_message(msg)

        # Fix the delivery for turn 2
        dm_ch_1002.send = AsyncMock()

        # Second turn should work normally
        for uid, action in [(1001, "loot"), (1002, "search"), (1003, "pray")]:
            msg = _mock_dm_message(users[uid], f"/turn {action}")
            await bot.on_message(msg)

        assert orch.handle_player_input.call_count == 2, (
            "Session should process second turn after delivery error"
        )

    @pytest.mark.asyncio
    async def test_get_user_returns_none_handled_gracefully(self):
        """If get_user returns None for a player, delivery continues for others."""
        bot = _make_bot()
        _setup_bot_with_session(bot)

        users = {}
        for uid in [1001, 1002, 1003]:
            u = _mock_user(user_id=uid)
            users[uid] = u
        # get_user returns None for player 1003 (user left server)
        bot.get_user = MagicMock(
            side_effect=lambda uid: users.get(uid) if uid != 1003 else None
        )

        # Should not crash
        for uid, action in [(1001, "attack"), (1002, "sneak"), (1003, "heal")]:
            msg = _mock_dm_message(users[uid], f"/turn {action}")
            await bot.on_message(msg)

        # Players 1001 and 1002 should still get narration
        for uid in [1001, 1002]:
            dm_ch = users[uid].create_dm.return_value
            assert dm_ch.send.called, (
                f"Player {uid} should receive narration even when 1003 is unreachable"
            )


# ---------------------------------------------------------------------------
# Integration: no active session
# ---------------------------------------------------------------------------


class TestNoActiveSession:
    """Edge case: /turn command when no session is active."""

    @pytest.mark.asyncio
    async def test_turn_without_session_sends_error(self):
        """If no multiplayer session is set up, /turn should send an error."""
        bot = _make_bot()
        # Do NOT set up a session
        user = _mock_user(name="Alice", user_id=1001)
        message = _mock_dm_message(user, "/turn I attack")

        await bot.on_message(message)

        assert message.channel.send.called
        sent_text = str(message.channel.send.call_args)
        assert any(
            word in sent_text.lower()
            for word in ["no game", "no session", "not started"]
        ), f"Should get no-session error, got: {sent_text}"

    @pytest.mark.asyncio
    async def test_turn_without_session_does_not_crash(self):
        """A /turn without a session should not raise an exception."""
        bot = _make_bot()
        user = _mock_user(name="Alice", user_id=1001)
        message = _mock_dm_message(user, "/turn I attack")

        # Should not raise
        await bot.on_message(message)


# ---------------------------------------------------------------------------
# Integration: typing indicator
# ---------------------------------------------------------------------------


class TestTypingIndicator:
    """UX: Bot shows typing indicator while resolving turn."""

    @pytest.mark.asyncio
    async def test_bot_shows_typing_during_resolution(self):
        """Bot should show a typing indicator while the orchestrator processes."""
        bot = _make_bot()
        party_channel = _mock_text_channel()
        _setup_bot_with_session(bot, party_channel=party_channel)

        users = {}
        for uid in [1001, 1002, 1003]:
            u = _mock_user(user_id=uid)
            users[uid] = u
        bot.get_user = MagicMock(side_effect=lambda uid: users.get(uid))

        for uid, action in [(1001, "attack"), (1002, "sneak"), (1003, "heal")]:
            msg = _mock_dm_message(users[uid], f"/turn {action}")
            await bot.on_message(msg)

        # The party channel or DM channels should have had typing() called
        # or trigger_typing() to show the "bot is typing..." indicator
        channel_calls = str(party_channel.method_calls)
        dm_calls = str(users[1001].create_dm.return_value.method_calls)
        has_typing = "typing" in channel_calls.lower() or "typing" in dm_calls.lower()
        assert has_typing, "Bot should show typing indicator during turn resolution"

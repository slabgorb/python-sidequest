"""Tests for SidequestBot on_ready, join message, and player tracking.

Story 9-3: SidequestBot — on_ready, join message with reactions, player tracking
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: Discord bot responds to on_ready event — logs bot username, sets status
  AC2: Join message posted to configured channel with player reaction emojis
  AC3: Player tracking maintained when users add/remove reactions
  AC4: Integration with player state management — can query current players
"""

import logging
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_bot(**kwargs):
    """Create a SidequestBot instance for testing."""
    from sidequest.discord.bot import SidequestBot

    return SidequestBot(**kwargs)


def _mock_user(name="TestUser", user_id=12345, bot=False):
    """Create a mock Discord user."""
    user = MagicMock()
    user.name = name
    user.id = user_id
    user.bot = bot
    user.display_name = name
    return user


def _mock_channel(channel_id=99999, name="sidequest"):
    """Create a mock Discord text channel."""
    channel = AsyncMock()
    channel.id = channel_id
    channel.name = name
    # send() returns a mock message
    msg = AsyncMock()
    msg.id = 77777
    msg.add_reaction = AsyncMock()
    channel.send = AsyncMock(return_value=msg)
    return channel


def _mock_reaction_payload(user, emoji="⚔️", message_id=77777):
    """Create a mock raw reaction event payload."""
    payload = MagicMock()
    payload.user_id = user.id
    payload.emoji = MagicMock()
    payload.emoji.name = emoji
    payload.message_id = message_id
    payload.member = user
    return payload


# ---------------------------------------------------------------------------
# AC1: on_ready — logs bot username, sets status
# ---------------------------------------------------------------------------


class TestOnReady:
    """AC1: Discord bot responds to the on_ready event."""

    @pytest.mark.asyncio
    async def test_on_ready_logs_bot_username(self, caplog):
        """on_ready logs the bot's username at INFO level."""
        bot = _make_bot()
        bot.user = _mock_user(name="SidequestBot#1234", bot=True)

        with caplog.at_level(logging.INFO):
            await bot.on_ready()

        assert any("SidequestBot" in record.message for record in caplog.records), (
            "on_ready should log the bot's username"
        )

    @pytest.mark.asyncio
    async def test_on_ready_sets_presence(self):
        """on_ready sets the bot's status/presence."""
        bot = _make_bot()
        bot.user = _mock_user(name="SidequestBot#1234", bot=True)
        bot.change_presence = AsyncMock()

        await bot.on_ready()

        bot.change_presence.assert_called_once()

    @pytest.mark.asyncio
    async def test_on_ready_presence_contains_game_activity(self):
        """on_ready sets an activity that indicates the bot is ready for games."""
        import nextcord

        bot = _make_bot()
        bot.user = _mock_user(name="SidequestBot#1234", bot=True)
        bot.change_presence = AsyncMock()

        await bot.on_ready()

        call_kwargs = bot.change_presence.call_args
        # Should pass an activity kwarg
        assert call_kwargs is not None
        all_args = str(call_kwargs)
        assert "activity" in all_args or isinstance(
            call_kwargs.kwargs.get("activity"), nextcord.Activity
        ), "on_ready should set a nextcord.Activity"


# ---------------------------------------------------------------------------
# AC2: Join message posted to channel with reaction emojis
# ---------------------------------------------------------------------------


class TestJoinMessage:
    """AC2: Join message posted to configured channel with reaction emojis."""

    @pytest.mark.asyncio
    async def test_post_join_message_sends_to_channel(self):
        """post_join_message sends a message to the given channel."""
        bot = _make_bot()
        channel = _mock_channel()

        await bot.post_join_message(channel)

        channel.send.assert_called_once()

    @pytest.mark.asyncio
    async def test_join_message_contains_join_instructions(self):
        """The join message tells players how to join (react to join)."""
        bot = _make_bot()
        channel = _mock_channel()

        await bot.post_join_message(channel)

        sent_content = str(channel.send.call_args)
        # Message should mention reacting or joining
        assert any(word in sent_content.lower() for word in ["react", "join", "emoji"]), (
            "Join message should instruct players to react to join"
        )

    @pytest.mark.asyncio
    async def test_join_message_adds_reaction_emojis(self):
        """The bot adds reaction emojis to the join message for players to click."""
        bot = _make_bot()
        channel = _mock_channel()
        mock_msg = channel.send.return_value

        await bot.post_join_message(channel)

        # Bot should add at least one reaction emoji to the message
        assert mock_msg.add_reaction.call_count >= 1, (
            "Bot should add at least one reaction emoji to the join message"
        )

    @pytest.mark.asyncio
    async def test_join_message_stores_message_id(self):
        """The bot stores the join message ID for tracking reactions."""
        bot = _make_bot()
        channel = _mock_channel()

        await bot.post_join_message(channel)

        assert bot.join_message_id is not None, (
            "Bot should store the join message ID after posting"
        )
        assert bot.join_message_id == 77777

    @pytest.mark.asyncio
    async def test_join_message_returns_message(self):
        """post_join_message returns the sent message object."""
        bot = _make_bot()
        channel = _mock_channel()

        result = await bot.post_join_message(channel)

        assert result is not None, "post_join_message should return the message"
        assert result.id == 77777


# ---------------------------------------------------------------------------
# AC3: Player tracking via reaction add/remove
# ---------------------------------------------------------------------------


class TestPlayerTracking:
    """AC3: Player tracking maintained when users add/remove reactions."""

    @pytest.mark.asyncio
    async def test_reaction_add_tracks_player(self):
        """Adding a reaction to the join message adds the user to players."""
        bot = _make_bot()
        bot.join_message_id = 77777
        user = _mock_user(name="Alice", user_id=1001)
        payload = _mock_reaction_payload(user, message_id=77777)

        await bot.on_raw_reaction_add(payload)

        assert 1001 in bot.players, "Reacting user should be tracked as a player"

    @pytest.mark.asyncio
    async def test_reaction_add_ignores_bot_reactions(self):
        """Bot's own reactions should not be tracked as players."""
        bot = _make_bot()
        bot.join_message_id = 77777
        bot_user = _mock_user(name="SidequestBot", user_id=9999, bot=True)
        payload = _mock_reaction_payload(bot_user, message_id=77777)
        payload.member = bot_user

        await bot.on_raw_reaction_add(payload)

        assert 9999 not in bot.players, "Bot reactions should not be tracked"

    @pytest.mark.asyncio
    async def test_reaction_add_ignores_other_messages(self):
        """Reactions on non-join messages should not track players."""
        bot = _make_bot()
        bot.join_message_id = 77777
        user = _mock_user(name="Alice", user_id=1001)
        payload = _mock_reaction_payload(user, message_id=55555)  # different msg

        await bot.on_raw_reaction_add(payload)

        assert 1001 not in bot.players, (
            "Reactions on other messages should not track players"
        )

    @pytest.mark.asyncio
    async def test_reaction_remove_untracks_player(self):
        """Removing a reaction from the join message removes the player."""
        bot = _make_bot()
        bot.join_message_id = 77777
        user = _mock_user(name="Alice", user_id=1001)

        # First add
        add_payload = _mock_reaction_payload(user, message_id=77777)
        await bot.on_raw_reaction_add(add_payload)
        assert 1001 in bot.players

        # Then remove
        remove_payload = _mock_reaction_payload(user, message_id=77777)
        await bot.on_raw_reaction_remove(remove_payload)

        assert 1001 not in bot.players, (
            "Removing reaction should remove the player from tracking"
        )

    @pytest.mark.asyncio
    async def test_reaction_remove_ignores_other_messages(self):
        """Removing reaction on non-join messages doesn't affect players."""
        bot = _make_bot()
        bot.join_message_id = 77777
        user = _mock_user(name="Alice", user_id=1001)

        # Add via join message
        add_payload = _mock_reaction_payload(user, message_id=77777)
        await bot.on_raw_reaction_add(add_payload)

        # Remove from different message
        remove_payload = _mock_reaction_payload(user, message_id=55555)
        await bot.on_raw_reaction_remove(remove_payload)

        assert 1001 in bot.players, (
            "Removing reaction on other messages should not affect player tracking"
        )

    @pytest.mark.asyncio
    async def test_multiple_players_tracked(self):
        """Multiple distinct players can be tracked via reactions."""
        bot = _make_bot()
        bot.join_message_id = 77777

        for i, name in enumerate(["Alice", "Bob", "Carol"], start=1001):
            user = _mock_user(name=name, user_id=i)
            payload = _mock_reaction_payload(user, message_id=77777)
            await bot.on_raw_reaction_add(payload)

        assert len(bot.players) == 3
        assert {1001, 1002, 1003} <= set(bot.players)

    @pytest.mark.asyncio
    async def test_duplicate_reaction_does_not_double_count(self):
        """Same user reacting twice should only be tracked once."""
        bot = _make_bot()
        bot.join_message_id = 77777
        user = _mock_user(name="Alice", user_id=1001)

        for _ in range(3):
            payload = _mock_reaction_payload(user, message_id=77777)
            await bot.on_raw_reaction_add(payload)

        # players should be a set or equivalent — no duplicates
        player_list = list(bot.players)
        assert player_list.count(1001) == 1, "Player should only appear once"


# ---------------------------------------------------------------------------
# AC4: Player list / state management
# ---------------------------------------------------------------------------


class TestPlayerList:
    """AC4: Integration with player state management — query current players."""

    def test_players_initially_empty(self):
        """Bot starts with no players."""
        bot = _make_bot()
        assert len(bot.players) == 0, "Players should be empty on init"

    def test_get_player_ids_returns_current_set(self):
        """get_player_ids() returns the set of tracked player user IDs."""
        bot = _make_bot()
        result = bot.get_player_ids()
        assert isinstance(result, (set, frozenset, list)), (
            "get_player_ids should return an iterable of IDs"
        )

    @pytest.mark.asyncio
    async def test_get_player_ids_reflects_reactions(self):
        """get_player_ids() returns IDs of users who reacted."""
        bot = _make_bot()
        bot.join_message_id = 77777

        for uid in [1001, 1002]:
            user = _mock_user(user_id=uid)
            payload = _mock_reaction_payload(user, message_id=77777)
            await bot.on_raw_reaction_add(payload)

        ids = bot.get_player_ids()
        assert 1001 in ids
        assert 1002 in ids

    def test_player_count(self):
        """player_count property or method returns number of tracked players."""
        bot = _make_bot()
        assert bot.player_count == 0

    @pytest.mark.asyncio
    async def test_player_count_after_joins(self):
        """player_count reflects reaction-based joins."""
        bot = _make_bot()
        bot.join_message_id = 77777

        for uid in [1001, 1002, 1003]:
            user = _mock_user(user_id=uid)
            payload = _mock_reaction_payload(user, message_id=77777)
            await bot.on_raw_reaction_add(payload)

        assert bot.player_count == 3

    def test_join_message_id_initially_none(self):
        """join_message_id is None before any join message is posted."""
        bot = _make_bot()
        assert bot.join_message_id is None

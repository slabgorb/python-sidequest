"""Tests for Story 32-10: Fix zombie creation flow on dm.start failure.

If `dm.start()` raises in the DM-based character creation path in
`sidequest/discord/bot.py`, the creation flow persists in `_creation_flows`
in a broken state, permanently blocking the user. These tests verify the
flow entry is cleaned up when start() raises.

TDD RED — tests should fail until try/except cleanup is added.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.discord.bot import SidequestBot


@pytest.fixture
def bot() -> SidequestBot:
    """Create a SidequestBot with mocked internals."""
    with patch.object(SidequestBot, "_register_slash_commands"):
        with patch.object(SidequestBot, "_add_decorated_application_commands"):
            b = SidequestBot.__new__(SidequestBot)
            b.players = set()
            b.join_message_id = None
            b._user_override = None
            b.multiplayer_session = None
            b.party_channel = None
            b.turn_timeout = 60
            b.orchestrator = None
            b.game_channel = None
            b.game_channel_name = None
            b.voice_adapter = None
            b._guilds_override = None
            b.channel_mirror = None
            b._creation_flows = {}
            b._creation_failed = set()
            # Provide a mock _connection so on_message can check self user
            b._connection = MagicMock()
            b._connection.user = MagicMock()
            b._connection.user.id = 99999  # bot's own user ID
    return b


class TestZombieCreationFlowCleanup:
    """Creation flow entries must be removed when dm.start() raises."""

    @pytest.mark.asyncio
    async def test_dm_creation_flow_cleaned_up_on_start_failure(self, bot: SidequestBot) -> None:
        """When dm.start() raises in the DM path, _creation_flows must not retain the entry."""
        author_id = 12345

        # Set up orchestrator with genre_pack and state
        bot.orchestrator = MagicMock()
        bot.orchestrator.state = MagicMock()
        bot.orchestrator.state.characters = []

        # Create a mock message from DM channel
        message = MagicMock()
        message.author.id = author_id
        message.author.display_name = "TestPlayer"
        message.content = "hello"
        message.channel = MagicMock()
        message.channel.send = AsyncMock()

        # Make it a DM channel
        import nextcord
        message.channel.__class__ = nextcord.DMChannel

        # Patch CharacterCreationDM to have start() raise
        with patch("sidequest.discord.bot.CharacterCreationDM") as MockDM:
            mock_dm_instance = MagicMock()
            mock_dm_instance.start = AsyncMock(side_effect=RuntimeError("DM creation exploded"))
            MockDM.return_value = mock_dm_instance

            # The DM path in on_message should handle the error
            await bot.on_message(message)

        # The creation flow should NOT have a zombie entry
        assert author_id not in bot._creation_flows, (
            f"Creation flow for user {author_id} was not cleaned up after dm.start() failure"
        )

    @pytest.mark.asyncio
    async def test_dm_creation_flow_persists_on_success(self, bot: SidequestBot) -> None:
        """When dm.start() succeeds, the flow should remain in _creation_flows."""
        author_id = 12345

        bot.orchestrator = MagicMock()
        bot.orchestrator.state = MagicMock()
        bot.orchestrator.state.characters = []

        message = MagicMock()
        message.author.id = author_id
        message.author.display_name = "TestPlayer"
        message.content = "hello"
        message.channel = MagicMock()
        message.channel.send = AsyncMock()

        import nextcord
        message.channel.__class__ = nextcord.DMChannel

        with patch("sidequest.discord.bot.CharacterCreationDM") as MockDM:
            mock_dm_instance = MagicMock()
            mock_dm_instance.start = AsyncMock()  # succeeds
            MockDM.return_value = mock_dm_instance

            await bot.on_message(message)

        assert author_id in bot._creation_flows, (
            "Creation flow should persist when dm.start() succeeds"
        )

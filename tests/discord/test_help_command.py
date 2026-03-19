"""Tests for Discord /help command — slash command listing, gameplay tips, session info.

Story 14-5: Discord /help command
RED phase — these tests define the help_command function and its registration
on SidequestBot.

Architecture:
  - help_command(interaction, *, session=None, player_count=0, turn_number=0)
  - Sends a Discord embed with:
    - Available slash commands (/start, /save, /map, /help, /inventory, /character, /shop, /stats, /equip, /use, /drop, /volume)
    - Gameplay tips (how to play, how turns work)
    - Session info if a game is active (player count, turn number, location)
  - Uses a Discord embed for rich formatting
  - Works with or without an active session

Acceptance criteria (inferred from story title):
  AC1: /help lists available slash commands
  AC2: /help shows gameplay tips
  AC3: /help shows session info when a game is active
  AC4: /help works when no session is active
  AC5: Command is registered on SidequestBot
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from sidequest.discord.commands.help import help_command


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _mock_interaction(user_name="Alice", user_id=1001):
    """Create a mock Discord interaction."""
    interaction = MagicMock()
    interaction.user = MagicMock()
    interaction.user.name = user_name
    interaction.user.id = user_id
    interaction.response = MagicMock()
    interaction.response.send_message = AsyncMock()
    return interaction


# ---------------------------------------------------------------------------
# AC1: Lists available slash commands
# ---------------------------------------------------------------------------


class TestCommandListing:
    """AC1: /help lists available slash commands."""

    @pytest.mark.asyncio
    async def test_response_mentions_start_command(self):
        """/help output mentions /start."""
        interaction = _mock_interaction()
        await help_command(interaction)
        call_kwargs = interaction.response.send_message.call_args
        embed = call_kwargs.kwargs.get("embed")
        embed_text = _embed_full_text(embed)
        assert "/start" in embed_text

    @pytest.mark.asyncio
    async def test_response_mentions_save_command(self):
        """/help output mentions /save."""
        interaction = _mock_interaction()
        await help_command(interaction)
        embed = interaction.response.send_message.call_args.kwargs.get("embed")
        assert "/save" in _embed_full_text(embed)

    @pytest.mark.asyncio
    async def test_response_mentions_map_command(self):
        """/help output mentions /map."""
        interaction = _mock_interaction()
        await help_command(interaction)
        embed = interaction.response.send_message.call_args.kwargs.get("embed")
        assert "/map" in _embed_full_text(embed)

    @pytest.mark.asyncio
    async def test_response_mentions_help_command(self):
        """/help output mentions /help itself."""
        interaction = _mock_interaction()
        await help_command(interaction)
        embed = interaction.response.send_message.call_args.kwargs.get("embed")
        assert "/help" in _embed_full_text(embed)

    @pytest.mark.asyncio
    @pytest.mark.parametrize("cmd", [
        "/inventory", "/character", "/shop", "/stats",
        "/equip", "/use", "/drop", "/volume",
    ])
    async def test_response_mentions_all_registered_commands(self, cmd):
        """/help output mentions all registered slash commands."""
        interaction = _mock_interaction()
        await help_command(interaction)
        embed = interaction.response.send_message.call_args.kwargs.get("embed")
        assert cmd in _embed_full_text(embed), f"Missing {cmd} in help text"


# ---------------------------------------------------------------------------
# AC2: Gameplay tips
# ---------------------------------------------------------------------------


class TestGameplayTips:
    """AC2: /help includes gameplay tips."""

    @pytest.mark.asyncio
    async def test_response_uses_embed(self):
        """/help sends a Discord embed, not plain text."""
        interaction = _mock_interaction()
        await help_command(interaction)
        call_kwargs = interaction.response.send_message.call_args
        assert call_kwargs.kwargs.get("embed") is not None

    @pytest.mark.asyncio
    async def test_embed_has_title(self):
        """The embed has a title."""
        interaction = _mock_interaction()
        await help_command(interaction)
        embed = interaction.response.send_message.call_args.kwargs["embed"]
        assert embed.title is not None
        assert len(embed.title) > 0

    @pytest.mark.asyncio
    async def test_embed_has_description_or_fields(self):
        """The embed has either a description or fields with content."""
        interaction = _mock_interaction()
        await help_command(interaction)
        embed = interaction.response.send_message.call_args.kwargs["embed"]
        has_content = (embed.description and len(embed.description) > 0) or len(embed.fields) > 0
        assert has_content, "Embed must have description or fields"

    @pytest.mark.asyncio
    async def test_tips_mention_turn_mechanics(self):
        """Tips explain how turns work (submit actions, wait for others)."""
        interaction = _mock_interaction()
        await help_command(interaction)
        embed = interaction.response.send_message.call_args.kwargs["embed"]
        text = _embed_full_text(embed).lower()
        assert any(
            word in text for word in ["action", "submit", "turn", "dm"]
        ), f"Tips should mention turn mechanics, got: {text[:200]}"

    @pytest.mark.asyncio
    async def test_embed_has_color(self):
        """The embed has a color set."""
        interaction = _mock_interaction()
        await help_command(interaction)
        embed = interaction.response.send_message.call_args.kwargs["embed"]
        assert embed.color is not None


# ---------------------------------------------------------------------------
# AC3: Session info when game is active
# ---------------------------------------------------------------------------


class TestSessionInfo:
    """AC3: /help shows session info when a game is active."""

    @pytest.mark.asyncio
    async def test_shows_player_count_when_session_active(self):
        """When a session is active, embed includes player count."""
        interaction = _mock_interaction()
        await help_command(interaction, session_active=True, player_count=3, turn_number=5)
        embed = interaction.response.send_message.call_args.kwargs["embed"]
        text = _embed_full_text(embed)
        assert "3" in text

    @pytest.mark.asyncio
    async def test_shows_turn_number_when_session_active(self):
        """When a session is active, embed includes turn number."""
        interaction = _mock_interaction()
        await help_command(interaction, session_active=True, player_count=2, turn_number=7)
        embed = interaction.response.send_message.call_args.kwargs["embed"]
        text = _embed_full_text(embed)
        assert "7" in text

    @pytest.mark.asyncio
    async def test_shows_location_when_provided(self):
        """When location is provided, embed includes it."""
        interaction = _mock_interaction()
        await help_command(
            interaction,
            session_active=True,
            player_count=2,
            turn_number=1,
            location="The Dark Forest",
        )
        embed = interaction.response.send_message.call_args.kwargs["embed"]
        text = _embed_full_text(embed)
        assert "Dark Forest" in text

    @pytest.mark.asyncio
    async def test_session_info_distinguishable_from_tips(self):
        """Session info is in a separate field or section from gameplay tips."""
        interaction = _mock_interaction()
        await help_command(interaction, session_active=True, player_count=3, turn_number=5)
        embed = interaction.response.send_message.call_args.kwargs["embed"]
        # Should have multiple fields or sections — at least commands + session
        assert len(embed.fields) >= 2 or (
            embed.description and len(embed.fields) >= 1
        ), "Active session help should have distinct sections"


# ---------------------------------------------------------------------------
# AC4: Works without an active session
# ---------------------------------------------------------------------------


class TestNoActiveSession:
    """AC4: /help works when no session is active."""

    @pytest.mark.asyncio
    async def test_no_session_still_shows_commands(self):
        """/help without a session still lists commands."""
        interaction = _mock_interaction()
        await help_command(interaction, session_active=False)
        embed = interaction.response.send_message.call_args.kwargs["embed"]
        text = _embed_full_text(embed)
        assert "/start" in text

    @pytest.mark.asyncio
    async def test_no_session_omits_session_info(self):
        """/help without a session does not show player count or turn number."""
        interaction = _mock_interaction()
        await help_command(interaction, session_active=False)
        embed = interaction.response.send_message.call_args.kwargs["embed"]
        text = _embed_full_text(embed).lower()
        # Should not mention specific session stats
        assert "turn 0" not in text
        assert "0 player" not in text

    @pytest.mark.asyncio
    async def test_default_params_assume_no_session(self):
        """/help with no keyword args assumes no active session."""
        interaction = _mock_interaction()
        await help_command(interaction)
        # Should not raise, and should send a response
        interaction.response.send_message.assert_called_once()

    @pytest.mark.asyncio
    async def test_no_session_suggests_start(self):
        """Without a session, help suggests using /start."""
        interaction = _mock_interaction()
        await help_command(interaction, session_active=False)
        embed = interaction.response.send_message.call_args.kwargs["embed"]
        text = _embed_full_text(embed).lower()
        assert "start" in text


# ---------------------------------------------------------------------------
# AC5: Bot registration
# ---------------------------------------------------------------------------


class TestBotRegistration:
    """AC5: /help is registered as a slash command on SidequestBot."""

    def test_bot_registers_help_slash_command(self):
        """SidequestBot has a /help slash command registered."""
        from sidequest.discord.bot import SidequestBot

        bot = SidequestBot()
        command_names = [cmd.name for cmd in bot.get_all_application_commands()]
        assert "help" in command_names, (
            f"/help must be registered as a slash command, found: {command_names}"
        )

    def test_help_command_importable(self):
        """help_command is importable from sidequest.discord.commands."""
        from sidequest.discord.commands import help_command as hc

        assert callable(hc)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _embed_full_text(embed) -> str:
    """Extract all text content from a Discord embed."""
    parts = []
    if embed.title:
        parts.append(embed.title)
    if embed.description:
        parts.append(embed.description)
    for field in embed.fields:
        parts.append(field.name)
        parts.append(field.value)
    if embed.footer and embed.footer.text:
        parts.append(embed.footer.text)
    return "\n".join(parts)

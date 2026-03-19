"""Tests for Discord /stats command — display session statistics embed.

Story 14-6: Discord /stats command
RED phase — these tests define the stats_command handler and its
registration on SidequestBot.

Architecture:
  - stats_command(interaction, *, stats=None, players=None)
  - Sends a Discord embed with session stats, per-player stats, and highlights
  - Works with or without an active session
  - Registered as /stats slash command on SidequestBot

Acceptance criteria covered:
  AC4: Stats refresh on-demand (no caching — reads from stats object)
  AC5: Stats embed is readable and properly formatted
  AC7: No impact on existing turn mechanics
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from sidequest.discord.commands.stats import stats_command


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _mock_interaction(user_name="Alice", user_id=1001):
    interaction = MagicMock()
    interaction.user = MagicMock()
    interaction.user.name = user_name
    interaction.user.id = user_id
    interaction.response = MagicMock()
    interaction.response.send_message = AsyncMock()
    return interaction


def _mock_stats(turn_count=5, total_actions=15, player_count=3):
    """Create a mock SessionStats with canned data."""
    mock = MagicMock()
    mock.turn_count = turn_count
    mock.total_actions = total_actions
    mock.get_session_summary.return_value = {
        "turn_count": turn_count,
        "total_actions": total_actions,
        "player_count": player_count,
    }
    mock.get_player_stats.return_value = {
        "action_count": 5,
        "actions": ["attack", "defend", "heal", "charge", "loot"],
    }
    mock.get_highlights.return_value = {
        "most_active": {"player_id": "player_1", "action_count": 5},
        "longest_action": {
            "player_id": "player_2",
            "action": "I perform an elaborate backflip",
        },
    }
    return mock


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


# ---------------------------------------------------------------------------
# AC5: Embed formatting
# ---------------------------------------------------------------------------


class TestStatsEmbed:
    """AC5: Stats embed is readable and properly formatted."""

    @pytest.mark.asyncio
    async def test_sends_embed(self):
        """/stats sends a Discord embed."""
        interaction = _mock_interaction()
        await stats_command(interaction, stats=_mock_stats())
        call_kwargs = interaction.response.send_message.call_args
        assert call_kwargs.kwargs.get("embed") is not None

    @pytest.mark.asyncio
    async def test_embed_has_title(self):
        interaction = _mock_interaction()
        await stats_command(interaction, stats=_mock_stats())
        embed = interaction.response.send_message.call_args.kwargs["embed"]
        assert embed.title is not None
        assert len(embed.title) > 0

    @pytest.mark.asyncio
    async def test_embed_has_color(self):
        interaction = _mock_interaction()
        await stats_command(interaction, stats=_mock_stats())
        embed = interaction.response.send_message.call_args.kwargs["embed"]
        assert embed.color is not None

    @pytest.mark.asyncio
    async def test_embed_shows_turn_count(self):
        interaction = _mock_interaction()
        await stats_command(interaction, stats=_mock_stats(turn_count=5))
        embed = interaction.response.send_message.call_args.kwargs["embed"]
        assert "5" in _embed_full_text(embed)

    @pytest.mark.asyncio
    async def test_embed_shows_total_actions(self):
        interaction = _mock_interaction()
        await stats_command(interaction, stats=_mock_stats(total_actions=15))
        embed = interaction.response.send_message.call_args.kwargs["embed"]
        assert "15" in _embed_full_text(embed)

    @pytest.mark.asyncio
    async def test_embed_shows_player_count(self):
        interaction = _mock_interaction()
        await stats_command(interaction, stats=_mock_stats(player_count=3))
        embed = interaction.response.send_message.call_args.kwargs["embed"]
        assert "3" in _embed_full_text(embed)

    @pytest.mark.asyncio
    async def test_embed_has_multiple_sections(self):
        """Embed should have fields or structured sections."""
        interaction = _mock_interaction()
        await stats_command(interaction, stats=_mock_stats())
        embed = interaction.response.send_message.call_args.kwargs["embed"]
        has_structure = len(embed.fields) >= 2 or (
            embed.description and len(embed.fields) >= 1
        )
        assert has_structure, "Stats embed should have distinct sections"


# ---------------------------------------------------------------------------
# AC3: Highlights / fun metrics
# ---------------------------------------------------------------------------


class TestHighlightsDisplay:
    """AC3: Fun metrics are shown with badges."""

    @pytest.mark.asyncio
    async def test_embed_mentions_highlights(self):
        """Stats embed includes highlight/badge section."""
        interaction = _mock_interaction()
        await stats_command(interaction, stats=_mock_stats())
        embed = interaction.response.send_message.call_args.kwargs["embed"]
        text = _embed_full_text(embed).lower()
        assert any(
            word in text for word in ["highlight", "badge", "award", "most", "longest"]
        ), f"Should show highlights, got: {text[:300]}"

    @pytest.mark.asyncio
    async def test_highlights_reference_players(self):
        """Highlights mention player IDs or names."""
        interaction = _mock_interaction()
        players = {
            "player_1": MagicMock(name="Aldric"),
            "player_2": MagicMock(name="Brynn"),
        }
        # Make .name accessible
        players["player_1"].name = "Aldric"
        players["player_2"].name = "Brynn"
        await stats_command(interaction, stats=_mock_stats(), players=players)
        embed = interaction.response.send_message.call_args.kwargs["embed"]
        text = _embed_full_text(embed)
        assert any(
            name in text for name in ["Aldric", "Brynn", "player_1", "player_2"]
        )


# ---------------------------------------------------------------------------
# No active session
# ---------------------------------------------------------------------------


class TestNoSession:
    """Stats command works when no session is active."""

    @pytest.mark.asyncio
    async def test_no_stats_sends_message(self):
        """/stats with no session sends a helpful message."""
        interaction = _mock_interaction()
        await stats_command(interaction, stats=None)
        interaction.response.send_message.assert_called_once()

    @pytest.mark.asyncio
    async def test_no_stats_mentions_no_session(self):
        """/stats with no session tells user there's no active game."""
        interaction = _mock_interaction()
        await stats_command(interaction, stats=None)
        call_args = interaction.response.send_message.call_args
        # Could be embed or plain text
        text = str(call_args).lower()
        assert any(
            word in text for word in ["no session", "no game", "no active", "start"]
        )


# ---------------------------------------------------------------------------
# AC4: On-demand (no caching)
# ---------------------------------------------------------------------------


class TestOnDemand:
    """AC4: Stats are read fresh from the stats object each call."""

    @pytest.mark.asyncio
    async def test_reads_from_stats_object_each_call(self):
        """Each /stats call reads from the stats object (not cached)."""
        interaction = _mock_interaction()
        stats = _mock_stats(turn_count=3)
        await stats_command(interaction, stats=stats)

        # Verify get_session_summary was called
        stats.get_session_summary.assert_called()

    @pytest.mark.asyncio
    async def test_second_call_reflects_updated_stats(self):
        """A second call shows updated data."""
        stats = _mock_stats(turn_count=3)
        i1 = _mock_interaction()
        await stats_command(i1, stats=stats)

        # Update the mock for the second call
        stats.get_session_summary.return_value = {
            "turn_count": 7,
            "total_actions": 21,
            "player_count": 3,
        }
        i2 = _mock_interaction()
        await stats_command(i2, stats=stats)

        embed2 = i2.response.send_message.call_args.kwargs["embed"]
        assert "7" in _embed_full_text(embed2)


# ---------------------------------------------------------------------------
# Bot registration
# ---------------------------------------------------------------------------


class TestBotRegistration:
    """Stats command is registered on SidequestBot."""

    def test_bot_registers_stats_slash_command(self):
        from sidequest.discord.bot import SidequestBot

        bot = SidequestBot()
        command_names = [cmd.name for cmd in bot.get_all_application_commands()]
        assert "stats" in command_names, (
            f"/stats must be registered, found: {command_names}"
        )

    def test_stats_command_importable(self):
        from sidequest.discord.commands import stats_command as sc

        assert callable(sc)

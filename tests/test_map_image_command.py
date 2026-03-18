"""Tests for /map slash command image rendering.

Story 12-3: /map slash command — serve current area map image on demand
RED phase — these tests define the image-rendering /map command behavior
that builds on 12-1's DiscordImageCallback and the existing text-only /map.

The /map command:
  - Submits a CARTOGRAPHY StageCue to the RenderQueue for the current location
  - Tags the cue with metadata identifying the requester
  - Sends the rendered map to the requesting player only (not all players)
  - Shows an acknowledgment while rendering ("Generating map...")
  - Falls back to text description when no renderer is available (NullRenderer)
  - Handles no-session gracefully

Acceptance criteria covered:
  AC1: /map command registered and triggers map render via RenderQueue
  AC2: Rendered map image sent to the requesting player's DM
  AC3: Command handles missing/invalid scene gracefully
  AC4: NullRenderer text fallback
  AC5: Acknowledgment shown while generating
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

from sidequest.renderer.models import RenderResult, RenderTier, StageCue


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _mock_interaction(user_name: str = "Alice", user_id: int = 1001):
    """Create a mock Discord interaction (slash command context)."""
    interaction = AsyncMock()
    interaction.user = MagicMock()
    interaction.user.name = user_name
    interaction.user.id = user_id
    interaction.user.display_name = user_name
    interaction.response = AsyncMock()
    interaction.followup = AsyncMock()
    interaction.guild_id = 55555
    interaction.channel_id = 99999
    return interaction


def _make_game_state(location: str = "The Forgotten Valley"):
    """Create a mock GameState with a location."""
    from sidequest.game.state import GameState

    return GameState(
        location=location,
        time_of_day="dusk",
    )


def _mock_render_queue():
    """Create a mock RenderQueue that captures submitted cues."""
    queue = AsyncMock()
    queue.submit = AsyncMock()
    return queue


# ---------------------------------------------------------------------------
# AC1: /map triggers map render via RenderQueue
# ---------------------------------------------------------------------------


class TestMapCommandRendering:
    """AC1: /map submits a CARTOGRAPHY StageCue to the RenderQueue."""

    @pytest.mark.asyncio
    async def test_map_command_submits_cartography_cue(self):
        """When /map is invoked with an active session, it submits a
        CARTOGRAPHY StageCue to the RenderQueue."""
        from sidequest.discord.commands.map import map_command

        interaction = _mock_interaction()
        state = _make_game_state(location="Dragon's Lair")
        queue = _mock_render_queue()

        await map_command(interaction, state=state, render_queue=queue)

        queue.submit.assert_called_once()
        cue = queue.submit.call_args[0][0]
        assert isinstance(cue, StageCue), "Must submit a StageCue"
        assert cue.tier == RenderTier.CARTOGRAPHY, (
            f"Must submit CARTOGRAPHY tier, got {cue.tier}"
        )

    @pytest.mark.asyncio
    async def test_cue_includes_current_location(self):
        """The submitted StageCue references the current game location."""
        from sidequest.discord.commands.map import map_command

        interaction = _mock_interaction()
        state = _make_game_state(location="The Sunken Temple")
        queue = _mock_render_queue()

        await map_command(interaction, state=state, render_queue=queue)

        cue = queue.submit.call_args[0][0]
        assert "sunken temple" in cue.location.lower() or "sunken temple" in cue.subject.lower(), (
            f"Cue must reference current location. Got location={cue.location!r}, subject={cue.subject!r}"
        )

    @pytest.mark.asyncio
    async def test_cue_metadata_tags_requester(self):
        """The StageCue metadata includes the requester's player ID
        so the callback knows to deliver only to them."""
        from sidequest.discord.commands.map import map_command

        interaction = _mock_interaction(user_id=42)
        state = _make_game_state()
        queue = _mock_render_queue()

        await map_command(interaction, state=state, render_queue=queue)

        cue = queue.submit.call_args[0][0]
        assert "source" in cue.metadata, "Cue must tag source as map_command"
        assert cue.metadata["source"] == "map_command", (
            f"Expected source='map_command', got {cue.metadata['source']!r}"
        )
        assert "requester" in cue.metadata, "Cue must tag the requester"
        assert cue.metadata["requester"] == 42, (
            f"Expected requester=42, got {cue.metadata['requester']!r}"
        )


# ---------------------------------------------------------------------------
# AC2: Rendered map sent to requesting player only
# ---------------------------------------------------------------------------


class TestMapDeliveryToRequester:
    """AC2: The map image goes to the requester, not all players."""

    @pytest.mark.asyncio
    async def test_callback_delivers_to_requester_only(self):
        """When a CARTOGRAPHY render completes with map_command metadata,
        the image is sent only to the requester's DM, not all players."""
        from sidequest.discord.image_delivery import DiscordImageCallback
        from sidequest.discord.bot import SidequestBot

        bot = SidequestBot()
        bot.players = {111, 222, 333}

        # Set up mock users
        users = {}
        dm_channels = {}
        for pid in bot.players:
            user = MagicMock()
            user.id = pid
            dm_channel = AsyncMock()
            dm_channel.send = AsyncMock()
            user.create_dm = AsyncMock(return_value=dm_channel)
            users[pid] = user
            dm_channels[pid] = dm_channel

        bot.get_user = MagicMock(side_effect=lambda uid: users.get(uid))
        callback = DiscordImageCallback(bot)

        # Create a render result with map_command metadata
        result = RenderResult(
            image_path=Path("/tmp/test_image.png"),
            width=1024,
            height=768,
            generation_time_ms=5000,
            tier=RenderTier.CARTOGRAPHY,
            cue=StageCue(
                tier=RenderTier.CARTOGRAPHY,
                subject="Map of Dragon's Lair",
                location="Dragon's Lair",
                metadata={"source": "map_command", "requester": 222},
            ),
            worker="test",
        )

        await callback(result)

        # Only player 222 should receive the map
        dm_channels[222].send.assert_called_once()
        dm_channels[111].send.assert_not_called()
        dm_channels[333].send.assert_not_called()

    @pytest.mark.asyncio
    async def test_non_map_cartography_goes_to_all_players(self):
        """A CARTOGRAPHY render without map_command metadata (e.g., auto-triggered)
        should still go to all players as before."""
        from sidequest.discord.image_delivery import DiscordImageCallback
        from sidequest.discord.bot import SidequestBot

        bot = SidequestBot()
        bot.players = {111, 222}

        users = {}
        dm_channels = {}
        for pid in bot.players:
            user = MagicMock()
            user.id = pid
            dm_channel = AsyncMock()
            dm_channel.send = AsyncMock()
            user.create_dm = AsyncMock(return_value=dm_channel)
            users[pid] = user
            dm_channels[pid] = dm_channel

        bot.get_user = MagicMock(side_effect=lambda uid: users.get(uid))
        callback = DiscordImageCallback(bot)

        # No map_command metadata — standard auto-triggered render
        result = RenderResult(
            image_path=Path("/tmp/test_image.png"),
            width=1024,
            height=768,
            generation_time_ms=5000,
            tier=RenderTier.CARTOGRAPHY,
            cue=StageCue(
                tier=RenderTier.CARTOGRAPHY,
                subject="Area map",
                location="Some location",
            ),
            worker="test",
        )

        await callback(result)

        # Both players should receive the map
        dm_channels[111].send.assert_called_once()
        dm_channels[222].send.assert_called_once()


# ---------------------------------------------------------------------------
# AC3: No-session graceful handling
# ---------------------------------------------------------------------------


class TestMapNoSession:
    """AC3: /map handles missing session gracefully."""

    @pytest.mark.asyncio
    async def test_no_state_returns_error_message(self):
        """When no game state exists, /map returns a user-friendly error."""
        from sidequest.discord.commands.map import map_command

        interaction = _mock_interaction()

        await map_command(interaction, state=None)

        interaction.response.send_message.assert_called_once()
        msg = interaction.response.send_message.call_args[0][0]
        assert "no active" in msg.lower() or "use /start" in msg.lower(), (
            f"Error message should mention no active session. Got: {msg!r}"
        )


# ---------------------------------------------------------------------------
# AC4: NullRenderer text fallback
# ---------------------------------------------------------------------------


class TestMapNullRendererFallback:
    """AC4: When no renderer is available, /map falls back to text."""

    @pytest.mark.asyncio
    async def test_no_render_queue_shows_text_map(self):
        """When render_queue is None (NullRenderer / text-only mode),
        /map shows the text-based map description."""
        from sidequest.discord.commands.map import map_command

        interaction = _mock_interaction()
        state = _make_game_state(location="The Crossroads")

        await map_command(interaction, state=state, render_queue=None)

        interaction.response.send_message.assert_called_once()
        msg = interaction.response.send_message.call_args[0][0]
        assert "crossroads" in msg.lower(), (
            f"Text fallback should include current location. Got: {msg!r}"
        )

    @pytest.mark.asyncio
    async def test_text_fallback_includes_characters(self):
        """Text fallback includes character names when present."""
        from sidequest.discord.commands.map import map_command
        from sidequest.game.character import Character

        interaction = _mock_interaction()
        state = _make_game_state(location="The Tavern")
        state.characters = [
            Character(name="Thrain", char_class="Fighter", race="Dwarf", hp=12, max_hp=12),
        ]

        await map_command(interaction, state=state, render_queue=None)

        msg = interaction.response.send_message.call_args[0][0]
        assert "thrain" in msg.lower(), (
            f"Text fallback should include character names. Got: {msg!r}"
        )


# ---------------------------------------------------------------------------
# AC5: Acknowledgment while generating
# ---------------------------------------------------------------------------


class TestMapAcknowledgment:
    """AC5: Player sees acknowledgment while map renders."""

    @pytest.mark.asyncio
    async def test_acknowledgment_sent_before_render(self):
        """When a render is queued, the player sees an immediate acknowledgment."""
        from sidequest.discord.commands.map import map_command

        interaction = _mock_interaction()
        state = _make_game_state(location="Crystal Caverns")
        queue = _mock_render_queue()

        await map_command(interaction, state=state, render_queue=queue)

        # The initial response should be an acknowledgment, not the map itself
        interaction.response.send_message.assert_called_once()
        msg = interaction.response.send_message.call_args[0][0]
        assert "generat" in msg.lower() or "map" in msg.lower(), (
            f"Acknowledgment should mention generating a map. Got: {msg!r}"
        )

    @pytest.mark.asyncio
    async def test_acknowledgment_mentions_location(self):
        """The acknowledgment mentions the location being mapped."""
        from sidequest.discord.commands.map import map_command

        interaction = _mock_interaction()
        state = _make_game_state(location="The Ember Forge")
        queue = _mock_render_queue()

        await map_command(interaction, state=state, render_queue=queue)

        msg = interaction.response.send_message.call_args[0][0]
        assert "ember forge" in msg.lower(), (
            f"Acknowledgment should name the location. Got: {msg!r}"
        )

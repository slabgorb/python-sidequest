"""Tests for Discord /volume command with guild persistence.

Story 20-7: Discord /volume command with guild persistence
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: /volume music 50 sets music channel to 0.5 on AudioMixer
  AC2: /volume with no args displays current levels for all channels
  AC3: /volume sfx 30 persisted per guild, restored on session start
  AC4: /volume music 200 returns error with valid range (0-100)
  AC5: Channel validation — only music/sfx/voice accepted
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _mock_interaction(guild_id: int = 55555, user_name: str = "Alice"):
    """Create a mock Discord interaction for slash command testing."""
    interaction = AsyncMock()
    interaction.user = MagicMock()
    interaction.user.name = user_name
    interaction.user.id = 1001
    interaction.user.display_name = user_name
    interaction.response = AsyncMock()
    interaction.followup = AsyncMock()
    interaction.guild_id = guild_id
    interaction.channel_id = 99999
    return interaction


def _mock_mixer():
    """Create a mock AudioMixer with volume tracking."""
    mixer = MagicMock()
    volumes = {"music": 1.0, "sfx": 1.0, "voice": 1.0}

    def get_volume(channel):
        return volumes[channel]

    def set_volume(channel, value):
        volumes[channel] = max(0.0, min(1.0, value))

    mixer.get_volume = MagicMock(side_effect=get_volume)
    mixer.set_volume = MagicMock(side_effect=set_volume)
    mixer._volumes = volumes
    return mixer


def _get_response_text(interaction) -> str:
    """Extract message text from whichever send method was used."""
    if interaction.response.send_message.called:
        return str(interaction.response.send_message.call_args)
    return str(interaction.followup.send.call_args)


# ---------------------------------------------------------------------------
# AC1: /volume music 50 sets music channel to 0.5
# ---------------------------------------------------------------------------


class TestVolumeSetChannel:
    """/volume <channel> <value> sets the channel volume on AudioMixer."""

    def test_volume_command_exists(self):
        from sidequest.discord.commands import volume_command

        assert callable(volume_command)

    @pytest.mark.asyncio
    async def test_volume_music_50_sets_half(self):
        from sidequest.discord.commands import volume_command

        interaction = _mock_interaction()
        mixer = _mock_mixer()

        await volume_command(interaction, mixer=mixer, channel="music", level=50)

        mixer.set_volume.assert_called_once_with("music", 0.5)

    @pytest.mark.asyncio
    async def test_volume_sfx_100_sets_full(self):
        from sidequest.discord.commands import volume_command

        interaction = _mock_interaction()
        mixer = _mock_mixer()

        await volume_command(interaction, mixer=mixer, channel="sfx", level=100)

        mixer.set_volume.assert_called_once_with("sfx", 1.0)

    @pytest.mark.asyncio
    async def test_volume_voice_0_sets_zero(self):
        from sidequest.discord.commands import volume_command

        interaction = _mock_interaction()
        mixer = _mock_mixer()

        await volume_command(interaction, mixer=mixer, channel="voice", level=0)

        mixer.set_volume.assert_called_once_with("voice", 0.0)

    @pytest.mark.asyncio
    async def test_volume_set_sends_confirmation(self):
        from sidequest.discord.commands import volume_command

        interaction = _mock_interaction()
        mixer = _mock_mixer()

        await volume_command(interaction, mixer=mixer, channel="music", level=75)

        msg = _get_response_text(interaction)
        assert "75" in msg or "music" in msg.lower()


# ---------------------------------------------------------------------------
# AC2: /volume with no args displays current levels
# ---------------------------------------------------------------------------


class TestVolumeDisplayLevels:
    """/volume with no args shows current levels for all channels."""

    @pytest.mark.asyncio
    async def test_no_args_shows_all_channels(self):
        from sidequest.discord.commands import volume_command

        interaction = _mock_interaction()
        mixer = _mock_mixer()

        await volume_command(interaction, mixer=mixer)

        msg = _get_response_text(interaction).lower()
        assert "music" in msg
        assert "sfx" in msg
        assert "voice" in msg

    @pytest.mark.asyncio
    async def test_no_args_shows_current_values(self):
        from sidequest.discord.commands import volume_command

        interaction = _mock_interaction()
        mixer = _mock_mixer()
        # Pre-set some volumes
        mixer._volumes["music"] = 0.5
        mixer._volumes["sfx"] = 0.7

        await volume_command(interaction, mixer=mixer)

        msg = _get_response_text(interaction)
        # Should show percentage values (50, 70)
        assert "50" in msg or "0.5" in msg
        assert "70" in msg or "0.7" in msg


# ---------------------------------------------------------------------------
# AC3: Volume persisted per guild, restored on session start
# ---------------------------------------------------------------------------


class TestVolumeGuildPersistence:
    """/volume settings persisted per guild in session state."""

    @pytest.mark.asyncio
    async def test_volume_stored_in_session(self):
        from sidequest.discord.commands import volume_command

        interaction = _mock_interaction(guild_id=12345)
        mixer = _mock_mixer()
        session_state = {}

        await volume_command(
            interaction,
            mixer=mixer,
            channel="sfx",
            level=30,
            session_state=session_state,
        )

        # Volume should be persisted in session state keyed by guild
        guild_key = str(interaction.guild_id)
        assert guild_key in session_state or "volumes" in session_state
        # The stored value should reflect sfx=0.3
        stored = session_state.get(guild_key, session_state.get("volumes", {}))
        if isinstance(stored, dict):
            assert stored.get("sfx") == 0.3 or stored.get("sfx") == 30

    @pytest.mark.asyncio
    async def test_different_guilds_independent(self):
        from sidequest.discord.commands import volume_command

        mixer = _mock_mixer()
        session_state = {}

        # Guild A sets music to 50
        interaction_a = _mock_interaction(guild_id=11111)
        await volume_command(
            interaction_a, mixer=mixer, channel="music", level=50,
            session_state=session_state,
        )

        # Guild B sets music to 80
        interaction_b = _mock_interaction(guild_id=22222)
        await volume_command(
            interaction_b, mixer=mixer, channel="music", level=80,
            session_state=session_state,
        )

        # Both should be stored independently
        assert session_state.get("11111", {}).get("music") != session_state.get("22222", {}).get("music")

    @pytest.mark.asyncio
    async def test_restore_volumes_on_session_start(self):
        """Saved volume settings are restored when a session starts."""
        from sidequest.discord.commands import restore_guild_volumes

        mixer = _mock_mixer()
        saved_state = {
            "55555": {"music": 0.4, "sfx": 0.6, "voice": 0.8},
        }

        restore_guild_volumes(mixer, guild_id=55555, session_state=saved_state)

        assert mixer.set_volume.call_count == 3


# ---------------------------------------------------------------------------
# AC4: /volume music 200 returns error with valid range
# ---------------------------------------------------------------------------


class TestVolumeRangeValidation:
    """/volume with out-of-range value returns error."""

    @pytest.mark.asyncio
    async def test_over_100_returns_error(self):
        from sidequest.discord.commands import volume_command

        interaction = _mock_interaction()
        mixer = _mock_mixer()

        await volume_command(interaction, mixer=mixer, channel="music", level=200)

        msg = _get_response_text(interaction).lower()
        assert "0" in msg and "100" in msg  # mentions valid range
        mixer.set_volume.assert_not_called()

    @pytest.mark.asyncio
    async def test_negative_returns_error(self):
        from sidequest.discord.commands import volume_command

        interaction = _mock_interaction()
        mixer = _mock_mixer()

        await volume_command(interaction, mixer=mixer, channel="music", level=-10)

        msg = _get_response_text(interaction).lower()
        assert "0" in msg and "100" in msg
        mixer.set_volume.assert_not_called()


# ---------------------------------------------------------------------------
# AC5: Channel validation — only music/sfx/voice accepted
# ---------------------------------------------------------------------------


class TestChannelValidation:
    """Only music, sfx, and voice channels are accepted."""

    @pytest.mark.asyncio
    async def test_invalid_channel_returns_error(self):
        from sidequest.discord.commands import volume_command

        interaction = _mock_interaction()
        mixer = _mock_mixer()

        await volume_command(interaction, mixer=mixer, channel="bass", level=50)

        msg = _get_response_text(interaction).lower()
        assert "music" in msg or "sfx" in msg or "voice" in msg  # suggests valid channels
        mixer.set_volume.assert_not_called()

    @pytest.mark.asyncio
    async def test_valid_channels_accepted(self):
        from sidequest.discord.commands import volume_command

        for channel in ("music", "sfx", "voice"):
            interaction = _mock_interaction()
            mixer = _mock_mixer()

            await volume_command(interaction, mixer=mixer, channel=channel, level=50)

            mixer.set_volume.assert_called_once()

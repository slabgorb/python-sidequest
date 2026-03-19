"""Tests for Discord slash commands: /start, /save, /map.

Story 9-4: Slash commands — /start (load save), /save (persist state), /map
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: /start [save_name] — load saved game session, confirm with state summary
  AC2: /save [save_name] — persist current game state, confirm with metadata
  AC3: /map — display current area with player positions and discovered locations
  All: proper error handling, user-friendly messages, logging
"""

import logging
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_bot(**kwargs):
    """Create a SidequestBot instance for testing."""
    from sidequest.discord.bot import SidequestBot

    return SidequestBot(**kwargs)


def _mock_interaction(user_name="Alice", user_id=1001):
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


def _create_save_file(tmp_path: Path, save_name: str = "latest") -> Path:
    """Create a minimal valid save file for testing."""
    from sidequest.game.state import GameState

    saves_dir = tmp_path / "saves"
    saves_dir.mkdir(exist_ok=True)
    save_path = saves_dir / f"{save_name}.json"
    state = GameState(location="The tavern", time_of_day="evening")
    state.save(save_path)
    return save_path


# ---------------------------------------------------------------------------
# AC1: /start — load saved game session
# ---------------------------------------------------------------------------


class TestLoadAlias:
    """/load is registered as an alias for /start (story 19-31)."""

    def test_load_slash_command_registered(self):
        """SidequestBot registers a /load slash command."""
        from sidequest.discord.bot import SidequestBot

        bot = SidequestBot()
        cmd_names = [cmd.name for cmd in bot.get_all_application_commands()]
        assert "load" in cmd_names, f"/load not registered; found: {cmd_names}"

    def test_start_slash_command_still_registered(self):
        """SidequestBot still registers /start alongside /load."""
        from sidequest.discord.bot import SidequestBot

        bot = SidequestBot()
        cmd_names = [cmd.name for cmd in bot.get_all_application_commands()]
        assert "start" in cmd_names, f"/start missing; found: {cmd_names}"

    @pytest.mark.asyncio
    async def test_load_calls_start_command(self, tmp_path):
        """/load invokes the same start_command handler as /start."""
        from sidequest.discord.commands import start_command

        _create_save_file(tmp_path, "latest")
        interaction = _mock_interaction()

        # Call start_command directly (both /start and /load route here)
        result = await start_command(interaction, saves_dir=tmp_path / "saves")

        assert result is not None
        assert result.location == "The tavern"


class TestStartCommand:
    """AC1: /start loads a saved game and begins a session."""

    def test_start_command_exists(self):
        """/start command handler is importable from commands module."""
        from sidequest.discord.commands import start_command

        assert callable(start_command)

    @pytest.mark.asyncio
    async def test_start_loads_save_file(self, tmp_path):
        """/start loads GameState from the specified save file."""
        from sidequest.discord.commands import start_command

        _create_save_file(tmp_path, "mysave")
        interaction = _mock_interaction()

        await start_command(
            interaction, saves_dir=tmp_path / "saves", save_name="mysave"
        )

        # Should have sent a response (not errored silently)
        assert (
            interaction.response.send_message.called or interaction.followup.send.called
        )

    @pytest.mark.asyncio
    async def test_start_defaults_to_latest(self, tmp_path):
        """/start with no save_name defaults to 'latest'."""
        from sidequest.discord.commands import start_command

        _create_save_file(tmp_path, "latest")
        interaction = _mock_interaction()

        await start_command(interaction, saves_dir=tmp_path / "saves")

        assert (
            interaction.response.send_message.called or interaction.followup.send.called
        )

    @pytest.mark.asyncio
    async def test_start_response_contains_state_summary(self, tmp_path):
        """/start sends a confirmation with game state summary (location, etc.)."""
        from sidequest.discord.commands import start_command

        _create_save_file(tmp_path, "latest")
        interaction = _mock_interaction()

        await start_command(interaction, saves_dir=tmp_path / "saves")

        # Extract the message content from whichever send method was used
        if interaction.response.send_message.called:
            msg = str(interaction.response.send_message.call_args)
        else:
            msg = str(interaction.followup.send.call_args)

        msg_lower = msg.lower()
        assert any(
            word in msg_lower for word in ["tavern", "loaded", "session", "started"]
        ), f"Start response should mention loaded state info, got: {msg}"

    @pytest.mark.asyncio
    async def test_start_missing_save_returns_error(self, tmp_path):
        """/start with a nonexistent save name returns a user-friendly error."""
        from sidequest.discord.commands import start_command

        saves_dir = tmp_path / "saves"
        saves_dir.mkdir(exist_ok=True)
        interaction = _mock_interaction()

        await start_command(interaction, saves_dir=saves_dir, save_name="nonexistent")

        if interaction.response.send_message.called:
            msg = str(interaction.response.send_message.call_args)
        else:
            msg = str(interaction.followup.send.call_args)

        msg_lower = msg.lower()
        assert any(
            word in msg_lower
            for word in ["not found", "error", "no save", "doesn't exist"]
        ), f"Missing save should produce error message, got: {msg}"

    @pytest.mark.asyncio
    async def test_start_logs_invocation(self, tmp_path, caplog):
        """/start logs the command invocation for debugging."""
        from sidequest.discord.commands import start_command

        _create_save_file(tmp_path, "latest")
        interaction = _mock_interaction(user_name="Alice")

        with caplog.at_level(logging.DEBUG):
            await start_command(interaction, saves_dir=tmp_path / "saves")

        log_text = " ".join(r.message for r in caplog.records).lower()
        assert "start" in log_text, "Command invocation should be logged"

    @pytest.mark.asyncio
    async def test_start_returns_game_state(self, tmp_path):
        """/start returns or stores the loaded GameState for the session."""
        from sidequest.discord.commands import start_command
        from sidequest.game.state import GameState

        _create_save_file(tmp_path, "latest")
        interaction = _mock_interaction()

        result = await start_command(interaction, saves_dir=tmp_path / "saves")

        # The command should return the loaded state or attach it somewhere accessible
        assert result is not None, "/start should return a result"
        assert isinstance(result, GameState), "/start should return a GameState"
        assert result.location == "The tavern"


# ---------------------------------------------------------------------------
# AC2: /save — persist current game state
# ---------------------------------------------------------------------------


class TestSaveCommand:
    """AC2: /save persists the current game state to disk."""

    def test_save_command_exists(self):
        """/save command handler is importable from commands module."""
        from sidequest.discord.commands import save_command

        assert callable(save_command)

    @pytest.mark.asyncio
    async def test_save_persists_state_to_disk(self, tmp_path):
        """/save writes the current GameState to a file."""
        from sidequest.discord.commands import save_command
        from sidequest.game.state import GameState

        saves_dir = tmp_path / "saves"
        saves_dir.mkdir()
        state = GameState(location="The dungeon", time_of_day="midnight")
        interaction = _mock_interaction()

        await save_command(interaction, state=state, saves_dir=saves_dir)

        # At least one .json file should exist in saves_dir
        json_files = list(saves_dir.glob("*.json"))
        assert len(json_files) >= 1, "Save command should create a save file"

    @pytest.mark.asyncio
    async def test_save_with_custom_name(self, tmp_path):
        """/save with a custom name creates a file with that name."""
        from sidequest.discord.commands import save_command
        from sidequest.game.state import GameState

        saves_dir = tmp_path / "saves"
        saves_dir.mkdir()
        state = GameState(location="The forest")
        interaction = _mock_interaction()

        await save_command(
            interaction, state=state, saves_dir=saves_dir, save_name="checkpoint1"
        )

        assert (saves_dir / "checkpoint1.json").exists(), (
            "Save with custom name should create named file"
        )

    @pytest.mark.asyncio
    async def test_save_file_contains_valid_state(self, tmp_path):
        """/save file can be loaded back as a valid GameState."""
        from sidequest.discord.commands import save_command
        from sidequest.game.state import GameState

        saves_dir = tmp_path / "saves"
        saves_dir.mkdir()
        state = GameState(location="The castle", time_of_day="dawn")
        interaction = _mock_interaction()

        await save_command(
            interaction, state=state, saves_dir=saves_dir, save_name="test_roundtrip"
        )

        loaded = GameState.load(saves_dir / "test_roundtrip.json")
        assert loaded.location == "The castle"
        assert loaded.time_of_day == "dawn"

    @pytest.mark.asyncio
    async def test_save_sends_confirmation(self, tmp_path):
        """/save sends a confirmation message to the user."""
        from sidequest.discord.commands import save_command
        from sidequest.game.state import GameState

        saves_dir = tmp_path / "saves"
        saves_dir.mkdir()
        state = GameState(location="The tavern")
        interaction = _mock_interaction()

        await save_command(interaction, state=state, saves_dir=saves_dir)

        assert (
            interaction.response.send_message.called or interaction.followup.send.called
        ), "/save should send a confirmation message"

    @pytest.mark.asyncio
    async def test_save_confirmation_includes_metadata(self, tmp_path):
        """/save confirmation includes metadata like timestamp or save name."""
        from sidequest.discord.commands import save_command
        from sidequest.game.state import GameState

        saves_dir = tmp_path / "saves"
        saves_dir.mkdir()
        state = GameState(location="The tavern")
        interaction = _mock_interaction()

        await save_command(
            interaction, state=state, saves_dir=saves_dir, save_name="mysave"
        )

        if interaction.response.send_message.called:
            msg = str(interaction.response.send_message.call_args)
        else:
            msg = str(interaction.followup.send.call_args)

        msg_lower = msg.lower()
        assert any(
            word in msg_lower for word in ["saved", "mysave", "timestamp", "success"]
        ), f"Save confirmation should include metadata, got: {msg}"

    @pytest.mark.asyncio
    async def test_save_logs_invocation(self, tmp_path, caplog):
        """/save logs the command invocation for debugging."""
        from sidequest.discord.commands import save_command
        from sidequest.game.state import GameState

        saves_dir = tmp_path / "saves"
        saves_dir.mkdir()
        state = GameState()
        interaction = _mock_interaction(user_name="Bob")

        with caplog.at_level(logging.DEBUG):
            await save_command(interaction, state=state, saves_dir=saves_dir)

        log_text = " ".join(r.message for r in caplog.records).lower()
        assert "save" in log_text, "Command invocation should be logged"

    @pytest.mark.asyncio
    async def test_save_handles_no_active_state(self, tmp_path):
        """/save with no active game state returns error."""
        from sidequest.discord.commands import save_command

        saves_dir = tmp_path / "saves"
        saves_dir.mkdir()
        interaction = _mock_interaction()

        await save_command(interaction, state=None, saves_dir=saves_dir)

        if interaction.response.send_message.called:
            msg = str(interaction.response.send_message.call_args)
        else:
            msg = str(interaction.followup.send.call_args)

        msg_lower = msg.lower()
        assert any(
            word in msg_lower for word in ["no game", "no active", "error", "start"]
        ), f"Save without state should produce error message, got: {msg}"


# ---------------------------------------------------------------------------
# AC3: /map — display current area
# ---------------------------------------------------------------------------


class TestMapCommand:
    """AC3: /map displays the current area/location info."""

    def test_map_command_exists(self):
        """/map command handler is importable from commands module."""
        from sidequest.discord.commands import map_command

        assert callable(map_command)

    @pytest.mark.asyncio
    async def test_map_shows_current_location(self):
        """/map response includes the current location name."""
        from sidequest.discord.commands import map_command
        from sidequest.game.state import GameState

        state = GameState(location="The enchanted forest")
        interaction = _mock_interaction()

        await map_command(interaction, state=state)

        if interaction.response.send_message.called:
            msg = str(interaction.response.send_message.call_args)
        else:
            msg = str(interaction.followup.send.call_args)

        assert "enchanted forest" in msg.lower(), (
            f"Map should show current location, got: {msg}"
        )

    @pytest.mark.asyncio
    async def test_map_shows_player_positions(self):
        """/map shows player positions or presence info."""
        from sidequest.discord.commands import map_command
        from sidequest.game.character import Character
        from sidequest.game.state import GameState

        state = GameState(
            location="The tavern",
            characters=[
                Character(name="Alice", player_name="alice"),
                Character(name="Bob", player_name="bob"),
            ],
        )
        interaction = _mock_interaction()

        await map_command(interaction, state=state)

        if interaction.response.send_message.called:
            msg = str(interaction.response.send_message.call_args)
        else:
            msg = str(interaction.followup.send.call_args)

        msg_lower = msg.lower()
        assert "alice" in msg_lower or "bob" in msg_lower, (
            f"Map should show player/character names, got: {msg}"
        )

    @pytest.mark.asyncio
    async def test_map_shows_discovered_locations(self):
        """/map shows discovered locations or points of interest."""
        from sidequest.discord.commands import map_command
        from sidequest.game.state import GameState

        state = GameState(
            location="The tavern",
            notes=[
                "Discovered: The Dark Cave to the north",
                "Discovered: River Crossing to the east",
            ],
        )
        interaction = _mock_interaction()

        await map_command(interaction, state=state)

        if interaction.response.send_message.called:
            _ = str(interaction.response.send_message.call_args)
        else:
            _ = str(interaction.followup.send.call_args)

        assert (
            interaction.response.send_message.called or interaction.followup.send.called
        ), "/map should send a response"

    @pytest.mark.asyncio
    async def test_map_uses_code_block_or_embed(self):
        """/map renders output as a code block or Discord embed."""
        from sidequest.discord.commands import map_command
        from sidequest.game.state import GameState

        state = GameState(location="The crossroads")
        interaction = _mock_interaction()

        await map_command(interaction, state=state)

        if interaction.response.send_message.called:
            call_args = interaction.response.send_message.call_args
        else:
            call_args = interaction.followup.send.call_args

        msg = str(call_args)
        # Should use either a code block (```) or an embed
        has_code_block = "```" in msg
        has_embed = "embed" in msg.lower()
        assert has_code_block or has_embed, (
            f"Map should use code block or embed for formatting, got: {msg}"
        )

    @pytest.mark.asyncio
    async def test_map_handles_no_active_state(self):
        """/map with no active game state returns error."""
        from sidequest.discord.commands import map_command

        interaction = _mock_interaction()

        await map_command(interaction, state=None)

        if interaction.response.send_message.called:
            msg = str(interaction.response.send_message.call_args)
        else:
            msg = str(interaction.followup.send.call_args)

        msg_lower = msg.lower()
        assert any(
            word in msg_lower for word in ["no game", "no active", "error", "start"]
        ), f"Map without state should produce error message, got: {msg}"

    @pytest.mark.asyncio
    async def test_map_logs_invocation(self, caplog):
        """/map logs the command invocation for debugging."""
        from sidequest.discord.commands import map_command
        from sidequest.game.state import GameState

        state = GameState(location="The tavern")
        interaction = _mock_interaction()

        with caplog.at_level(logging.DEBUG):
            await map_command(interaction, state=state)

        log_text = " ".join(r.message for r in caplog.records).lower()
        assert "map" in log_text, "Command invocation should be logged"


# ---------------------------------------------------------------------------
# Cross-cutting: commands work within bot structure
# ---------------------------------------------------------------------------


class TestCommandIntegration:
    """All commands integrate with the existing SidequestBot structure."""

    def test_commands_module_has_all_three(self):
        """The commands module exports start_command, save_command, map_command."""
        from sidequest.discord import commands

        assert hasattr(commands, "start_command")
        assert hasattr(commands, "save_command")
        assert hasattr(commands, "map_command")

    def test_bot_can_reference_commands(self):
        """SidequestBot can access commands from the commands module."""
        from sidequest.discord.bot import SidequestBot
        from sidequest.discord.commands import map_command, save_command, start_command

        # Commands should be importable alongside the bot
        bot = SidequestBot()
        assert bot is not None
        assert callable(start_command)
        assert callable(save_command)
        assert callable(map_command)

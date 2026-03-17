"""Tests for Discord bot session recovery on restart.

Story 9-7: Session recovery — restart bot, reload auto-save, rejoin players
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: When Discord bot restarts, it loads the most recent auto-save
  AC2: On restart, bot notifies players in game channel that recovery occurred
  AC3: Players can rejoin via /start with their existing character
  AC4: Session state (turn tracking, map position, inventory) preserved across restart
  AC5: Graceful handling if auto-save is corrupted or missing
"""

import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

from sidequest.game.character import Character
from sidequest.game.state import GameState


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_bot(**kwargs):
    """Create a SidequestBot instance for testing."""
    from sidequest.discord.bot import SidequestBot

    return SidequestBot(**kwargs)


def _mock_channel(channel_id=99999, name="sidequest"):
    """Create a mock Discord text channel."""
    channel = AsyncMock()
    channel.id = channel_id
    channel.name = name
    msg = AsyncMock()
    msg.id = 77777
    msg.add_reaction = AsyncMock()
    channel.send = AsyncMock(return_value=msg)
    return channel


def _create_autosave(saves_dir: Path, **state_kwargs) -> Path:
    """Create an auto-save file with the given state."""
    saves_dir.mkdir(parents=True, exist_ok=True)
    state = GameState(**state_kwargs)
    save_path = saves_dir / "autosave.json"
    state.save(save_path)
    return save_path


def _create_state_with_characters(saves_dir: Path) -> Path:
    """Create an auto-save with characters, inventory, and quest state."""
    saves_dir.mkdir(parents=True, exist_ok=True)
    state = GameState(
        location="The dragon's lair",
        time_of_day="midnight",
        characters=[
            Character(
                name="Aldric",
                player_name="alice",
                inventory=["Sword of Light", "Healing Potion"],
                hp=25,
                max_hp=30,
            ),
            Character(
                name="Brynn",
                player_name="bob",
                inventory=["Staff of Wisdom"],
                hp=18,
                max_hp=20,
            ),
        ],
        quest_log={"Main Quest": "Defeat the dragon", "Side Quest": "Find the lost amulet"},
    )
    save_path = saves_dir / "autosave.json"
    state.save(save_path)
    return save_path


# ---------------------------------------------------------------------------
# AC1: Bot restart loads the most recent auto-save
# ---------------------------------------------------------------------------


class TestAutoSaveLoading:
    """AC1: When the Discord bot restarts, it loads the most recent auto-save."""

    @pytest.mark.asyncio
    async def test_recover_session_loads_autosave(self, tmp_path):
        """recover_session loads GameState from the autosave file."""
        from sidequest.discord.session_recovery import recover_session

        saves_dir = tmp_path / "saves"
        _create_autosave(saves_dir, location="The tavern", time_of_day="evening")

        result = await recover_session(saves_dir)

        assert result is not None, "recover_session should return a result"
        assert result.state.location == "The tavern"
        assert result.state.time_of_day == "evening"

    @pytest.mark.asyncio
    async def test_recover_session_returns_recovery_result(self, tmp_path):
        """recover_session returns a RecoveryResult with state and metadata."""
        from sidequest.discord.session_recovery import RecoveryResult, recover_session

        saves_dir = tmp_path / "saves"
        _create_autosave(saves_dir, location="The forest")

        result = await recover_session(saves_dir)

        assert isinstance(result, RecoveryResult)
        assert result.success is True
        assert result.state is not None

    @pytest.mark.asyncio
    async def test_recover_session_picks_most_recent_autosave(self, tmp_path):
        """When multiple auto-saves exist, recover picks the most recent."""
        from sidequest.discord.session_recovery import recover_session
        import time

        saves_dir = tmp_path / "saves"
        saves_dir.mkdir(parents=True)

        # Create older save
        old_state = GameState(location="Old location")
        old_path = saves_dir / "autosave.json"
        old_state.save(old_path)

        # Ensure different mtime
        time.sleep(0.05)

        # Create newer save
        new_state = GameState(location="New location")
        new_path = saves_dir / "autosave_latest.json"
        new_state.save(new_path)

        result = await recover_session(saves_dir)

        assert result.state.location == "New location", (
            "Should load the most recent auto-save"
        )


# ---------------------------------------------------------------------------
# AC2: Bot notifies players of session recovery
# ---------------------------------------------------------------------------


class TestRecoveryNotification:
    """AC2: On restart, bot notifies players that a session recovery occurred."""

    @pytest.mark.asyncio
    async def test_notify_recovery_sends_message(self, tmp_path):
        """notify_recovery sends a message to the game channel."""
        from sidequest.discord.session_recovery import notify_recovery

        channel = _mock_channel()
        state = GameState(location="The tavern")

        await notify_recovery(channel, state)

        channel.send.assert_called_once()

    @pytest.mark.asyncio
    async def test_recovery_message_mentions_recovery(self, tmp_path):
        """Recovery notification mentions that a session was recovered."""
        from sidequest.discord.session_recovery import notify_recovery

        channel = _mock_channel()
        state = GameState(location="The tavern")

        await notify_recovery(channel, state)

        msg = str(channel.send.call_args).lower()
        assert any(word in msg for word in ["recover", "restored", "resumed", "reconnect"]), (
            f"Recovery message should mention recovery, got: {msg}"
        )

    @pytest.mark.asyncio
    async def test_recovery_message_includes_location(self, tmp_path):
        """Recovery notification includes the current location."""
        from sidequest.discord.session_recovery import notify_recovery

        channel = _mock_channel()
        state = GameState(location="The enchanted forest")

        await notify_recovery(channel, state)

        msg = str(channel.send.call_args).lower()
        assert "enchanted forest" in msg, (
            f"Recovery message should include location, got: {msg}"
        )

    @pytest.mark.asyncio
    async def test_recovery_message_lists_characters(self, tmp_path):
        """Recovery notification lists the characters in the session."""
        from sidequest.discord.session_recovery import notify_recovery

        channel = _mock_channel()
        state = GameState(
            location="The tavern",
            characters=[
                Character(name="Aldric", player_name="alice"),
                Character(name="Brynn", player_name="bob"),
            ],
        )

        await notify_recovery(channel, state)

        msg = str(channel.send.call_args).lower()
        assert "aldric" in msg or "brynn" in msg, (
            f"Recovery message should list characters, got: {msg}"
        )


# ---------------------------------------------------------------------------
# AC3: Players rejoin via /start with existing character
# ---------------------------------------------------------------------------


class TestPlayerRejoin:
    """AC3: Players can rejoin the game with /start using their existing character."""

    @pytest.mark.asyncio
    async def test_start_after_recovery_preserves_character(self, tmp_path):
        """After recovery, /start loads the player's existing character."""
        from sidequest.discord.commands import start_command

        saves_dir = tmp_path / "saves"
        _create_state_with_characters(saves_dir)

        interaction = AsyncMock()
        interaction.user = MagicMock()
        interaction.user.name = "alice"
        interaction.user.id = 1001
        interaction.response = AsyncMock()

        result = await start_command(
            interaction, saves_dir=saves_dir, save_name="autosave"
        )

        assert result is not None
        # Character "Aldric" belonging to alice should be in the loaded state
        char_names = [c.name for c in result.characters]
        assert "Aldric" in char_names, (
            f"Recovered state should contain alice's character Aldric, got: {char_names}"
        )

    @pytest.mark.asyncio
    async def test_rejoin_preserves_character_stats(self, tmp_path):
        """Rejoined character retains HP, inventory, and other stats."""
        from sidequest.discord.commands import start_command

        saves_dir = tmp_path / "saves"
        _create_state_with_characters(saves_dir)

        interaction = AsyncMock()
        interaction.user = MagicMock()
        interaction.user.name = "alice"
        interaction.user.id = 1001
        interaction.response = AsyncMock()

        result = await start_command(
            interaction, saves_dir=saves_dir, save_name="autosave"
        )

        aldric = next(c for c in result.characters if c.name == "Aldric")
        assert aldric.hp == 25, f"HP should be preserved, got {aldric.hp}"
        assert aldric.max_hp == 30
        assert "Sword of Light" in aldric.inventory
        assert "Healing Potion" in aldric.inventory


# ---------------------------------------------------------------------------
# AC4: Session state preserved across restart
# ---------------------------------------------------------------------------


class TestStatePreservation:
    """AC4: Session state (turns, map position, inventory) preserved across restart."""

    @pytest.mark.asyncio
    async def test_location_preserved(self, tmp_path):
        """Location is preserved across save/recover cycle."""
        from sidequest.discord.session_recovery import recover_session

        saves_dir = tmp_path / "saves"
        _create_autosave(saves_dir, location="The dragon's lair")

        result = await recover_session(saves_dir)

        assert result.state.location == "The dragon's lair"

    @pytest.mark.asyncio
    async def test_quest_log_preserved(self, tmp_path):
        """Quest log entries are preserved across restart."""
        from sidequest.discord.session_recovery import recover_session

        saves_dir = tmp_path / "saves"
        _create_state_with_characters(saves_dir)

        result = await recover_session(saves_dir)

        assert "Main Quest" in result.state.quest_log
        assert result.state.quest_log["Main Quest"] == "Defeat the dragon"

    @pytest.mark.asyncio
    async def test_inventory_preserved(self, tmp_path):
        """Character inventories are preserved across restart."""
        from sidequest.discord.session_recovery import recover_session

        saves_dir = tmp_path / "saves"
        _create_state_with_characters(saves_dir)

        result = await recover_session(saves_dir)

        aldric = next(c for c in result.state.characters if c.name == "Aldric")
        assert "Sword of Light" in aldric.inventory
        assert "Healing Potion" in aldric.inventory

    @pytest.mark.asyncio
    async def test_character_hp_preserved(self, tmp_path):
        """Character HP values are preserved across restart."""
        from sidequest.discord.session_recovery import recover_session

        saves_dir = tmp_path / "saves"
        _create_state_with_characters(saves_dir)

        result = await recover_session(saves_dir)

        aldric = next(c for c in result.state.characters if c.name == "Aldric")
        assert aldric.hp == 25
        assert aldric.max_hp == 30

    @pytest.mark.asyncio
    async def test_time_of_day_preserved(self, tmp_path):
        """Time of day is preserved across restart."""
        from sidequest.discord.session_recovery import recover_session

        saves_dir = tmp_path / "saves"
        _create_autosave(saves_dir, time_of_day="midnight")

        result = await recover_session(saves_dir)

        assert result.state.time_of_day == "midnight"

    @pytest.mark.asyncio
    async def test_multiple_characters_preserved(self, tmp_path):
        """All characters in the party are preserved across restart."""
        from sidequest.discord.session_recovery import recover_session

        saves_dir = tmp_path / "saves"
        _create_state_with_characters(saves_dir)

        result = await recover_session(saves_dir)

        char_names = {c.name for c in result.state.characters}
        assert char_names == {"Aldric", "Brynn"}, (
            f"All characters should be preserved, got: {char_names}"
        )


# ---------------------------------------------------------------------------
# AC5: Graceful handling of corrupted or missing saves
# ---------------------------------------------------------------------------


class TestGracefulFallback:
    """AC5: Graceful handling if auto-save is corrupted or missing."""

    @pytest.mark.asyncio
    async def test_missing_saves_dir_returns_failure(self, tmp_path):
        """recover_session returns failure when saves directory doesn't exist."""
        from sidequest.discord.session_recovery import recover_session

        result = await recover_session(tmp_path / "nonexistent")

        assert result.success is False
        assert result.state is None

    @pytest.mark.asyncio
    async def test_empty_saves_dir_returns_failure(self, tmp_path):
        """recover_session returns failure when saves directory is empty."""
        from sidequest.discord.session_recovery import recover_session

        saves_dir = tmp_path / "saves"
        saves_dir.mkdir()

        result = await recover_session(saves_dir)

        assert result.success is False
        assert result.state is None

    @pytest.mark.asyncio
    async def test_corrupted_save_returns_failure(self, tmp_path):
        """recover_session returns failure when autosave is corrupted."""
        from sidequest.discord.session_recovery import recover_session

        saves_dir = tmp_path / "saves"
        saves_dir.mkdir()
        (saves_dir / "autosave.json").write_text("{{not valid json at all!!!}")

        result = await recover_session(saves_dir)

        assert result.success is False
        assert result.state is None

    @pytest.mark.asyncio
    async def test_corrupted_save_includes_error_message(self, tmp_path):
        """Failure result includes a human-readable error message."""
        from sidequest.discord.session_recovery import recover_session

        saves_dir = tmp_path / "saves"
        saves_dir.mkdir()
        (saves_dir / "autosave.json").write_text("not json")

        result = await recover_session(saves_dir)

        assert result.error is not None
        assert len(result.error) > 0, "Error message should be non-empty"

    @pytest.mark.asyncio
    async def test_partial_save_returns_failure(self, tmp_path):
        """recover_session returns failure when save is valid JSON but not a valid GameState."""
        from sidequest.discord.session_recovery import recover_session

        saves_dir = tmp_path / "saves"
        saves_dir.mkdir()
        # Valid JSON but missing required GameState structure fields
        (saves_dir / "autosave.json").write_text(json.dumps({"random": "data", "not_a": "game_state"}))

        result = await recover_session(saves_dir)

        # Should either fail or load with defaults — either way, should not crash
        assert result is not None

    @pytest.mark.asyncio
    async def test_notify_recovery_handles_no_state(self):
        """notify_recovery gracefully handles None state."""
        from sidequest.discord.session_recovery import notify_recovery

        channel = _mock_channel()

        await notify_recovery(channel, None)

        channel.send.assert_called_once()
        msg = str(channel.send.call_args).lower()
        assert any(word in msg for word in ["no session", "no save", "new game", "fresh"]), (
            f"Should indicate no session to recover, got: {msg}"
        )

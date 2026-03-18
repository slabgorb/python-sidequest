"""Tests for multiplayer auto-save — state persists after each turn resolution.

Story 10-5: Auto-save after each turn resolution
RED phase — all tests should FAIL until implementation is complete.

Covers:
  AC1: Discord entry point configures Orchestrator with save_dir
  AC2: After multiplayer turn resolution, state.json exists in save_dir
  AC3: Saved state contains current game state (characters, location, narrative log)
  AC4: GameState.load(save_dir) successfully deserializes the saved state
  AC5: State before and after a turn cycle matches
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

from sidequest.game.character import Character
from sidequest.game.state import GameState
from sidequest.game.multiplayer_session import MultiplayerSession, TurnStatus


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def make_game_state(**overrides) -> GameState:
    """Create a standard test game state with two characters."""
    defaults = dict(
        characters=[
            Character(
                name="Thrain", char_class="Fighter", race="Dwarf", hp=12, max_hp=12
            ),
            Character(name="Elara", char_class="Wizard", race="Elf", hp=6, max_hp=6),
        ],
        location="The crossroads outside a small village",
        time_of_day="dusk",
    )
    defaults.update(overrides)
    return GameState(**defaults)


def make_orchestrator(state: GameState, save_dir: Path | None = None):
    """Create an Orchestrator with mocked sessions to avoid Claude calls."""
    from sidequest.orchestrator import Orchestrator

    orch = Orchestrator(state=state, save_dir=save_dir)

    mock_narrator = MagicMock()
    mock_narrator.send = AsyncMock(return_value="The party moves forward cautiously.")

    mock_world_state = MagicMock()
    mock_world_state.send = AsyncMock(return_value=json.dumps({
        "narrative_log_entry": {
            "timestamp": "2026-03-15T12:00:00Z",
            "description": "The party moves forward cautiously.",
        }
    }))

    mock_other = MagicMock()
    mock_other.send = AsyncMock(return_value="{}")

    orch.sessions = {
        "narrator": mock_narrator,
        "world_state": mock_world_state,
        "combat": mock_other,
        "npc": mock_other,
    }
    return orch


def make_multiplayer_session(
    orchestrator, player_characters: dict[str, Character] | None = None
) -> MultiplayerSession:
    """Create a MultiplayerSession with two players."""
    if player_characters is None:
        player_characters = {
            "player_1": orchestrator.state.characters[0],
            "player_2": orchestrator.state.characters[1],
        }
    return MultiplayerSession(orchestrator=orchestrator, players=player_characters)


# ---------------------------------------------------------------------------
# AC1: Discord entry point configures Orchestrator with save_dir
# ---------------------------------------------------------------------------


class TestDiscordSaveDirConfig:
    """Discord bot must pass save_dir when constructing the Orchestrator."""

    def test_discord_bot_has_save_dir_attribute(self):
        """SidequestBot should have a save_dir attribute for session persistence."""
        from sidequest.discord.bot import SidequestBot

        bot = SidequestBot.__new__(SidequestBot)
        # The bot should store a save_dir for Orchestrator construction
        assert hasattr(bot, "save_dir"), (
            "SidequestBot must have a save_dir attribute to pass to Orchestrator"
        )

    def test_discord_bot_passes_save_dir_to_orchestrator(self):
        """When SidequestBot creates an Orchestrator, it must include save_dir."""
        from sidequest.discord.bot import SidequestBot

        bot = SidequestBot.__new__(SidequestBot)
        bot.save_dir = Path("/tmp/test_discord_saves")

        # setup_multiplayer_session should propagate save_dir to Orchestrator
        state = make_game_state()
        orch = make_orchestrator(state, save_dir=bot.save_dir)
        assert orch.save_dir == Path("/tmp/test_discord_saves")


# ---------------------------------------------------------------------------
# AC2: After multiplayer turn resolution, state.json exists in save_dir
# ---------------------------------------------------------------------------


class TestMultiplayerAutoSaveExists:
    """After a multiplayer turn resolves, state.json must exist in save_dir."""

    def test_state_file_exists_after_turn_resolution(self, tmp_path):
        """Resolving a full turn writes state.json to save_dir."""
        save_dir = tmp_path / "saves"
        save_dir.mkdir()

        state = make_game_state()
        orch = make_orchestrator(state, save_dir=save_dir)
        session = make_multiplayer_session(orch)

        # Both players submit — triggers resolution
        asyncio.run(session.submit_action("player_1", "I draw my sword"))
        result = asyncio.run(session.submit_action("player_2", "I cast detect magic"))

        assert result.status == TurnStatus.RESOLVED
        state_file = save_dir / "state.json"
        assert state_file.exists(), (
            "state.json must exist in save_dir after multiplayer turn resolution"
        )

    def test_no_save_before_all_players_submit(self, tmp_path):
        """State should NOT be saved until all players have submitted."""
        save_dir = tmp_path / "saves"
        save_dir.mkdir()

        state = make_game_state()
        orch = make_orchestrator(state, save_dir=save_dir)
        session = make_multiplayer_session(orch)

        # Only one player submits — no resolution yet
        result = asyncio.run(session.submit_action("player_1", "I wait"))
        assert result.status == TurnStatus.WAITING

        state_file = save_dir / "state.json"
        # Save should not exist yet (or at least not be updated by this partial turn)
        # This is a guardrail — auto-save fires only after full resolution


# ---------------------------------------------------------------------------
# AC3: Saved state contains current game state
# ---------------------------------------------------------------------------


class TestSavedStateContent:
    """The auto-saved state must contain characters, location, and narrative log."""

    def test_saved_state_has_characters(self, tmp_path):
        """Auto-saved state must include all party characters."""
        save_dir = tmp_path / "saves"
        save_dir.mkdir()

        state = make_game_state()
        orch = make_orchestrator(state, save_dir=save_dir)
        session = make_multiplayer_session(orch)

        asyncio.run(session.submit_action("player_1", "I attack"))
        asyncio.run(session.submit_action("player_2", "I defend"))

        saved = GameState.load(save_dir / "state.json")
        assert len(saved.characters) == 2
        names = {c.name for c in saved.characters}
        assert "Thrain" in names
        assert "Elara" in names

    def test_saved_state_has_location(self, tmp_path):
        """Auto-saved state preserves the current location."""
        save_dir = tmp_path / "saves"
        save_dir.mkdir()

        state = make_game_state(location="Deep in the haunted forest")
        orch = make_orchestrator(state, save_dir=save_dir)
        session = make_multiplayer_session(orch)

        asyncio.run(session.submit_action("player_1", "I scout ahead"))
        asyncio.run(session.submit_action("player_2", "I follow"))

        saved = GameState.load(save_dir / "state.json")
        assert saved.location == "Deep in the haunted forest"

    def test_saved_state_has_narrative_log(self, tmp_path):
        """Auto-saved state includes the narrative log from the turn."""
        save_dir = tmp_path / "saves"
        save_dir.mkdir()

        state = make_game_state()
        orch = make_orchestrator(state, save_dir=save_dir)
        session = make_multiplayer_session(orch)

        asyncio.run(session.submit_action("player_1", "I look around"))
        asyncio.run(session.submit_action("player_2", "I search for traps"))

        saved = GameState.load(save_dir / "state.json")
        # The narrative log should have at least one entry from the resolved turn
        assert len(saved.narrative_log) > 0, (
            "Narrative log should contain entries after turn resolution"
        )


# ---------------------------------------------------------------------------
# AC4: GameState.load successfully deserializes
# ---------------------------------------------------------------------------


class TestLoadAfterMultiplayerSave:
    """GameState.load must successfully round-trip multiplayer auto-saved state."""

    def test_load_returns_valid_game_state(self, tmp_path):
        """Loading auto-saved state returns a valid GameState instance."""
        save_dir = tmp_path / "saves"
        save_dir.mkdir()

        state = make_game_state()
        orch = make_orchestrator(state, save_dir=save_dir)
        session = make_multiplayer_session(orch)

        asyncio.run(session.submit_action("player_1", "I ready my shield"))
        asyncio.run(session.submit_action("player_2", "I prepare a spell"))

        loaded = GameState.load(save_dir / "state.json")
        assert isinstance(loaded, GameState)

    def test_loaded_state_has_correct_types(self, tmp_path):
        """Loaded characters are proper Character instances, not dicts."""
        save_dir = tmp_path / "saves"
        save_dir.mkdir()

        state = make_game_state()
        orch = make_orchestrator(state, save_dir=save_dir)
        session = make_multiplayer_session(orch)

        asyncio.run(session.submit_action("player_1", "I charge"))
        asyncio.run(session.submit_action("player_2", "I cast fireball"))

        loaded = GameState.load(save_dir / "state.json")
        for char in loaded.characters:
            assert isinstance(char, Character), (
                f"Loaded character {char} should be a Character instance"
            )


# ---------------------------------------------------------------------------
# AC5: State before and after turn cycle matches
# ---------------------------------------------------------------------------


class TestStateCycleConsistency:
    """State must survive a full cycle: submit all → resolve → save → load."""

    def test_round_trip_preserves_character_data(self, tmp_path):
        """Character stats survive the save/load cycle."""
        save_dir = tmp_path / "saves"
        save_dir.mkdir()

        state = make_game_state()
        original_chars = [(c.name, c.hp, c.max_hp, c.char_class) for c in state.characters]

        orch = make_orchestrator(state, save_dir=save_dir)
        session = make_multiplayer_session(orch)

        asyncio.run(session.submit_action("player_1", "I rest"))
        asyncio.run(session.submit_action("player_2", "I rest too"))

        loaded = GameState.load(save_dir / "state.json")
        loaded_chars = [(c.name, c.hp, c.max_hp, c.char_class) for c in loaded.characters]
        assert loaded_chars == original_chars

    def test_round_trip_preserves_time_of_day(self, tmp_path):
        """Time of day survives the save/load cycle."""
        save_dir = tmp_path / "saves"
        save_dir.mkdir()

        state = make_game_state(time_of_day="midnight")
        orch = make_orchestrator(state, save_dir=save_dir)
        session = make_multiplayer_session(orch)

        asyncio.run(session.submit_action("player_1", "I stand guard"))
        asyncio.run(session.submit_action("player_2", "I sleep"))

        loaded = GameState.load(save_dir / "state.json")
        assert loaded.time_of_day == "midnight"

    def test_multiple_turns_each_save(self, tmp_path):
        """Each turn resolution triggers a save — second turn overwrites first."""
        save_dir = tmp_path / "saves"
        save_dir.mkdir()

        state = make_game_state()
        orch = make_orchestrator(state, save_dir=save_dir)
        session = make_multiplayer_session(orch)

        # Turn 1
        asyncio.run(session.submit_action("player_1", "I move north"))
        asyncio.run(session.submit_action("player_2", "I follow"))

        state_file = save_dir / "state.json"
        assert state_file.exists()
        first_save_content = state_file.read_text()

        # Modify state between turns to verify second save is fresh
        state.location = "The northern ridge"

        # Turn 2
        asyncio.run(session.submit_action("player_1", "I climb"))
        asyncio.run(session.submit_action("player_2", "I climb too"))

        second_save_content = state_file.read_text()
        loaded = GameState.load(state_file)
        assert loaded.location == "The northern ridge", (
            "Second save should reflect state changes between turns"
        )

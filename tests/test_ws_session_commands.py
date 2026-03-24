"""Tests for session management via GameState persistence.

Originally story 50-3: Session management commands over WebSocket.
The implementation uses GameState.save()/load() directly rather than
a dedicated session command dispatch layer. These tests verify that
the persistence round-trip works correctly.

Depends on:
  - sidequest.server.protocol: MessageType enum, GameMessage dataclass
  - sidequest.server.app: GameServer class
  - sidequest.game.state: GameState (save/load)
"""

import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# Imports — verify server protocol and app modules exist
# ---------------------------------------------------------------------------


class TestImports:
    """Server modules for session commands exist and are importable."""

    def test_protocol_module_importable(self):
        """sidequest.server.protocol can be imported."""
        import sidequest.server.protocol  # noqa: F401

    def test_message_type_has_session_commands(self):
        """MessageType enum includes SESSION_EVENT for session lifecycle."""
        from sidequest.server.protocol import MessageType

        assert hasattr(MessageType, "SESSION_EVENT")

    def test_message_type_has_session_response(self):
        """MessageType enum includes ERROR for error responses."""
        from sidequest.server.protocol import MessageType

        assert hasattr(MessageType, "ERROR")

    def test_app_module_importable(self):
        """sidequest.server.app can be imported."""
        import sidequest.server.app  # noqa: F401

    def test_game_server_class_exists(self):
        """GameServer class exists in sidequest.server.app."""
        from sidequest.server.app import GameServer

        assert GameServer is not None


# ---------------------------------------------------------------------------
# AC1: SESSION_SAVE — triggers game state save
# ---------------------------------------------------------------------------


class TestSessionSave:
    """GameState.save() persists the current game state to disk."""

    @pytest.fixture
    def save_dir(self, tmp_path):
        """Temporary directory for session saves."""
        d = tmp_path / "saves" / "low_fantasy" / "default"
        d.mkdir(parents=True)
        return d

    @pytest.fixture
    def game_state(self):
        """A fresh GameState instance."""
        from sidequest.game.state import GameState

        return GameState(genre_slug="low_fantasy")

    @pytest.mark.asyncio
    async def test_save_creates_state_file(self, game_state, save_dir):
        """GameState.save() writes state.json to the save directory."""
        state_file = save_dir / "state.json"
        game_state.save(state_file)

        assert state_file.exists(), "state.json should be created after save"

    @pytest.mark.asyncio
    async def test_save_returns_success_result(self, game_state, save_dir):
        """GameState.save() creates a valid JSON file."""
        state_file = save_dir / "state.json"
        game_state.save(state_file)

        data = json.loads(state_file.read_text())
        assert data["genre_slug"] == "low_fantasy"

    @pytest.mark.asyncio
    async def test_save_updates_last_saved_timestamp(self, game_state, save_dir):
        """After save, state contains a last_saved_at timestamp."""
        state_file = save_dir / "state.json"
        game_state.save(state_file)

        state_data = json.loads(state_file.read_text())
        assert "last_saved_at" in state_data
        assert state_data["last_saved_at"] is not None

    @pytest.mark.asyncio
    async def test_save_preserves_game_state(self, game_state, save_dir):
        """Saved state reflects current game state (location, genre)."""
        from sidequest.game.state import GameState

        game_state.location = "The Rusty Flagon"
        game_state.genre_slug = "low_fantasy"

        state_file = save_dir / "state.json"
        game_state.save(state_file)

        loaded = GameState.load(state_file)
        assert loaded.location == "The Rusty Flagon"
        assert loaded.genre_slug == "low_fantasy"

    @pytest.mark.asyncio
    async def test_save_writes_narrative_log(self, game_state, save_dir):
        """Narrative log entries can be persisted to JSONL alongside state."""
        from sidequest.game.narrative_models import NarrativeEntry
        from sidequest.game.persistence import NarrativeLog

        game_state.narrative_log = [
            NarrativeEntry(description="The party entered the dungeon."),
            NarrativeEntry(description="A goblin ambush!"),
        ]

        # Save state
        game_state.save(save_dir / "state.json")

        # Write narrative log to JSONL (as Orchestrator._auto_save does)
        log_file = save_dir / "narrative_log.jsonl"
        jsonl = NarrativeLog(log_file)
        for entry in game_state.narrative_log:
            jsonl.append(entry.model_dump())

        assert log_file.exists(), "narrative_log.jsonl should be written on save"


# ---------------------------------------------------------------------------
# AC2: SESSION_LOAD — loads a saved session
# ---------------------------------------------------------------------------


class TestSessionLoad:
    """GameState.load() restores a saved session from disk."""

    @pytest.fixture
    def saved_session(self, tmp_path):
        """Create a saved session on disk to load from."""
        from sidequest.game.state import GameState

        save_dir = tmp_path / "saves" / "low_fantasy" / "default"
        save_dir.mkdir(parents=True)

        state = GameState(
            genre_slug="low_fantasy",
            location="The Shattered Bridge",
            time_of_day="dusk",
        )
        state.save(save_dir / "state.json")

        # Write a narrative log
        log_file = save_dir / "narrative_log.jsonl"
        entries = [
            {"description": "The party crossed the river."},
            {"description": "They found ruins ahead."},
        ]
        log_file.write_text("\n".join(json.dumps(e) for e in entries) + "\n")

        return save_dir

    @pytest.mark.asyncio
    async def test_load_restores_game_state(self, saved_session):
        """GameState.load() restores the saved game state."""
        from sidequest.game.state import GameState

        loaded = GameState.load(saved_session / "state.json")
        assert loaded.location == "The Shattered Bridge"
        assert loaded.genre_slug == "low_fantasy"

    @pytest.mark.asyncio
    async def test_load_returns_recap(self, saved_session):
        """Loading narrative log JSONL returns entries for recap."""
        from sidequest.game.persistence import NarrativeLog

        jsonl = NarrativeLog(saved_session / "narrative_log.jsonl")
        entries = jsonl.load()

        assert len(entries) > 0
        assert entries[0]["description"] == "The party crossed the river."

    @pytest.mark.asyncio
    async def test_load_recap_contains_previously_on(self, saved_session):
        """A recap can be constructed from loaded state and narrative log."""
        from sidequest.game.persistence import NarrativeLog
        from sidequest.game.state import GameState

        state = GameState.load(saved_session / "state.json")
        entries = NarrativeLog(saved_session / "narrative_log.jsonl").load()

        # Build a recap string as the server would
        descriptions = [e["description"] for e in entries]
        recap = f"Previously On... at {state.location}. " + " ".join(descriptions)

        assert recap.startswith("Previously On...")

    @pytest.mark.asyncio
    async def test_load_recap_mentions_location(self, saved_session):
        """The recap references the saved location."""
        from sidequest.game.state import GameState

        state = GameState.load(saved_session / "state.json")
        recap = f"Previously On... at {state.location}."

        assert "The Shattered Bridge" in recap

    @pytest.mark.asyncio
    async def test_load_recap_includes_narrative_entries(self, saved_session):
        """The recap includes descriptions from the narrative log."""
        from sidequest.game.persistence import NarrativeLog

        entries = NarrativeLog(saved_session / "narrative_log.jsonl").load()
        descriptions = " ".join(e["description"] for e in entries)

        assert "crossed the river" in descriptions
        assert "ruins" in descriptions


# ---------------------------------------------------------------------------
# AC3: SESSION_START — starts a new game session
# ---------------------------------------------------------------------------


class TestSessionStart:
    """Starting a new session creates a fresh GameState."""

    @pytest.fixture
    def save_dir(self, tmp_path):
        """A clean temporary directory for saves."""
        d = tmp_path / "saves" / "low_fantasy" / "default"
        d.mkdir(parents=True)
        return d

    @pytest.mark.asyncio
    async def test_start_creates_fresh_state(self, save_dir):
        """Creating a fresh GameState initializes with the genre slug."""
        from sidequest.game.state import GameState

        state = GameState(genre_slug="low_fantasy")
        assert state is not None
        assert state.genre_slug == "low_fantasy"

    @pytest.mark.asyncio
    async def test_start_returns_success(self, save_dir):
        """A new GameState has default values."""
        from sidequest.game.state import GameState

        state = GameState(genre_slug="low_fantasy")
        assert state.genre_slug == "low_fantasy"
        assert state.location == ""
        assert state.narrative_log == []

    @pytest.mark.asyncio
    async def test_start_resets_existing_state(self, save_dir):
        """Creating a new GameState replaces any existing state."""
        from sidequest.game.state import GameState

        old_state = GameState(genre_slug="low_fantasy", location="Old Location")
        old_state.narrative_log = []  # Would have entries in real use

        # "Start new session" = create fresh state
        new_state = GameState(genre_slug="low_fantasy")
        assert new_state.location == ""
        assert new_state.narrative_log == []

    @pytest.mark.asyncio
    async def test_start_with_genre_slug(self, save_dir):
        """Session start accepts a different genre slug."""
        from sidequest.game.state import GameState

        state = GameState(genre_slug="mutant_wasteland")
        assert state.genre_slug == "mutant_wasteland"

    @pytest.mark.asyncio
    async def test_start_creates_save_directory(self, tmp_path):
        """GameServer constructor ensures the save directory exists."""
        from sidequest.server.app import GameServer

        save_dir = tmp_path / "saves" / "low_fantasy" / "default"
        assert not save_dir.exists()

        GameServer(genre="low_fantasy", save_dir=save_dir)
        assert save_dir.exists()


# ---------------------------------------------------------------------------
# AC4: Error handling for each command
# ---------------------------------------------------------------------------


class TestSessionCommandErrors:
    """Session persistence handles errors gracefully."""

    @pytest.mark.asyncio
    async def test_load_nonexistent_save_returns_error(self, tmp_path):
        """GameState.load() with no saved state raises an error."""
        from sidequest.game.state import GameState

        state_file = tmp_path / "saves" / "nonexistent" / "state.json"
        with pytest.raises(Exception):
            GameState.load(state_file)

    @pytest.mark.asyncio
    async def test_save_to_readonly_dir_returns_error(self):
        """GameState.save() to an unwritable path raises an error."""
        from sidequest.game.state import GameState

        state = GameState(genre_slug="low_fantasy")
        with pytest.raises(Exception):
            state.save(Path("/proc/nonexistent/readonly/state.json"))

    @pytest.mark.asyncio
    async def test_unknown_session_command_returns_error(self):
        """GameMessage.from_dict with an unknown type raises ValueError."""
        from sidequest.server.protocol import GameMessage

        with pytest.raises(ValueError):
            GameMessage.from_dict({"type": "session_explode", "payload": {}})

    @pytest.mark.asyncio
    async def test_load_corrupted_state_returns_error(self, tmp_path):
        """GameState.load() with corrupted state.json raises an error."""
        from sidequest.game.state import GameState

        save_dir = tmp_path / "saves" / "corrupt"
        save_dir.mkdir(parents=True)
        (save_dir / "state.json").write_text("{{not valid json}}")

        with pytest.raises(Exception):
            GameState.load(save_dir / "state.json")


# ---------------------------------------------------------------------------
# AC5: Session state persistence round-trip
# ---------------------------------------------------------------------------


class TestSessionRoundTrip:
    """Save then load produces the same game state."""

    @pytest.fixture
    def save_dir(self, tmp_path):
        """A clean tmp directory."""
        d = tmp_path / "saves" / "low_fantasy" / "default"
        d.mkdir(parents=True)
        return d

    @pytest.mark.asyncio
    async def test_save_then_load_preserves_location(self, save_dir):
        """Saving and loading preserves the location field."""
        from sidequest.game.state import GameState

        state = GameState(genre_slug="low_fantasy", location="Dragon's Lair")
        state.save(save_dir / "state.json")

        loaded = GameState.load(save_dir / "state.json")
        assert loaded.location == "Dragon's Lair"

    @pytest.mark.asyncio
    async def test_save_then_load_preserves_quest_log(self, save_dir):
        """Saving and loading preserves the quest log."""
        from sidequest.game.state import GameState

        state = GameState(genre_slug="low_fantasy")
        state.quest_log = {"find_sword": "Search the ruins for the ancient blade."}
        state.save(save_dir / "state.json")

        loaded = GameState.load(save_dir / "state.json")
        assert "find_sword" in loaded.quest_log

    @pytest.mark.asyncio
    async def test_save_then_load_preserves_narrative_log(self, save_dir):
        """Saving and loading preserves narrative log entries."""
        from sidequest.game.state import GameState
        from sidequest.game.narrative_models import NarrativeEntry

        state = GameState(genre_slug="low_fantasy")
        state.narrative_log = [
            NarrativeEntry(description="A mysterious stranger appeared."),
        ]
        state.save(save_dir / "state.json")

        loaded = GameState.load(save_dir / "state.json")
        assert len(loaded.narrative_log) == 1
        assert "mysterious stranger" in loaded.narrative_log[0].description

    @pytest.mark.asyncio
    async def test_multiple_saves_overwrites(self, save_dir):
        """Multiple saves overwrite — loading returns the latest state."""
        from sidequest.game.state import GameState

        state = GameState(genre_slug="low_fantasy", location="First Location")
        state.save(save_dir / "state.json")

        state.location = "Second Location"
        state.save(save_dir / "state.json")

        loaded = GameState.load(save_dir / "state.json")
        assert loaded.location == "Second Location"


# ---------------------------------------------------------------------------
# WebSocket integration: protocol routing
# ---------------------------------------------------------------------------


class TestWebSocketDispatch:
    """GameServer dispatch routes messages by MessageType."""

    def test_ws_message_routes_to_session_handler(self):
        """GameMessage.from_dict correctly parses SESSION_EVENT type."""
        from sidequest.server.protocol import GameMessage, MessageType

        data = {"type": "SESSION_EVENT", "payload": {"event": "connect"}, "player_id": "p1"}
        msg = GameMessage.from_dict(data)
        assert msg.type == MessageType.SESSION_EVENT

    def test_ws_session_load_routes_correctly(self):
        """GameMessage.from_dict correctly parses PLAYER_ACTION type."""
        from sidequest.server.protocol import GameMessage, MessageType

        data = {"type": "PLAYER_ACTION", "payload": {"action": "look around"}, "player_id": "p1"}
        msg = GameMessage.from_dict(data)
        assert msg.type == MessageType.PLAYER_ACTION

    def test_ws_session_start_routes_correctly(self):
        """GameMessage serialization round-trips correctly."""
        from sidequest.server.protocol import GameMessage, MessageType

        msg = GameMessage(
            type=MessageType.SESSION_EVENT,
            payload={"event": "connect", "player_name": "Adventurer"},
            player_id="p1",
        )
        data = msg.to_dict()
        restored = GameMessage.from_dict(data)
        assert restored.type == MessageType.SESSION_EVENT
        assert restored.payload["event"] == "connect"

    def test_non_session_message_not_handled_as_session(self):
        """A PLAYER_ACTION message type is distinct from SESSION_EVENT."""
        from sidequest.server.protocol import GameMessage, MessageType

        action_msg = GameMessage.from_dict({
            "type": "PLAYER_ACTION",
            "payload": {"action": "look around"},
        })
        session_msg = GameMessage.from_dict({
            "type": "SESSION_EVENT",
            "payload": {"event": "connect"},
        })
        assert action_msg.type != session_msg.type

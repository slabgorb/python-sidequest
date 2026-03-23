"""Tests for session management commands over WebSocket.

Story 50-3: Session management commands (save/load/start) over WebSocket
TDD RED — all tests should fail until implementation exists.

Depends on:
  - 50-1: MessageType enum, GameMessage dataclass (sidequest.server.protocol)
  - 50-2: GameServer wrapping MultiplayerSession (sidequest.server.app)

Acceptance criteria (from PRD FR3-FR6):
  AC1: SESSION_SAVE — host saves game state via command
  AC2: SESSION_LOAD — host loads a saved session; server sends recap
  AC3: SESSION_START — host starts a new game session
  AC4: Error handling for each command
  AC5: Session state persistence round-trip (save then load)
"""

import asyncio
import json
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_game_message(msg_type: str, payload: dict | None = None, **kwargs) -> dict:
    """Build a GameMessage-shaped dict for sending to the server."""
    msg = {"type": msg_type, "payload": payload or {}}
    msg.update(kwargs)
    return msg


# ---------------------------------------------------------------------------
# Imports — verify server protocol and app modules exist
# ---------------------------------------------------------------------------


class TestImports:
    """Server modules for session commands exist and are importable."""

    def test_protocol_module_importable(self):
        """sidequest.server.protocol can be imported."""
        import sidequest.server.protocol  # noqa: F401

    def test_message_type_has_session_commands(self):
        """MessageType enum includes SESSION_SAVE, SESSION_LOAD, SESSION_START."""
        from sidequest.server.protocol import MessageType

        assert hasattr(MessageType, "SESSION_SAVE")
        assert hasattr(MessageType, "SESSION_LOAD")
        assert hasattr(MessageType, "SESSION_START")

    def test_message_type_has_session_response(self):
        """MessageType enum includes a SESSION_RESULT response type."""
        from sidequest.server.protocol import MessageType

        assert hasattr(MessageType, "SESSION_RESULT")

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
    """SESSION_SAVE command persists the current game state to disk."""

    @pytest.fixture
    def save_dir(self, tmp_path):
        """Temporary directory for session saves."""
        return tmp_path / "saves" / "low_fantasy" / "default"

    @pytest.fixture
    def game_server(self, save_dir):
        """A GameServer instance with a tmp save directory."""
        from sidequest.server.app import GameServer

        server = GameServer(genre="low_fantasy", save_dir=save_dir)
        return server

    @pytest.mark.asyncio
    async def test_save_creates_state_file(self, game_server, save_dir):
        """SESSION_SAVE writes state.json to the save directory."""
        msg = _make_game_message("session_save")
        result = await game_server.handle_session_command(msg)

        state_file = save_dir / "state.json"
        assert state_file.exists(), "state.json should be created after save"

    @pytest.mark.asyncio
    async def test_save_returns_success_result(self, game_server):
        """SESSION_SAVE returns a SESSION_RESULT with success=True."""
        msg = _make_game_message("session_save")
        result = await game_server.handle_session_command(msg)

        assert result["type"] == "session_result"
        assert result["payload"]["success"] is True
        assert result["payload"]["command"] == "save"

    @pytest.mark.asyncio
    async def test_save_updates_last_saved_timestamp(self, game_server, save_dir):
        """After save, state contains a last_saved_at timestamp."""
        msg = _make_game_message("session_save")
        await game_server.handle_session_command(msg)

        state_file = save_dir / "state.json"
        state_data = json.loads(state_file.read_text())
        assert "last_saved_at" in state_data
        assert state_data["last_saved_at"] is not None

    @pytest.mark.asyncio
    async def test_save_preserves_game_state(self, game_server, save_dir):
        """Saved state reflects current game state (location, characters, etc.)."""
        from sidequest.game.state import GameState

        # Modify state before saving
        game_server.game_state.location = "The Rusty Flagon"
        game_server.game_state.genre_slug = "low_fantasy"

        msg = _make_game_message("session_save")
        await game_server.handle_session_command(msg)

        loaded = GameState.load(save_dir / "state.json")
        assert loaded.location == "The Rusty Flagon"
        assert loaded.genre_slug == "low_fantasy"

    @pytest.mark.asyncio
    async def test_save_writes_narrative_log(self, game_server, save_dir):
        """SESSION_SAVE also persists the narrative log."""
        game_server.game_state.narrative_log = [
            {"description": "The party entered the dungeon."},
            {"description": "A goblin ambush!"},
        ]

        msg = _make_game_message("session_save")
        await game_server.handle_session_command(msg)

        log_file = save_dir / "narrative_log.jsonl"
        assert log_file.exists(), "narrative_log.jsonl should be written on save"


# ---------------------------------------------------------------------------
# AC2: SESSION_LOAD — loads a saved session, delivers recap
# ---------------------------------------------------------------------------


class TestSessionLoad:
    """SESSION_LOAD command restores a saved session and sends a recap."""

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

    @pytest.fixture
    def game_server(self, saved_session):
        """A GameServer pointed at the saved session directory."""
        from sidequest.server.app import GameServer

        return GameServer(genre="low_fantasy", save_dir=saved_session)

    @pytest.mark.asyncio
    async def test_load_restores_game_state(self, game_server):
        """SESSION_LOAD restores the saved game state."""
        msg = _make_game_message("session_load")
        await game_server.handle_session_command(msg)

        assert game_server.game_state.location == "The Shattered Bridge"
        assert game_server.game_state.genre_slug == "low_fantasy"

    @pytest.mark.asyncio
    async def test_load_returns_recap(self, game_server):
        """SESSION_LOAD returns a SESSION_RESULT containing a recap string."""
        msg = _make_game_message("session_load")
        result = await game_server.handle_session_command(msg)

        assert result["type"] == "session_result"
        assert result["payload"]["success"] is True
        assert result["payload"]["command"] == "load"
        assert "recap" in result["payload"]
        assert len(result["payload"]["recap"]) > 0

    @pytest.mark.asyncio
    async def test_load_recap_contains_previously_on(self, game_server):
        """The recap starts with 'Previously On...' prefix."""
        msg = _make_game_message("session_load")
        result = await game_server.handle_session_command(msg)

        recap = result["payload"]["recap"]
        assert recap.startswith("Previously On...")

    @pytest.mark.asyncio
    async def test_load_recap_mentions_location(self, game_server):
        """The recap references the saved location."""
        msg = _make_game_message("session_load")
        result = await game_server.handle_session_command(msg)

        recap = result["payload"]["recap"]
        assert "The Shattered Bridge" in recap

    @pytest.mark.asyncio
    async def test_load_recap_includes_narrative_entries(self, game_server):
        """The recap includes descriptions from the narrative log."""
        msg = _make_game_message("session_load")
        result = await game_server.handle_session_command(msg)

        recap = result["payload"]["recap"]
        assert "crossed the river" in recap
        assert "ruins" in recap


# ---------------------------------------------------------------------------
# AC3: SESSION_START — starts a new game session
# ---------------------------------------------------------------------------


class TestSessionStart:
    """SESSION_START command initializes a fresh game session."""

    @pytest.fixture
    def game_server(self, tmp_path):
        """A GameServer with a clean tmp directory."""
        from sidequest.server.app import GameServer

        save_dir = tmp_path / "saves" / "low_fantasy" / "default"
        return GameServer(genre="low_fantasy", save_dir=save_dir)

    @pytest.mark.asyncio
    async def test_start_creates_fresh_state(self, game_server):
        """SESSION_START initializes a fresh GameState."""
        msg = _make_game_message("session_start", {"genre_slug": "low_fantasy"})
        await game_server.handle_session_command(msg)

        assert game_server.game_state is not None
        assert game_server.game_state.genre_slug == "low_fantasy"

    @pytest.mark.asyncio
    async def test_start_returns_success(self, game_server):
        """SESSION_START returns a SESSION_RESULT with success=True."""
        msg = _make_game_message("session_start", {"genre_slug": "low_fantasy"})
        result = await game_server.handle_session_command(msg)

        assert result["type"] == "session_result"
        assert result["payload"]["success"] is True
        assert result["payload"]["command"] == "start"

    @pytest.mark.asyncio
    async def test_start_resets_existing_state(self, game_server):
        """SESSION_START on a server with existing state replaces it."""
        # Set up existing state
        game_server.game_state.location = "Old Location"
        game_server.game_state.narrative_log = [{"description": "old event"}]

        msg = _make_game_message("session_start", {"genre_slug": "low_fantasy"})
        await game_server.handle_session_command(msg)

        assert game_server.game_state.location == ""
        assert game_server.game_state.narrative_log == []

    @pytest.mark.asyncio
    async def test_start_with_genre_slug(self, game_server):
        """SESSION_START accepts genre_slug in the payload."""
        msg = _make_game_message("session_start", {"genre_slug": "mutant_wasteland"})
        await game_server.handle_session_command(msg)

        assert game_server.game_state.genre_slug == "mutant_wasteland"

    @pytest.mark.asyncio
    async def test_start_creates_save_directory(self, game_server, tmp_path):
        """SESSION_START ensures the save directory exists."""
        msg = _make_game_message("session_start", {"genre_slug": "low_fantasy"})
        await game_server.handle_session_command(msg)

        save_dir = tmp_path / "saves" / "low_fantasy" / "default"
        assert save_dir.exists() or game_server.save_dir.exists()


# ---------------------------------------------------------------------------
# AC4: Error handling for each command
# ---------------------------------------------------------------------------


class TestSessionCommandErrors:
    """Session commands handle errors gracefully."""

    @pytest.fixture
    def game_server(self, tmp_path):
        """A GameServer with a tmp directory."""
        from sidequest.server.app import GameServer

        save_dir = tmp_path / "saves" / "low_fantasy" / "default"
        return GameServer(genre="low_fantasy", save_dir=save_dir)

    @pytest.mark.asyncio
    async def test_load_nonexistent_save_returns_error(self, tmp_path):
        """SESSION_LOAD with no saved state returns an error result."""
        from sidequest.server.app import GameServer

        save_dir = tmp_path / "saves" / "nonexistent"
        server = GameServer(genre="low_fantasy", save_dir=save_dir)

        msg = _make_game_message("session_load")
        result = await server.handle_session_command(msg)

        assert result["type"] == "session_result"
        assert result["payload"]["success"] is False
        assert "error" in result["payload"]

    @pytest.mark.asyncio
    async def test_save_to_readonly_dir_returns_error(self, game_server):
        """SESSION_SAVE to an unwritable path returns an error result."""
        # Point at a path that can't be created
        game_server.save_dir = Path("/proc/nonexistent/readonly")

        msg = _make_game_message("session_save")
        result = await game_server.handle_session_command(msg)

        assert result["type"] == "session_result"
        assert result["payload"]["success"] is False
        assert "error" in result["payload"]

    @pytest.mark.asyncio
    async def test_unknown_session_command_returns_error(self, game_server):
        """An unrecognized session command type returns an error."""
        msg = _make_game_message("session_explode")
        result = await game_server.handle_session_command(msg)

        assert result["type"] == "session_result"
        assert result["payload"]["success"] is False

    @pytest.mark.asyncio
    async def test_load_corrupted_state_returns_error(self, tmp_path):
        """SESSION_LOAD with corrupted state.json returns an error."""
        from sidequest.server.app import GameServer

        save_dir = tmp_path / "saves" / "corrupt"
        save_dir.mkdir(parents=True)
        (save_dir / "state.json").write_text("{{not valid json}}")

        server = GameServer(genre="low_fantasy", save_dir=save_dir)

        msg = _make_game_message("session_load")
        result = await server.handle_session_command(msg)

        assert result["type"] == "session_result"
        assert result["payload"]["success"] is False
        assert "error" in result["payload"]


# ---------------------------------------------------------------------------
# AC5: Session state persistence round-trip
# ---------------------------------------------------------------------------


class TestSessionRoundTrip:
    """Save then load produces the same game state."""

    @pytest.fixture
    def game_server(self, tmp_path):
        """A GameServer with a clean tmp directory."""
        from sidequest.server.app import GameServer

        save_dir = tmp_path / "saves" / "low_fantasy" / "default"
        return GameServer(genre="low_fantasy", save_dir=save_dir)

    @pytest.mark.asyncio
    async def test_save_then_load_preserves_location(self, game_server):
        """Saving and loading preserves the location field."""
        game_server.game_state.location = "Dragon's Lair"
        game_server.game_state.genre_slug = "low_fantasy"

        save_msg = _make_game_message("session_save")
        await game_server.handle_session_command(save_msg)

        # Reset in-memory state
        game_server.game_state.location = ""

        load_msg = _make_game_message("session_load")
        await game_server.handle_session_command(load_msg)

        assert game_server.game_state.location == "Dragon's Lair"

    @pytest.mark.asyncio
    async def test_save_then_load_preserves_quest_log(self, game_server):
        """Saving and loading preserves the quest log."""
        game_server.game_state.quest_log = {
            "find_sword": "Search the ruins for the ancient blade.",
        }

        save_msg = _make_game_message("session_save")
        await game_server.handle_session_command(save_msg)

        game_server.game_state.quest_log = {}

        load_msg = _make_game_message("session_load")
        await game_server.handle_session_command(load_msg)

        assert "find_sword" in game_server.game_state.quest_log

    @pytest.mark.asyncio
    async def test_save_then_load_preserves_narrative_log(self, game_server):
        """Saving and loading preserves narrative log entries."""
        game_server.game_state.narrative_log = [
            {"description": "A mysterious stranger appeared."},
        ]

        save_msg = _make_game_message("session_save")
        await game_server.handle_session_command(save_msg)

        game_server.game_state.narrative_log = []

        load_msg = _make_game_message("session_load")
        await game_server.handle_session_command(load_msg)

        assert len(game_server.game_state.narrative_log) == 1
        assert "mysterious stranger" in game_server.game_state.narrative_log[0].description

    @pytest.mark.asyncio
    async def test_multiple_saves_overwrites(self, game_server, tmp_path):
        """Multiple saves overwrite — loading returns the latest state."""
        game_server.game_state.location = "First Location"
        await game_server.handle_session_command(_make_game_message("session_save"))

        game_server.game_state.location = "Second Location"
        await game_server.handle_session_command(_make_game_message("session_save"))

        game_server.game_state.location = ""
        await game_server.handle_session_command(_make_game_message("session_load"))

        assert game_server.game_state.location == "Second Location"


# ---------------------------------------------------------------------------
# WebSocket integration: commands dispatched from WS messages
# ---------------------------------------------------------------------------


class TestWebSocketDispatch:
    """Session commands are correctly dispatched from WebSocket messages."""

    @pytest.fixture
    def game_server(self, tmp_path):
        """A GameServer with a tmp directory."""
        from sidequest.server.app import GameServer

        save_dir = tmp_path / "saves" / "low_fantasy" / "default"
        return GameServer(genre="low_fantasy", save_dir=save_dir)

    @pytest.mark.asyncio
    async def test_ws_message_routes_to_session_handler(self, game_server):
        """A WebSocket message with type=session_save routes to handle_session_command."""
        msg_data = json.dumps(_make_game_message("session_save"))

        result = await game_server.handle_message(msg_data)

        assert result is not None
        assert result["type"] == "session_result"
        assert result["payload"]["command"] == "save"

    @pytest.mark.asyncio
    async def test_ws_session_load_routes_correctly(self, game_server, tmp_path):
        """A session_load WS message is handled via handle_message."""
        from sidequest.game.state import GameState

        save_dir = game_server.save_dir
        save_dir.mkdir(parents=True, exist_ok=True)
        state = GameState(genre_slug="low_fantasy", location="Tavern")
        state.save(save_dir / "state.json")
        log_file = save_dir / "narrative_log.jsonl"
        log_file.write_text(json.dumps({"description": "Arrived."}) + "\n")

        msg_data = json.dumps(_make_game_message("session_load"))
        result = await game_server.handle_message(msg_data)

        assert result["payload"]["command"] == "load"
        assert result["payload"]["success"] is True

    @pytest.mark.asyncio
    async def test_ws_session_start_routes_correctly(self, game_server):
        """A session_start WS message is handled via handle_message."""
        msg_data = json.dumps(
            _make_game_message("session_start", {"genre_slug": "low_fantasy"})
        )
        result = await game_server.handle_message(msg_data)

        assert result["payload"]["command"] == "start"
        assert result["payload"]["success"] is True

    @pytest.mark.asyncio
    async def test_non_session_message_not_handled_as_session(self, game_server):
        """A non-session message type (e.g. player_action) is not treated as a session command."""
        msg_data = json.dumps(_make_game_message("player_action", {"action": "look around"}))
        result = await game_server.handle_message(msg_data)

        # Should either return None or a non-session_result response
        if result is not None:
            assert result.get("type") != "session_result" or result["payload"].get("command") not in ("save", "load", "start")

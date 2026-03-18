"""Tests for session persistence wiring — auto-save, startup flow, agent sessions.

Story 7-2: Session persistence — auto-save after turns, SessionPicker on startup
RED phase — tests for ACs not covered by existing session_persistence/resume tests.

These tests cover:
  AC1: GameState is saved to disk after each orchestrator turn
  AC2: On app startup, SessionPickerScreen appears if saves exist
  AC3: Loading a saved session restores GameState and agent session UUIDs
  AC4: New game from session picker flows into character creation
  AC5: Save file includes all GameState fields including agent_sessions
  AC6: Corrupt or missing save files are handled gracefully (no crash)
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

from sidequest.game.character import Character
from sidequest.game.state import GameState


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def make_game_state(**overrides) -> GameState:
    """Create a standard test game state."""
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


def create_save(
    saves_dir: Path, name: str = "save_001", state: GameState | None = None
) -> Path:
    """Create a valid save directory with state.json and metadata.json."""
    state = state or make_game_state()
    slot = saves_dir / name
    slot.mkdir(parents=True, exist_ok=True)
    state.save(slot / "state.json")
    metadata = {
        "timestamp": "2026-03-16T12:00:00",
        "character_names": [c.name for c in state.characters],
        "location": state.location,
        "save_name": name,
    }
    (slot / "metadata.json").write_text(json.dumps(metadata))
    return slot


# ---------------------------------------------------------------------------
# AC1: Auto-save after each orchestrator turn
# ---------------------------------------------------------------------------


class TestAutoSaveAfterTurn:
    """GameState must be saved to disk after each orchestrator turn."""

    def test_orchestrator_has_save_dir(self):
        """Orchestrator should accept a save_dir parameter."""
        from sidequest.orchestrator import Orchestrator

        state = make_game_state()
        orch = Orchestrator(state=state, save_dir=Path("/tmp/test_saves"))
        assert orch.save_dir == Path("/tmp/test_saves")

    def test_orchestrator_auto_saves_after_turn(self, tmp_path):
        """After handle_player_input, state is saved to save_dir."""
        from sidequest.orchestrator import Orchestrator

        save_dir = tmp_path / "saves" / "current"
        save_dir.mkdir(parents=True)

        state = make_game_state()
        orch = Orchestrator(state=state, save_dir=save_dir)

        # Mock the session to avoid actual claude calls
        mock_session = MagicMock()
        mock_session.send = AsyncMock(return_value="You see a dark cave.")
        orch.sessions = {"narrator": mock_session, "world_state": mock_session}

        asyncio.run(orch.handle_player_input("look around"))

        state_file = save_dir / "state.json"
        assert state_file.exists(), "State should be auto-saved after each turn"

    def test_auto_save_contains_current_state(self, tmp_path):
        """Auto-saved state reflects changes from the turn."""
        from sidequest.orchestrator import Orchestrator

        save_dir = tmp_path / "saves" / "current"
        save_dir.mkdir(parents=True)

        state = make_game_state()
        orch = Orchestrator(state=state, save_dir=save_dir)

        # Mock sessions
        mock_session = MagicMock()
        mock_session.send = AsyncMock(return_value="{}")
        orch.sessions = {"narrator": mock_session, "world_state": mock_session}

        # Simulate a state change
        state.location = "Inside the dark cave"
        asyncio.run(orch.handle_player_input("enter the cave"))

        saved = GameState.load(save_dir / "state.json")
        assert saved.location == "Inside the dark cave"


# ---------------------------------------------------------------------------
# AC2: SessionPickerScreen on startup if saves exist
# ---------------------------------------------------------------------------


class TestStartupSessionPicker:
    """SessionPickerScreen should appear on startup if saves exist."""

    def test_app_has_saves_dir_attribute(self):
        """SidequestApp should have a saves_dir for session management."""
        from sidequest.ui.app import SidequestApp

        app = SidequestApp(game_state=make_game_state())
        assert hasattr(app, "saves_dir"), "App must have a saves_dir attribute"

    def test_app_saves_dir_default(self):
        """Default saves_dir should be ~/.sidequest/saves or similar."""
        from sidequest.ui.app import SidequestApp

        app = SidequestApp(game_state=make_game_state())
        assert app.saves_dir is not None
        assert "sidequest" in str(app.saves_dir).lower()


# ---------------------------------------------------------------------------
# AC3: Loading restores GameState and agent session UUIDs
# ---------------------------------------------------------------------------


class TestAgentSessionRestore:
    """Loading a saved session must restore agent session UUIDs."""

    def test_game_state_has_agent_sessions_field(self):
        """GameState must have an agent_sessions dict field."""
        state = GameState()
        assert hasattr(state, "agent_sessions"), "GameState needs agent_sessions field"
        assert isinstance(state.agent_sessions, dict)

    def test_agent_sessions_default_empty(self):
        """agent_sessions defaults to empty dict for new games."""
        state = GameState()
        assert state.agent_sessions == {}

    def test_agent_sessions_round_trip(self, tmp_path):
        """agent_sessions persist through save/load."""
        state = make_game_state()
        state.agent_sessions = {
            "narrator": "uuid-narrator-123",
            "combat": "uuid-combat-456",
            "npc": "uuid-npc-789",
            "world_state": "uuid-ws-abc",
        }
        save_path = tmp_path / "state.json"
        state.save(save_path)

        restored = GameState.load(save_path)
        assert restored.agent_sessions == {
            "narrator": "uuid-narrator-123",
            "combat": "uuid-combat-456",
            "npc": "uuid-npc-789",
            "world_state": "uuid-ws-abc",
        }

    def test_agent_sessions_in_json(self, tmp_path):
        """agent_sessions appears in the serialized JSON."""
        state = make_game_state()
        state.agent_sessions = {"narrator": "test-uuid"}
        save_path = tmp_path / "state.json"
        state.save(save_path)

        data = json.loads(save_path.read_text())
        assert "agent_sessions" in data
        assert data["agent_sessions"]["narrator"] == "test-uuid"


# ---------------------------------------------------------------------------
# AC4: New game from session picker flows into character creation
# ---------------------------------------------------------------------------


class TestNewGameFromPicker:
    """New game option from SessionPicker must trigger character creation."""

    def test_new_session_requested_message_exists(self):
        """NewSessionRequested message class should exist."""
        from sidequest.ui.session_picker import NewSessionRequested

        msg = NewSessionRequested()
        assert msg is not None

    def test_session_loaded_message_has_game_state(self):
        """SessionLoaded message must carry the loaded GameState."""
        from sidequest.ui.session_picker import SessionLoaded

        state = make_game_state()
        msg = SessionLoaded(game_state=state)
        assert msg.game_state is state

    def test_app_handles_new_session_requested(self):
        """SidequestApp must have a handler for NewSessionRequested."""
        from sidequest.ui.app import SidequestApp

        app = SidequestApp(game_state=make_game_state())
        handler_name = "on_new_session_requested"
        assert hasattr(app, handler_name) or hasattr(
            app, "on_session_picker_screen_new_session_requested"
        ), "App must handle NewSessionRequested message from SessionPicker"

    def test_app_handles_session_loaded(self):
        """SidequestApp must have a handler for SessionLoaded."""
        from sidequest.ui.app import SidequestApp

        app = SidequestApp(game_state=make_game_state())
        handler_name = "on_session_loaded"
        assert hasattr(app, handler_name) or hasattr(
            app, "on_session_picker_screen_session_loaded"
        ), "App must handle SessionLoaded message from SessionPicker"


# ---------------------------------------------------------------------------
# AC5: Save file includes all GameState fields
# ---------------------------------------------------------------------------


class TestSaveCompleteness:
    """Save file must include all GameState fields including agent_sessions."""

    def test_save_includes_agent_sessions(self, tmp_path):
        """Saved state must contain agent_sessions."""
        state = make_game_state()
        state.agent_sessions = {"narrator": "uuid-1", "combat": "uuid-2"}
        save_path = tmp_path / "state.json"
        state.save(save_path)

        data = json.loads(save_path.read_text())
        assert "agent_sessions" in data

    def test_save_includes_combat_state(self, tmp_path):
        """Saved state must contain combat state."""
        state = make_game_state()
        state.combat.in_combat = True
        state.combat.round_number = 3
        save_path = tmp_path / "state.json"
        state.save(save_path)

        data = json.loads(save_path.read_text())
        assert data["combat"]["in_combat"] is True
        assert data["combat"]["round_number"] == 3

    def test_save_includes_narrative_log(self, tmp_path):
        """Saved state must contain narrative_log entries."""
        state = make_game_state()
        state.narrative_log = [{"timestamp": "T1", "description": "Event one"}]
        save_path = tmp_path / "state.json"
        state.save(save_path)

        data = json.loads(save_path.read_text())
        assert len(data["narrative_log"]) == 1

    def test_full_round_trip_with_agent_sessions(self, tmp_path):
        """Complete round-trip preserves all fields including agent_sessions."""
        state = make_game_state(
            location="The dungeon",
            quest_log={"find_key": "active"},
        )
        state.agent_sessions = {
            "narrator": "n-uuid",
            "combat": "c-uuid",
            "npc": "npc-uuid",
            "world_state": "ws-uuid",
        }
        state.narrative_log = [{"description": "Entered dungeon"}]
        state.combat.in_combat = True

        save_path = tmp_path / "state.json"
        state.save(save_path)
        restored = GameState.load(save_path)

        assert restored.location == "The dungeon"
        assert restored.quest_log == {"find_key": "active"}
        assert restored.agent_sessions == state.agent_sessions
        assert len(restored.narrative_log) == 1
        assert restored.combat.in_combat is True
        assert len(restored.characters) == 2


# ---------------------------------------------------------------------------
# AC6: Corrupt or missing save files handled gracefully
# ---------------------------------------------------------------------------


class TestGracefulErrorHandling:
    """Corrupt or missing saves must not crash the app."""

    def test_list_sessions_handles_no_saves_dir(self, tmp_path):
        """list_sessions returns empty list if saves_dir doesn't exist."""
        from sidequest.ui.session_picker import list_sessions

        nonexistent = tmp_path / "nonexistent"
        result = list_sessions(nonexistent)
        assert result == []

    def test_list_sessions_handles_empty_dir(self, tmp_path):
        """list_sessions returns empty list for empty saves directory."""
        from sidequest.ui.session_picker import list_sessions

        result = list_sessions(tmp_path)
        assert result == []

    def test_list_sessions_skips_corrupt_metadata(self, tmp_path):
        """Sessions with corrupt metadata.json are skipped, not crashing."""
        from sidequest.ui.session_picker import list_sessions

        # Create one valid save
        create_save(tmp_path, "good_save")

        # Create one corrupt save
        bad = tmp_path / "bad_save"
        bad.mkdir()
        (bad / "metadata.json").write_text("not json {{{")

        result = list_sessions(tmp_path)
        assert len(result) == 1
        assert result[0]["save_name"] == "good_save"

    def test_load_corrupt_state_raises(self, tmp_path):
        """Loading corrupt state.json raises, doesn't silently return bad data."""
        save_path = tmp_path / "state.json"
        save_path.write_text("corrupted {{{ not json")
        with pytest.raises(Exception):
            GameState.load(save_path)

    def test_list_sessions_skips_non_directories(self, tmp_path):
        """Files in saves_dir (not directories) are ignored."""
        from sidequest.ui.session_picker import list_sessions

        # Create a file that isn't a directory
        (tmp_path / "not_a_save.txt").write_text("just a file")
        create_save(tmp_path, "real_save")

        result = list_sessions(tmp_path)
        assert len(result) == 1
        assert result[0]["save_name"] == "real_save"

    def test_list_sessions_skips_dir_without_metadata(self, tmp_path):
        """Directories without metadata.json are skipped."""
        from sidequest.ui.session_picker import list_sessions

        # Directory with state.json but no metadata.json
        incomplete = tmp_path / "incomplete"
        incomplete.mkdir()
        (incomplete / "state.json").write_text("{}")

        create_save(tmp_path, "complete_save")

        result = list_sessions(tmp_path)
        assert len(result) == 1
        assert result[0]["save_name"] == "complete_save"

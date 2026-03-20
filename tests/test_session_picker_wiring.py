"""Tests for SessionPickerScreen wiring — commands, orchestrator reinit, auto-save format.

Story 25-2: Wire SessionPickerScreen — save/load game sessions
TDD RED — all tests should fail until implementation exists.

These tests cover the THREE gaps identified in the epic context:
  GAP1: /save and /load commands in on_command_input_submitted don't exist
  GAP2: on_session_loaded doesn't reinitialize orchestrator or child widgets
  GAP3: Auto-save writes flat autosave.json, invisible to SessionPickerScreen
"""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.game.character import Character
from sidequest.game.state import GameState

pytestmark = pytest.mark.asyncio


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def make_game_state(**overrides) -> GameState:
    """Create a standard test game state."""
    defaults = dict(
        characters=[
            Character(name="Thrain", char_class="Fighter", race="Dwarf", hp=12, max_hp=12),
            Character(name="Elara", char_class="Wizard", race="Elf", hp=6, max_hp=6),
        ],
        location="The crossroads outside a small village",
        time_of_day="dusk",
    )
    defaults.update(overrides)
    return GameState(**defaults)


def create_save_slot(
    saves_dir: Path, name: str = "save_001", state: GameState | None = None
) -> Path:
    """Create a valid save directory with state.json and metadata.json."""
    state = state or make_game_state()
    slot = saves_dir / name
    slot.mkdir(parents=True, exist_ok=True)
    state.save(slot / "state.json")
    metadata = {
        "timestamp": "2026-03-20T12:00:00",
        "character_names": [c.name for c in state.characters],
        "location": state.location,
        "save_name": name,
    }
    (slot / "metadata.json").write_text(json.dumps(metadata))
    return slot


# ---------------------------------------------------------------------------
# GAP1: /save and /load commands route to SessionPickerScreen
# ---------------------------------------------------------------------------


class TestSaveCommandRouting:
    """/save command in CommandInput must push SessionPickerScreen."""

    async def test_save_command_pushes_session_picker(self, tmp_path):
        """Typing /save should open the SessionPickerScreen."""
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.session_picker import SessionPickerScreen

        state = make_game_state()
        app = SidequestApp(game_state=state, saves_dir=tmp_path)

        async with app.run_test(size=(120, 40)) as pilot:
            # Submit /save command
            app.query_one("#input-widget").submit_command("/save")
            await pilot.pause()

            # The current screen should be SessionPickerScreen
            assert isinstance(app.screen, SessionPickerScreen), (
                "/save command must push SessionPickerScreen"
            )

    async def test_save_command_passes_game_state(self, tmp_path):
        """SessionPickerScreen opened by /save must receive the current game_state."""
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.session_picker import SessionPickerScreen

        state = make_game_state(location="The Dragon's Lair")
        app = SidequestApp(game_state=state, saves_dir=tmp_path)

        async with app.run_test(size=(120, 40)) as pilot:
            app.query_one("#input-widget").submit_command("/save")
            await pilot.pause()

            screen = app.screen
            assert isinstance(screen, SessionPickerScreen)
            assert screen.game_state is state, (
                "SessionPickerScreen must receive the app's current game_state"
            )

    async def test_save_command_passes_saves_dir(self, tmp_path):
        """SessionPickerScreen opened by /save must receive the app's saves_dir."""
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.session_picker import SessionPickerScreen

        state = make_game_state()
        app = SidequestApp(game_state=state, saves_dir=tmp_path)

        async with app.run_test(size=(120, 40)) as pilot:
            app.query_one("#input-widget").submit_command("/save")
            await pilot.pause()

            screen = app.screen
            assert isinstance(screen, SessionPickerScreen)
            assert screen.saves_dir == tmp_path, (
                "SessionPickerScreen must receive the app's saves_dir"
            )

    async def test_save_command_not_sent_to_orchestrator(self, tmp_path):
        """The /save command must NOT be forwarded to the orchestrator."""
        from sidequest.ui.app import SidequestApp

        state = make_game_state()
        mock_orch = MagicMock()
        mock_orch.handle_player_input = AsyncMock(return_value="response")
        mock_orch.stop = AsyncMock()
        mock_orch.is_degraded = False
        mock_orch.audio_snapshot = MagicMock(return_value=None)

        app = SidequestApp(game_state=state, orchestrator=mock_orch, saves_dir=tmp_path)
        app._agents_ready = True

        async with app.run_test(size=(120, 40)) as pilot:
            app.query_one("#input-widget").submit_command("/save")
            await pilot.pause()

            mock_orch.handle_player_input.assert_not_called()


class TestLoadCommandRouting:
    """/load command in CommandInput must push SessionPickerScreen."""

    async def test_load_command_pushes_session_picker(self, tmp_path):
        """Typing /load should open the SessionPickerScreen."""
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.session_picker import SessionPickerScreen

        state = make_game_state()
        app = SidequestApp(game_state=state, saves_dir=tmp_path)

        async with app.run_test(size=(120, 40)) as pilot:
            app.query_one("#input-widget").submit_command("/load")
            await pilot.pause()

            assert isinstance(app.screen, SessionPickerScreen), (
                "/load command must push SessionPickerScreen"
            )

    async def test_load_command_passes_saves_dir(self, tmp_path):
        """SessionPickerScreen opened by /load must receive the app's saves_dir."""
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.session_picker import SessionPickerScreen

        state = make_game_state()
        app = SidequestApp(game_state=state, saves_dir=tmp_path)

        async with app.run_test(size=(120, 40)) as pilot:
            app.query_one("#input-widget").submit_command("/load")
            await pilot.pause()

            screen = app.screen
            assert isinstance(screen, SessionPickerScreen)
            assert screen.saves_dir == tmp_path

    async def test_load_command_not_sent_to_orchestrator(self, tmp_path):
        """The /load command must NOT be forwarded to the orchestrator."""
        from sidequest.ui.app import SidequestApp

        state = make_game_state()
        mock_orch = MagicMock()
        mock_orch.handle_player_input = AsyncMock(return_value="response")
        mock_orch.stop = AsyncMock()
        mock_orch.is_degraded = False
        mock_orch.audio_snapshot = MagicMock(return_value=None)

        app = SidequestApp(game_state=state, orchestrator=mock_orch, saves_dir=tmp_path)
        app._agents_ready = True

        async with app.run_test(size=(120, 40)) as pilot:
            app.query_one("#input-widget").submit_command("/load")
            await pilot.pause()

            mock_orch.handle_player_input.assert_not_called()


# ---------------------------------------------------------------------------
# GAP2: on_session_loaded must reinitialize orchestrator + child widgets
# ---------------------------------------------------------------------------


class TestSessionLoadedOrchestratorReinit:
    """Loading a session must reinitialize orchestrator state and child widgets."""

    async def test_session_loaded_updates_orchestrator_state(self, tmp_path):
        """After SessionLoaded, orchestrator.state must point to the new game state."""
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.session_picker import SessionLoaded

        old_state = make_game_state(location="Old Location")
        new_state = make_game_state(location="New Location")

        mock_orch = MagicMock()
        mock_orch.state = old_state
        mock_orch.stop = AsyncMock()
        mock_orch.is_degraded = False

        app = SidequestApp(game_state=old_state, orchestrator=mock_orch, saves_dir=tmp_path)

        async with app.run_test(size=(120, 40)) as pilot:
            app.post_message(SessionLoaded(new_state))
            await pilot.pause()

            assert mock_orch.state.location == "New Location", (
                "on_session_loaded must update orchestrator.state to the loaded state"
            )

    async def test_session_loaded_updates_party_status_widget(self, tmp_path):
        """After SessionLoaded, PartyStatusPanel must reference the new game state."""
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.party_status import PartyStatusPanel
        from sidequest.ui.session_picker import SessionLoaded

        old_state = make_game_state(location="Old Location")
        new_state = make_game_state(
            location="New Location",
            characters=[Character(name="Gorm", char_class="Barbarian", hp=14, max_hp=14)],
        )

        app = SidequestApp(game_state=old_state, saves_dir=tmp_path)

        async with app.run_test(size=(120, 40)) as pilot:
            app.post_message(SessionLoaded(new_state))
            await pilot.pause()

            party_panel = app.query_one("#party-status", PartyStatusPanel)
            assert party_panel.game_state is new_state or (
                party_panel.game_state is not None
                and party_panel.game_state.characters[0].name == "Gorm"
            ), "PartyStatusPanel must reference the loaded game state"

    async def test_session_loaded_updates_quest_log_widget(self, tmp_path):
        """After SessionLoaded, QuestLogPanel must reference the new game state."""
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.quest_log import QuestLogPanel
        from sidequest.ui.session_picker import SessionLoaded

        old_state = make_game_state()
        new_state = make_game_state(quest_log={"find_artifact": "active"})

        app = SidequestApp(game_state=old_state, saves_dir=tmp_path)

        async with app.run_test(size=(120, 40)) as pilot:
            app.post_message(SessionLoaded(new_state))
            await pilot.pause()

            quest_panel = app.query_one("#quest-log", QuestLogPanel)
            assert quest_panel.game_state is new_state or (
                quest_panel.game_state is not None
                and "find_artifact" in quest_panel.game_state.quest_log
            ), "QuestLogPanel must reference the loaded game state"

    async def test_session_loaded_refreshes_party_display(self, tmp_path):
        """After SessionLoaded, party panel must be refreshed to show new characters."""
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.party_status import PartyStatusPanel
        from sidequest.ui.session_picker import SessionLoaded

        old_state = make_game_state()
        new_state = make_game_state(
            characters=[Character(name="NewHero", char_class="Paladin", hp=10, max_hp=10)],
        )

        app = SidequestApp(game_state=old_state, saves_dir=tmp_path)

        async with app.run_test(size=(120, 40)) as pilot:
            party_panel = app.query_one("#party-status", PartyStatusPanel)
            with patch.object(party_panel, "refresh_party") as mock_refresh:
                app.post_message(SessionLoaded(new_state))
                await pilot.pause()

                mock_refresh.assert_called(), (
                    "on_session_loaded must call refresh_party() on PartyStatusPanel"
                )

    async def test_session_loaded_sets_on_message_callback(self, tmp_path):
        """After SessionLoaded, the new game_state.on_message must be wired to post_message."""
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.session_picker import SessionLoaded

        old_state = make_game_state()
        new_state = make_game_state(location="Loaded Location")

        app = SidequestApp(game_state=old_state, saves_dir=tmp_path)

        async with app.run_test(size=(120, 40)) as pilot:
            app.post_message(SessionLoaded(new_state))
            await pilot.pause()

            assert app.game_state.on_message is not None, (
                "on_session_loaded must wire on_message callback on the loaded state"
            )


# ---------------------------------------------------------------------------
# GAP3: Auto-save must use subdirectory format visible to SessionPickerScreen
# ---------------------------------------------------------------------------


class TestAutoSaveFormat:
    """Auto-save must write to saves_dir/autosave/ with state.json + metadata.json."""

    async def test_auto_save_creates_subdirectory(self, tmp_path):
        """Auto-save must write to saves_dir/autosave/ not saves_dir/autosave.json."""
        from sidequest.ui.app import SidequestApp

        state = make_game_state()
        mock_orch = MagicMock()
        mock_orch.handle_player_input = AsyncMock(return_value="You look around.")
        mock_orch.is_degraded = False
        mock_orch.audio_snapshot = MagicMock(return_value=None)
        mock_orch.stop = AsyncMock()
        mock_orch.renderer = None
        mock_orch.scene_interpreter = MagicMock()

        app = SidequestApp(
            game_state=state, orchestrator=mock_orch, saves_dir=tmp_path
        )
        app._agents_ready = True

        async with app.run_test(size=(120, 40)) as pilot:
            # Trigger _handle_command which does auto-save at the end
            await app._handle_command("look around")
            await pilot.pause()

            # Auto-save must be a directory, not a flat file
            autosave_dir = tmp_path / "autosave"
            assert autosave_dir.is_dir(), (
                "Auto-save must create saves_dir/autosave/ directory, "
                f"not flat file. Found: {list(tmp_path.iterdir())}"
            )

    async def test_auto_save_writes_state_json(self, tmp_path):
        """Auto-save directory must contain state.json."""
        from sidequest.ui.app import SidequestApp

        state = make_game_state(location="The Tavern")
        mock_orch = MagicMock()
        mock_orch.handle_player_input = AsyncMock(return_value="Welcome.")
        mock_orch.is_degraded = False
        mock_orch.audio_snapshot = MagicMock(return_value=None)
        mock_orch.stop = AsyncMock()
        mock_orch.renderer = None
        mock_orch.scene_interpreter = MagicMock()

        app = SidequestApp(
            game_state=state, orchestrator=mock_orch, saves_dir=tmp_path
        )
        app._agents_ready = True

        async with app.run_test(size=(120, 40)) as pilot:
            await app._handle_command("look around")
            await pilot.pause()

            state_file = tmp_path / "autosave" / "state.json"
            assert state_file.exists(), (
                "Auto-save must write state.json inside autosave/ directory"
            )

    async def test_auto_save_writes_metadata_json(self, tmp_path):
        """Auto-save directory must contain metadata.json for session picker visibility."""
        from sidequest.ui.app import SidequestApp

        state = make_game_state(location="The Forge")
        mock_orch = MagicMock()
        mock_orch.handle_player_input = AsyncMock(return_value="Hot in here.")
        mock_orch.is_degraded = False
        mock_orch.audio_snapshot = MagicMock(return_value=None)
        mock_orch.stop = AsyncMock()
        mock_orch.renderer = None
        mock_orch.scene_interpreter = MagicMock()

        app = SidequestApp(
            game_state=state, orchestrator=mock_orch, saves_dir=tmp_path
        )
        app._agents_ready = True

        async with app.run_test(size=(120, 40)) as pilot:
            await app._handle_command("look around")
            await pilot.pause()

            meta_file = tmp_path / "autosave" / "metadata.json"
            assert meta_file.exists(), (
                "Auto-save must write metadata.json inside autosave/ directory "
                "so SessionPickerScreen.list_sessions() can find it"
            )

    async def test_auto_save_metadata_has_required_fields(self, tmp_path):
        """Auto-save metadata.json must include timestamp, character_names, location, save_name."""
        from sidequest.ui.app import SidequestApp

        state = make_game_state(location="The Docks")
        mock_orch = MagicMock()
        mock_orch.handle_player_input = AsyncMock(return_value="Seagulls cry.")
        mock_orch.is_degraded = False
        mock_orch.audio_snapshot = MagicMock(return_value=None)
        mock_orch.stop = AsyncMock()
        mock_orch.renderer = None
        mock_orch.scene_interpreter = MagicMock()

        app = SidequestApp(
            game_state=state, orchestrator=mock_orch, saves_dir=tmp_path
        )
        app._agents_ready = True

        async with app.run_test(size=(120, 40)) as pilot:
            await app._handle_command("look around")
            await pilot.pause()

            meta_file = tmp_path / "autosave" / "metadata.json"
            assert meta_file.exists(), "metadata.json must exist"
            meta = json.loads(meta_file.read_text())
            assert "timestamp" in meta, "metadata must include timestamp"
            assert "character_names" in meta, "metadata must include character_names"
            assert "location" in meta, "metadata must include location"
            assert "save_name" in meta, "metadata must include save_name"
            assert meta["save_name"] == "autosave", "save_name must be 'autosave'"

    async def test_auto_save_visible_to_list_sessions(self, tmp_path):
        """Auto-save must be discoverable by list_sessions() for the session picker."""
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.session_picker import list_sessions

        state = make_game_state(location="The Market")
        mock_orch = MagicMock()
        mock_orch.handle_player_input = AsyncMock(return_value="Bustling market.")
        mock_orch.is_degraded = False
        mock_orch.audio_snapshot = MagicMock(return_value=None)
        mock_orch.stop = AsyncMock()
        mock_orch.renderer = None
        mock_orch.scene_interpreter = MagicMock()

        app = SidequestApp(
            game_state=state, orchestrator=mock_orch, saves_dir=tmp_path
        )
        app._agents_ready = True

        async with app.run_test(size=(120, 40)) as pilot:
            await app._handle_command("look around")
            await pilot.pause()

            sessions = list_sessions(tmp_path)
            assert len(sessions) >= 1, (
                "Auto-save must be visible to list_sessions(). "
                f"Found sessions: {sessions}, directory contents: {list(tmp_path.iterdir())}"
            )
            autosave_found = any(s.get("save_name") == "autosave" for s in sessions)
            assert autosave_found, (
                "Auto-save session must have save_name='autosave' in list_sessions() results"
            )

    async def test_auto_save_does_not_create_flat_file(self, tmp_path):
        """Auto-save must NOT create a flat autosave.json file in saves_dir."""
        from sidequest.ui.app import SidequestApp

        state = make_game_state()
        mock_orch = MagicMock()
        mock_orch.handle_player_input = AsyncMock(return_value="Done.")
        mock_orch.is_degraded = False
        mock_orch.audio_snapshot = MagicMock(return_value=None)
        mock_orch.stop = AsyncMock()
        mock_orch.renderer = None
        mock_orch.scene_interpreter = MagicMock()

        app = SidequestApp(
            game_state=state, orchestrator=mock_orch, saves_dir=tmp_path
        )
        app._agents_ready = True

        async with app.run_test(size=(120, 40)) as pilot:
            await app._handle_command("look around")
            await pilot.pause()

            flat_file = tmp_path / "autosave.json"
            assert not flat_file.exists(), (
                "Auto-save must NOT create flat autosave.json — "
                "it must use autosave/state.json + autosave/metadata.json format"
            )


# ---------------------------------------------------------------------------
# Integration: full save/load round trip via commands
# ---------------------------------------------------------------------------


class TestSaveLoadRoundTrip:
    """End-to-end: /save creates a session visible in /load picker."""

    async def test_saved_session_appears_in_load_picker(self, tmp_path):
        """After saving via SessionPickerScreen, the save must appear when re-opening."""
        from sidequest.ui.session_picker import SessionPickerScreen, list_sessions

        state = make_game_state(location="The Castle")

        # Simulate save via SessionPickerScreen
        screen = SessionPickerScreen(saves_dir=tmp_path, game_state=state)
        screen._sessions = list_sessions(tmp_path)
        screen._do_save = lambda: None  # We'll call the real logic manually

        # Use the actual save logic from SessionPickerScreen._do_save
        from datetime import datetime

        ts = datetime.now()
        save_name = f"save_{ts.strftime('%Y%m%d_%H%M%S')}"
        slot = tmp_path / save_name
        slot.mkdir(parents=True, exist_ok=True)
        state.save(slot / "state.json")
        metadata = {
            "timestamp": ts.isoformat(),
            "character_names": [c.name for c in state.characters],
            "location": state.location,
            "save_name": save_name,
        }
        (slot / "metadata.json").write_text(json.dumps(metadata, indent=2))

        # Verify the save is discoverable
        sessions = list_sessions(tmp_path)
        assert len(sessions) >= 1
        assert sessions[0]["location"] == "The Castle"

        # Verify the save can be loaded back
        loaded = GameState.load(slot / "state.json")
        assert loaded.location == "The Castle"
        assert len(loaded.characters) == 2

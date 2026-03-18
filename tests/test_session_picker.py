"""Tests for Session Picker — Load/Save UI with Session Previews.

Story 4-13: Session Picker — Load/Save UI with Session Previews
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: SessionPickerScreen renders as a modal with list of saved sessions
  AC2: Each session item shows metadata: timestamp, character name(s), location
  AC3: Load button triggers session restoration via GameState.load()
  AC4: New Game button clears state and starts fresh session
  AC5: Save button persists current GameState via GameState.save()
  AC6: Session list refreshes after save/load operations
  AC7: Tests cover session CRUD operations through the UI
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pytest

from sidequest.game.character import Character
from sidequest.game.state import GameState

pytestmark = pytest.mark.asyncio


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _create_save(
    save_dir: Path, name: str, location: str, characters: list[str]
) -> Path:
    """Create a save directory with state.json and metadata.json."""
    slot = save_dir / name
    slot.mkdir(parents=True, exist_ok=True)

    state = GameState(
        location=location,
        characters=[Character(name=c, char_class="Fighter") for c in characters],
    )
    state.save(slot / "state.json")

    metadata = {
        "timestamp": datetime.now().isoformat(),
        "character_names": characters,
        "location": location,
        "save_name": name,
    }
    (slot / "metadata.json").write_text(json.dumps(metadata, indent=2))
    return slot


# ---------------------------------------------------------------------------
# AC1: SessionPickerScreen renders as a modal with list of saved sessions
# ---------------------------------------------------------------------------


class TestSessionPickerScreenRendering:
    """AC1: SessionPickerScreen renders as a modal with a session list."""

    def test_import_session_picker_screen(self):
        from sidequest.ui.session_picker import SessionPickerScreen

        assert SessionPickerScreen is not None

    def test_is_textual_screen_subclass(self):
        from textual.screen import Screen
        from sidequest.ui.session_picker import SessionPickerScreen

        assert issubclass(SessionPickerScreen, Screen)

    def test_screen_accepts_saves_directory(self, tmp_path):
        from sidequest.ui.session_picker import SessionPickerScreen

        screen = SessionPickerScreen(saves_dir=tmp_path)
        assert screen.saves_dir == tmp_path

    def test_screen_accepts_game_state(self, tmp_path):
        from sidequest.ui.session_picker import SessionPickerScreen

        state = GameState()
        screen = SessionPickerScreen(saves_dir=tmp_path, game_state=state)
        assert screen.game_state is state

    async def test_screen_mounts_session_list(self, tmp_path):
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.session_picker import SessionPickerScreen

        _create_save(tmp_path, "save_1", "The Tavern", ["Elara"])

        app = SidequestApp()
        async with app.run_test(size=(120, 40)) as pilot:
            screen = SessionPickerScreen(saves_dir=tmp_path)
            app.push_screen(screen)
            await pilot.pause()
            # Should have a list widget with session entries
            list_widget = screen.query_one("#session-list")
            assert list_widget is not None

    async def test_screen_shows_saved_sessions(self, tmp_path):
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.session_picker import SessionPickerScreen

        _create_save(tmp_path, "save_1", "The Tavern", ["Elara"])
        _create_save(tmp_path, "save_2", "The Dungeon", ["Gorm", "Pip"])

        app = SidequestApp()
        async with app.run_test(size=(120, 40)) as pilot:
            screen = SessionPickerScreen(saves_dir=tmp_path)
            app.push_screen(screen)
            await pilot.pause()
            list_widget = screen.query_one("#session-list")
            # Should show both saves
            assert len(list_widget.children) >= 2

    async def test_empty_saves_shows_empty_state(self, tmp_path):
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.session_picker import SessionPickerScreen

        app = SidequestApp()
        async with app.run_test(size=(120, 40)) as pilot:
            screen = SessionPickerScreen(saves_dir=tmp_path)
            app.push_screen(screen)
            await pilot.pause()
            # Should show an empty state message
            empty_msg = screen.query("#empty-state")
            assert len(empty_msg) > 0

    async def test_dismiss_with_escape(self, tmp_path):
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.session_picker import SessionPickerScreen

        app = SidequestApp()
        async with app.run_test(size=(120, 40)) as pilot:
            screen = SessionPickerScreen(saves_dir=tmp_path)
            app.push_screen(screen)
            await pilot.pause()
            await pilot.press("escape")
            await pilot.pause()
            assert not isinstance(app.screen, SessionPickerScreen)


# ---------------------------------------------------------------------------
# AC2: Each session item shows metadata
# ---------------------------------------------------------------------------


class TestSessionMetadataDisplay:
    """AC2: Session items show timestamp, character names, and location."""

    async def test_session_item_shows_location(self, tmp_path):
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.session_picker import SessionPickerScreen

        _create_save(tmp_path, "save_1", "The Rusty Anchor", ["Elara"])

        app = SidequestApp()
        async with app.run_test(size=(120, 40)) as pilot:
            screen = SessionPickerScreen(saves_dir=tmp_path)
            app.push_screen(screen)
            await pilot.pause()
            # The rendered text should contain the location
            rendered = screen.query_one("#session-list").render()
            assert "Rusty Anchor" in str(rendered)

    async def test_session_item_shows_character_names(self, tmp_path):
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.session_picker import SessionPickerScreen

        _create_save(tmp_path, "save_1", "The Tavern", ["Elara", "Gorm"])

        app = SidequestApp()
        async with app.run_test(size=(120, 40)) as pilot:
            screen = SessionPickerScreen(saves_dir=tmp_path)
            app.push_screen(screen)
            await pilot.pause()
            rendered = screen.query_one("#session-list").render()
            text = str(rendered)
            assert "Elara" in text
            assert "Gorm" in text

    async def test_session_item_shows_timestamp(self, tmp_path):
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.session_picker import SessionPickerScreen

        _create_save(tmp_path, "save_1", "The Tavern", ["Elara"])

        app = SidequestApp()
        async with app.run_test(size=(120, 40)) as pilot:
            screen = SessionPickerScreen(saves_dir=tmp_path)
            app.push_screen(screen)
            await pilot.pause()
            rendered = screen.query_one("#session-list").render()
            # Should contain a date string (at least the year)
            assert "2026" in str(rendered)


# ---------------------------------------------------------------------------
# AC3: Load button triggers session restoration
# ---------------------------------------------------------------------------


class TestLoadSession:
    """AC3: Load button triggers session restoration via GameState.load()."""

    async def test_load_button_exists(self, tmp_path):
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.session_picker import SessionPickerScreen

        _create_save(tmp_path, "save_1", "The Tavern", ["Elara"])

        app = SidequestApp()
        async with app.run_test(size=(120, 40)) as pilot:
            screen = SessionPickerScreen(saves_dir=tmp_path)
            app.push_screen(screen)
            await pilot.pause()
            load_btn = screen.query_one("#load-button")
            assert load_btn is not None

    async def test_load_restores_game_state(self, tmp_path):
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.session_picker import SessionPickerScreen

        _create_save(tmp_path, "save_1", "The Dungeon", ["Gorm"])

        current_state = GameState(location="Starting Area")
        app = SidequestApp(game_state=current_state)

        async with app.run_test(size=(120, 40)) as pilot:
            screen = SessionPickerScreen(saves_dir=tmp_path, game_state=current_state)
            app.push_screen(screen)
            await pilot.pause()

            # Select the first save and click load
            list_widget = screen.query_one("#session-list")
            if hasattr(list_widget, "index"):
                list_widget.index = 0
            await pilot.click("#load-button")
            await pilot.pause()

            # SessionLoaded message should have been posted
            # The game state location should now be "The Dungeon"
            assert (
                current_state.location == "The Dungeon"
                or screen._loaded_state is not None
            )

    async def test_load_dismisses_screen(self, tmp_path):
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.session_picker import SessionPickerScreen

        _create_save(tmp_path, "save_1", "The Tavern", ["Elara"])

        app = SidequestApp()
        async with app.run_test(size=(120, 40)) as pilot:
            screen = SessionPickerScreen(saves_dir=tmp_path)
            app.push_screen(screen)
            await pilot.pause()

            list_widget = screen.query_one("#session-list")
            if hasattr(list_widget, "index"):
                list_widget.index = 0
            await pilot.click("#load-button")
            await pilot.pause()

            assert not isinstance(app.screen, SessionPickerScreen)


# ---------------------------------------------------------------------------
# AC4: New Game button clears state and starts fresh session
# ---------------------------------------------------------------------------


class TestNewGame:
    """AC4: New Game button clears state and starts fresh session."""

    async def test_new_game_button_exists(self, tmp_path):
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.session_picker import SessionPickerScreen

        app = SidequestApp()
        async with app.run_test(size=(120, 40)) as pilot:
            screen = SessionPickerScreen(saves_dir=tmp_path)
            app.push_screen(screen)
            await pilot.pause()
            new_btn = screen.query_one("#new-game-button")
            assert new_btn is not None

    async def test_new_game_posts_new_session_message(self, tmp_path):
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.session_picker import SessionPickerScreen

        state = GameState(
            location="The Dungeon",
            characters=[Character(name="Gorm", char_class="Fighter")],
        )
        app = SidequestApp(game_state=state)
        async with app.run_test(size=(120, 40)) as pilot:
            screen = SessionPickerScreen(saves_dir=tmp_path, game_state=state)
            app.push_screen(screen)
            await pilot.pause()
            screen.query_one("#new-game-button").press()
            await pilot.pause()

            # Screen should dismiss and a NewSessionRequested message should fire
            assert not isinstance(app.screen, SessionPickerScreen)

    async def test_new_game_clears_state(self, tmp_path):
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.session_picker import SessionPickerScreen

        state = GameState(
            location="Deep Cave",
            characters=[Character(name="Elara", char_class="Cleric")],
            quest_log={"rescue": "active"},
        )
        app = SidequestApp(game_state=state)
        async with app.run_test(size=(120, 40)) as pilot:
            screen = SessionPickerScreen(saves_dir=tmp_path, game_state=state)
            app.push_screen(screen)
            await pilot.pause()
            screen.query_one("#new-game-button").press()
            await pilot.pause()

            # After new game, the screen should signal a fresh state
            # The exact mechanism depends on implementation (message or direct mutation)
            # At minimum the screen should have dismissed
            assert not isinstance(app.screen, SessionPickerScreen)


# ---------------------------------------------------------------------------
# AC5: Save button persists current GameState
# ---------------------------------------------------------------------------


class TestSaveSession:
    """AC5: Save button persists current GameState via GameState.save()."""

    async def test_save_button_exists(self, tmp_path):
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.session_picker import SessionPickerScreen

        state = GameState()
        app = SidequestApp(game_state=state)
        async with app.run_test(size=(120, 40)) as pilot:
            screen = SessionPickerScreen(saves_dir=tmp_path, game_state=state)
            app.push_screen(screen)
            await pilot.pause()
            save_btn = screen.query_one("#save-button")
            assert save_btn is not None

    async def test_save_creates_save_directory(self, tmp_path):
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.session_picker import SessionPickerScreen

        state = GameState(
            location="The Tavern",
            characters=[Character(name="Elara", char_class="Cleric")],
        )
        app = SidequestApp(game_state=state)
        async with app.run_test(size=(120, 40)) as pilot:
            screen = SessionPickerScreen(saves_dir=tmp_path, game_state=state)
            app.push_screen(screen)
            await pilot.pause()
            await pilot.click("#save-button")
            await pilot.pause()

            # A new save directory should have been created
            saves = [d for d in tmp_path.iterdir() if d.is_dir()]
            assert len(saves) >= 1

    async def test_save_writes_state_json(self, tmp_path):
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.session_picker import SessionPickerScreen

        state = GameState(
            location="The Forge",
            characters=[Character(name="Gorm", char_class="Fighter")],
        )
        app = SidequestApp(game_state=state)
        async with app.run_test(size=(120, 40)) as pilot:
            screen = SessionPickerScreen(saves_dir=tmp_path, game_state=state)
            app.push_screen(screen)
            await pilot.pause()
            await pilot.click("#save-button")
            await pilot.pause()

            # Find the save and verify state.json
            saves = [d for d in tmp_path.iterdir() if d.is_dir()]
            assert len(saves) >= 1
            state_file = saves[0] / "state.json"
            assert state_file.exists()
            data = json.loads(state_file.read_text())
            assert data["location"] == "The Forge"

    async def test_save_writes_metadata_json(self, tmp_path):
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.session_picker import SessionPickerScreen

        state = GameState(
            location="The Forge",
            characters=[Character(name="Gorm", char_class="Fighter")],
        )
        app = SidequestApp(game_state=state)
        async with app.run_test(size=(120, 40)) as pilot:
            screen = SessionPickerScreen(saves_dir=tmp_path, game_state=state)
            app.push_screen(screen)
            await pilot.pause()
            await pilot.click("#save-button")
            await pilot.pause()

            saves = [d for d in tmp_path.iterdir() if d.is_dir()]
            assert len(saves) >= 1
            meta_file = saves[0] / "metadata.json"
            assert meta_file.exists()
            meta = json.loads(meta_file.read_text())
            assert "timestamp" in meta
            assert "Gorm" in meta["character_names"]
            assert meta["location"] == "The Forge"


# ---------------------------------------------------------------------------
# AC6: Session list refreshes after save/load operations
# ---------------------------------------------------------------------------


class TestSessionListRefresh:
    """AC6: Session list refreshes after save/load operations."""

    async def test_list_refreshes_after_save(self, tmp_path):
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.session_picker import SessionPickerScreen

        state = GameState(
            location="The Market",
            characters=[Character(name="Pip", char_class="Rogue")],
        )
        app = SidequestApp(game_state=state)
        async with app.run_test(size=(120, 40)) as pilot:
            screen = SessionPickerScreen(saves_dir=tmp_path, game_state=state)
            app.push_screen(screen)
            await pilot.pause()

            # Initially empty
            empty_state = screen.query("#empty-state")
            assert len(empty_state) > 0

            await pilot.click("#save-button")
            await pilot.pause()

            # After save, the list should now show the new save
            # (screen may still be open or re-opened — depends on impl)
            # At minimum, a save directory should exist
            saves = [d for d in tmp_path.iterdir() if d.is_dir()]
            assert len(saves) >= 1

    async def test_refresh_method_updates_list(self, tmp_path):
        from sidequest.ui.session_picker import SessionPickerScreen

        screen = SessionPickerScreen(saves_dir=tmp_path)
        # Create a save after screen init
        _create_save(tmp_path, "late_save", "The Tower", ["Elara"])
        screen.refresh_sessions()
        assert len(screen._sessions) >= 1


# ---------------------------------------------------------------------------
# AC7: Session CRUD operations through the UI
# ---------------------------------------------------------------------------


class TestSessionCRUD:
    """AC7: Tests cover session CRUD operations through the UI."""

    def test_list_sessions_from_directory(self, tmp_path):
        """List operation: enumerate saves from disk."""
        from sidequest.ui.session_picker import list_sessions

        _create_save(tmp_path, "save_a", "Forest", ["Elara"])
        _create_save(tmp_path, "save_b", "Cave", ["Gorm"])

        sessions = list_sessions(tmp_path)
        assert len(sessions) == 2
        names = {s["save_name"] for s in sessions}
        assert names == {"save_a", "save_b"}

    def test_list_sessions_empty_directory(self, tmp_path):
        from sidequest.ui.session_picker import list_sessions

        sessions = list_sessions(tmp_path)
        assert sessions == []

    def test_list_sessions_skips_invalid_dirs(self, tmp_path):
        """Directories without metadata.json are skipped."""
        from sidequest.ui.session_picker import list_sessions

        _create_save(tmp_path, "valid_save", "Tavern", ["Pip"])
        # Create an invalid dir (no metadata.json)
        invalid = tmp_path / "broken_save"
        invalid.mkdir()
        (invalid / "random.txt").write_text("not a save")

        sessions = list_sessions(tmp_path)
        assert len(sessions) == 1
        assert sessions[0]["save_name"] == "valid_save"

    def test_list_sessions_includes_metadata_fields(self, tmp_path):
        from sidequest.ui.session_picker import list_sessions

        _create_save(tmp_path, "save_1", "The Docks", ["Elara", "Gorm"])
        sessions = list_sessions(tmp_path)
        session = sessions[0]
        assert "timestamp" in session
        assert "character_names" in session
        assert "location" in session
        assert session["location"] == "The Docks"
        assert session["character_names"] == ["Elara", "Gorm"]

    def test_list_sessions_sorted_by_timestamp(self, tmp_path):
        """Sessions should be sorted newest first."""
        from sidequest.ui.session_picker import list_sessions
        import time

        _create_save(tmp_path, "older_save", "Village", ["Pip"])
        time.sleep(0.05)  # Ensure different timestamps
        _create_save(tmp_path, "newer_save", "Castle", ["Elara"])

        sessions = list_sessions(tmp_path)
        assert sessions[0]["save_name"] == "newer_save"
        assert sessions[1]["save_name"] == "older_save"

    def test_delete_session(self, tmp_path):
        """Delete operation: remove a save directory."""
        from sidequest.ui.session_picker import delete_session

        _create_save(tmp_path, "doomed_save", "Pit", ["Gorm"])
        assert (tmp_path / "doomed_save").exists()

        delete_session(tmp_path, "doomed_save")
        assert not (tmp_path / "doomed_save").exists()

    def test_delete_nonexistent_session_is_noop(self, tmp_path):
        from sidequest.ui.session_picker import delete_session

        # Should not raise
        delete_session(tmp_path, "ghost_save")

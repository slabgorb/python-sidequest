"""Tests for SessionManager lifecycle — save, new, switch, list.

Story 58-7: Session manager — load/save/switch games without server restart,
genre pack swap at session boundary.

TDD RED phase — all new tests should FAIL because the methods don't exist yet.
Existing load() and _generate_recap() tests verify backward compatibility.

AC mapping:
  AC1: save(state) persists state.json and narrative_log.jsonl atomically
  AC2: new_session(genre_slug) creates fresh GameState and save directory
  AC3: switch_session(session_id) loads a different save and returns SessionResult
  AC4: list_saves() returns available saves with genre, character names, last played
  AC5: Orchestrator calls bind_genre() when genre changes during session switch
  AC6: All existing tests pass, new tests verify full session lifecycle
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from sidequest.game.character import Character
from sidequest.game.persistence import NarrativeLog
from sidequest.game.session import SessionManager, SessionResult
from sidequest.game.state import GameState


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_state(
    genre_slug: str = "low_fantasy",
    world_slug: str = "default",
    location: str = "The Tavern",
    characters: list[Character] | None = None,
) -> GameState:
    """Create a minimal GameState for testing."""
    return GameState(
        genre_slug=genre_slug,
        world_slug=world_slug,
        location=location,
        characters=characters or [],
    )


def _seed_save(
    saves_root: Path,
    genre_slug: str,
    world_slug: str,
    location: str = "Somewhere",
    characters: list[Character] | None = None,
) -> Path:
    """Create a valid save directory with state.json and narrative_log.jsonl."""
    save_dir = saves_root / genre_slug / world_slug
    save_dir.mkdir(parents=True, exist_ok=True)
    state = _make_state(
        genre_slug=genre_slug,
        world_slug=world_slug,
        location=location,
        characters=characters or [],
    )
    state.last_saved_at = datetime.now(tz=timezone.utc)
    (save_dir / "state.json").write_text(state.model_dump_json(indent=2))
    log = NarrativeLog(save_dir / "narrative_log.jsonl")
    log.append({"description": f"Arrived at {location}"})
    return save_dir


# ===========================================================================
# AC1: SessionManager.save(state) persists state.json + narrative_log.jsonl
# ===========================================================================


class TestSessionManagerSave:
    """AC1: save(state) writes state.json and narrative_log.jsonl to session_dir."""

    def test_save_writes_state_json(self, tmp_path: Path) -> None:
        """save(state) must create state.json in session_dir."""
        session_dir = tmp_path / "saves" / "low_fantasy" / "default"
        session_dir.mkdir(parents=True)
        mgr = SessionManager(session_dir)
        state = _make_state(location="The Crossroads")

        mgr.save(state)

        state_path = session_dir / "state.json"
        assert state_path.exists(), "state.json not written by save()"
        data = json.loads(state_path.read_text())
        assert data["location"] == "The Crossroads"

    def test_save_writes_narrative_log(self, tmp_path: Path) -> None:
        """save(state) must persist narrative_log entries as JSONL."""
        session_dir = tmp_path / "saves" / "low_fantasy" / "default"
        session_dir.mkdir(parents=True)
        mgr = SessionManager(session_dir)
        state = _make_state()
        # Simulate narrative log entries on the state
        from sidequest.game.narrative_models import NarrativeEntry

        state.narrative_log.append(
            NarrativeEntry(description="The party entered the dungeon")
        )
        state.narrative_log.append(
            NarrativeEntry(description="A goblin appeared")
        )

        mgr.save(state)

        log_path = session_dir / "narrative_log.jsonl"
        assert log_path.exists(), "narrative_log.jsonl not written by save()"
        entries = NarrativeLog(log_path).load()
        assert len(entries) >= 2
        descriptions = [e.get("description", "") for e in entries]
        assert "The party entered the dungeon" in descriptions

    def test_save_sets_last_saved_at(self, tmp_path: Path) -> None:
        """save(state) must update last_saved_at on the state."""
        session_dir = tmp_path / "saves" / "low_fantasy" / "default"
        session_dir.mkdir(parents=True)
        mgr = SessionManager(session_dir)
        state = _make_state()
        assert state.last_saved_at is None

        mgr.save(state)

        # Verify via the persisted file
        data = json.loads((session_dir / "state.json").read_text())
        assert data["last_saved_at"] is not None

    def test_save_creates_session_dir_if_missing(self, tmp_path: Path) -> None:
        """save() should create the session directory if it doesn't exist."""
        session_dir = tmp_path / "saves" / "low_fantasy" / "new_world"
        mgr = SessionManager(session_dir)
        state = _make_state()

        mgr.save(state)

        assert session_dir.exists()
        assert (session_dir / "state.json").exists()


# ===========================================================================
# AC1 (atomicity): save() is atomic — write to temp, then rename
# ===========================================================================


class TestSessionManagerSaveAtomicity:
    """Save must be atomic to prevent corruption on crash."""

    def test_save_does_not_leave_temp_files(self, tmp_path: Path) -> None:
        """After a successful save, no .tmp files should remain."""
        session_dir = tmp_path / "saves" / "low_fantasy" / "default"
        session_dir.mkdir(parents=True)
        mgr = SessionManager(session_dir)
        state = _make_state()

        mgr.save(state)

        tmp_files = list(session_dir.glob("*.tmp"))
        assert tmp_files == [], f"Temp files left behind: {tmp_files}"

    def test_save_state_is_valid_json_after_write(self, tmp_path: Path) -> None:
        """state.json must be valid JSON (not half-written)."""
        session_dir = tmp_path / "saves" / "low_fantasy" / "default"
        session_dir.mkdir(parents=True)
        mgr = SessionManager(session_dir)
        state = _make_state(location="Atomicity Test")

        mgr.save(state)

        # Must parse without error
        data = json.loads((session_dir / "state.json").read_text())
        assert data["location"] == "Atomicity Test"

    def test_save_preserves_old_state_on_write_failure(self, tmp_path: Path) -> None:
        """If the write fails, the previous state.json must remain intact."""
        session_dir = tmp_path / "saves" / "low_fantasy" / "default"
        session_dir.mkdir(parents=True)
        mgr = SessionManager(session_dir)

        # Write initial good state
        old_state = _make_state(location="Old Location")
        mgr.save(old_state)

        # Attempt a save that will fail (simulate by making dir read-only)
        new_state = _make_state(location="New Location")
        # Patch Path.write_text to raise mid-write for the temp file
        original_write = Path.write_text
        call_count = 0

        def failing_write(self_path, *args, **kwargs):
            nonlocal call_count
            call_count += 1
            # Fail on the temp file write (which is the first write in atomic save)
            if ".tmp" in str(self_path) or call_count > 1:
                raise OSError("Simulated disk failure")
            return original_write(self_path, *args, **kwargs)

        with patch.object(Path, "write_text", failing_write):
            with pytest.raises(OSError):
                mgr.save(new_state)

        # Old state must still be readable
        data = json.loads((session_dir / "state.json").read_text())
        assert data["location"] == "Old Location"


# ===========================================================================
# AC2: new_session(genre_slug) creates fresh GameState + save directory
# ===========================================================================


class TestNewSession:
    """AC2: new_session() creates a fresh game in a new save directory."""

    def test_new_session_returns_session_result(self, tmp_path: Path) -> None:
        """new_session() must return a SessionResult."""
        mgr = SessionManager(tmp_path / "saves" / "placeholder")
        mgr.saves_root = tmp_path / "saves"

        result = mgr.new_session("low_fantasy")

        assert isinstance(result, SessionResult)

    def test_new_session_creates_save_directory(self, tmp_path: Path) -> None:
        """new_session() must create the save directory structure."""
        saves_root = tmp_path / "saves"
        mgr = SessionManager(saves_root / "placeholder")
        mgr.saves_root = saves_root

        mgr.new_session("low_fantasy")

        # Should have created saves/low_fantasy/default/ or similar
        genre_dirs = list(saves_root.glob("low_fantasy/*"))
        assert len(genre_dirs) >= 1, "No save directory created for genre"

    def test_new_session_returns_fresh_game_state(self, tmp_path: Path) -> None:
        """The returned state should be a fresh GameState with the genre_slug set."""
        saves_root = tmp_path / "saves"
        mgr = SessionManager(saves_root / "placeholder")
        mgr.saves_root = saves_root

        result = mgr.new_session("mutant_wasteland")

        assert result.state.genre_slug == "mutant_wasteland"
        assert result.state.characters == []
        assert result.state.location == ""

    def test_new_session_with_world_slug(self, tmp_path: Path) -> None:
        """new_session() should accept an optional world_slug parameter."""
        saves_root = tmp_path / "saves"
        mgr = SessionManager(saves_root / "placeholder")
        mgr.saves_root = saves_root

        result = mgr.new_session("low_fantasy", world_slug="my_campaign")

        assert result.state.world_slug == "my_campaign"

    def test_new_session_updates_current_session_id(self, tmp_path: Path) -> None:
        """After new_session(), current_session_id must reflect the new session."""
        saves_root = tmp_path / "saves"
        mgr = SessionManager(saves_root / "placeholder")
        mgr.saves_root = saves_root

        mgr.new_session("low_fantasy", world_slug="fresh_start")

        assert mgr.current_session_id is not None
        assert "low_fantasy" in mgr.current_session_id


# ===========================================================================
# AC3: switch_session(session_id) loads a different save
# ===========================================================================


class TestSwitchSession:
    """AC3: switch_session() loads a different saved game."""

    def test_switch_session_returns_session_result(self, tmp_path: Path) -> None:
        """switch_session() must return a SessionResult with state and recap."""
        saves_root = tmp_path / "saves"
        _seed_save(saves_root, "low_fantasy", "campaign_a", location="The Inn")

        mgr = SessionManager(saves_root / "low_fantasy" / "campaign_a")
        mgr.saves_root = saves_root

        result = mgr.switch_session("low_fantasy/campaign_a")

        assert isinstance(result, SessionResult)
        assert result.state.location == "The Inn"

    def test_switch_session_loads_narrative_entries(self, tmp_path: Path) -> None:
        """switch_session() must load narrative log entries."""
        saves_root = tmp_path / "saves"
        _seed_save(saves_root, "low_fantasy", "campaign_a")

        mgr = SessionManager(saves_root / "low_fantasy" / "campaign_a")
        mgr.saves_root = saves_root

        result = mgr.switch_session("low_fantasy/campaign_a")

        assert len(result.narrative_entries) > 0

    def test_switch_session_updates_current_session_id(self, tmp_path: Path) -> None:
        """After switching, current_session_id must point to the new session."""
        saves_root = tmp_path / "saves"
        _seed_save(saves_root, "low_fantasy", "campaign_a")
        _seed_save(saves_root, "mutant_wasteland", "default")

        mgr = SessionManager(saves_root / "low_fantasy" / "campaign_a")
        mgr.saves_root = saves_root

        mgr.switch_session("mutant_wasteland/default")

        assert mgr.current_session_id == "mutant_wasteland/default"

    def test_switch_session_updates_session_dir(self, tmp_path: Path) -> None:
        """After switching, session_dir must point to the new save directory."""
        saves_root = tmp_path / "saves"
        _seed_save(saves_root, "low_fantasy", "campaign_a")
        _seed_save(saves_root, "mutant_wasteland", "default")

        mgr = SessionManager(saves_root / "low_fantasy" / "campaign_a")
        mgr.saves_root = saves_root

        mgr.switch_session("mutant_wasteland/default")

        assert mgr.session_dir == saves_root / "mutant_wasteland" / "default"

    def test_switch_session_raises_on_missing_save(self, tmp_path: Path) -> None:
        """switch_session() must raise when the target save doesn't exist."""
        saves_root = tmp_path / "saves"
        saves_root.mkdir(parents=True)
        mgr = SessionManager(saves_root / "low_fantasy" / "default")
        mgr.saves_root = saves_root

        with pytest.raises((FileNotFoundError, ValueError)):
            mgr.switch_session("nonexistent_genre/missing")


# ===========================================================================
# AC4: list_saves() enumerates available saves with metadata
# ===========================================================================


class TestListSaves:
    """AC4: list_saves() returns available saves with genre, characters, last_played."""

    def test_list_saves_returns_list(self, tmp_path: Path) -> None:
        """list_saves() must return a list."""
        saves_root = tmp_path / "saves"
        saves_root.mkdir(parents=True)
        mgr = SessionManager(saves_root / "placeholder")
        mgr.saves_root = saves_root

        result = mgr.list_saves()

        assert isinstance(result, list)

    def test_list_saves_finds_existing_saves(self, tmp_path: Path) -> None:
        """list_saves() must discover saves in the directory tree."""
        saves_root = tmp_path / "saves"
        _seed_save(saves_root, "low_fantasy", "default", location="The Tavern")
        _seed_save(saves_root, "mutant_wasteland", "campaign_1", location="Wasteland")

        mgr = SessionManager(saves_root / "placeholder")
        mgr.saves_root = saves_root

        saves = mgr.list_saves()

        assert len(saves) >= 2

    def test_list_saves_includes_genre_slug(self, tmp_path: Path) -> None:
        """Each save entry must include the genre_slug."""
        saves_root = tmp_path / "saves"
        _seed_save(saves_root, "low_fantasy", "default")

        mgr = SessionManager(saves_root / "placeholder")
        mgr.saves_root = saves_root

        saves = mgr.list_saves()

        genre_slugs = [s.genre_slug if hasattr(s, "genre_slug") else s.get("genre_slug") for s in saves]
        assert "low_fantasy" in genre_slugs

    def test_list_saves_includes_character_names(self, tmp_path: Path) -> None:
        """Each save entry should include character names."""
        saves_root = tmp_path / "saves"
        _seed_save(
            saves_root,
            "low_fantasy",
            "default",
            characters=[Character(name="Elara", char_class="Cleric")],
        )

        mgr = SessionManager(saves_root / "placeholder")
        mgr.saves_root = saves_root

        saves = mgr.list_saves()

        # At least one save should mention Elara
        found = False
        for s in saves:
            chars = s.characters if hasattr(s, "characters") else s.get("characters", [])
            if "Elara" in str(chars):
                found = True
                break
        assert found, f"Character 'Elara' not found in saves: {saves}"

    def test_list_saves_includes_last_played(self, tmp_path: Path) -> None:
        """Each save entry should include a last_played timestamp."""
        saves_root = tmp_path / "saves"
        _seed_save(saves_root, "low_fantasy", "default")

        mgr = SessionManager(saves_root / "placeholder")
        mgr.saves_root = saves_root

        saves = mgr.list_saves()

        assert len(saves) > 0
        save = saves[0]
        last_played = save.last_played if hasattr(save, "last_played") else save.get("last_played")
        assert last_played is not None, "last_played missing from save entry"

    def test_list_saves_works_without_saves_json(self, tmp_path: Path) -> None:
        """list_saves() must work via directory scan when saves.json doesn't exist."""
        saves_root = tmp_path / "saves"
        _seed_save(saves_root, "low_fantasy", "default")
        # Explicitly ensure no saves.json
        saves_json = saves_root / "saves.json"
        if saves_json.exists():
            saves_json.unlink()

        mgr = SessionManager(saves_root / "placeholder")
        mgr.saves_root = saves_root

        saves = mgr.list_saves()

        assert len(saves) >= 1, "list_saves() failed without saves.json"

    def test_list_saves_empty_directory(self, tmp_path: Path) -> None:
        """list_saves() should return empty list when no saves exist."""
        saves_root = tmp_path / "saves"
        saves_root.mkdir(parents=True)
        mgr = SessionManager(saves_root / "placeholder")
        mgr.saves_root = saves_root

        saves = mgr.list_saves()

        assert saves == []


# ===========================================================================
# AC (tracking): current_session_id tracks the active session
# ===========================================================================


class TestCurrentSessionId:
    """current_session_id property tracks which session is active."""

    def test_current_session_id_from_session_dir(self, tmp_path: Path) -> None:
        """current_session_id should be derivable from the current session_dir."""
        saves_root = tmp_path / "saves"
        session_dir = saves_root / "low_fantasy" / "default"
        session_dir.mkdir(parents=True)
        mgr = SessionManager(session_dir)
        mgr.saves_root = saves_root

        assert mgr.current_session_id is not None

    def test_current_session_id_format(self, tmp_path: Path) -> None:
        """current_session_id should be genre_slug/world_slug format."""
        saves_root = tmp_path / "saves"
        session_dir = saves_root / "low_fantasy" / "my_campaign"
        session_dir.mkdir(parents=True)
        mgr = SessionManager(session_dir)
        mgr.saves_root = saves_root

        assert mgr.current_session_id == "low_fantasy/my_campaign"


# ===========================================================================
# AC5: Orchestrator calls bind_genre() when genre changes during switch
# ===========================================================================


class TestOrchestratorGenreSwap:
    """AC5: Orchestrator must call bind_genre() when genre changes on switch."""

    def test_orchestrator_calls_bind_genre_on_genre_change(self, tmp_path: Path) -> None:
        """When switching to a session with a different genre, bind_genre() must be called."""
        from sidequest.orchestrator import Orchestrator

        saves_root = tmp_path / "saves"
        _seed_save(saves_root, "low_fantasy", "default", location="Tavern")
        _seed_save(saves_root, "mutant_wasteland", "default", location="Bunker")

        # Create orchestrator with low_fantasy session
        state = _make_state(genre_slug="low_fantasy")
        orch = Orchestrator(game_state=state, save_dir=saves_root / "low_fantasy" / "default")

        # Mock bind_genre to track calls
        orch.bind_genre = MagicMock()

        # Switch to mutant_wasteland — should trigger bind_genre
        orch.session_manager.saves_root = saves_root
        orch.switch_session("mutant_wasteland/default")

        orch.bind_genre.assert_called_once()

    def test_orchestrator_skips_bind_genre_same_genre(self, tmp_path: Path) -> None:
        """When switching within the same genre, bind_genre() should NOT be called."""
        from sidequest.orchestrator import Orchestrator

        saves_root = tmp_path / "saves"
        _seed_save(saves_root, "low_fantasy", "campaign_a", location="Tavern")
        _seed_save(saves_root, "low_fantasy", "campaign_b", location="Castle")

        state = _make_state(genre_slug="low_fantasy")
        orch = Orchestrator(game_state=state, save_dir=saves_root / "low_fantasy" / "campaign_a")

        orch.bind_genre = MagicMock()

        # Switch within same genre
        orch.session_manager.saves_root = saves_root
        orch.switch_session("low_fantasy/campaign_b")

        orch.bind_genre.assert_not_called()


# ===========================================================================
# Backward compatibility: existing load() and _generate_recap() still work
# ===========================================================================


class TestExistingLoadAndRecap:
    """Existing SessionManager.load() and _generate_recap() must still work."""

    def test_load_returns_session_result(self, tmp_path: Path) -> None:
        """load() must return a SessionResult with state and entries."""
        session_dir = tmp_path / "save"
        session_dir.mkdir()
        state = _make_state(location="The Crossroads")
        (session_dir / "state.json").write_text(state.model_dump_json(indent=2))
        log = NarrativeLog(session_dir / "narrative_log.jsonl")
        log.append({"description": "Traveled east"})

        mgr = SessionManager(session_dir)
        result = mgr.load()

        assert isinstance(result, SessionResult)
        assert result.state.location == "The Crossroads"
        assert len(result.narrative_entries) == 1

    def test_load_generates_recap(self, tmp_path: Path) -> None:
        """load() must generate a 'Previously On' recap from entries."""
        session_dir = tmp_path / "save"
        session_dir.mkdir()
        state = _make_state(
            location="The Dungeon",
            characters=[Character(name="Gorm", char_class="Fighter")],
        )
        (session_dir / "state.json").write_text(state.model_dump_json(indent=2))
        log = NarrativeLog(session_dir / "narrative_log.jsonl")
        log.append({"description": "Entered the dungeon"})

        mgr = SessionManager(session_dir)
        result = mgr.load()

        assert "Previously On" in result.recap
        assert "Gorm" in result.recap
        assert "The Dungeon" in result.recap

    def test_load_empty_narrative_log(self, tmp_path: Path) -> None:
        """load() with no narrative entries returns empty recap."""
        session_dir = tmp_path / "save"
        session_dir.mkdir()
        state = _make_state()
        (session_dir / "state.json").write_text(state.model_dump_json(indent=2))
        # No narrative log file

        mgr = SessionManager(session_dir)
        result = mgr.load()

        assert result.recap == ""
        assert result.narrative_entries == []

    def test_generate_recap_includes_event_descriptions(self, tmp_path: Path) -> None:
        """_generate_recap must include event descriptions as bullet points."""
        session_dir = tmp_path / "save"
        session_dir.mkdir()
        state = _make_state(location="Market Square")
        (session_dir / "state.json").write_text(state.model_dump_json(indent=2))
        log = NarrativeLog(session_dir / "narrative_log.jsonl")
        log.append({"description": "Bought supplies"})
        log.append({"description": "Met a mysterious stranger"})

        mgr = SessionManager(session_dir)
        result = mgr.load()

        assert "- Bought supplies" in result.recap
        assert "- Met a mysterious stranger" in result.recap


# ===========================================================================
# REVIEWER REWORK: Regression tests for HIGH/MEDIUM findings
# ===========================================================================


class TestOrchestratorSwitchSessionSubsystemSync:
    """HIGH findings: switch_session must propagate state to all subsystems."""

    def test_switch_session_updates_prompt_builder_state(self, tmp_path: Path) -> None:
        """[HIGH] After switch_session, prompt_builder.state must reference the NEW state.

        Bug: Orchestrator.switch_session() updates self.state but not
        self.prompt_builder.state, causing prompts to use stale characters/location.
        """
        from sidequest.orchestrator import Orchestrator

        saves_root = tmp_path / "saves"
        _seed_save(saves_root, "low_fantasy", "campaign_a", location="The Tavern")
        _seed_save(saves_root, "low_fantasy", "campaign_b", location="The Castle")

        state = _make_state(genre_slug="low_fantasy", location="The Tavern")
        orch = Orchestrator(game_state=state, save_dir=saves_root / "low_fantasy" / "campaign_a")
        orch.session_manager.saves_root = saves_root

        # Switch to campaign_b
        orch.bind_genre = MagicMock()  # prevent genre init
        orch.switch_session("low_fantasy/campaign_b")

        # prompt_builder.state MUST point to the new state
        assert orch.prompt_builder.state is orch.state
        assert orch.prompt_builder.state.location == "The Castle"

    def test_switch_session_resets_narrative_log_hwm(self, tmp_path: Path) -> None:
        """[HIGH] After switch_session, _narrative_log_hwm must match new state's log length.

        Bug: _narrative_log_hwm keeps the old session's value, causing _auto_save()
        to compute wrong deltas — either re-writing or missing entries.
        """
        from sidequest.orchestrator import Orchestrator

        saves_root = tmp_path / "saves"
        _seed_save(saves_root, "low_fantasy", "campaign_a", location="The Tavern")
        _seed_save(saves_root, "low_fantasy", "campaign_b", location="The Castle")

        state = _make_state(genre_slug="low_fantasy", location="The Tavern")
        orch = Orchestrator(game_state=state, save_dir=saves_root / "low_fantasy" / "campaign_a")
        orch.session_manager.saves_root = saves_root

        # Simulate some narrative entries in current session to move hwm
        from sidequest.game.narrative_models import NarrativeEntry
        orch.state.narrative_log.extend([
            NarrativeEntry(description="Event 1"),
            NarrativeEntry(description="Event 2"),
            NarrativeEntry(description="Event 3"),
        ])
        orch._narrative_log_hwm = len(orch.state.narrative_log)

        # Switch to campaign_b (which has a different narrative log)
        orch.bind_genre = MagicMock()
        orch.switch_session("low_fantasy/campaign_b")

        # hwm must be reset to new state's narrative log length, not old value
        assert orch._narrative_log_hwm == len(orch.state.narrative_log)

    def test_switch_session_calls_sync_state(self, tmp_path: Path) -> None:
        """[HIGH] After switch_session, _sync_state() must be called so agents read fresh state.

        Bug: _sync_state() writes state to disk for agent coordination.
        Not calling it means agents read stale state from the previous session.
        """
        from sidequest.orchestrator import Orchestrator

        saves_root = tmp_path / "saves"
        _seed_save(saves_root, "low_fantasy", "campaign_a", location="The Tavern")
        _seed_save(saves_root, "low_fantasy", "campaign_b", location="The Castle")

        state = _make_state(genre_slug="low_fantasy", location="The Tavern")
        orch = Orchestrator(game_state=state, save_dir=saves_root / "low_fantasy" / "campaign_a")
        orch.session_manager.saves_root = saves_root

        # Track _sync_state calls
        orch._sync_state = MagicMock()

        orch.bind_genre = MagicMock()
        orch.switch_session("low_fantasy/campaign_b")

        orch._sync_state.assert_called()

    def test_switch_session_state_file_reflects_new_session(self, tmp_path: Path) -> None:
        """[HIGH] After switch, the state file on disk must contain the NEW session's data.

        Integration test: verify the full path from switch_session → _sync_state → disk.
        """
        from sidequest.orchestrator import Orchestrator
        import json

        saves_root = tmp_path / "saves"
        _seed_save(saves_root, "low_fantasy", "campaign_a", location="The Tavern")
        _seed_save(saves_root, "low_fantasy", "campaign_b", location="The Castle")

        state = _make_state(genre_slug="low_fantasy", location="The Tavern")
        orch = Orchestrator(game_state=state, save_dir=saves_root / "low_fantasy" / "campaign_a")
        orch.session_manager.saves_root = saves_root

        orch.bind_genre = MagicMock()
        orch.switch_session("low_fantasy/campaign_b")

        # Read the state file from workdir — it should reflect "The Castle"
        state_file = orch.workdir / "game_state.json"
        assert state_file.exists(), "_sync_state not called — no state file on disk"
        disk_state = json.loads(state_file.read_text())
        assert disk_state["location"] == "The Castle"


class TestOrchestratorSwitchSessionGenreFallback:
    """MEDIUM finding: genre fallback must not pass wrong type to bind_genre."""

    def test_genre_load_failure_raises_not_silent(self, tmp_path: Path) -> None:
        """[MEDIUM] When GenrePackLoader fails, switch_session must raise, not pass a string.

        Bug: except Exception catches loader failure and assigns genre_slug (str)
        to bind_genre(GenrePack), which will crash with AttributeError later.
        Should propagate the error cleanly.
        """
        from sidequest.orchestrator import Orchestrator

        saves_root = tmp_path / "saves"
        _seed_save(saves_root, "low_fantasy", "default", location="Tavern")
        _seed_save(saves_root, "mutant_wasteland", "default", location="Bunker")

        state = _make_state(genre_slug="low_fantasy")
        orch = Orchestrator(game_state=state, save_dir=saves_root / "low_fantasy" / "default")
        orch.session_manager.saves_root = saves_root

        # Do NOT mock bind_genre — let the real path execute
        # GenrePackLoader will fail because no genre pack YAML exists in tmp_path
        # The fallback should NOT silently pass a string to bind_genre
        with pytest.raises(Exception) as exc_info:
            orch.switch_session("mutant_wasteland/default")

        # The error should be about genre loading, not an AttributeError
        # from passing a string to ConfigResolver
        assert "AttributeError" not in str(type(exc_info.value).__name__)


class TestListSavesCorruptSaveLogging:
    """MEDIUM finding: list_saves() should not silently swallow corrupt saves."""

    def test_list_saves_logs_corrupt_saves(self, tmp_path: Path, caplog) -> None:
        """[MEDIUM] When a save file is corrupt, list_saves() must log a warning.

        Bug: except Exception silently swallows errors from GameState.load(),
        returning empty characters/None timestamp with no indication of corruption.
        """
        import logging

        saves_root = tmp_path / "saves"
        # Create a valid save
        _seed_save(saves_root, "low_fantasy", "good_save", location="Tavern")
        # Create a corrupt save
        corrupt_dir = saves_root / "low_fantasy" / "corrupt_save"
        corrupt_dir.mkdir(parents=True)
        (corrupt_dir / "state.json").write_text("{invalid json content!!!}")

        mgr = SessionManager(saves_root / "placeholder")
        mgr.saves_root = saves_root

        with caplog.at_level(logging.WARNING):
            saves = mgr.list_saves()

        # Should still return the good save
        good_saves = [s for s in saves if s.session_id == "low_fantasy/good_save"]
        assert len(good_saves) == 1

        # Should have logged a warning about the corrupt save
        assert any("corrupt" in r.message.lower() or "failed" in r.message.lower()
                    or "error" in r.message.lower()
                    for r in caplog.records), \
            f"No warning logged for corrupt save. Log records: {[r.message for r in caplog.records]}"

"""Tests for standardized save file format across entry points.

Story 8-23: Standardize save file format across entry points
TDD RED phase — these tests should FAIL until implementation is complete.

The current save format is inconsistent:
  - CLI saves a flat state.json with no metadata or subdirectory
  - TUI session picker saves state.json + metadata.json in a subdirectory
  - Orchestrator writes game_state.json (different filename!) to its workdir
  - No schema version anywhere
  - No genre info in save files
  - CLI saves are invisible to the session picker

Acceptance criteria:
  AC1: All entry points produce save files with identical canonical structure
  AC2: Saves from one entry point can be loaded by the other
  AC3: The canonical format includes schema version and all required fields
  AC4: The orchestrator's sync_state writes the same format as save()
"""

import json
from pathlib import Path


from sidequest.game.character import Character
from sidequest.game.state import GameState


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _sample_game_state() -> GameState:
    """Build a GameState with characters for cross-entry-point tests."""
    return GameState(
        characters=[
            Character(name="Kael", char_class="Ranger", race="Elf", level=3,
                      hp=24, max_hp=30, ac=14, inventory=["Longbow"]),
            Character(name="Mira", char_class="Wizard", race="Human", level=3,
                      hp=12, max_hp=18, ac=11, inventory=["Spellbook"]),
        ],
        location="The Thornwood Crossing",
        time_of_day="twilight",
        quest_log={"beast_hunt": "active"},
        notes=["The beast leaves claw marks on oak trees"],
        genre="low_fantasy",
        entry_point="cli",
    )


def _make_cli_save(state: GameState, saves_dir: Path) -> Path:
    """Simulate how the CLI currently saves: flat state.json, no metadata."""
    saves_dir.mkdir(parents=True, exist_ok=True)
    save_path = saves_dir / "state.json"
    state.save(save_path)
    return save_path


def _make_tui_save(state: GameState, saves_dir: Path) -> Path:
    """Simulate how the TUI session picker currently saves:
    subdirectory with state.json + metadata.json."""
    from datetime import datetime

    ts = datetime.now()
    save_name = f"save_{ts.strftime('%Y%m%d_%H%M%S')}"
    slot = saves_dir / save_name
    slot.mkdir(parents=True, exist_ok=True)
    state.save(slot / "state.json")
    metadata = {
        "timestamp": ts.isoformat(),
        "character_names": [c.name for c in state.characters],
        "location": state.location,
        "save_name": save_name,
    }
    (slot / "metadata.json").write_text(json.dumps(metadata, indent=2))
    return slot


# ---------------------------------------------------------------------------
# AC1: All entry points produce canonical save structure
# ---------------------------------------------------------------------------


class TestCanonicalSaveStructure:
    """AC1: Every save must use the same canonical directory layout and
    include the same required fields — regardless of entry point."""

    def test_save_file_contains_schema_version(self, tmp_path: Path):
        """The canonical format must include a schema_version field so we
        can detect and migrate old saves."""
        state = _sample_game_state()
        save_path = tmp_path / "state.json"
        state.save(save_path)
        data = json.loads(save_path.read_text())
        assert "schema_version" in data, (
            "Save file must include a 'schema_version' field for format migration"
        )

    def test_schema_version_is_integer(self, tmp_path: Path):
        """schema_version must be an integer for simple comparison."""
        state = _sample_game_state()
        save_path = tmp_path / "state.json"
        state.save(save_path)
        data = json.loads(save_path.read_text())
        assert isinstance(data.get("schema_version"), int), (
            "schema_version must be an integer"
        )

    def test_save_file_contains_saved_at_timestamp(self, tmp_path: Path):
        """Every save must include a saved_at ISO timestamp."""
        state = _sample_game_state()
        save_path = tmp_path / "state.json"
        state.save(save_path)
        data = json.loads(save_path.read_text())
        assert "saved_at" in data, (
            "Save file must include a 'saved_at' ISO timestamp"
        )

    def test_save_file_contains_genre(self, tmp_path: Path):
        """Saves must record which genre pack was active so we can reload it."""
        state = _sample_game_state()
        save_path = tmp_path / "state.json"
        state.save(save_path)
        data = json.loads(save_path.read_text())
        assert data.get("genre"), (
            "Save file must include a non-empty 'genre' field identifying the active genre pack"
        )

    def test_save_file_contains_entry_point(self, tmp_path: Path):
        """Saves must record which entry point created them (cli/tui) for debugging."""
        state = _sample_game_state()
        save_path = tmp_path / "state.json"
        state.save(save_path)
        data = json.loads(save_path.read_text())
        assert data.get("entry_point"), (
            "Save file must include a non-empty 'entry_point' field (cli or tui)"
        )


# ---------------------------------------------------------------------------
# AC2: Cross-entry-point compatibility
# ---------------------------------------------------------------------------


class TestCrossEntryPointCompatibility:
    """AC2: A save from CLI must be loadable by TUI session picker and
    vice versa. Currently the CLI saves a flat file and the TUI saves
    in a subdirectory — these formats are incompatible."""

    def test_cli_save_loadable_by_session_picker(self, tmp_path: Path):
        """The TUI session picker uses list_sessions() which expects
        subdirectories with metadata.json. A CLI save (flat state.json)
        is currently invisible to it."""
        from sidequest.ui.session_picker import list_sessions

        state = _sample_game_state()
        _make_cli_save(state, tmp_path)

        sessions = list_sessions(tmp_path)
        assert len(sessions) >= 1, (
            "CLI saves must be discoverable by the TUI session picker"
        )

    def test_tui_save_loadable_by_cli(self, tmp_path: Path):
        """A TUI save (in subdirectory) must be loadable directly
        by the CLI's load path."""
        state = _sample_game_state()
        slot = _make_tui_save(state, tmp_path)
        restored = GameState.load(slot / "state.json")
        assert restored.location == state.location
        assert len(restored.characters) == len(state.characters)

    def test_cli_and_tui_saves_produce_identical_state_json(self, tmp_path: Path):
        """state.json from CLI and TUI must have the same top-level keys."""
        state = _sample_game_state()

        # CLI save
        cli_dir = tmp_path / "cli"
        cli_path = _make_cli_save(state, cli_dir)
        cli_data = json.loads(cli_path.read_text())

        # TUI save
        tui_dir = tmp_path / "tui"
        tui_slot = _make_tui_save(state, tui_dir)
        tui_data = json.loads((tui_slot / "state.json").read_text())

        # Both must have the same set of top-level keys
        assert set(cli_data.keys()) == set(tui_data.keys()), (
            f"CLI keys {sorted(cli_data.keys())} != TUI keys {sorted(tui_data.keys())}"
        )

    def test_round_trip_cli_to_tui(self, tmp_path: Path):
        """Save from CLI, load via TUI path, verify state integrity."""
        state = _sample_game_state()
        cli_dir = tmp_path / "saves"
        _make_cli_save(state, cli_dir)

        # TUI's session picker loads from subdirectory/state.json
        # After standardization, CLI should save in a subdirectory too
        # For now, test that state.json can be loaded regardless of path
        restored = GameState.load(cli_dir / "state.json")
        assert restored.characters[0].name == "Kael"
        assert restored.characters[1].name == "Mira"
        assert restored.location == "The Thornwood Crossing"

    def test_round_trip_tui_to_cli(self, tmp_path: Path):
        """Save from TUI, load via CLI path, verify state integrity."""
        state = _sample_game_state()
        tui_dir = tmp_path / "saves"
        slot = _make_tui_save(state, tui_dir)
        restored = GameState.load(slot / "state.json")
        assert restored.characters[0].name == "Kael"
        assert restored.quest_log == {"beast_hunt": "active"}


# ---------------------------------------------------------------------------
# AC3: Canonical format has all required fields
# ---------------------------------------------------------------------------


class TestCanonicalFormatCompleteness:
    """AC3: The canonical save format must include all fields needed
    for a complete session restore, including metadata that's currently
    only in the separate metadata.json file."""

    REQUIRED_TOP_LEVEL_KEYS = {
        "schema_version",
        "saved_at",
        "characters",
        "npc_registry",
        "location",
        "time_of_day",
        "quest_log",
        "notes",
        "narrative_log",
        "combat",
        "agent_sessions",
    }

    def test_save_contains_all_required_keys(self, tmp_path: Path):
        """Every required key must be present in the saved JSON."""
        state = _sample_game_state()
        save_path = tmp_path / "state.json"
        state.save(save_path)
        data = json.loads(save_path.read_text())
        missing = self.REQUIRED_TOP_LEVEL_KEYS - set(data.keys())
        assert not missing, f"Save file missing required keys: {missing}"

    def test_load_with_schema_version_succeeds(self, tmp_path: Path):
        """GameState.load() must handle the schema_version field."""
        state = _sample_game_state()
        save_path = tmp_path / "state.json"
        state.save(save_path)

        # Manually add schema_version to test forward compatibility
        data = json.loads(save_path.read_text())
        data["schema_version"] = 1
        save_path.write_text(json.dumps(data, indent=2))

        restored = GameState.load(save_path)
        assert restored.location == "The Thornwood Crossing"

    def test_save_schema_version_is_current(self, tmp_path: Path):
        """schema_version must be at least 1 (the first standardized version)."""
        state = _sample_game_state()
        save_path = tmp_path / "state.json"
        state.save(save_path)
        data = json.loads(save_path.read_text())
        version = data.get("schema_version", 0)
        assert version >= 1, f"schema_version must be >= 1, got {version}"

    def test_saved_at_is_valid_iso_timestamp(self, tmp_path: Path):
        """saved_at must be a parseable ISO 8601 timestamp."""
        from datetime import datetime

        state = _sample_game_state()
        save_path = tmp_path / "state.json"
        state.save(save_path)
        data = json.loads(save_path.read_text())
        saved_at = data.get("saved_at", "")
        # Must not raise
        parsed = datetime.fromisoformat(saved_at)
        assert parsed.year >= 2024


# ---------------------------------------------------------------------------
# AC4: Orchestrator sync_state uses canonical format
# ---------------------------------------------------------------------------


class TestOrchestratorFormatConsistency:
    """AC4: The Orchestrator's _sync_state (which writes game_state.json)
    must produce the same format as GameState.save(). Currently they use
    different filenames and potentially different content."""

    def test_to_json_includes_schema_version(self):
        """GameState.to_json() (used by _sync_state) must include schema_version."""
        state = _sample_game_state()
        json_str = state.to_json()
        data = json.loads(json_str)
        assert "schema_version" in data, (
            "to_json() must include schema_version — _sync_state relies on it"
        )

    def test_to_json_and_save_produce_same_keys(self, tmp_path: Path):
        """to_json() and save() must produce JSON with the same top-level keys."""
        state = _sample_game_state()

        # save() output
        save_path = tmp_path / "state.json"
        state.save(save_path)
        save_data = json.loads(save_path.read_text())

        # to_json() output
        to_json_data = json.loads(state.to_json())

        assert set(save_data.keys()) == set(to_json_data.keys()), (
            f"save() keys {sorted(save_data.keys())} != "
            f"to_json() keys {sorted(to_json_data.keys())}"
        )

    def test_to_json_and_save_produce_same_game_state(self, tmp_path: Path):
        """The game state portion of both outputs must be identical."""
        state = _sample_game_state()

        save_path = tmp_path / "state.json"
        state.save(save_path)
        save_data = json.loads(save_path.read_text())

        to_json_data = json.loads(state.to_json())

        # Compare game state fields (excluding metadata like saved_at)
        game_fields = ["characters", "location", "time_of_day", "quest_log",
                       "notes", "narrative_log", "combat", "agent_sessions",
                       "npc_registry"]
        for field in game_fields:
            assert save_data.get(field) == to_json_data.get(field), (
                f"Field '{field}' differs between save() and to_json()"
            )


# ---------------------------------------------------------------------------
# Edge cases and defensive tests
# ---------------------------------------------------------------------------


class TestSaveFormatEdgeCases:
    """Edge cases that should work correctly with the standardized format."""

    def test_save_empty_state_has_schema_version(self, tmp_path: Path):
        """Even an empty/default GameState must include schema_version."""
        state = GameState()
        save_path = tmp_path / "state.json"
        state.save(save_path)
        data = json.loads(save_path.read_text())
        assert "schema_version" in data

    def test_load_v1_save_without_schema_version_still_works(self, tmp_path: Path):
        """Pre-standardization saves (without schema_version) must still load
        for backwards compatibility — defaulting to version 0 or similar."""
        # Simulate a pre-standardization save (current format)
        save_path = tmp_path / "state.json"
        old_data = {
            "characters": [],
            "npc_registry": {"npcs": [], "archetypes": []},
            "location": "Old save location",
            "time_of_day": "dawn",
            "quest_log": {},
            "notes": [],
            "narrative_log": [],
            "combat": {
                "in_combat": False, "turn_order": [], "current_turn": "",
                "available_actions": [], "enemies": [], "round_number": 0,
                "active_effects": [],
            },
            "agent_sessions": {},
        }
        save_path.write_text(json.dumps(old_data, indent=2))

        # Must load without error (backwards compat)
        restored = GameState.load(save_path)
        assert restored.location == "Old save location"

    def test_multiple_saves_all_get_different_timestamps(self, tmp_path: Path):
        """Each save() call must produce a unique saved_at timestamp."""
        import time

        state = _sample_game_state()
        timestamps = []
        for i in range(3):
            save_path = tmp_path / f"state_{i}.json"
            state.save(save_path)
            data = json.loads(save_path.read_text())
            timestamps.append(data.get("saved_at", ""))
            time.sleep(0.01)  # Ensure time advances

        # All timestamps should be non-empty and distinct
        assert all(t for t in timestamps), "All saves must have saved_at"
        assert len(set(timestamps)) == 3, "Each save must have a unique timestamp"

    def test_save_format_is_valid_json_with_indentation(self, tmp_path: Path):
        """Save files must be human-readable (indented JSON)."""
        state = _sample_game_state()
        save_path = tmp_path / "state.json"
        state.save(save_path)
        raw = save_path.read_text()
        # Must have newlines (indented, not compact)
        assert "\n" in raw, "Save file must be indented JSON, not compact"
        # Must be valid JSON
        data = json.loads(raw)
        assert isinstance(data, dict)

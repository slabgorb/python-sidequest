"""Tests for 41-3: Game state backup system — versioned snapshots with restore.

TDD RED — all tests should fail until implementation exists.

The game engine needs a versioned backup system so game state can be recovered
when things go wrong. GameState.save() currently writes to a single state.json
with no history. This story adds create_backup() and restore_from_backup() to
GameState, storing versioned snapshots in a backups/ directory.

Acceptance criteria:
  AC1: GameState backup system creates versioned snapshots with timestamp + metadata
  AC2: Restore functionality loads any previous snapshot by version number or timestamp
  AC3: Backup metadata includes: timestamp, genre_slug, world_slug, character count,
       location, time_of_day
  AC4: Backups are stored in versioned directory structure (backups/v1/, v2/, etc.)
  AC5: API: state.create_backup() → returns version metadata;
       state.restore_from_backup(version_id) → restores state
  AC6: Snapshots are created automatically on save, with optional manual checkpoint
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from sidequest.game.character import Character
from sidequest.game.state import GameState


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _make_character(
    name: str = "Kael",
    race: str = "Human",
    char_class: str = "Fighter",
    hp: int = 20,
    max_hp: int = 20,
) -> Character:
    return Character(
        name=name,
        race=race,
        char_class=char_class,
        hp=hp,
        max_hp=max_hp,
    )


def _make_state(
    genre_slug: str = "low_fantasy",
    world_slug: str = "testworld",
    location: str = "The Village square",
    time_of_day: str = "morning",
) -> GameState:
    return GameState(
        genre_slug=genre_slug,
        world_slug=world_slug,
        characters=[_make_character()],
        location=location,
        time_of_day=time_of_day,
    )


# ===========================================================================
# AC1: Creates versioned snapshots with timestamp + metadata
# ===========================================================================


class TestCreateBackup:
    """create_backup() must produce a versioned snapshot with metadata."""

    def test_create_backup_returns_metadata(self, tmp_path: Path):
        """create_backup() must return a dict with version info."""
        state = _make_state()
        result = state.create_backup(tmp_path)
        assert isinstance(result, dict), "create_backup must return metadata dict"
        assert "version" in result, "Metadata must include version number"
        assert "timestamp" in result, "Metadata must include timestamp"

    def test_create_backup_increments_version(self, tmp_path: Path):
        """Sequential backups must have incrementing version numbers."""
        state = _make_state()
        v1 = state.create_backup(tmp_path)
        v2 = state.create_backup(tmp_path)
        assert v1["version"] == 1
        assert v2["version"] == 2

    def test_create_backup_writes_state_file(self, tmp_path: Path):
        """The backup must write the full game state to disk."""
        state = _make_state(location="The Tavern")
        result = state.create_backup(tmp_path)
        version = result["version"]
        backup_dir = tmp_path / "backups" / f"v{version}"
        state_file = backup_dir / "state.json"
        assert state_file.exists(), f"Backup state file must exist at {state_file}"
        loaded = json.loads(state_file.read_text())
        assert loaded["location"] == "The Tavern"

    def test_create_backup_timestamp_is_utc(self, tmp_path: Path):
        """Backup timestamp must be UTC ISO format."""
        state = _make_state()
        result = state.create_backup(tmp_path)
        ts = datetime.fromisoformat(result["timestamp"])
        assert ts.tzinfo is not None, "Timestamp must be timezone-aware"


# ===========================================================================
# AC2: Restore functionality loads any previous snapshot
# ===========================================================================


class TestRestoreFromBackup:
    """restore_from_backup() must load a previous game state."""

    def test_restore_by_version_number(self, tmp_path: Path):
        """Restoring by version number must return the state at that version."""
        state = _make_state(location="Village")
        state.create_backup(tmp_path)

        # Modify state
        state.location = "Forest"
        state.create_backup(tmp_path)

        # Restore to v1
        restored = GameState.restore_from_backup(tmp_path, version=1)
        assert restored.location == "Village", (
            f"Restored state should have location 'Village', got '{restored.location}'"
        )

    def test_restore_returns_game_state_instance(self, tmp_path: Path):
        """restore_from_backup must return a GameState instance."""
        state = _make_state()
        state.create_backup(tmp_path)
        restored = GameState.restore_from_backup(tmp_path, version=1)
        assert isinstance(restored, GameState)

    def test_restore_preserves_characters(self, tmp_path: Path):
        """Restored state must include all characters."""
        state = _make_state()
        state.create_backup(tmp_path)
        restored = GameState.restore_from_backup(tmp_path, version=1)
        assert len(restored.characters) == 1
        assert restored.characters[0].name == "Kael"

    def test_restore_invalid_version_raises(self, tmp_path: Path):
        """Restoring a non-existent version must raise an error."""
        state = _make_state()
        state.create_backup(tmp_path)
        with pytest.raises((FileNotFoundError, ValueError)):
            GameState.restore_from_backup(tmp_path, version=999)

    def test_restore_latest_when_no_version_specified(self, tmp_path: Path):
        """When no version is given, restore the most recent backup."""
        state = _make_state(location="Village")
        state.create_backup(tmp_path)
        state.location = "Castle"
        state.create_backup(tmp_path)

        restored = GameState.restore_from_backup(tmp_path)
        assert restored.location == "Castle"


# ===========================================================================
# AC3: Backup metadata includes required fields
# ===========================================================================


class TestBackupMetadata:
    """Metadata must include all required fields."""

    def test_metadata_has_genre_slug(self, tmp_path: Path):
        state = _make_state(genre_slug="low_fantasy")
        result = state.create_backup(tmp_path)
        assert result.get("genre_slug") == "low_fantasy"

    def test_metadata_has_world_slug(self, tmp_path: Path):
        state = _make_state(world_slug="testworld")
        result = state.create_backup(tmp_path)
        assert result.get("world_slug") == "testworld"

    def test_metadata_has_character_count(self, tmp_path: Path):
        state = _make_state()
        result = state.create_backup(tmp_path)
        assert result.get("character_count") == 1

    def test_metadata_has_location(self, tmp_path: Path):
        state = _make_state(location="The Dark Forest")
        result = state.create_backup(tmp_path)
        assert result.get("location") == "The Dark Forest"

    def test_metadata_has_time_of_day(self, tmp_path: Path):
        state = _make_state(time_of_day="midnight")
        result = state.create_backup(tmp_path)
        assert result.get("time_of_day") == "midnight"

    def test_metadata_written_to_disk(self, tmp_path: Path):
        """Metadata must be persisted alongside the state file."""
        state = _make_state()
        result = state.create_backup(tmp_path)
        version = result["version"]
        meta_file = tmp_path / "backups" / f"v{version}" / "metadata.json"
        assert meta_file.exists(), "Metadata file must be written to backup directory"
        meta = json.loads(meta_file.read_text())
        assert meta["genre_slug"] == "low_fantasy"
        assert meta["character_count"] == 1


# ===========================================================================
# AC4: Backups stored in versioned directory structure
# ===========================================================================


class TestBackupDirectoryStructure:
    """Backups must use backups/v1/, v2/, etc. directory layout."""

    def test_first_backup_creates_v1_directory(self, tmp_path: Path):
        state = _make_state()
        state.create_backup(tmp_path)
        assert (tmp_path / "backups" / "v1").is_dir()

    def test_second_backup_creates_v2_directory(self, tmp_path: Path):
        state = _make_state()
        state.create_backup(tmp_path)
        state.create_backup(tmp_path)
        assert (tmp_path / "backups" / "v2").is_dir()

    def test_backup_directory_contains_state_and_metadata(self, tmp_path: Path):
        state = _make_state()
        state.create_backup(tmp_path)
        v1_dir = tmp_path / "backups" / "v1"
        assert (v1_dir / "state.json").exists()
        assert (v1_dir / "metadata.json").exists()


# ===========================================================================
# AC5: API — create_backup() and restore_from_backup()
# ===========================================================================


class TestBackupAPI:
    """Verify the public API shape."""

    def test_create_backup_is_instance_method(self):
        """create_backup must be callable on a GameState instance."""
        state = _make_state()
        assert hasattr(state, "create_backup"), "GameState must have create_backup method"
        assert callable(state.create_backup)

    def test_restore_from_backup_is_classmethod(self):
        """restore_from_backup must be callable on the GameState class."""
        assert hasattr(GameState, "restore_from_backup"), (
            "GameState must have restore_from_backup classmethod"
        )
        assert callable(GameState.restore_from_backup)

    def test_list_backups_available(self, tmp_path: Path):
        """There should be a way to list available backups."""
        state = _make_state()
        state.create_backup(tmp_path)
        state.create_backup(tmp_path)
        backups = GameState.list_backups(tmp_path)
        assert len(backups) == 2
        assert backups[0]["version"] == 1
        assert backups[1]["version"] == 2


# ===========================================================================
# AC6: Automatic backup on save, optional manual checkpoint
# ===========================================================================


class TestAutoBackupOnSave:
    """save() must create a backup automatically."""

    def test_save_creates_backup(self, tmp_path: Path):
        """Calling save() must also create a versioned backup."""
        state = _make_state()
        state_file = tmp_path / "state.json"
        state.save(state_file, backup_dir=tmp_path)
        assert (tmp_path / "backups" / "v1").is_dir(), (
            "save() must create a backup in backups/v1/"
        )

    def test_multiple_saves_create_multiple_backups(self, tmp_path: Path):
        """Each save() call must create a new versioned backup."""
        state = _make_state()
        state_file = tmp_path / "state.json"
        state.save(state_file, backup_dir=tmp_path)
        state.location = "New Location"
        state.save(state_file, backup_dir=tmp_path)
        assert (tmp_path / "backups" / "v1").is_dir()
        assert (tmp_path / "backups" / "v2").is_dir()

    def test_save_without_backup_dir_skips_backup(self, tmp_path: Path):
        """save() without backup_dir must still work (backwards compatible)."""
        state = _make_state()
        state_file = tmp_path / "state.json"
        state.save(state_file)
        assert state_file.exists()
        assert not (tmp_path / "backups").exists()

"""Tests for session persistence — save/load game state and narrative log.

Story E1-8: Session persistence — state.json and save/load
TDD — tests for GameState.save/.load and NarrativeLog JSONL persistence.

Acceptance criteria:
  AC1: GameState class has .save(path) method that writes to state.json
  AC2: GameState class has .load(path) class method that restores from state.json
  AC3: NarrativeLog class appends entries to narrative_log.jsonl in JSONL format
  AC4: NarrativeLog class can load all entries from file
  AC5: Both serialization paths are tested with TDD (tests first)
  AC6: State save/load round-trip test passes (save then load produces identical state)
"""

import json
from pathlib import Path

import pytest

from sidequest.game.character import Character
from sidequest.game.narrative_character import NarrativeState, Relationship
from sidequest.game.state import GameState
from sidequest.game.persistence import NarrativeLog


# ---------------------------------------------------------------------------
# AC1: GameState.save writes to disk
# ---------------------------------------------------------------------------


class TestGameStateSave:
    """AC1: GameState.save(path) writes state to JSON file."""

    def test_save_creates_file(self, tmp_path):
        state = GameState()
        save_path = tmp_path / "state.json"
        state.save(save_path)
        assert save_path.exists()

    def test_save_writes_valid_json(self, tmp_path):
        state = GameState(location="The tavern")
        save_path = tmp_path / "state.json"
        state.save(save_path)
        data = json.loads(save_path.read_text())
        assert data["location"] == "The tavern"

    def test_save_includes_characters(self, tmp_path):
        state = GameState(characters=[Character(name="Elara", char_class="Cleric")])
        save_path = tmp_path / "state.json"
        state.save(save_path)
        data = json.loads(save_path.read_text())
        assert len(data["characters"]) == 1
        assert data["characters"][0]["name"] == "Elara"

    def test_save_includes_quest_log(self, tmp_path):
        state = GameState(quest_log={"find_key": "in progress"})
        save_path = tmp_path / "state.json"
        state.save(save_path)
        data = json.loads(save_path.read_text())
        assert data["quest_log"]["find_key"] == "in progress"

    def test_save_overwrites_existing_file(self, tmp_path):
        save_path = tmp_path / "state.json"
        state1 = GameState(location="The tavern")
        state1.save(save_path)
        state2 = GameState(location="The dungeon")
        state2.save(save_path)
        data = json.loads(save_path.read_text())
        assert data["location"] == "The dungeon"

    def test_save_accepts_pathlib_path(self, tmp_path):
        state = GameState()
        save_path = tmp_path / "state.json"
        assert isinstance(save_path, Path)
        state.save(save_path)
        assert save_path.exists()


# ---------------------------------------------------------------------------
# AC2: GameState.load restores from disk
# ---------------------------------------------------------------------------


class TestGameStateLoad:
    """AC2: GameState.load(path) restores state from JSON file."""

    def test_load_restores_location(self, tmp_path):
        save_path = tmp_path / "state.json"
        save_path.write_text(
            json.dumps({"location": "The dungeon", "time_of_day": "midnight"})
        )
        state = GameState.load(save_path)
        assert state.location == "The dungeon"

    def test_load_restores_characters(self, tmp_path):
        save_path = tmp_path / "state.json"
        original = GameState(
            characters=[Character(name="Gorm", char_class="Fighter", hp=15, max_hp=20)]
        )
        save_path.write_text(original.model_dump_json(indent=2))
        restored = GameState.load(save_path)
        assert len(restored.characters) == 1
        assert restored.characters[0].name == "Gorm"
        assert restored.characters[0].hp == 15

    def test_load_restores_quest_log(self, tmp_path):
        save_path = tmp_path / "state.json"
        original = GameState(quest_log={"rescue": "completed", "explore": "active"})
        save_path.write_text(original.model_dump_json(indent=2))
        restored = GameState.load(save_path)
        assert restored.quest_log == {"rescue": "completed", "explore": "active"}

    def test_load_returns_game_state_instance(self, tmp_path):
        save_path = tmp_path / "state.json"
        GameState().save(save_path)
        restored = GameState.load(save_path)
        assert isinstance(restored, GameState)

    def test_load_raises_on_missing_file(self, tmp_path):
        save_path = tmp_path / "nonexistent.json"
        with pytest.raises(FileNotFoundError):
            GameState.load(save_path)


# ---------------------------------------------------------------------------
# AC6: Round-trip test
# ---------------------------------------------------------------------------


class TestGameStateRoundTrip:
    """AC6: Save then load produces identical state."""

    def test_round_trip_default_state(self, tmp_path):
        save_path = tmp_path / "state.json"
        original = GameState()
        original.save(save_path)
        restored = GameState.load(save_path)
        assert restored.location == original.location
        assert restored.time_of_day == original.time_of_day
        assert restored.quest_log == original.quest_log
        assert restored.notes == original.notes

    def test_round_trip_full_state(self, tmp_path):
        save_path = tmp_path / "state.json"
        original = GameState(
            characters=[
                Character(
                    name="Elara",
                    char_class="Cleric",
                    race="Half-Elf",
                    personality="Cautious but kind",
                    backstory="Raised in the marshlands",
                    relationships=[
                        Relationship(target="Gorm", description="Trusted ally"),
                    ],
                    narrative_state=NarrativeState(
                        situation="Healing the wounded",
                        emotional_state="Determined",
                        goals=["Find a cure"],
                    ),
                    inventory=["Staff", "Healing herbs"],
                ),
            ],
            location="The Rusty Anchor",
            time_of_day="midnight",
            quest_log={"find_key": "completed", "rescue": "active"},
            notes=["The barkeep knows something", "Guard patrols at dawn"],
        )
        original.save(save_path)
        restored = GameState.load(save_path)
        assert restored.location == original.location
        assert restored.time_of_day == original.time_of_day
        assert restored.quest_log == original.quest_log
        assert restored.notes == original.notes
        assert len(restored.characters) == 1
        char = restored.characters[0]
        assert char.name == "Elara"
        assert char.personality == "Cautious but kind"
        assert set(char.inventory.unstructured) == {"Staff", "Healing herbs"}
        assert char.relationships[0].target == "Gorm"
        assert char.narrative_state.emotional_state == "Determined"

    def test_round_trip_multiple_characters(self, tmp_path):
        save_path = tmp_path / "state.json"
        original = GameState(
            characters=[
                Character(name="Elara", char_class="Cleric"),
                Character(name="Gorm", char_class="Fighter"),
                Character(name="Pip", char_class="Rogue"),
            ]
        )
        original.save(save_path)
        restored = GameState.load(save_path)
        assert len(restored.characters) == 3
        assert [c.name for c in restored.characters] == ["Elara", "Gorm", "Pip"]


# ---------------------------------------------------------------------------
# AC3: NarrativeLog appends entries in JSONL format
# ---------------------------------------------------------------------------


class TestNarrativeLogAppend:
    """AC3: NarrativeLog appends entries to JSONL file."""

    def test_append_creates_file(self, tmp_path):
        log_path = tmp_path / "narrative_log.jsonl"
        log = NarrativeLog(log_path)
        log.append(
            {"timestamp": "2026-03-15T12:00:00Z", "description": "Party arrived"}
        )
        assert log_path.exists()

    def test_append_writes_jsonl_format(self, tmp_path):
        log_path = tmp_path / "narrative_log.jsonl"
        log = NarrativeLog(log_path)
        log.append(
            {"timestamp": "2026-03-15T12:00:00Z", "description": "Party arrived"}
        )
        lines = log_path.read_text().strip().split("\n")
        assert len(lines) == 1
        entry = json.loads(lines[0])
        assert entry["description"] == "Party arrived"

    def test_append_multiple_entries(self, tmp_path):
        log_path = tmp_path / "narrative_log.jsonl"
        log = NarrativeLog(log_path)
        log.append(
            {"timestamp": "2026-03-15T12:00:00Z", "description": "Party arrived"}
        )
        log.append(
            {"timestamp": "2026-03-15T12:05:00Z", "description": "Met the barkeep"}
        )
        log.append(
            {"timestamp": "2026-03-15T12:10:00Z", "description": "Fight broke out"}
        )
        lines = log_path.read_text().strip().split("\n")
        assert len(lines) == 3

    def test_append_preserves_existing_entries(self, tmp_path):
        log_path = tmp_path / "narrative_log.jsonl"
        log = NarrativeLog(log_path)
        log.append({"timestamp": "2026-03-15T12:00:00Z", "description": "First"})
        log.append({"timestamp": "2026-03-15T12:05:00Z", "description": "Second"})
        lines = log_path.read_text().strip().split("\n")
        assert json.loads(lines[0])["description"] == "First"
        assert json.loads(lines[1])["description"] == "Second"

    def test_each_line_is_valid_json(self, tmp_path):
        log_path = tmp_path / "narrative_log.jsonl"
        log = NarrativeLog(log_path)
        log.append({"timestamp": "T1", "description": "Event one"})
        log.append({"timestamp": "T2", "description": "Event two"})
        for line in log_path.read_text().strip().split("\n"):
            json.loads(line)  # Should not raise


# ---------------------------------------------------------------------------
# AC4: NarrativeLog loads all entries
# ---------------------------------------------------------------------------


class TestNarrativeLogLoad:
    """AC4: NarrativeLog can load all entries from file."""

    def test_load_returns_list_of_dicts(self, tmp_path):
        log_path = tmp_path / "narrative_log.jsonl"
        log = NarrativeLog(log_path)
        log.append({"timestamp": "T1", "description": "Event one"})
        entries = log.load()
        assert isinstance(entries, list)
        assert len(entries) == 1
        assert entries[0]["description"] == "Event one"

    def test_load_multiple_entries(self, tmp_path):
        log_path = tmp_path / "narrative_log.jsonl"
        log = NarrativeLog(log_path)
        log.append({"timestamp": "T1", "description": "First"})
        log.append({"timestamp": "T2", "description": "Second"})
        log.append({"timestamp": "T3", "description": "Third"})
        entries = log.load()
        assert len(entries) == 3
        assert entries[2]["description"] == "Third"

    def test_load_empty_file(self, tmp_path):
        log_path = tmp_path / "narrative_log.jsonl"
        log_path.write_text("")
        log = NarrativeLog(log_path)
        entries = log.load()
        assert entries == []

    def test_load_nonexistent_file_returns_empty(self, tmp_path):
        log_path = tmp_path / "nonexistent.jsonl"
        log = NarrativeLog(log_path)
        entries = log.load()
        assert entries == []

    def test_round_trip_preserves_data(self, tmp_path):
        log_path = tmp_path / "narrative_log.jsonl"
        log = NarrativeLog(log_path)
        original_entries = [
            {
                "timestamp": "2026-03-15T12:00:00Z",
                "description": "Party arrived at tavern",
            },
            {
                "timestamp": "2026-03-15T12:05:00Z",
                "description": "Barkeep revealed passage",
            },
        ]
        for entry in original_entries:
            log.append(entry)
        loaded = log.load()
        assert loaded == original_entries

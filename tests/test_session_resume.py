"""Tests for session resume with "Previously On" recap.

Story E1-9: Session resume with Previously On recap
TDD — tests for SessionManager resume flow and recap generation.

Acceptance criteria:
  AC1: Load game state from saved session files (state.json and narrative_log.jsonl)
  AC2: Generate a "Previously On" narrative recap summarizing prior events
  AC3: Display recap to player before resuming gameplay
  AC4: Resume game with loaded character, world state, and interaction history
  AC5: Handle missing or corrupted session files gracefully
"""

import json
from pathlib import Path

import pytest

from sidequest.game.character import Character
from sidequest.game.narrative_character import NarrativeState, Relationship
from sidequest.game.persistence import NarrativeLog
from sidequest.game.session import SessionManager
from sidequest.game.state import GameState


# ---------------------------------------------------------------------------
# AC1: Load game state from saved session files
# ---------------------------------------------------------------------------


class TestSessionManagerLoad:
    """AC1: SessionManager loads state and narrative log from disk."""

    def test_load_restores_game_state(self, tmp_path):
        state = GameState(location="The tavern", time_of_day="midnight")
        state.save(tmp_path / "state.json")
        sm = SessionManager(tmp_path)
        result = sm.load()
        assert result.state.location == "The tavern"
        assert result.state.time_of_day == "midnight"

    def test_load_restores_narrative_log(self, tmp_path):
        state = GameState()
        state.save(tmp_path / "state.json")
        log = NarrativeLog(tmp_path / "narrative_log.jsonl")
        log.append({"timestamp": "T1", "description": "Party arrived at tavern"})
        log.append({"timestamp": "T2", "description": "Met the barkeep"})
        sm = SessionManager(tmp_path)
        result = sm.load()
        assert len(result.narrative_entries) == 2
        assert result.narrative_entries[0]["description"] == "Party arrived at tavern"

    def test_load_restores_characters(self, tmp_path):
        state = GameState(
            characters=[Character(name="Elara", char_class="Cleric")]
        )
        state.save(tmp_path / "state.json")
        sm = SessionManager(tmp_path)
        result = sm.load()
        assert len(result.state.characters) == 1
        assert result.state.characters[0].name == "Elara"

    def test_load_returns_session_result(self, tmp_path):
        state = GameState()
        state.save(tmp_path / "state.json")
        sm = SessionManager(tmp_path)
        result = sm.load()
        assert hasattr(result, "state")
        assert hasattr(result, "narrative_entries")
        assert hasattr(result, "recap")


# ---------------------------------------------------------------------------
# AC2: Generate "Previously On" narrative recap
# ---------------------------------------------------------------------------


class TestRecapGeneration:
    """AC2: Generate a narrative recap from narrative log entries."""

    def test_recap_includes_event_descriptions(self, tmp_path):
        state = GameState()
        state.save(tmp_path / "state.json")
        log = NarrativeLog(tmp_path / "narrative_log.jsonl")
        log.append({"timestamp": "T1", "description": "Party arrived at the village"})
        log.append({"timestamp": "T2", "description": "Discovered the hidden shrine"})
        sm = SessionManager(tmp_path)
        result = sm.load()
        assert "arrived at the village" in result.recap
        assert "hidden shrine" in result.recap

    def test_recap_has_previously_on_header(self, tmp_path):
        state = GameState()
        state.save(tmp_path / "state.json")
        log = NarrativeLog(tmp_path / "narrative_log.jsonl")
        log.append({"timestamp": "T1", "description": "Something happened"})
        sm = SessionManager(tmp_path)
        result = sm.load()
        assert "previously on" in result.recap.lower()

    def test_recap_empty_when_no_narrative_log(self, tmp_path):
        state = GameState()
        state.save(tmp_path / "state.json")
        sm = SessionManager(tmp_path)
        result = sm.load()
        assert result.recap == ""

    def test_recap_preserves_event_order(self, tmp_path):
        state = GameState()
        state.save(tmp_path / "state.json")
        log = NarrativeLog(tmp_path / "narrative_log.jsonl")
        log.append({"timestamp": "T1", "description": "First event"})
        log.append({"timestamp": "T2", "description": "Second event"})
        log.append({"timestamp": "T3", "description": "Third event"})
        sm = SessionManager(tmp_path)
        result = sm.load()
        first_pos = result.recap.index("First event")
        second_pos = result.recap.index("Second event")
        third_pos = result.recap.index("Third event")
        assert first_pos < second_pos < third_pos

    def test_recap_includes_location_context(self, tmp_path):
        """Recap should mention where the party currently is."""
        state = GameState(location="The Rusty Anchor")
        state.save(tmp_path / "state.json")
        log = NarrativeLog(tmp_path / "narrative_log.jsonl")
        log.append({"timestamp": "T1", "description": "Party arrived"})
        sm = SessionManager(tmp_path)
        result = sm.load()
        assert "Rusty Anchor" in result.recap

    def test_recap_includes_character_names(self, tmp_path):
        """Recap should mention the party members."""
        state = GameState(
            characters=[
                Character(name="Elara", char_class="Cleric"),
                Character(name="Gorm", char_class="Fighter"),
            ]
        )
        state.save(tmp_path / "state.json")
        log = NarrativeLog(tmp_path / "narrative_log.jsonl")
        log.append({"timestamp": "T1", "description": "Journey began"})
        sm = SessionManager(tmp_path)
        result = sm.load()
        assert "Elara" in result.recap
        assert "Gorm" in result.recap


# ---------------------------------------------------------------------------
# AC3/AC4: Display recap and resume with loaded state
# ---------------------------------------------------------------------------


class TestSessionResume:
    """AC3/AC4: Resume returns recap text and loaded game state."""

    def test_resume_returns_state_and_recap(self, tmp_path):
        state = GameState(
            location="The dungeon",
            characters=[Character(name="Pip", char_class="Rogue")],
        )
        state.save(tmp_path / "state.json")
        log = NarrativeLog(tmp_path / "narrative_log.jsonl")
        log.append({"timestamp": "T1", "description": "Entered the dungeon"})
        sm = SessionManager(tmp_path)
        result = sm.load()
        # State is fully loaded
        assert result.state.location == "The dungeon"
        assert result.state.characters[0].name == "Pip"
        # Recap is available for display
        assert isinstance(result.recap, str)
        assert "dungeon" in result.recap.lower()

    def test_resume_with_quest_log(self, tmp_path):
        state = GameState(
            quest_log={"find_key": "completed", "rescue_villagers": "active"}
        )
        state.save(tmp_path / "state.json")
        sm = SessionManager(tmp_path)
        result = sm.load()
        assert result.state.quest_log["find_key"] == "completed"
        assert result.state.quest_log["rescue_villagers"] == "active"

    def test_resume_with_full_character_state(self, tmp_path):
        state = GameState(
            characters=[
                Character(
                    name="Elara",
                    char_class="Cleric",
                    hp=5,
                    max_hp=8,
                    personality="Cautious",
                    relationships=[
                        Relationship(target="Gorm", description="Trusted ally"),
                    ],
                    narrative_state=NarrativeState(
                        emotional_state="Worried",
                        goals=["Find healing herbs"],
                    ),
                    inventory=["Staff", "Bandages"],
                ),
            ]
        )
        state.save(tmp_path / "state.json")
        sm = SessionManager(tmp_path)
        result = sm.load()
        char = result.state.characters[0]
        assert char.hp == 5
        assert char.personality == "Cautious"
        assert char.relationships[0].target == "Gorm"
        assert char.narrative_state.emotional_state == "Worried"


# ---------------------------------------------------------------------------
# AC5: Handle missing or corrupted session files gracefully
# ---------------------------------------------------------------------------


class TestSessionErrorHandling:
    """AC5: Graceful handling of missing/corrupted files."""

    def test_missing_state_file_raises(self, tmp_path):
        """No state.json means we can't resume — should raise."""
        sm = SessionManager(tmp_path)
        with pytest.raises(FileNotFoundError):
            sm.load()

    def test_missing_narrative_log_loads_with_empty_history(self, tmp_path):
        """Missing narrative log is OK — just no recap."""
        state = GameState(location="The tavern")
        state.save(tmp_path / "state.json")
        sm = SessionManager(tmp_path)
        result = sm.load()
        assert result.state.location == "The tavern"
        assert result.narrative_entries == []
        assert result.recap == ""

    def test_corrupted_state_file_raises(self, tmp_path):
        """Corrupted state.json should raise, not silently fail."""
        (tmp_path / "state.json").write_text("not valid json {{{")
        sm = SessionManager(tmp_path)
        with pytest.raises(Exception):  # ValidationError or JSONDecodeError
            sm.load()

    def test_empty_session_dir(self, tmp_path):
        """Empty directory — no files at all."""
        sm = SessionManager(tmp_path)
        with pytest.raises(FileNotFoundError):
            sm.load()

    def test_session_manager_accepts_path(self, tmp_path):
        """SessionManager should accept a Path for the session directory."""
        sm = SessionManager(tmp_path)
        assert isinstance(sm.session_dir, Path)

"""Tests for 'Previously on...' recap generation on session load.

Story 10-7: Previously on... recap on session load
Covers:
  - Generate recap from narrative_log entries
  - Include character names and location
  - Configurable entry count (default 5)
  - Empty log produces minimal recap
  - Fewer entries than max returns all available
  - Recap has proper formatting with heading
"""

from __future__ import annotations

import pytest

from sidequest.game.character import Character
from sidequest.game.state import GameState
from sidequest.discord.recap import generate_recap


def make_game_state(
    num_log_entries: int = 0,
    location: str = "The crossroads outside a small village",
    time_of_day: str = "dusk",
) -> GameState:
    """Create a game state with optional narrative log entries."""
    characters = [
        Character(name="Thrain", char_class="Fighter", race="Dwarf", hp=12, max_hp=12),
        Character(name="Elara", char_class="Wizard", race="Elf", hp=6, max_hp=6),
    ]
    log_entries = [
        {
            "timestamp": f"2026-03-15T{12 + i}:00:00Z",
            "description": f"Event {i + 1}: The party encountered something interesting.",
        }
        for i in range(num_log_entries)
    ]
    return GameState(
        characters=characters,
        location=location,
        time_of_day=time_of_day,
        narrative_log=log_entries,
    )


class TestRecapHeading:
    """Recap should have a 'Previously on...' heading."""

    def test_recap_starts_with_heading(self):
        state = make_game_state(num_log_entries=3)
        recap = generate_recap(state)
        assert recap.startswith("**Previously on...**")

    def test_recap_includes_location(self):
        state = make_game_state(num_log_entries=1, location="The haunted forest")
        recap = generate_recap(state)
        assert "The haunted forest" in recap

    def test_recap_includes_character_names(self):
        state = make_game_state(num_log_entries=1)
        recap = generate_recap(state)
        assert "Thrain" in recap
        assert "Elara" in recap

    def test_recap_includes_time_of_day(self):
        state = make_game_state(num_log_entries=1, time_of_day="midnight")
        recap = generate_recap(state)
        assert "midnight" in recap


class TestRecapContent:
    """Recap should include narrative log entries."""

    def test_includes_log_descriptions(self):
        state = make_game_state(num_log_entries=3)
        recap = generate_recap(state)
        assert "Event 1" in recap
        assert "Event 2" in recap
        assert "Event 3" in recap

    def test_default_max_entries_is_five(self):
        state = make_game_state(num_log_entries=10)
        recap = generate_recap(state)
        # Should include last 5, not first 5
        assert "Event 10" in recap
        assert "Event 9" in recap
        assert "Event 6" in recap
        # Should NOT include entries beyond the last 5
        assert "Event 5" not in recap

    def test_custom_max_entries(self):
        state = make_game_state(num_log_entries=10)
        recap = generate_recap(state, max_entries=3)
        assert "Event 10" in recap
        assert "Event 8" in recap
        # Should NOT include entries beyond the last 3
        assert "Event 7" not in recap

    def test_fewer_entries_than_max_returns_all(self):
        state = make_game_state(num_log_entries=2)
        recap = generate_recap(state)
        assert "Event 1" in recap
        assert "Event 2" in recap


class TestRecapEdgeCases:
    """Edge cases for recap generation."""

    def test_empty_log_produces_minimal_recap(self):
        state = make_game_state(num_log_entries=0)
        recap = generate_recap(state)
        assert "Previously on..." in recap
        # Should still include location and characters
        assert "Thrain" in recap
        assert "crossroads" in recap

    def test_single_entry(self):
        state = make_game_state(num_log_entries=1)
        recap = generate_recap(state)
        assert "Event 1" in recap

    def test_recap_returns_string(self):
        state = make_game_state(num_log_entries=3)
        recap = generate_recap(state)
        assert isinstance(recap, str)

    def test_no_characters_still_works(self):
        state = GameState(
            characters=[],
            location="Nowhere",
            narrative_log=[{"timestamp": "now", "description": "Something happened."}],
        )
        recap = generate_recap(state)
        assert "Previously on..." in recap
        assert "Something happened" in recap

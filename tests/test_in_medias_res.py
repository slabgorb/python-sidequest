"""Tests for in medias res entry — --preset CLI flag and WorldBuilder integration."""

import subprocess
import sys

from sidequest.game.world_builder import WorldBuilder
from sidequest.genre.models import Maturity


def test_preset_veteran_builds_playable_state():
    """--preset veteran should produce a state ready for gameplay."""
    state = WorldBuilder("low_fantasy").at_maturity(Maturity.VETERAN).build()
    assert len(state.characters) == 1
    assert state.characters[0].level == 10
    assert state.location != ""
    assert len(state.active_tropes) > 0


def test_preset_fresh_has_no_characters():
    """--preset fresh should produce a clean state (no char creation yet)."""
    state = WorldBuilder("low_fantasy").at_maturity(Maturity.FRESH).build()
    assert len(state.characters) == 0


def test_cli_preset_flag_accepted():
    """The --preset flag should be accepted by the argument parser."""
    result = subprocess.run(
        [sys.executable, "-m", "sidequest.main", "--preset", "veteran", "--help"],
        capture_output=True,
        text=True,
        timeout=10,
    )
    # --help exits with 0 regardless, but it proves the flag is recognized
    assert result.returncode == 0
    assert "--preset" in result.stdout


def test_last_saved_at_set_on_save(tmp_path):
    """GameState.save() should set last_saved_at."""
    from sidequest.game.state import GameState

    state = GameState()
    assert state.last_saved_at is None

    save_path = tmp_path / "state.json"
    state.save(save_path)

    assert state.last_saved_at is not None

    # Reload and verify
    restored = GameState.load(save_path)
    assert restored.last_saved_at is not None

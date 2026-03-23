"""Test that _auto_save passes backup_dir to GameState.save."""

from pathlib import Path
from unittest.mock import MagicMock, patch

from sidequest.game.state import GameState
from sidequest.orchestrator import Orchestrator


def test_auto_save_passes_backup_dir(tmp_path: Path) -> None:
    """_auto_save should call state.save with backup_dir=save_dir."""
    state = GameState()
    save_dir = tmp_path / "saves"
    original_save = GameState.save

    orch = Orchestrator(state=state, save_dir=save_dir)

    calls: list[tuple] = []

    def tracking_save(self_inner, *args, **kwargs):
        calls.append((args, kwargs))
        return original_save(self_inner, *args, **kwargs)

    with patch.object(GameState, "save", tracking_save):
        orch._auto_save()

    assert len(calls) == 1
    assert calls[0] == ((save_dir / "state.json",), {"backup_dir": save_dir})


def test_auto_save_creates_backup_directory(tmp_path: Path) -> None:
    """_auto_save should create a versioned backup under save_dir/backups/."""
    state = GameState()
    save_dir = tmp_path / "saves"

    orch = Orchestrator(state=state, save_dir=save_dir)
    orch._auto_save()

    # State file should exist
    assert (save_dir / "state.json").exists()
    # Backup directory should have been created
    backups = save_dir / "backups"
    assert backups.exists()
    assert (backups / "v1").exists()
    assert (backups / "v1" / "state.json").exists()

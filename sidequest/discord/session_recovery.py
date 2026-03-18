"""Session recovery — reload auto-save on bot restart."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

from sidequest.game.state import GameState

logger = logging.getLogger(__name__)


@dataclass
class RecoveryResult:
    """Result of attempting to recover a saved session."""

    success: bool
    state: GameState | None = None
    error: str | None = None


async def recover_session(saves_dir: Path) -> RecoveryResult:
    """Load the most recent auto-save from the saves directory.

    Returns a RecoveryResult with success=True and the loaded state,
    or success=False with an error message if recovery fails.
    """
    if not saves_dir.exists():
        return RecoveryResult(success=False, error="Saves directory does not exist")

    # Find all JSON save files, sorted by modification time (newest first)
    save_files = sorted(
        saves_dir.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True
    )

    if not save_files:
        return RecoveryResult(success=False, error="No save files found")

    save_path = save_files[0]
    logger.info("Recovering session from %s", save_path.name)

    try:
        state = GameState.load(save_path)
    except Exception as e:
        return RecoveryResult(success=False, error=f"Failed to load save: {e}")

    return RecoveryResult(success=True, state=state)


async def notify_recovery(channel, state: GameState | None) -> None:
    """Send a recovery notification to the game channel."""
    if state is None:
        await channel.send("No session to recover. Start a fresh game with /start!")
        return

    parts = [f"Session recovered! Resuming at {state.location}."]

    if state.characters:
        names = ", ".join(c.name for c in state.characters)
        parts.append(f"Party: {names}")

    await channel.send(" ".join(parts))

"""Discord /save command — persist current game state to disk."""

import logging
from datetime import datetime, timezone
from pathlib import Path

from sidequest.game.state import GameState

logger = logging.getLogger(__name__)


async def save_command(
    interaction,
    *,
    state: GameState | None,
    saves_dir: Path,
    save_name: str = "latest",
) -> None:
    """Persist current game state to a save file."""
    logger.debug(
        "save command invoked by %s (save_name=%s)",
        getattr(interaction.user, "name", "?"),
        save_name,
    )

    if state is None:
        await interaction.response.send_message(
            "No active game session. Use /start to begin."
        )
        return

    save_path = saves_dir / f"{save_name}.json"
    state.save(save_path)

    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    await interaction.response.send_message(
        f"Game saved as '{save_name}'. Timestamp: {timestamp}. Location: {state.location}."
    )

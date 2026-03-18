"""Discord /start command — load a saved game session."""

import logging
from pathlib import Path

from sidequest.game.state import GameState

logger = logging.getLogger(__name__)


async def start_command(
    interaction,
    *,
    saves_dir: Path,
    save_name: str = "latest",
) -> GameState | None:
    """Load a saved game session and return the GameState."""
    logger.debug(
        "start command invoked by %s (save_name=%s)",
        getattr(interaction.user, "name", "?"),
        save_name,
    )

    save_path = saves_dir / f"{save_name}.json"

    if not save_path.exists():
        await interaction.response.send_message(
            f"Save not found: '{save_name}' doesn't exist."
        )
        return None

    state = GameState.load(save_path)
    await interaction.response.send_message(
        f"Session started — loaded save '{save_name}'. Location: {state.location}, Time: {state.time_of_day}."
    )
    return state

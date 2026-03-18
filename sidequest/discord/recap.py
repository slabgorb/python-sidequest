"""Generate 'Previously on...' recaps from saved game state.

When a session loads from a save file, each player receives a recap
of recent events based on the narrative log.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sidequest.game.state import GameState

DEFAULT_MAX_ENTRIES = 5


def generate_recap(state: GameState, max_entries: int = DEFAULT_MAX_ENTRIES) -> str:
    """Generate a recap string from game state.

    Includes character names, location, time of day, and the most recent
    narrative log entries (up to max_entries).
    """
    lines: list[str] = []

    # Heading
    lines.append("**Previously on...**")
    lines.append("")

    # Party and location context
    if state.characters:
        names = ", ".join(c.name for c in state.characters)
        lines.append(f"*The party ({names}) at {state.location}, {state.time_of_day}.*")
    else:
        lines.append(f"*At {state.location}, {state.time_of_day}.*")
    lines.append("")

    # Narrative log entries (most recent N)
    entries = state.narrative_log[-max_entries:] if state.narrative_log else []

    if entries:
        for entry in entries:
            description = entry.get("description", "")
            lines.append(f"- {description}")
    else:
        lines.append("*The story begins...*")

    return "\n".join(lines)

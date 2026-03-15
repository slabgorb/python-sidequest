"""Session management — load saved games and generate recaps."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from sidequest.game.persistence import NarrativeLog
from sidequest.game.state import GameState


@dataclass
class SessionResult:
    """Result of loading a saved session."""

    state: GameState
    narrative_entries: list[dict] = field(default_factory=list)
    recap: str = ""


class SessionManager:
    """Manages session save/load and generates narrative recaps."""

    def __init__(self, session_dir: Path) -> None:
        self.session_dir = session_dir

    def load(self) -> SessionResult:
        """Load a saved session and generate a recap."""
        state = GameState.load(self.session_dir / "state.json")
        log = NarrativeLog(self.session_dir / "narrative_log.jsonl")
        entries = log.load()
        recap = self._generate_recap(state, entries)
        return SessionResult(state=state, narrative_entries=entries, recap=recap)

    def _generate_recap(self, state: GameState, entries: list[dict]) -> str:
        """Generate a 'Previously On' narrative recap."""
        if not entries:
            return ""

        lines = ["Previously On..."]
        lines.append("")

        # Party members
        if state.characters:
            names = ", ".join(c.name for c in state.characters)
            lines.append(f"The party — {names} — had been adventuring.")
            lines.append("")

        # Event descriptions in order
        for entry in entries:
            desc = entry.get("description", "")
            if desc:
                lines.append(f"- {desc}")

        # Current location
        lines.append("")
        lines.append(f"The party now finds themselves at {state.location}.")

        return "\n".join(lines)

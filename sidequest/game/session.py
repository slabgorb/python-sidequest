"""Session management — load, save, switch, and enumerate saved games."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

_log = logging.getLogger(__name__)

from sidequest.game.persistence import NarrativeLog
from sidequest.game.state import GameState


@dataclass
class SessionResult:
    """Result of loading a saved session."""

    state: GameState
    narrative_entries: list[dict] = field(default_factory=list)
    recap: str = ""


@dataclass
class SaveInfo:
    """Metadata for a single saved game."""

    session_id: str
    genre_slug: str
    world_slug: str
    characters: list[str]
    last_played: datetime | None


class SessionManager:
    """Manages session save/load/switch and generates narrative recaps."""

    def __init__(self, session_dir: Path) -> None:
        self.session_dir = session_dir
        self.saves_root: Path | None = None

    @property
    def current_session_id(self) -> str | None:
        """Derive session id (genre_slug/world_slug) from session_dir relative to saves_root."""
        if self.saves_root is not None:
            try:
                rel = self.session_dir.relative_to(self.saves_root)
                return str(rel)
            except ValueError:
                pass
        # Fallback: use last two path components
        parts = self.session_dir.parts
        if len(parts) >= 2:
            return f"{parts[-2]}/{parts[-1]}"
        return None

    def save(self, state: GameState) -> None:
        """Persist state and narrative log atomically to session_dir."""
        self.session_dir.mkdir(parents=True, exist_ok=True)
        state.last_saved_at = datetime.now(tz=timezone.utc)

        # Atomic write for state.json: write to temp, then rename
        state_path = self.session_dir / "state.json"
        tmp_path = self.session_dir / "state.json.tmp"
        tmp_path.write_text(state.model_dump_json(indent=2))
        tmp_path.replace(state_path)

        # Write narrative log entries
        if state.narrative_log:
            log_path = self.session_dir / "narrative_log.jsonl"
            log_tmp = self.session_dir / "narrative_log.jsonl.tmp"
            lines = []
            for entry in state.narrative_log:
                data = entry.model_dump() if hasattr(entry, "model_dump") else entry
                lines.append(json.dumps(data))
            log_tmp.write_text("\n".join(lines) + "\n")
            log_tmp.replace(log_path)

    def new_session(self, genre_slug: str, world_slug: str = "default") -> SessionResult:
        """Create a fresh game session with a new save directory."""
        if self.saves_root is None:
            raise ValueError("saves_root must be set before creating a new session")

        save_dir = self.saves_root / genre_slug / world_slug
        save_dir.mkdir(parents=True, exist_ok=True)

        state = GameState(genre_slug=genre_slug, world_slug=world_slug)
        self.session_dir = save_dir
        self.save(state)
        return SessionResult(state=state)

    def switch_session(self, session_id: str) -> SessionResult:
        """Load a different saved game by session_id (genre_slug/world_slug)."""
        if self.saves_root is None:
            raise ValueError("saves_root must be set before switching sessions")

        target_dir = self.saves_root / session_id
        if not target_dir.exists() or not (target_dir / "state.json").exists():
            raise FileNotFoundError(f"No save found at {session_id}")

        self.session_dir = target_dir
        return self.load()

    def list_saves(self) -> list[SaveInfo]:
        """Enumerate available saves by scanning the saves_root directory."""
        if self.saves_root is None or not self.saves_root.exists():
            return []

        saves: list[SaveInfo] = []
        for state_file in self.saves_root.rglob("state.json"):
            save_dir = state_file.parent
            try:
                rel = save_dir.relative_to(self.saves_root)
            except ValueError:
                continue
            parts = rel.parts
            if len(parts) < 2:
                continue
            genre_slug = parts[0]
            world_slug = str(Path(*parts[1:]))

            try:
                state = GameState.load(state_file)
                characters = [c.name for c in state.characters]
                last_played = state.last_saved_at
            except Exception:
                _log.warning("Failed to load save at %s", state_file)
                characters = []
                last_played = None

            saves.append(SaveInfo(
                session_id=f"{genre_slug}/{world_slug}",
                genre_slug=genre_slug,
                world_slug=world_slug,
                characters=characters,
                last_played=last_played,
            ))
        return saves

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

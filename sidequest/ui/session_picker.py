"""Session Picker — Load/Save UI with Session Previews.

Story 4-13: A Textual Screen modal for browsing, loading, saving,
and deleting game sessions with metadata display.
"""

from __future__ import annotations

import json
import shutil
from datetime import datetime
from pathlib import Path

from textual.app import ComposeResult
from textual.binding import Binding
from textual.message import Message
from textual.screen import Screen
from textual.containers import VerticalScroll
from textual.widgets import Button, Static

from sidequest.game.state import GameState


# ---------------------------------------------------------------------------
# Messages
# ---------------------------------------------------------------------------


class SessionLoaded(Message):
    """Posted when a session is loaded from disk."""

    def __init__(self, game_state: GameState) -> None:
        super().__init__()
        self.game_state = game_state


class NewSessionRequested(Message):
    """Posted when the user requests a fresh game."""


# ---------------------------------------------------------------------------
# Helper functions (CRUD)
# ---------------------------------------------------------------------------


def list_sessions(saves_dir: Path) -> list[dict]:
    """List saved sessions from *saves_dir*, sorted newest-first.

    Discovers sessions in two formats:
    - Subdirectories with ``metadata.json`` (TUI session picker format)
    - Flat ``state.json`` files in saves_dir (CLI format)
    """
    if not saves_dir.exists():
        return []

    sessions: list[dict] = []
    for entry in saves_dir.iterdir():
        if entry.is_dir():
            meta_file = entry / "metadata.json"
            if not meta_file.exists():
                continue
            try:
                meta = json.loads(meta_file.read_text())
                sessions.append(meta)
            except (json.JSONDecodeError, OSError):
                continue
        elif entry.name == "state.json" and entry.is_file():
            try:
                data = json.loads(entry.read_text())
                sessions.append({
                    "timestamp": data.get("saved_at", ""),
                    "character_names": [c.get("name", "") for c in data.get("characters", [])],
                    "location": data.get("location", ""),
                    "save_name": "",
                })
            except (json.JSONDecodeError, OSError, TypeError, AttributeError):
                continue

    sessions.sort(key=lambda s: s.get("timestamp", ""), reverse=True)
    return sessions


def _is_safe_path(saves_dir: Path, name: str) -> bool:
    """Return True if *name* resolves to a path inside *saves_dir*."""
    target = (saves_dir / name).resolve()
    return str(target).startswith(str(saves_dir.resolve()))


def delete_session(saves_dir: Path, name: str) -> None:
    """Delete a saved session directory.  No-op if it doesn't exist."""
    if not _is_safe_path(saves_dir, name):
        return
    target = saves_dir / name
    if target.exists():
        shutil.rmtree(target)


# ---------------------------------------------------------------------------
# Screen
# ---------------------------------------------------------------------------


class SessionPickerScreen(Screen):
    """Modal session browser with load / save / new-game controls."""

    BINDINGS = [
        Binding("escape", "dismiss_picker", "Close"),
    ]

    DEFAULT_CSS = """
    SessionPickerScreen {
        align: center middle;
    }

    #session-picker-container {
        width: 80%;
        height: 90%;
        border: solid $primary;
        background: $surface;
        color: $text;
        padding: 1 2;
    }

    #session-list {
        height: 1fr;
        overflow-y: auto;
    }

    .session-item {
        padding: 0 1;
        margin: 0 0 1 0;
    }

    #empty-state {
        padding: 2;
        text-align: center;
    }

    #button-bar {
        height: 3;
        dock: bottom;
    }
    """

    def __init__(
        self,
        saves_dir: Path,
        game_state: GameState | None = None,
        **kwargs,
    ) -> None:
        super().__init__(**kwargs)
        self.saves_dir = saves_dir
        self.game_state = game_state
        self._sessions: list[dict] = []
        self._selected_index: int = 0
        self._loaded_state: GameState | None = None

    # -- composition --------------------------------------------------------

    def compose(self) -> ComposeResult:
        with VerticalScroll(id="session-picker-container"):
            yield Static("[bold]Session Picker[/bold]", id="picker-title")
            yield Static("", id="session-list")
            yield Static("", id="button-bar")

        yield Button("Load", id="load-button", variant="primary")
        yield Button("Save", id="save-button", variant="success")
        yield Button("New Game", id="new-game-button", variant="warning")

    def on_mount(self) -> None:
        self.refresh_sessions()

    # -- session list -------------------------------------------------------

    def _build_session_text(self) -> str:
        """Build the display text for all sessions."""
        if not self._sessions:
            return ""

        lines: list[str] = []
        for i, session in enumerate(self._sessions):
            ts = session.get("timestamp", "")
            try:
                dt = datetime.fromisoformat(ts)
                formatted_ts = dt.strftime("%Y-%m-%d %H:%M")
            except (ValueError, TypeError):
                formatted_ts = ts

            chars = ", ".join(session.get("character_names", []))
            location = session.get("location", "Unknown")
            name = session.get("save_name", f"save_{i}")

            lines.append(
                f"[bold]{name}[/bold]\n"
                f"  {formatted_ts}  |  {chars}  |  {location}"
            )
        return "\n\n".join(lines)

    def refresh_sessions(self) -> None:
        """Re-scan the saves directory and update the list widget."""
        self._sessions = list_sessions(self.saves_dir)
        self._selected_index = 0

        try:
            list_widget = self.query_one("#session-list", Static)
        except Exception:
            # Not yet mounted
            return

        # Remove any existing empty-state
        for node in self.query("#empty-state"):
            node.remove()

        # Remove old session-item children
        for child in list(list_widget.children):
            child.remove()

        if not self._sessions:
            list_widget.update("")
            list_widget.mount(
                Static("[dim]No saved sessions[/dim]", id="empty-state")
            )
            return

        # Update the widget's own text (for .render()) and mount children (for .children)
        list_widget.update(self._build_session_text())
        for i, session in enumerate(self._sessions):
            ts = session.get("timestamp", "")
            try:
                dt = datetime.fromisoformat(ts)
                formatted_ts = dt.strftime("%Y-%m-%d %H:%M")
            except (ValueError, TypeError):
                formatted_ts = ts
            chars = ", ".join(session.get("character_names", []))
            location = session.get("location", "Unknown")
            name = session.get("save_name", f"save_{i}")
            text = f"{name} | {formatted_ts} | {chars} | {location}"
            list_widget.mount(Static(text, classes="session-item"))

    # -- actions ------------------------------------------------------------

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "load-button":
            self._do_load()
        elif event.button.id == "save-button":
            self._do_save()
        elif event.button.id == "new-game-button":
            self._do_new_game()

    def _do_load(self) -> None:
        """Load the selected session and dismiss."""
        if not self._sessions:
            return

        session = self._sessions[self._selected_index]
        save_name = session.get("save_name", "")

        if not _is_safe_path(self.saves_dir, save_name):
            return

        if save_name:
            state_file = self.saves_dir / save_name / "state.json"
        else:
            state_file = self.saves_dir / "state.json"

        if state_file.exists():
            loaded = GameState.load(state_file)
            self._loaded_state = loaded

            # Update the passed-in game_state in place if provided
            if self.game_state is not None:
                for field in GameState.model_fields:
                    setattr(self.game_state, field, getattr(loaded, field))

            self.post_message(SessionLoaded(loaded))

        self.app.pop_screen()

    def _do_save(self) -> None:
        """Save the current game state to a new slot."""
        if self.game_state is None:
            return

        # Generate a save name from timestamp
        ts = datetime.now()
        save_name = f"save_{ts.strftime('%Y%m%d_%H%M%S')}"
        slot = self.saves_dir / save_name
        slot.mkdir(parents=True, exist_ok=True)

        # Write state
        self.game_state.save(slot / "state.json")

        # Write metadata
        char_names = [c.name for c in self.game_state.characters]
        metadata = {
            "timestamp": ts.isoformat(),
            "character_names": char_names,
            "location": self.game_state.location,
            "save_name": save_name,
        }
        (slot / "metadata.json").write_text(json.dumps(metadata, indent=2))

        # Refresh the list to show the new save
        self.refresh_sessions()

    def _do_new_game(self) -> None:
        """Signal a new game and dismiss."""
        self.post_message(NewSessionRequested())
        self.app.pop_screen()

    def action_dismiss_picker(self) -> None:
        self.app.pop_screen()

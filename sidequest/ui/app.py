"""SidequestApp — main Textual application with CSS-based panel layout."""

from __future__ import annotations

from pathlib import Path

from textual.app import App, ComposeResult
from textual.widgets import RichLog, Static

from sidequest.game.state import GameState
from sidequest.ui.command_input import CommandInput
from sidequest.ui.party_status import PartyStatusPanel


class SidequestApp(App):
    """Textual app for the SideQuest AI Dungeon Master UI."""

    TITLE = "SideQuest"
    CSS_PATH = Path(__file__).parent / "styles.css"

    def __init__(self, game_state: GameState | None = None, **kwargs) -> None:
        super().__init__(**kwargs)
        self.game_state = game_state

    def compose(self) -> ComposeResult:
        yield RichLog(id="narrative", markup=True, wrap=True, auto_scroll=True)
        yield PartyStatusPanel(game_state=self.game_state, id="party-status")
        yield CommandInput(id="input-widget")
        yield Static("", id="image-panel")
        yield Static("SideQuest — AI Dungeon Master", id="info-bar")

    def append_narrative(self, text: str, *, speaker: str | None = None) -> None:
        """Append a message to the narrative panel.

        Args:
            text: The message content (supports Rich markup).
            speaker: Optional speaker label (e.g. "narrator", "dm", "system").
        """
        narrative = self.query_one("#narrative", RichLog)
        if speaker:
            narrative.write(f"[bold]{speaker}:[/bold] {text}")
        else:
            narrative.write(text)

    def clear_narrative(self) -> None:
        """Clear all content from the narrative panel."""
        narrative = self.query_one("#narrative", RichLog)
        narrative.clear()

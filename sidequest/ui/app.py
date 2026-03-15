"""SidequestApp — main Textual application with CSS-based panel layout."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from textual.app import App, ComposeResult
from textual.widgets import RichLog, Static

from sidequest.game.state import GameState
from sidequest.ui.command_input import CommandInput
from sidequest.ui.image_panel import ImagePanel
from sidequest.ui.party_status import PartyStatusPanel

if TYPE_CHECKING:
    from sidequest.orchestrator import Orchestrator


class SidequestApp(App):
    """Textual app for the SideQuest AI Dungeon Master UI."""

    TITLE = "SideQuest"
    CSS_PATH = Path(__file__).parent / "styles.css"

    def __init__(
        self,
        game_state: GameState | None = None,
        orchestrator: Orchestrator | None = None,
        **kwargs,
    ) -> None:
        super().__init__(**kwargs)
        self.game_state = game_state
        self.orchestrator = orchestrator

    def compose(self) -> ComposeResult:
        yield RichLog(id="narrative", markup=True, wrap=True, auto_scroll=True)
        yield PartyStatusPanel(game_state=self.game_state, id="party-status")
        yield CommandInput(id="input-widget")
        yield ImagePanel(id="image-panel")
        yield Static("SideQuest — AI Dungeon Master", id="info-bar")

    def on_command_input_submitted(self, event: CommandInput.Submitted) -> None:
        """Handle player command submission — route through orchestrator."""
        if self.orchestrator is None:
            return
        command = event.command
        self.append_narrative(command, speaker="you")
        try:
            response = self.orchestrator.handle_player_input(command)
            self.append_narrative(response, speaker="dm")
        except Exception:
            self.append_narrative(
                "[italic]Something went wrong. Try again.[/italic]",
                speaker="system",
            )
        self.query_one("#party-status", PartyStatusPanel).refresh_party()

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

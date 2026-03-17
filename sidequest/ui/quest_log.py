"""Quest Log Panel — reactive quest list from GameState.quest_log."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.widget import Widget
from textual.widgets import Label, Static

from sidequest.game.state import GameState


class QuestLogPanel(Widget):
    """Displays quests and their statuses from GameState.quest_log."""

    DEFAULT_CSS = """
    QuestLogPanel {
        height: 100%;
        width: 100%;
    }
    """

    def __init__(
        self,
        game_state: GameState | None = None,
        *,
        id: str | None = None,
    ) -> None:
        super().__init__(id=id)
        self._game_state = game_state or GameState()

    @property
    def game_state(self) -> GameState:
        return self._game_state

    @game_state.setter
    def game_state(self, value: GameState) -> None:
        self._game_state = value

    def compose(self) -> ComposeResult:
        yield from self._build_entries()

    def _build_entries(self) -> list[Widget]:
        quests = self._game_state.quest_log
        if not quests:
            return [Static("No quests yet")]
        entries: list[Widget] = []
        for title, status in quests.items():
            entries.append(Label(f"{title} — {status}"))
        return entries

    def on_quest_log_changed(self, event: object) -> None:
        """Handle QuestLogChanged message — refresh quest display."""
        self.refresh_quests()

    def refresh_quests(self) -> None:
        """Re-render the panel to reflect current GameState."""
        self.query("Label, Static").remove()
        for widget in self._build_entries():
            self.mount(widget)

    def render(self) -> str:
        """Return a text representation for testing."""
        quests = self._game_state.quest_log
        if not quests:
            return "No quests yet"
        lines = []
        for title, status in quests.items():
            lines.append(f"{title} — {status}")
        return "\n".join(lines)

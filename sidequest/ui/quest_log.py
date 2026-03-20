"""Quest Log Panel — reactive quest list from GameState.quest_log."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.widget import Widget
from textual.widgets import Label, Static

from sidequest.game.state import GameState

_COMPLETED_STATUSES = frozenset({"completed", "done", "finished", "failed"})


class QuestLogPanel(Widget):
    """Displays active quests with a completed count from GameState.quest_log."""

    DEFAULT_CSS = """
    QuestLogPanel {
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
        self.display = bool(self._game_state.quest_log)
        yield from self._build_entries()

    def _build_entries(self) -> list[Widget]:
        quests = self._game_state.quest_log
        if not quests:
            return [Static("No quests yet")]

        active: list[tuple[str, str]] = []
        completed_count = 0
        for title, status in quests.items():
            if status.lower() in _COMPLETED_STATUSES:
                completed_count += 1
            else:
                active.append((title, status))

        entries: list[Widget] = []
        for title, status in active:
            entries.append(Label(f"{title} — {status}"))

        if completed_count:
            entries.append(
                Static(f"[dim]{completed_count} quest{'s' if completed_count != 1 else ''} completed[/dim]")
            )

        if not entries:
            return [Static("[dim]All quests completed[/dim]")]

        return entries

    def on_quest_log_changed(self, event: object) -> None:
        """Handle QuestLogChanged message — refresh quest display."""
        self.refresh_quests()

    def refresh_quests(self) -> None:
        """Re-render the panel to reflect current GameState."""
        self.query("Label, Static").remove()
        for widget in self._build_entries():
            self.mount(widget)
        self.display = bool(self._game_state.quest_log)

    def render(self) -> str:
        """Return a text representation for testing."""
        quests = self._game_state.quest_log
        if not quests:
            return "No quests yet"

        active: list[tuple[str, str]] = []
        completed_count = 0
        for title, status in quests.items():
            if status.lower() in _COMPLETED_STATUSES:
                completed_count += 1
            else:
                active.append((title, status))

        lines = []
        for title, status in active:
            lines.append(f"{title} — {status}")
        if completed_count:
            lines.append(f"{completed_count} quest{'s' if completed_count != 1 else ''} completed")
        if not lines:
            return "All quests completed"
        return "\n".join(lines)

"""Party Status Panel — live HP bars from GameState."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.widget import Widget
from textual.widgets import Label, ProgressBar, Static

from sidequest.game.state import GameState


def hp_ratio(current: int, maximum: int) -> float:
    """Return HP as a float between 0.0 and 1.0."""
    if maximum <= 0:
        return 0.0
    return current / maximum


def format_hp(current: int, maximum: int) -> str:
    """Format HP as 'current/max'."""
    return f"{current}/{maximum}"


class PartyStatusPanel(Widget):
    """Displays live HP bars for each character in the party."""

    DEFAULT_CSS = """
    PartyStatusPanel {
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
        self._game_state = game_state or GameState(characters=[])

    @property
    def game_state(self) -> GameState:
        return self._game_state

    @game_state.setter
    def game_state(self, value: GameState) -> None:
        self._game_state = value

    def compose(self) -> ComposeResult:
        self.display = bool(self._game_state.characters)
        yield from self._build_entries()

    def _build_entries(self) -> list[Widget]:
        characters = self._game_state.characters
        if not characters:
            return [Static("No party members")]
        entries: list[Widget] = []
        for char in characters:
            pct = hp_ratio(char.hp, char.max_hp) * 100
            class_info = f" {char.char_class}" if char.char_class else ""
            level_info = f" Lv{char.level}" if char.level > 1 else ""
            label = Label(f"{char.name}{class_info}{level_info}  {format_hp(char.hp, char.max_hp)}")
            bar = ProgressBar(total=100, show_eta=False, show_percentage=False)
            bar.progress = pct
            entries.append(label)
            entries.append(bar)
        return entries

    def on_character_stats_changed(self, event: object) -> None:
        """Handle CharacterStatsChanged message — refresh party display."""
        self.refresh_party()

    def refresh_party(self) -> None:
        """Re-render the panel to reflect current GameState."""
        self.query("Label, ProgressBar, Static").remove()
        for widget in self._build_entries():
            self.mount(widget)
        self.display = bool(self._game_state.characters)

    def render(self) -> str:
        """Return a text representation for testing."""
        characters = self._game_state.characters
        if not characters:
            return "No party members"
        lines = []
        for char in characters:
            class_info = f" {char.char_class}" if char.char_class else ""
            level_info = f" Lv{char.level}" if char.level > 1 else ""
            lines.append(f"{char.name}{class_info}{level_info}  {format_hp(char.hp, char.max_hp)}")
        return "\n".join(lines)

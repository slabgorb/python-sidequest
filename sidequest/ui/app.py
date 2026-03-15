"""SidequestApp — main Textual application with CSS-based panel layout."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from textual.app import App, ComposeResult
from textual.theme import Theme
from textual.widgets import RichLog, Static

from sidequest.game.state import GameState
from sidequest.ui.command_input import CommandInput
from sidequest.ui.image_panel import ImagePanel
from sidequest.ui.party_status import PartyStatusPanel
from sidequest.ui.quest_log import QuestLogPanel

if TYPE_CHECKING:
    from sidequest.genre.models import GenreTheme
    from sidequest.orchestrator import Orchestrator


class _GenreThemeDescriptor:
    """Descriptor that stores a GenreTheme while letting Textual's theme system work."""

    def __set_name__(self, owner: type, name: str) -> None:
        self.attr = "_genre_theme"

    def __get__(self, obj: object, objtype: type | None = None) -> object:
        if obj is None:
            return self
        genre_theme = getattr(obj, self.attr, None)
        if genre_theme is not None:
            return genre_theme
        # Fall through to Textual's default theme name for init compatibility
        return "textual-dark"

    def __set__(self, obj: object, value: object) -> None:
        from sidequest.genre.models import GenreTheme

        if isinstance(value, GenreTheme):
            object.__setattr__(obj, self.attr, value)
        else:
            # Textual setting its own theme string — store it but keep genre theme
            if getattr(obj, self.attr, None) is None:
                object.__setattr__(obj, "_textual_theme", value)


class SidequestApp(App):
    """Textual app for the SideQuest AI Dungeon Master UI."""

    TITLE = "SideQuest"
    CSS_PATH = Path(__file__).parent / "styles.css"

    # Shadow Textual's reactive 'theme' with our descriptor
    theme = _GenreThemeDescriptor()

    def __init__(
        self,
        game_state: GameState | None = None,
        orchestrator: Orchestrator | None = None,
        theme: GenreTheme | None = None,
        **kwargs,
    ) -> None:
        # Pre-set _genre_theme so descriptor works during super().__init__()
        object.__setattr__(self, "_genre_theme", None)
        object.__setattr__(self, "_theme_css", "")
        super().__init__(**kwargs)
        self.game_state = game_state
        self.orchestrator = orchestrator
        if theme is not None:
            self.theme = theme
            from sidequest.ui.theme import generate_theme_css
            self._theme_css = generate_theme_css(theme)

    @property
    def current_theme(self) -> Theme:
        """Override to keep Textual internals working when genre theme is set."""
        fallback = self.get_theme("textual-dark")
        assert fallback is not None
        return fallback

    @property
    def css(self) -> str:
        """Append genre theme CSS to the base stylesheet."""
        base = super().css
        if self._theme_css:
            return base + "\n" + self._theme_css
        return base

    def compose(self) -> ComposeResult:
        yield RichLog(id="narrative", markup=True, wrap=True, auto_scroll=True)
        yield PartyStatusPanel(game_state=self.game_state, id="party-status")
        yield QuestLogPanel(game_state=self.game_state, id="quest-log")
        yield CommandInput(id="input-widget")
        yield ImagePanel(id="image-panel")
        yield Static("SideQuest — AI Dungeon Master", id="info-bar")

    def on_command_input_submitted(self, event: CommandInput.Submitted) -> None:
        """Handle player command submission — route through orchestrator."""
        command = event.command

        # Handle /party toggle before orchestrator routing
        if command.strip().lower() == "/party":
            self._toggle_character_sheet()
            return

        if self.orchestrator is None:
            return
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
        self.query_one("#quest-log", QuestLogPanel).refresh_quests()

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

    def _toggle_character_sheet(self) -> None:
        """Toggle the character sheet overlay on/off."""
        from sidequest.ui.character_sheet import CharacterSheetScreen

        # If character sheet is already showing, dismiss it
        if isinstance(self.screen, CharacterSheetScreen):
            self.pop_screen()
            return

        # Don't open sheet for empty party
        characters = self.game_state.characters if self.game_state else []
        if not characters:
            return

        self.push_screen(CharacterSheetScreen(characters=characters, index=0))

    def clear_narrative(self) -> None:
        """Clear all content from the narrative panel."""
        narrative = self.query_one("#narrative", RichLog)
        narrative.clear()

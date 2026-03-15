"""SidequestApp — main Textual application with CSS-based panel layout."""

from pathlib import Path

from textual.app import App, ComposeResult
from textual.widgets import Footer, Input, RichLog, Static


class SidequestApp(App):
    """Textual app for the SideQuest AI Dungeon Master UI."""

    TITLE = "SideQuest"
    CSS_PATH = Path(__file__).parent / "styles.css"

    def compose(self) -> ComposeResult:
        yield RichLog(id="narrative")
        yield Static("Party Status", id="party-status")
        yield Input(placeholder="What do you do?", id="input-widget")
        yield Static("", id="image-panel")
        yield Static("SideQuest — AI Dungeon Master", id="info-bar")

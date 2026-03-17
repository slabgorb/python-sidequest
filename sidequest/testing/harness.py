"""SidequestTestHarness — async context manager wrapping Textual Pilot."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from sidequest.game.state import GameState
from sidequest.ui.app import SidequestApp


class SidequestTestHarness:
    """Headless test harness for SidequestApp using Textual's Pilot.

    Usage::

        async with SidequestTestHarness(game_state=state) as harness:
            await harness.submit_command("look around")
            harness.assert_narrative_contains("cave")
    """

    DEFAULT_SIZE = (140, 40)

    def __init__(
        self,
        *,
        game_state: GameState | None = None,
        orchestrator: object | None = None,
        size: tuple[int, int] | None = None,
    ) -> None:
        self._game_state = game_state
        self._orchestrator = orchestrator
        self._size = size or self.DEFAULT_SIZE
        self.app: SidequestApp | None = None
        self.pilot = None
        self._ctx = None

    async def __aenter__(self) -> SidequestTestHarness:
        self.app = SidequestApp(
            game_state=self._game_state,
            orchestrator=self._orchestrator,
        )
        self._ctx = self.app.run_test(size=self._size)
        self.pilot = await self._ctx.__aenter__()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        if self._ctx is not None:
            await self._ctx.__aexit__(exc_type, exc_val, exc_tb)
        return None

    # -- Input simulation ---------------------------------------------------

    async def submit_command(self, text: str) -> None:
        """Type text into the command input and submit it."""
        from sidequest.ui.command_input import CommandInput

        cmd_input = self.app.query_one("#input-widget", CommandInput)
        cmd_input.submit_command(text)
        await self.pilot.pause()

    async def press_key(self, key: str) -> None:
        """Send a single keypress to the app."""
        await self.pilot.press(key)

    async def press_keys(self, *keys: str) -> None:
        """Send multiple keypresses sequentially."""
        for key in keys:
            await self.pilot.press(key)

    async def type_text(self, text: str) -> None:
        """Type text into the focused input without submitting."""
        from textual.widgets import Input

        # Find the inner Input inside CommandInput
        inputs = list(self.app.query(Input))
        if inputs:
            inputs[0].value = text
            await self.pilot.pause()

    def get_input_value(self) -> str:
        """Return the current value of the command input widget."""
        from textual.widgets import Input

        inputs = list(self.app.query(Input))
        if inputs:
            return inputs[0].value
        return ""

    # -- Panel verification -------------------------------------------------

    def get_narrative_text(self) -> str:
        """Return all narrative panel content as a single string."""
        from textual.containers import VerticalScroll
        from rich.text import Text

        narrative = self.app.query_one("#narrative", VerticalScroll)
        texts = []
        
        # Iterate through all child widgets in the VerticalScroll
        for child in narrative.children:
            # Get the rendered text from each widget
            if hasattr(child, 'render'):
                # For Markdown and Static widgets
                rendered = child.render()
                if rendered and hasattr(rendered, 'plain'):
                    texts.append(rendered.plain)
                elif isinstance(rendered, Text):
                    texts.append(rendered.plain)
            elif hasattr(child, 'text'):
                texts.append(child.text)
        
        return "\n".join(texts) if texts else ""

    def get_narrative_lines(self) -> list[str]:
        """Return narrative entries as a list of strings."""
        from textual.containers import VerticalScroll
        from rich.text import Text

        narrative = self.app.query_one("#narrative", VerticalScroll)
        lines = []
        
        # Each child widget is a message
        for child in narrative.children:
            if hasattr(child, 'render'):
                rendered = child.render()
                if rendered and hasattr(rendered, 'plain'):
                    text_content = rendered.plain
                    if text_content.strip():
                        lines.append(text_content)
                elif isinstance(rendered, Text):
                    text_content = rendered.plain
                    if text_content.strip():
                        lines.append(text_content)
            elif hasattr(child, 'text'):
                text_content = child.text
                if text_content.strip():
                    lines.append(text_content)
        
        return lines

    def get_party_names(self) -> list[str]:
        """Return character names displayed in the party panel."""
        if self.app.game_state is None:
            return []
        return [c.name for c in self.app.game_state.characters]

    def get_quest_entries(self) -> dict[str, str]:
        """Return quest log entries as {title: status}."""
        if self.app.game_state is None:
            return {}
        return dict(self.app.game_state.quest_log)

    def get_visible_panel_ids(self) -> set[str]:
        """Return the set of currently visible panel IDs."""
        panel_ids = (
            "narrative", "party-status", "quest-log", "turn-order",
            "action-bar", "input-widget", "image-panel", "audio-status",
            "info-bar",
        )
        visible = set()
        for pid in panel_ids:
            try:
                widget = self.app.query_one(f"#{pid}")
                if widget.display:
                    visible.add(pid)
            except Exception:
                pass
        return visible

    def assert_panel_visible(self, panel_id: str) -> None:
        """Assert that a panel is currently visible."""
        visible = self.get_visible_panel_ids()
        assert panel_id in visible, (
            f"Panel '{panel_id}' should be visible but is not. "
            f"Visible panels: {visible}"
        )

    def assert_panel_hidden(self, panel_id: str) -> None:
        """Assert that a panel is currently hidden."""
        visible = self.get_visible_panel_ids()
        assert panel_id not in visible, (
            f"Panel '{panel_id}' should be hidden but is visible. "
            f"Visible panels: {visible}"
        )

    def assert_narrative_contains(self, text: str) -> None:
        """Assert that the narrative panel contains the given text."""
        narrative = self.get_narrative_text()
        assert text in narrative, (
            f"Expected '{text}' in narrative, but got:\n{narrative}"
        )

    # -- Screen transitions -------------------------------------------------

    async def open_character_sheet(self) -> None:
        """Push the character sheet screen (no-op if party is empty)."""
        from sidequest.ui.character_sheet import CharacterSheetScreen

        characters = self.app.game_state.characters if self.app.game_state else []
        if not characters:
            return
        self.app.push_screen(CharacterSheetScreen(characters=characters, index=0))
        await self.pilot.pause()

    async def close_screen(self) -> None:
        """Pop the current overlay screen."""
        self.app.pop_screen()
        await self.pilot.pause()

    async def open_session_picker(self, *, saves_dir: Path) -> None:
        """Push the session picker screen."""
        from sidequest.ui.session_picker import SessionPickerScreen

        game_state = self.app.game_state
        self.app.push_screen(SessionPickerScreen(saves_dir=saves_dir, game_state=game_state))
        await self.pilot.pause()

    @property
    def current_screen_name(self) -> str:
        """Return the class name of the active screen."""
        return type(self.app.screen).__name__

    # -- Layout testing -----------------------------------------------------

    async def resize(self, width: int, height: int) -> None:
        """Resize the terminal and trigger responsive layout update."""
        await self.app.resize(width, height)
        await self.pilot.pause()

    # -- Persistence --------------------------------------------------------

    async def save_game(self, saves_dir: Path) -> None:
        """Save the current game state to the given directory."""
        if self.app.game_state is None:
            return

        ts = datetime.now()
        save_name = f"save_{ts.strftime('%Y%m%d_%H%M%S')}"
        slot = saves_dir / save_name
        slot.mkdir(parents=True, exist_ok=True)

        self.app.game_state.save(slot / "state.json")

        import json

        char_names = [c.name for c in self.app.game_state.characters]
        metadata = {
            "timestamp": ts.isoformat(),
            "character_names": char_names,
            "location": self.app.game_state.location,
            "save_name": save_name,
        }
        (slot / "metadata.json").write_text(json.dumps(metadata, indent=2))

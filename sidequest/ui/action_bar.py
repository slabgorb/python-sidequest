"""ActionBar — contextual combat action buttons."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.widget import Widget
from textual.widgets import Button

from sidequest.game.state import GameState


class ActionBar(Widget):
    """Displays clickable action buttons during combat."""

    DEFAULT_CSS = """
    ActionBar {
        height: auto;
        width: 100%;
        layout: horizontal;
    }
    ActionBar Button {
        margin: 0 1;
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
        self._mounted_actions: list[str] = []

    def compose(self) -> ComposeResult:
        for action in self._game_state.combat.available_actions:
            yield Button(action.capitalize(), name=action)
        self._mounted_actions = list(self._game_state.combat.available_actions)

    def refresh_actions(self) -> None:
        """Re-render buttons to reflect current available_actions."""
        new_actions = self._game_state.combat.available_actions
        # Remove buttons for actions no longer available
        for child in list(self.children):
            if isinstance(child, Button) and child.name not in new_actions:
                child.remove()
        # Add buttons for new actions
        for action in new_actions:
            if action not in self._mounted_actions:
                self.mount(Button(action.capitalize(), name=action))
        self._mounted_actions = list(new_actions)

    def render(self) -> str:
        """Text representation for testing."""
        actions = self._game_state.combat.available_actions
        if not actions:
            return ""
        return " | ".join(a.capitalize() for a in actions)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Post the action as a command when a button is clicked."""
        import logging

        action = event.button.name
        if action:
            from sidequest.ui.command_input import CommandInput

            try:
                input_widget = self.app.query_one("#input-widget", CommandInput)
                input_widget.submit_command(f"/{action}")
            except Exception as exc:
                logging.getLogger("sidequest").warning(
                    "ActionBar button press failed: %s", exc
                )

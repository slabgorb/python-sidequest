"""CommandInput widget — freeform text input with command history.

Story 4-4: Provides a text input that remembers submitted commands
and allows up/down arrow navigation through history.
"""

from __future__ import annotations

from dataclasses import dataclass

from textual import events
from textual.app import ComposeResult
from textual.message import Message
from textual.widget import Widget
from textual.widgets import Input


@dataclass
class CommandSubmitted:
    """Message emitted when a command is submitted."""

    command: str


class CommandHistory:
    """Maintains an ordered list of submitted commands with cursor navigation."""

    def __init__(self) -> None:
        self._commands: list[str] = []
        self._position: int = 0

    def __len__(self) -> int:
        return len(self._commands)

    def __iter__(self):
        return iter(self._commands)

    def add(self, command: str) -> None:
        self._commands.append(command)
        self._position = len(self._commands)

    def up(self) -> str:
        if not self._commands:
            return ""
        if self._position > 0:
            self._position -= 1
        return self._commands[self._position]

    def down(self) -> str:
        if not self._commands:
            return ""
        if self._position < len(self._commands):
            self._position += 1
        if self._position >= len(self._commands):
            return ""
        return self._commands[self._position]


class _HistoryInput(Input):
    """Inner Input subclass that intercepts up/down for history navigation."""

    def _on_paste(self, event: events.Paste) -> None:
        """Join multi-line paste into a single line before Input handles it."""
        if self.disabled:
            event.text = ""
            return
        if event.text and "\n" in event.text:
            joined = " ".join(
                line.strip() for line in event.text.splitlines() if line.strip()
            )
            event.text = joined

    async def _on_key(self, event) -> None:
        """Intercept up/down before Input handles them."""
        if event.key in ("up", "down"):
            parent = self.parent
            if isinstance(parent, CommandInput):
                if event.key == "up":
                    result = parent.history.up()
                else:
                    result = parent.history.down()
                self.value = result
                self.cursor_position = len(result)
                event.stop()
                event.prevent_default()
                return
        await super()._on_key(event)


class CommandInput(Widget):
    """Freeform text input with command history navigation."""

    can_focus = False
    can_focus_children = True

    class Submitted(Message):
        """Posted when a command is submitted via Enter."""

        def __init__(self, command: str) -> None:
            super().__init__()
            self.command = command

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.history = CommandHistory()
        self._on_command_submitted = None

    @property
    def on_command_submitted(self):
        return self._on_command_submitted

    @on_command_submitted.setter
    def on_command_submitted(self, callback):
        self._on_command_submitted = callback

    def compose(self) -> ComposeResult:
        yield _HistoryInput(placeholder="What do you do?")

    _DEFAULT_PLACEHOLDER = "What do you do?"
    _PROCESSING_PLACEHOLDER = "The Narrator council deliberates..."
    _LISTENING_PLACEHOLDER = "🎧 Listening..."

    def on_mount(self) -> None:
        inner = list(self.query(Input))[0]
        inner.focus()

    def set_processing(self) -> None:
        """Lock the input while the Narrator is thinking."""
        inner = list(self.query(Input))[0]
        inner.value = ""
        inner.placeholder = self._PROCESSING_PLACEHOLDER
        inner.disabled = True
        self.add_class("processing")
        self.remove_class("listening")

    def set_listening(self) -> None:
        """Show listening state — voice playback is active, prompt dims."""
        inner = list(self.query(Input))[0]
        inner.value = ""
        inner.placeholder = self._LISTENING_PLACEHOLDER
        inner.disabled = True
        self.add_class("listening")
        self.remove_class("processing")

    def set_ready(self) -> None:
        """Restore the input for the next command."""
        inner = list(self.query(Input))[0]
        inner.disabled = False
        inner.placeholder = self._DEFAULT_PLACEHOLDER
        inner.focus()
        self.remove_class("listening")
        self.remove_class("processing")

    def submit_command(self, command: str) -> None:
        """Programmatically submit a command (adds to history, posts message)."""
        text = command.strip()
        if not text:
            return
        self.history.add(text)
        msg = CommandSubmitted(command=text)
        if self._on_command_submitted:
            self._on_command_submitted(msg)
        self.post_message(self.Submitted(text))

    @property
    def value(self) -> str:
        """Return the current text in the inner input."""
        inner = list(self.query(Input))[0]
        return inner.value

    @value.setter
    def value(self, text: str) -> None:
        """Set the text of the inner input."""
        inner = list(self.query(Input))[0]
        inner.value = text

    async def action_submit(self) -> None:
        """Programmatically submit the current input value."""
        text = self.value.strip()
        if not text:
            return
        inner = list(self.query(Input))[0]
        inner.value = ""
        self.history.add(text)
        msg = CommandSubmitted(command=text)
        if self._on_command_submitted:
            self._on_command_submitted(msg)
        self.post_message(self.Submitted(text))

    def on_input_submitted(self, event: Input.Submitted) -> None:
        """Handle Enter key on the inner Input."""
        event.stop()
        text = event.value.strip()
        if not text:
            return
        inner = list(self.query(Input))[0]
        inner.value = ""
        self.history.add(text)
        msg = CommandSubmitted(command=text)
        if self._on_command_submitted:
            self._on_command_submitted(msg)
        self.post_message(self.Submitted(text))

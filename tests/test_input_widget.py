"""Tests for Input Widget — Freeform Text with History.

Story 4-4: Input Widget — Freeform Text with History and Slash Commands
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: Freeform text input widget that accepts player commands
  AC2: Command history navigation using up/down arrow keys
  AC3: Submit command on Enter key
  AC4: Integration with app's Input widget container
  AC5: Tests for input capture, history, and submission
"""

import pytest

from sidequest.ui.app import SidequestApp

pytestmark = pytest.mark.asyncio


# ---------------------------------------------------------------------------
# AC1: Freeform text input widget accepts player commands
# ---------------------------------------------------------------------------


class TestCommandInputWidget:
    """A dedicated CommandInput widget must exist and accept text."""

    def test_command_input_importable(self):
        """CommandInput should be importable from sidequest.ui.command_input."""
        from sidequest.ui.command_input import CommandInput

        assert CommandInput is not None

    def test_command_input_is_textual_widget(self):
        """CommandInput must be a Textual Widget subclass."""
        from textual.widget import Widget

        from sidequest.ui.command_input import CommandInput

        assert issubclass(CommandInput, Widget)

    async def test_command_input_renders_in_app(self):
        """CommandInput should mount and render without errors."""
        from sidequest.ui.command_input import CommandInput

        app = SidequestApp()
        async with app.run_test() as pilot:
            widget = CommandInput()
            await app.mount(widget)
            await pilot.pause()
            assert widget is not None

    async def test_command_input_has_text_input(self):
        """CommandInput should contain a text input field."""
        from textual.widgets import Input

        from sidequest.ui.command_input import CommandInput

        app = SidequestApp()
        async with app.run_test() as pilot:
            widget = CommandInput()
            await app.mount(widget)
            await pilot.pause()
            inputs = list(widget.query(Input))
            assert len(inputs) >= 1, "CommandInput should contain an Input widget"

    async def test_command_input_has_placeholder(self):
        """CommandInput's inner Input should have placeholder text."""
        from sidequest.ui.command_input import CommandInput

        app = SidequestApp()
        async with app.run_test() as pilot:
            widget = CommandInput()
            await app.mount(widget)
            await pilot.pause()
            from textual.widgets import Input

            inner = list(widget.query(Input))[0]
            assert inner.placeholder, "Input should have placeholder text"


# ---------------------------------------------------------------------------
# AC2: Command history navigation using up/down arrow keys
# ---------------------------------------------------------------------------


class TestCommandHistory:
    """CommandInput must maintain a history of submitted commands."""

    def test_command_history_importable(self):
        """CommandHistory should be importable."""
        from sidequest.ui.command_input import CommandHistory

        assert CommandHistory is not None

    def test_empty_history(self):
        """New history should be empty."""
        from sidequest.ui.command_input import CommandHistory

        history = CommandHistory()
        assert len(history) == 0

    def test_add_command_to_history(self):
        """Adding a command increases history length."""
        from sidequest.ui.command_input import CommandHistory

        history = CommandHistory()
        history.add("look around")
        assert len(history) == 1

    def test_history_preserves_order(self):
        """Commands are stored in submission order."""
        from sidequest.ui.command_input import CommandHistory

        history = CommandHistory()
        history.add("look around")
        history.add("go north")
        history.add("attack goblin")
        assert list(history) == ["look around", "go north", "attack goblin"]

    def test_navigate_up_returns_previous(self):
        """Pressing up once returns the most recent command."""
        from sidequest.ui.command_input import CommandHistory

        history = CommandHistory()
        history.add("look around")
        history.add("go north")
        assert history.up() == "go north"

    def test_navigate_up_twice(self):
        """Pressing up twice returns the second-most-recent command."""
        from sidequest.ui.command_input import CommandHistory

        history = CommandHistory()
        history.add("look around")
        history.add("go north")
        history.up()  # "go north"
        assert history.up() == "look around"

    def test_navigate_up_at_top_stays(self):
        """Pressing up past the oldest command stays at the oldest."""
        from sidequest.ui.command_input import CommandHistory

        history = CommandHistory()
        history.add("look around")
        history.up()  # "look around"
        assert history.up() == "look around"  # stays at top

    def test_navigate_down_returns_newer(self):
        """Pressing down after up returns a newer command."""
        from sidequest.ui.command_input import CommandHistory

        history = CommandHistory()
        history.add("look around")
        history.add("go north")
        history.up()  # "go north"
        history.up()  # "look around"
        assert history.down() == "go north"

    def test_navigate_down_past_newest_returns_empty(self):
        """Pressing down past the newest command returns empty string."""
        from sidequest.ui.command_input import CommandHistory

        history = CommandHistory()
        history.add("look around")
        history.up()  # "look around"
        assert history.down() == ""

    def test_reset_position_after_add(self):
        """Adding a new command resets navigation to the end."""
        from sidequest.ui.command_input import CommandHistory

        history = CommandHistory()
        history.add("look around")
        history.add("go north")
        history.up()  # "go north"
        history.up()  # "look around"
        history.add("attack goblin")
        assert history.up() == "attack goblin"

    def test_empty_history_up_returns_empty(self):
        """Navigating up on empty history returns empty string."""
        from sidequest.ui.command_input import CommandHistory

        history = CommandHistory()
        assert history.up() == ""

    def test_empty_history_down_returns_empty(self):
        """Navigating down on empty history returns empty string."""
        from sidequest.ui.command_input import CommandHistory

        history = CommandHistory()
        assert history.down() == ""

    def test_duplicate_commands_stored(self):
        """Duplicate commands should be stored (shell-like behavior)."""
        from sidequest.ui.command_input import CommandHistory

        history = CommandHistory()
        history.add("look")
        history.add("look")
        assert len(history) == 2


# ---------------------------------------------------------------------------
# AC2 (continued): Up/down arrow keys in the widget
# ---------------------------------------------------------------------------


class TestCommandInputKeyNavigation:
    """Up/down arrow keys navigate history in the CommandInput widget."""

    async def test_up_arrow_populates_input(self):
        """Pressing up arrow should populate input with previous command."""
        from sidequest.ui.command_input import CommandInput

        app = SidequestApp()
        async with app.run_test() as pilot:
            widget = CommandInput()
            await app.mount(widget)
            await pilot.pause()

            # Simulate submitting commands first
            widget.submit_command("look around")
            widget.submit_command("go north")
            await pilot.pause()

            # Press up arrow
            await pilot.press("up")
            from textual.widgets import Input

            inner = list(widget.query(Input))[0]
            assert inner.value == "go north"

    async def test_down_arrow_navigates_forward(self):
        """Pressing down after up navigates forward in history."""
        from sidequest.ui.command_input import CommandInput

        app = SidequestApp()
        async with app.run_test() as pilot:
            widget = CommandInput()
            await app.mount(widget)
            await pilot.pause()

            widget.submit_command("look around")
            widget.submit_command("go north")
            await pilot.pause()

            await pilot.press("up")  # "go north"
            await pilot.press("up")  # "look around"
            await pilot.press("down")  # "go north"

            from textual.widgets import Input

            inner = list(widget.query(Input))[0]
            assert inner.value == "go north"

    async def test_up_arrow_on_empty_history_no_crash(self):
        """Pressing up with no history should not crash."""
        from sidequest.ui.command_input import CommandInput

        app = SidequestApp()
        async with app.run_test() as pilot:
            widget = CommandInput()
            await app.mount(widget)
            await pilot.pause()
            await pilot.press("up")
            # No crash is the assertion — widget still functional
            from textual.widgets import Input

            inner = list(widget.query(Input))[0]
            assert inner.value == ""


# ---------------------------------------------------------------------------
# AC3: Submit command on Enter key
# ---------------------------------------------------------------------------


class TestCommandSubmission:
    """Enter key submits the current input and clears it."""

    async def test_enter_submits_command(self):
        """Pressing Enter should emit a CommandSubmitted message."""
        from sidequest.ui.command_input import CommandInput

        app = SidequestApp()
        submitted = []

        async with app.run_test() as pilot:
            widget = CommandInput()
            await app.mount(widget)
            await pilot.pause()

            # Listen for the message
            widget.on_command_submitted = lambda msg: submitted.append(msg.command)

            from textual.widgets import Input

            inner = list(widget.query(Input))[0]
            inner.value = "attack the dragon"
            await pilot.press("enter")
            await pilot.pause()

            assert len(submitted) >= 1, "CommandSubmitted should have been emitted"
            assert submitted[0] == "attack the dragon"

    async def test_enter_clears_input(self):
        """After submitting, the input field should be cleared."""
        from sidequest.ui.command_input import CommandInput

        app = SidequestApp()
        async with app.run_test() as pilot:
            widget = CommandInput()
            await app.mount(widget)
            await pilot.pause()

            from textual.widgets import Input

            inner = list(widget.query(Input))[0]
            inner.value = "look around"
            await pilot.press("enter")
            await pilot.pause()

            assert inner.value == "", "Input should be cleared after submit"

    async def test_enter_adds_to_history(self):
        """Submitted command should be added to history."""
        from sidequest.ui.command_input import CommandInput

        app = SidequestApp()
        async with app.run_test() as pilot:
            widget = CommandInput()
            await app.mount(widget)
            await pilot.pause()

            from textual.widgets import Input

            inner = list(widget.query(Input))[0]
            inner.value = "go north"
            await pilot.press("enter")
            await pilot.pause()

            # Now up arrow should recall the command
            await pilot.press("up")
            assert inner.value == "go north"

    async def test_empty_enter_does_not_submit(self):
        """Pressing Enter with empty input should not submit."""
        from sidequest.ui.command_input import CommandInput

        app = SidequestApp()
        async with app.run_test() as pilot:
            widget = CommandInput()
            await app.mount(widget)
            await pilot.pause()

            # Submit with empty input
            await pilot.press("enter")
            await pilot.pause()

            # History should remain empty
            assert len(widget.history) == 0, "Empty commands should not be submitted"

    async def test_whitespace_only_does_not_submit(self):
        """Pressing Enter with only whitespace should not submit."""
        from sidequest.ui.command_input import CommandInput

        app = SidequestApp()
        async with app.run_test() as pilot:
            widget = CommandInput()
            await app.mount(widget)
            await pilot.pause()

            from textual.widgets import Input

            inner = list(widget.query(Input))[0]
            inner.value = "   "
            await pilot.press("enter")
            await pilot.pause()

            assert len(widget.history) == 0, (
                "Whitespace-only commands should not be submitted"
            )


# ---------------------------------------------------------------------------
# AC3 (continued): CommandSubmitted message
# ---------------------------------------------------------------------------


class TestCommandSubmittedMessage:
    """CommandSubmitted message should carry the command text."""

    def test_command_submitted_importable(self):
        """CommandSubmitted message class should be importable."""
        from sidequest.ui.command_input import CommandSubmitted

        assert CommandSubmitted is not None

    def test_command_submitted_has_command_attr(self):
        """CommandSubmitted should have a 'command' attribute."""
        from sidequest.ui.command_input import CommandSubmitted

        # The message should be constructable with a command
        msg = CommandSubmitted(command="test command")
        assert msg.command == "test command"


# ---------------------------------------------------------------------------
# AC4: Integration with app's Input widget container
# ---------------------------------------------------------------------------


class TestAppIntegration:
    """CommandInput must replace the plain Input in SidequestApp."""

    async def test_app_uses_command_input_widget(self):
        """The #input-widget slot should now be a CommandInput, not plain Input."""
        from sidequest.ui.command_input import CommandInput

        app = SidequestApp()
        async with app.run_test() as pilot:
            widget = pilot.app.query_one("#input-widget")
            assert isinstance(widget, CommandInput), (
                f"Expected CommandInput, got {type(widget).__name__}"
            )

    async def test_app_receives_command_submitted(self):
        """App should be able to handle CommandSubmitted messages from the widget."""
        app = SidequestApp()
        async with app.run_test() as pilot:
            widget = pilot.app.query_one("#input-widget")
            from textual.widgets import Input

            # Find the inner input and type + submit
            inner = list(widget.query(Input))[0]
            inner.value = "hello world"
            await pilot.press("enter")
            await pilot.pause()
            # Should not crash — app handles the message gracefully

    async def test_input_widget_positioned_in_layout(self):
        """CommandInput should be positioned below the narrative panel."""
        app = SidequestApp()
        async with app.run_test(size=(120, 40)) as pilot:
            widget = pilot.app.query_one("#input-widget")
            narrative = pilot.app.query_one("#narrative")
            # Input should be below narrative
            assert widget.region.y >= narrative.region.y, (
                "Input widget should be positioned below the narrative panel"
            )

    async def test_all_panels_still_present(self):
        """Swapping Input for CommandInput should not break other panels."""
        app = SidequestApp()
        async with app.run_test() as pilot:
            panel_ids = [
                "#narrative",
                "#party-status",
                "#input-widget",
                "#image-panel",
                "#info-bar",
            ]
            for pid in panel_ids:
                widget = pilot.app.query_one(pid)
                assert widget is not None, f"Panel {pid} not found"


# ---------------------------------------------------------------------------
# AC5: Full integration — multi-command sequence
# ---------------------------------------------------------------------------


class TestFullIntegration:
    """End-to-end tests for typing, submitting, and recalling commands."""

    async def test_type_submit_recall_cycle(self):
        """Type a command, submit, then recall with up arrow."""
        from sidequest.ui.command_input import CommandInput

        app = SidequestApp()
        async with app.run_test() as pilot:
            widget = pilot.app.query_one("#input-widget")
            assert isinstance(widget, CommandInput)

            from textual.widgets import Input

            inner = list(widget.query(Input))[0]

            # Type and submit three commands
            for cmd in ["look around", "go north", "attack goblin"]:
                inner.value = cmd
                await pilot.press("enter")
                await pilot.pause()

            # Input should be clear
            assert inner.value == ""

            # Navigate history
            await pilot.press("up")
            assert inner.value == "attack goblin"
            await pilot.press("up")
            assert inner.value == "go north"
            await pilot.press("up")
            assert inner.value == "look around"

            # Navigate back down
            await pilot.press("down")
            assert inner.value == "go north"

    async def test_submit_multiple_then_new_command(self):
        """After recalling history, typing new text replaces it."""
        from sidequest.ui.command_input import CommandInput

        app = SidequestApp()
        async with app.run_test() as pilot:
            widget = pilot.app.query_one("#input-widget")
            assert isinstance(widget, CommandInput)

            from textual.widgets import Input

            inner = list(widget.query(Input))[0]

            inner.value = "look around"
            await pilot.press("enter")
            await pilot.pause()

            # Recall it
            await pilot.press("up")
            assert inner.value == "look around"

            # Type something new (overwrite)
            inner.value = "cast fireball"
            await pilot.press("enter")
            await pilot.pause()

            # History should have both
            assert len(widget.history) == 2


# ---------------------------------------------------------------------------
# AC6: Multi-line paste and dictation support (Story 8-27)
# ---------------------------------------------------------------------------


class TestMultiLinePaste:
    """Pasting multi-line text should preserve all content, joined with spaces."""

    async def test_paste_single_line_preserved(self):
        """Pasting a single line should work as before (baseline)."""
        from textual.events import Paste
        from textual.widgets import Input

        from sidequest.ui.command_input import CommandInput

        app = SidequestApp()
        async with app.run_test() as pilot:
            widget = CommandInput()
            await app.mount(widget)
            await pilot.pause()

            inner = list(widget.query(Input))[0]
            inner.post_message(Paste("look around"))
            await pilot.pause()

            assert inner.value == "look around"

    async def test_paste_multiline_joined_with_spaces(self):
        """Pasting multi-line text should join lines with spaces, not truncate."""
        from textual.events import Paste
        from textual.widgets import Input

        from sidequest.ui.command_input import CommandInput

        app = SidequestApp()
        async with app.run_test() as pilot:
            widget = CommandInput()
            await app.mount(widget)
            await pilot.pause()

            inner = list(widget.query(Input))[0]
            inner.post_message(Paste("I want to\nattack the dragon"))
            await pilot.pause()

            assert inner.value == "I want to attack the dragon", (
                f"Multi-line paste should join with spaces, got: {inner.value!r}"
            )

    async def test_paste_three_lines_all_preserved(self):
        """Pasting three lines should join all three with spaces."""
        from textual.events import Paste
        from textual.widgets import Input

        from sidequest.ui.command_input import CommandInput

        app = SidequestApp()
        async with app.run_test() as pilot:
            widget = CommandInput()
            await app.mount(widget)
            await pilot.pause()

            inner = list(widget.query(Input))[0]
            inner.post_message(Paste("go north\nthen east\nthen south"))
            await pilot.pause()

            assert inner.value == "go north then east then south", (
                f"Three-line paste should join all lines, got: {inner.value!r}"
            )

    async def test_paste_blank_lines_stripped(self):
        """Blank lines in pasted text should be stripped before joining."""
        from textual.events import Paste
        from textual.widgets import Input

        from sidequest.ui.command_input import CommandInput

        app = SidequestApp()
        async with app.run_test() as pilot:
            widget = CommandInput()
            await app.mount(widget)
            await pilot.pause()

            inner = list(widget.query(Input))[0]
            inner.post_message(Paste("hello\n\nworld"))
            await pilot.pause()

            assert inner.value == "hello world", (
                f"Blank lines should be stripped, got: {inner.value!r}"
            )

    async def test_paste_crlf_line_endings(self):
        """Windows-style CRLF line endings should be handled correctly."""
        from textual.events import Paste
        from textual.widgets import Input

        from sidequest.ui.command_input import CommandInput

        app = SidequestApp()
        async with app.run_test() as pilot:
            widget = CommandInput()
            await app.mount(widget)
            await pilot.pause()

            inner = list(widget.query(Input))[0]
            inner.post_message(Paste("first line\r\nsecond line"))
            await pilot.pause()

            assert inner.value == "first line second line", (
                f"CRLF paste should be joined, got: {inner.value!r}"
            )

    async def test_paste_dictation_text_preserved(self):
        """Dictation tools like Vibe Whisper often produce multi-line text.
        The full dictated command should be preserved as a single input."""
        from textual.events import Paste
        from textual.widgets import Input

        from sidequest.ui.command_input import CommandInput

        app = SidequestApp()
        async with app.run_test() as pilot:
            widget = CommandInput()
            await app.mount(widget)
            await pilot.pause()

            inner = list(widget.query(Input))[0]
            dictated = "I want to cast fireball\nat the group of goblins\nnear the cave entrance"
            inner.post_message(Paste(dictated))
            await pilot.pause()

            expected = (
                "I want to cast fireball at the group of goblins near the cave entrance"
            )
            assert inner.value == expected, (
                f"Dictation text should be fully preserved, got: {inner.value!r}"
            )


class TestMultiLinePasteSubmission:
    """Submitting multi-line pasted content should send the full text."""

    async def test_submit_pasted_multiline_sends_full_text(self):
        """Enter after pasting multi-line text should submit the joined result."""
        from textual.events import Paste
        from textual.widgets import Input

        from sidequest.ui.command_input import CommandInput

        app = SidequestApp()
        submitted = []

        async with app.run_test() as pilot:
            widget = CommandInput()
            await app.mount(widget)
            await pilot.pause()

            widget.on_command_submitted = lambda msg: submitted.append(msg.command)

            inner = list(widget.query(Input))[0]
            inner.post_message(Paste("attack the\nred dragon"))
            await pilot.pause()

            await pilot.press("enter")
            await pilot.pause()

            assert len(submitted) >= 1, "Command should have been submitted"
            assert submitted[0] == "attack the red dragon", (
                f"Submitted command should be joined text, got: {submitted[0]!r}"
            )

    async def test_history_stores_joined_pasted_text(self):
        """Command history should store the joined version of pasted text."""
        from textual.events import Paste
        from textual.widgets import Input

        from sidequest.ui.command_input import CommandInput

        app = SidequestApp()
        async with app.run_test() as pilot:
            widget = CommandInput()
            await app.mount(widget)
            await pilot.pause()

            inner = list(widget.query(Input))[0]
            inner.post_message(Paste("look\naround"))
            await pilot.pause()

            await pilot.press("enter")
            await pilot.pause()

            # Recall from history
            await pilot.press("up")
            assert inner.value == "look around", (
                f"History should store joined text, got: {inner.value!r}"
            )

    async def test_history_works_after_paste_and_typed_commands(self):
        """History navigation should work across both typed and pasted commands."""
        from textual.events import Paste
        from textual.widgets import Input

        from sidequest.ui.command_input import CommandInput

        app = SidequestApp()
        async with app.run_test() as pilot:
            widget = CommandInput()
            await app.mount(widget)
            await pilot.pause()

            inner = list(widget.query(Input))[0]

            # Type a command
            inner.value = "go north"
            await pilot.press("enter")
            await pilot.pause()

            # Paste a multi-line command
            inner.post_message(Paste("cast fireball\nat the dragon"))
            await pilot.pause()
            await pilot.press("enter")
            await pilot.pause()

            # Type another command
            inner.value = "loot the body"
            await pilot.press("enter")
            await pilot.pause()

            # Navigate back through all three
            await pilot.press("up")
            assert inner.value == "loot the body"
            await pilot.press("up")
            assert inner.value == "cast fireball at the dragon"
            await pilot.press("up")
            assert inner.value == "go north"


class TestMultiLinePasteExistingBehavior:
    """Existing functionality must not regress when paste support is added."""

    async def test_placeholder_unchanged_after_paste_support(self):
        """Placeholder text should still display correctly."""
        from textual.widgets import Input

        from sidequest.ui.command_input import CommandInput

        app = SidequestApp()
        async with app.run_test() as pilot:
            widget = CommandInput()
            await app.mount(widget)
            await pilot.pause()

            inner = list(widget.query(Input))[0]
            assert inner.placeholder == "What do you do?"

    async def test_disable_enable_cycle_after_paste(self):
        """set_processing/set_ready cycle should still work after pasting."""
        from textual.events import Paste
        from textual.widgets import Input

        from sidequest.ui.command_input import CommandInput

        app = SidequestApp()
        async with app.run_test() as pilot:
            widget = CommandInput()
            await app.mount(widget)
            await pilot.pause()

            inner = list(widget.query(Input))[0]

            # Paste and submit
            inner.post_message(Paste("hello\nworld"))
            await pilot.pause()
            await pilot.press("enter")
            await pilot.pause()

            # Simulate processing cycle
            widget.set_processing()
            assert inner.disabled is True
            assert inner.placeholder == "The DM council deliberates..."

            widget.set_ready()
            assert inner.disabled is False
            assert inner.placeholder == "What do you do?"

    async def test_paste_into_disabled_input_ignored(self):
        """Pasting while input is disabled should not change the value."""
        from textual.events import Paste
        from textual.widgets import Input

        from sidequest.ui.command_input import CommandInput

        app = SidequestApp()
        async with app.run_test() as pilot:
            widget = CommandInput()
            await app.mount(widget)
            await pilot.pause()

            inner = list(widget.query(Input))[0]

            widget.set_processing()
            inner.post_message(Paste("sneaky\npaste"))
            await pilot.pause()

            assert inner.value == "", "Paste into disabled input should be ignored"

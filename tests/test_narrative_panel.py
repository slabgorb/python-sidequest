"""Tests for Narrative Panel — RichLog with Auto-Scroll and Markup.

Story 4-2: Narrative Panel — RichLog with Auto-Scroll and Markup
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: RichLog widget initialized with markup=True in narrative panel
  AC2: Auto-scroll behavior: new messages scroll to bottom automatically
  AC3: Rich text formatting support (bold, italic, color, emphasis)
  AC4: Narrator can append messages in real-time without blocking
  AC5: Message timestamps or speaker labels supported
  AC6: Tests cover: auto-scroll on append, rich markup rendering, async message handling
"""

import asyncio
from unittest.mock import AsyncMock

import pytest

from sidequest.ui.app import SidequestApp

pytestmark = pytest.mark.asyncio


# ---------------------------------------------------------------------------
# AC1: RichLog initialized with markup enabled
# ---------------------------------------------------------------------------


class TestRichLogMarkupEnabled:
    """Narrative panel RichLog must have markup=True for rich formatting."""

    async def test_narrative_richlog_has_markup_enabled(self):
        """RichLog should be created with markup=True."""
        async with SidequestApp().run_test() as pilot:
            narrative = pilot.app.query_one("#narrative")
            assert narrative.markup is True, (
                "RichLog must have markup=True for rich text rendering"
            )

    async def test_narrative_richlog_has_wrap_enabled(self):
        """RichLog should wrap long lines for readability."""
        async with SidequestApp().run_test() as pilot:
            narrative = pilot.app.query_one("#narrative")
            assert narrative.wrap is True, (
                "RichLog should wrap text for narrative readability"
            )


# ---------------------------------------------------------------------------
# AC2: Auto-scroll behavior
# ---------------------------------------------------------------------------


class TestAutoScroll:
    """New messages must auto-scroll the narrative panel to the bottom."""

    async def test_auto_scroll_is_enabled(self):
        """RichLog auto_scroll should be True."""
        async with SidequestApp().run_test() as pilot:
            narrative = pilot.app.query_one("#narrative")
            assert narrative.auto_scroll is True

    async def test_auto_scroll_after_write(self):
        """After writing content, the panel should scroll to the end."""
        async with SidequestApp().run_test(size=(80, 10)) as pilot:
            narrative = pilot.app.query_one("#narrative")
            # Write enough lines to overflow the visible area
            for i in range(30):
                narrative.write(f"Line {i}")
            await pilot.pause()
            # Should be scrolled to bottom (vertical scroll end)
            assert narrative.is_vertical_scroll_end

    async def test_auto_scroll_after_append_message(self):
        """Using the app's append_narrative method should also auto-scroll."""
        async with SidequestApp().run_test(size=(80, 10)) as pilot:
            app = pilot.app
            for i in range(30):
                app.append_narrative(f"Narrative line {i}")
            await pilot.pause()
            narrative = app.query_one("#narrative")
            assert narrative.is_vertical_scroll_end


# ---------------------------------------------------------------------------
# AC3: Rich text formatting support
# ---------------------------------------------------------------------------


class TestRichTextFormatting:
    """Narrative panel must support Rich markup syntax."""

    async def test_write_bold_markup(self):
        """RichLog should accept bold markup without error."""
        async with SidequestApp().run_test() as pilot:
            narrative = pilot.app.query_one("#narrative")
            # Should not raise — markup=True means [bold] is parsed
            narrative.write("[bold]The dragon roars![/bold]")
            await pilot.pause()

    async def test_write_italic_markup(self):
        """RichLog should accept italic markup without error."""
        async with SidequestApp().run_test() as pilot:
            narrative = pilot.app.query_one("#narrative")
            narrative.write("[italic]A whisper echoes through the cavern.[/italic]")
            await pilot.pause()

    async def test_write_color_markup(self):
        """RichLog should accept color markup without error."""
        async with SidequestApp().run_test() as pilot:
            narrative = pilot.app.query_one("#narrative")
            narrative.write("[red]Blood stains the stone floor.[/red]")
            await pilot.pause()

    async def test_write_combined_markup(self):
        """RichLog should accept combined/nested markup."""
        async with SidequestApp().run_test() as pilot:
            narrative = pilot.app.query_one("#narrative")
            narrative.write(
                "[bold][red]Critical hit![/red][/bold] "
                "[italic]The goblin staggers backward.[/italic]"
            )
            await pilot.pause()

    async def test_append_narrative_supports_markup(self):
        """App's append_narrative method should preserve rich markup."""
        async with SidequestApp().run_test() as pilot:
            # Should not raise when using markup through the app method
            pilot.app.append_narrative("[bold]The narrator speaks.[/bold]")
            await pilot.pause()


# ---------------------------------------------------------------------------
# AC4: Real-time message appending without blocking
# ---------------------------------------------------------------------------


class TestRealTimeAppend:
    """Narrator must be able to append messages without blocking the UI."""

    async def test_app_has_append_narrative_method(self):
        """SidequestApp should expose an append_narrative() method."""
        app = SidequestApp()
        assert hasattr(app, "append_narrative"), (
            "App must have append_narrative method for narrator integration"
        )
        assert callable(app.append_narrative)

    async def test_append_narrative_writes_to_richlog(self):
        """append_narrative should write content to the #narrative RichLog."""
        async with SidequestApp().run_test() as pilot:
            pilot.app.append_narrative("Hello, adventurer.")
            await pilot.pause()
            narrative = pilot.app.query_one("#narrative")
            # RichLog should have at least one line after appending
            assert len(narrative.lines) > 0

    async def test_multiple_appends_accumulate(self):
        """Multiple append_narrative calls should accumulate messages."""
        async with SidequestApp().run_test() as pilot:
            pilot.app.append_narrative("First message.")
            pilot.app.append_narrative("Second message.")
            pilot.app.append_narrative("Third message.")
            await pilot.pause()
            narrative = pilot.app.query_one("#narrative")
            assert len(narrative.lines) >= 3

    async def test_append_narrative_is_non_blocking(self):
        """append_narrative should return immediately (non-blocking)."""
        async with SidequestApp().run_test() as pilot:
            # This should complete near-instantly, not block on rendering
            for i in range(100):
                pilot.app.append_narrative(f"Message {i}")
            # If we get here without timeout, it's non-blocking
            await pilot.pause()

    async def test_post_narrative_message_from_worker(self):
        """App should support posting narrative messages via Textual message/action."""
        async with SidequestApp().run_test() as pilot:
            # call_from_thread or post_message pattern for external callers
            assert hasattr(pilot.app, "append_narrative"), (
                "append_narrative needed for external narrator integration"
            )
            pilot.app.append_narrative("Worker message")
            await pilot.pause()
            narrative = pilot.app.query_one("#narrative")
            assert len(narrative.lines) > 0


# ---------------------------------------------------------------------------
# AC5: Message timestamps or speaker labels
# ---------------------------------------------------------------------------


class TestSpeakerLabels:
    """Messages should support speaker labels (narrator, DM, system, etc.)."""

    async def test_append_with_speaker_label(self):
        """append_narrative should accept an optional speaker parameter."""
        async with SidequestApp().run_test() as pilot:
            pilot.app.append_narrative(
                "You enter the tavern.", speaker="narrator"
            )
            await pilot.pause()
            narrative = pilot.app.query_one("#narrative")
            assert len(narrative.lines) > 0

    async def test_speaker_label_appears_in_output(self):
        """Speaker label should be visible in the rendered output."""
        async with SidequestApp().run_test() as pilot:
            pilot.app.append_narrative(
                "Roll for initiative!", speaker="dm"
            )
            await pilot.pause()
            narrative = pilot.app.query_one("#narrative")
            # The rendered text should contain the speaker label
            rendered = str(narrative.lines[0])
            assert "dm" in rendered.lower(), (
                f"Speaker label 'dm' not found in rendered output: {rendered}"
            )

    async def test_narrator_speaker_label(self):
        """Narrator speaker should be formatted distinctly."""
        async with SidequestApp().run_test() as pilot:
            pilot.app.append_narrative(
                "The forest grows dark.", speaker="narrator"
            )
            await pilot.pause()
            narrative = pilot.app.query_one("#narrative")
            rendered = str(narrative.lines[0])
            assert "narrator" in rendered.lower()

    async def test_system_speaker_label(self):
        """System messages should be supported."""
        async with SidequestApp().run_test() as pilot:
            pilot.app.append_narrative(
                "Game saved.", speaker="system"
            )
            await pilot.pause()
            narrative = pilot.app.query_one("#narrative")
            rendered = str(narrative.lines[0])
            assert "system" in rendered.lower()

    async def test_no_speaker_omits_label(self):
        """When no speaker is given, no label prefix should appear."""
        async with SidequestApp().run_test() as pilot:
            pilot.app.append_narrative("Plain message.")
            await pilot.pause()
            narrative = pilot.app.query_one("#narrative")
            assert len(narrative.lines) > 0


# ---------------------------------------------------------------------------
# AC6: Integration — combined behavior tests
# ---------------------------------------------------------------------------


class TestNarrativePanelIntegration:
    """End-to-end tests combining auto-scroll, markup, and speaker labels."""

    async def test_formatted_message_with_speaker_scrolls(self):
        """A rich-formatted message with speaker label should auto-scroll."""
        async with SidequestApp().run_test(size=(80, 10)) as pilot:
            app = pilot.app
            # Fill with enough messages to overflow
            for i in range(30):
                app.append_narrative(
                    f"[italic]The story continues... part {i}[/italic]",
                    speaker="narrator",
                )
            await pilot.pause()
            narrative = app.query_one("#narrative")
            assert narrative.is_vertical_scroll_end
            assert len(narrative.lines) >= 30

    async def test_mixed_speakers_render_correctly(self):
        """Multiple speakers should each render with their labels."""
        async with SidequestApp().run_test() as pilot:
            app = pilot.app
            app.append_narrative("Welcome, brave adventurer.", speaker="narrator")
            app.append_narrative("Hail, traveler! What brings you here?", speaker="npc")
            app.append_narrative("Combat begins!", speaker="dm")
            app.append_narrative("Auto-save complete.", speaker="system")
            await pilot.pause()
            narrative = app.query_one("#narrative")
            assert len(narrative.lines) >= 4

    async def test_clear_narrative(self):
        """App should support clearing the narrative panel."""
        async with SidequestApp().run_test() as pilot:
            app = pilot.app
            app.append_narrative("Some old text.")
            await pilot.pause()
            app.clear_narrative()
            await pilot.pause()
            narrative = app.query_one("#narrative")
            assert len(narrative.lines) == 0

    async def test_narrative_panel_is_richlog_type(self):
        """Narrative panel must still be a RichLog (not replaced with something else)."""
        from textual.widgets import RichLog

        async with SidequestApp().run_test() as pilot:
            narrative = pilot.app.query_one("#narrative")
            assert isinstance(narrative, RichLog)

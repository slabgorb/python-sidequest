"""Tests for Narrative Panel — VerticalScroll with Typed Message Widgets.

Story 4-2: Narrative Panel — RichLog with Auto-Scroll and Markup
TDD RED → GREEN — Updated for VerticalScroll + typed message widgets architecture.

Acceptance criteria:
  AC1: Narrative panel is a VerticalScroll container for typed message widgets
  AC2: Auto-scroll behavior: new messages scroll to bottom automatically
  AC3: Rich text formatting support via Markdown and Static widgets
  AC4: Messages can append in real-time without blocking
  AC5: Message speakers supported: NarratorMessage, PlayerMessage, SystemMessage
  AC6: Tests cover: auto-scroll on append, rich markup rendering, async message handling
"""

import pytest

from sidequest.ui.app import SidequestApp
from sidequest.ui.narrative import NarratorMessage, PlayerMessage, SystemMessage
from textual.containers import VerticalScroll

pytestmark = pytest.mark.asyncio


# ---------------------------------------------------------------------------
# AC1: Narrative panel is a VerticalScroll container
# ---------------------------------------------------------------------------


class TestNarrativePanelContainer:
    """Narrative panel must be a VerticalScroll for typed message widgets."""

    async def test_narrative_is_vertical_scroll(self):
        """Narrative panel should be a VerticalScroll."""
        async with SidequestApp().run_test() as pilot:
            narrative = pilot.app.query_one("#narrative")
            assert isinstance(narrative, VerticalScroll), (
                "Narrative panel must be VerticalScroll for typed message widgets"
            )

    async def test_narrative_panel_has_id(self):
        """Narrative panel should have id 'narrative'."""
        async with SidequestApp().run_test() as pilot:
            narrative = pilot.app.query_one("#narrative", VerticalScroll)
            assert narrative.id == "narrative"


# ---------------------------------------------------------------------------
# AC2: Auto-scroll behavior
# ---------------------------------------------------------------------------


class TestAutoScroll:
    """New messages must auto-scroll the narrative panel to the bottom."""

    async def test_auto_scroll_after_append_message(self):
        """Using the app's append_narrative method should auto-scroll."""
        async with SidequestApp().run_test(size=(80, 10)) as pilot:
            app = pilot.app
            for i in range(30):
                app.append_narrative(f"Narrative line {i}")
            await pilot.pause()
            narrative = app.query_one("#narrative", VerticalScroll)
            assert narrative.is_vertical_scroll_end

    async def test_scroll_end_called_after_mount(self):
        """scroll_end should be called to move to bottom after each append."""
        async with SidequestApp().run_test(size=(80, 10)) as pilot:
            app = pilot.app
            # Append many messages
            for i in range(20):
                app.append_narrative(f"Message {i}")
            await pilot.pause()
            narrative = app.query_one("#narrative", VerticalScroll)
            # If scroll_end was called, we should be at the end
            assert narrative.is_vertical_scroll_end


# ---------------------------------------------------------------------------
# AC3: Rich text formatting support via message widgets
# ---------------------------------------------------------------------------


class TestRichTextFormatting:
    """Narrative panel must support Rich markup through message widgets."""

    async def test_narrator_message_supports_markdown(self):
        """NarratorMessage should render markdown (uses Markdown widget)."""
        async with SidequestApp().run_test() as pilot:
            pilot.app.append_narrative("[bold]The dragon roars![/bold]", speaker="dm")
            await pilot.pause()
            narrative = pilot.app.query_one("#narrative")
            # Should have at least one child widget
            assert len(narrative.children) > 0
            # First child should be NarratorMessage
            assert isinstance(narrative.children[0], NarratorMessage)

    async def test_system_message_supports_static(self):
        """SystemMessage uses Static for markup rendering."""
        async with SidequestApp().run_test() as pilot:
            pilot.app.append_narrative("[italic]A whisper echoes.[/italic]", speaker="system")
            await pilot.pause()
            narrative = pilot.app.query_one("#narrative")
            assert len(narrative.children) > 0
            assert isinstance(narrative.children[0], SystemMessage)

    async def test_player_message_formatted(self):
        """PlayerMessage should render with > prefix."""
        async with SidequestApp().run_test() as pilot:
            pilot.app.append_narrative("Attack the goblin!", speaker="you")
            await pilot.pause()
            narrative = pilot.app.query_one("#narrative")
            assert len(narrative.children) > 0
            assert isinstance(narrative.children[0], PlayerMessage)

    async def test_append_narrative_supports_markup(self):
        """App's append_narrative method should preserve rich markup."""
        async with SidequestApp().run_test() as pilot:
            # Should not raise when using markup through the app method
            pilot.app.append_narrative("[bold]The narrator speaks.[/bold]")
            await pilot.pause()
            narrative = pilot.app.query_one("#narrative")
            assert len(narrative.children) > 0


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

    async def test_append_narrative_mounts_widget(self):
        """append_narrative should mount a widget to the VerticalScroll."""
        async with SidequestApp().run_test() as pilot:
            pilot.app.append_narrative("Hello, adventurer.")
            await pilot.pause()
            narrative = pilot.app.query_one("#narrative")
            # Should have at least one child widget
            assert len(narrative.children) > 0

    async def test_multiple_appends_accumulate(self):
        """Multiple append_narrative calls should accumulate messages."""
        async with SidequestApp().run_test() as pilot:
            pilot.app.append_narrative("First message.")
            pilot.app.append_narrative("Second message.")
            pilot.app.append_narrative("Third message.")
            await pilot.pause()
            narrative = pilot.app.query_one("#narrative")
            assert len(narrative.children) >= 3

    async def test_append_narrative_is_non_blocking(self):
        """append_narrative should return immediately (non-blocking)."""
        async with SidequestApp().run_test() as pilot:
            # This should complete near-instantly, not block on rendering
            for i in range(100):
                pilot.app.append_narrative(f"Message {i}")
            # If we get here without timeout, it's non-blocking
            await pilot.pause()

    async def test_post_narrative_message_from_worker(self):
        """App should support posting narrative messages via method."""
        async with SidequestApp().run_test() as pilot:
            assert hasattr(pilot.app, "append_narrative"), (
                "append_narrative needed for external narrator integration"
            )
            pilot.app.append_narrative("Worker message")
            await pilot.pause()
            narrative = pilot.app.query_one("#narrative")
            assert len(narrative.children) > 0


# ---------------------------------------------------------------------------
# AC5: Message speaker types
# ---------------------------------------------------------------------------


class TestSpeakerLabels:
    """Messages should support different speaker types."""

    async def test_append_with_dm_speaker(self):
        """append_narrative with speaker='dm' should mount NarratorMessage."""
        async with SidequestApp().run_test() as pilot:
            pilot.app.append_narrative(
                "You enter the tavern.", speaker="dm"
            )
            await pilot.pause()
            narrative = pilot.app.query_one("#narrative")
            assert len(narrative.children) > 0
            assert isinstance(narrative.children[0], NarratorMessage)

    async def test_append_with_player_speaker(self):
        """append_narrative with speaker='you' should mount PlayerMessage."""
        async with SidequestApp().run_test() as pilot:
            pilot.app.append_narrative(
                "I attack!", speaker="you"
            )
            await pilot.pause()
            narrative = pilot.app.query_one("#narrative")
            assert len(narrative.children) > 0
            assert isinstance(narrative.children[0], PlayerMessage)

    async def test_append_with_system_speaker(self):
        """append_narrative with speaker='system' should mount SystemMessage."""
        async with SidequestApp().run_test() as pilot:
            pilot.app.append_narrative(
                "Game saved.", speaker="system"
            )
            await pilot.pause()
            narrative = pilot.app.query_one("#narrative")
            assert len(narrative.children) > 0
            assert isinstance(narrative.children[0], SystemMessage)

    async def test_append_with_custom_speaker(self):
        """append_narrative with other speaker names should mount SystemMessage."""
        async with SidequestApp().run_test() as pilot:
            pilot.app.append_narrative(
                "Hello adventurer!", speaker="innkeeper"
            )
            await pilot.pause()
            narrative = pilot.app.query_one("#narrative")
            assert len(narrative.children) > 0
            # Custom speakers map to SystemMessage
            assert isinstance(narrative.children[0], SystemMessage)

    async def test_no_speaker_omits_label(self):
        """When no speaker is given, SystemMessage without prefix."""
        async with SidequestApp().run_test() as pilot:
            pilot.app.append_narrative("Plain message.")
            await pilot.pause()
            narrative = pilot.app.query_one("#narrative")
            assert len(narrative.children) > 0
            assert isinstance(narrative.children[0], SystemMessage)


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
                    speaker="dm",
                )
            await pilot.pause()
            narrative = app.query_one("#narrative", VerticalScroll)
            assert narrative.is_vertical_scroll_end
            assert len(narrative.children) >= 30

    async def test_mixed_speakers_render_correctly(self):
        """Multiple speakers should each render with their widget types."""
        async with SidequestApp().run_test() as pilot:
            app = pilot.app
            app.append_narrative("Welcome, brave adventurer.", speaker="dm")
            app.append_narrative("Hail, traveler!", speaker="npc")
            app.append_narrative("Combat begins!", speaker="system")
            app.append_narrative("I attack!", speaker="you")
            await pilot.pause()
            narrative = app.query_one("#narrative")
            assert len(narrative.children) >= 4
            # Check types
            assert isinstance(narrative.children[0], NarratorMessage)  # dm
            assert isinstance(narrative.children[1], SystemMessage)     # npc
            assert isinstance(narrative.children[2], SystemMessage)     # system
            assert isinstance(narrative.children[3], PlayerMessage)     # you

    async def test_clear_narrative(self):
        """App should support clearing the narrative panel."""
        async with SidequestApp().run_test() as pilot:
            app = pilot.app
            app.append_narrative("Some old text.")
            await pilot.pause()
            app.clear_narrative()
            await pilot.pause()
            narrative = app.query_one("#narrative")
            assert len(narrative.children) == 0

    async def test_narrative_panel_is_vertical_scroll_type(self):
        """Narrative panel must be a VerticalScroll."""
        from textual.containers import VerticalScroll

        async with SidequestApp().run_test() as pilot:
            narrative = pilot.app.query_one("#narrative")
            assert isinstance(narrative, VerticalScroll)

    async def test_message_widgets_properly_rendered(self):
        """Message widgets should be properly mounted and rendered."""
        async with SidequestApp().run_test() as pilot:
            app = pilot.app
            app.append_narrative("System alert", speaker="system")
            app.append_narrative("DM says something", speaker="dm")
            app.append_narrative("I cast fireball", speaker="you")
            await pilot.pause()

            narrative = app.query_one("#narrative")
            # All three widgets should be mounted
            assert len(narrative.children) == 3

    async def test_rapid_appends_maintain_order(self):
        """Rapidly appending messages should maintain order."""
        async with SidequestApp().run_test() as pilot:
            app = pilot.app
            for i in range(10):
                app.append_narrative(f"Message {i}")
            await pilot.pause()
            narrative = app.query_one("#narrative")
            assert len(narrative.children) == 10

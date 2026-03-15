"""Tests for Responsive Layout — Graceful Collapse on Smaller Terminals.

Story 4-11: Responsive Layout — Graceful Collapse on Smaller Terminals
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1:  Breakpoint constants defined for Wide/Medium/Narrow/Tiny thresholds
  AC2:  Wide (120+ cols) — all panels visible
  AC3:  Medium (80-119 cols) — image and quest log hidden
  AC4:  Narrow (60-79 cols) — image, quest log, and party status hidden
  AC5:  Tiny (<60 cols) — only narrative and input visible
  AC6:  Priority panels (narrative, input) always visible at every size
  AC7:  Terminal resize events trigger panel visibility updates
  AC8:  Combat mode — action bar remains visible even in constrained sizes
  AC9:  No layout crashes at extreme sizes (very small, very large)
  AC10: Hidden panels don't consume layout space (display=none, not just invisible)
"""

import pytest

from sidequest.ui.app import SidequestApp
from sidequest.game.state import GameState

pytestmark = pytest.mark.asyncio


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _combat_game_state() -> GameState:
    """Create a GameState with combat active for combat-related tests."""
    gs = GameState()
    gs.combat.in_combat = True
    gs.combat.turn_order = ["Hero", "Goblin"]
    gs.combat.current_turn = "Hero"
    gs.combat.available_actions = ["attack", "defend", "flee"]
    gs.combat.round_number = 1
    gs.combat.enemies = [{"name": "Goblin", "hp": 10, "max_hp": 10, "ac": 12}]
    return gs


# Panel IDs grouped by priority
PRIORITY_PANELS = ["#narrative", "#input-widget"]
OPTIONAL_PANELS = ["#image-panel", "#quest-log", "#party-status"]
COMBAT_PANELS = ["#action-bar", "#turn-order"]


# ---------------------------------------------------------------------------
# AC1: Breakpoint constants
# ---------------------------------------------------------------------------


class TestBreakpointConstants:
    """Breakpoint thresholds must be defined and importable."""

    def test_breakpoints_importable(self):
        """Responsive breakpoint constants should be importable from the app."""
        from sidequest.ui.responsive import (
            WIDE_MIN,
            MEDIUM_MIN,
            NARROW_MIN,
        )
        assert WIDE_MIN == 120
        assert MEDIUM_MIN == 80
        assert NARROW_MIN == 60

    def test_get_visible_panels_importable(self):
        """A function to compute visible panels from width should exist."""
        from sidequest.ui.responsive import get_visible_panels

        result = get_visible_panels(120)
        assert isinstance(result, set)


# ---------------------------------------------------------------------------
# AC2: Wide layout (120+ cols) — all panels visible
# ---------------------------------------------------------------------------


class TestWideLayout:
    """At 120+ columns, all panels should be visible."""

    async def test_all_optional_panels_visible_at_wide(self):
        """Image, quest log, and party status all visible at 120+ cols."""
        async with SidequestApp().run_test(size=(140, 40)) as pilot:
            await pilot.pause()
            for pid in OPTIONAL_PANELS:
                widget = pilot.app.query_one(pid)
                assert widget.display is True, (
                    f"{pid} should be visible at wide (140 cols)"
                )

    async def test_priority_panels_visible_at_wide(self):
        """Narrative and input always visible at wide."""
        async with SidequestApp().run_test(size=(140, 40)) as pilot:
            await pilot.pause()
            for pid in PRIORITY_PANELS:
                widget = pilot.app.query_one(pid)
                assert widget.display is True, (
                    f"{pid} should be visible at wide (140 cols)"
                )


# ---------------------------------------------------------------------------
# AC3: Medium layout (80-119 cols) — hide image and quest log
# ---------------------------------------------------------------------------


class TestMediumLayout:
    """At 80-119 columns, image and quest log should be hidden."""

    async def test_image_hidden_at_medium(self):
        """Image panel should be hidden at medium width."""
        async with SidequestApp().run_test(size=(100, 40)) as pilot:
            await pilot.pause()
            widget = pilot.app.query_one("#image-panel")
            assert widget.display is False, (
                "Image panel should be hidden at 100 cols (medium)"
            )

    async def test_quest_log_hidden_at_medium(self):
        """Quest log should be hidden at medium width."""
        async with SidequestApp().run_test(size=(100, 40)) as pilot:
            await pilot.pause()
            widget = pilot.app.query_one("#quest-log")
            assert widget.display is False, (
                "Quest log should be hidden at 100 cols (medium)"
            )

    async def test_party_status_visible_at_medium(self):
        """Party status should still be visible at medium width."""
        async with SidequestApp().run_test(size=(100, 40)) as pilot:
            await pilot.pause()
            widget = pilot.app.query_one("#party-status")
            assert widget.display is True, (
                "Party status should remain visible at 100 cols (medium)"
            )

    async def test_priority_panels_visible_at_medium(self):
        """Narrative and input always visible at medium."""
        async with SidequestApp().run_test(size=(100, 40)) as pilot:
            await pilot.pause()
            for pid in PRIORITY_PANELS:
                widget = pilot.app.query_one(pid)
                assert widget.display is True, (
                    f"{pid} should be visible at medium (100 cols)"
                )


# ---------------------------------------------------------------------------
# AC4: Narrow layout (60-79 cols) — hide image, quest log, party status
# ---------------------------------------------------------------------------


class TestNarrowLayout:
    """At 60-79 columns, image, quest log, and party status should be hidden."""

    async def test_image_hidden_at_narrow(self):
        async with SidequestApp().run_test(size=(70, 40)) as pilot:
            await pilot.pause()
            widget = pilot.app.query_one("#image-panel")
            assert widget.display is False, (
                "Image panel should be hidden at 70 cols (narrow)"
            )

    async def test_quest_log_hidden_at_narrow(self):
        async with SidequestApp().run_test(size=(70, 40)) as pilot:
            await pilot.pause()
            widget = pilot.app.query_one("#quest-log")
            assert widget.display is False, (
                "Quest log should be hidden at 70 cols (narrow)"
            )

    async def test_party_status_hidden_at_narrow(self):
        async with SidequestApp().run_test(size=(70, 40)) as pilot:
            await pilot.pause()
            widget = pilot.app.query_one("#party-status")
            assert widget.display is False, (
                "Party status should be hidden at 70 cols (narrow)"
            )

    async def test_priority_panels_visible_at_narrow(self):
        """Narrative and input always visible at narrow."""
        async with SidequestApp().run_test(size=(70, 40)) as pilot:
            await pilot.pause()
            for pid in PRIORITY_PANELS:
                widget = pilot.app.query_one(pid)
                assert widget.display is True, (
                    f"{pid} should be visible at narrow (70 cols)"
                )


# ---------------------------------------------------------------------------
# AC5: Tiny layout (<60 cols) — only narrative and input
# ---------------------------------------------------------------------------


class TestTinyLayout:
    """At <60 columns, only narrative and input should be visible."""

    async def test_all_optional_panels_hidden_at_tiny(self):
        """All optional panels hidden at tiny width."""
        async with SidequestApp().run_test(size=(50, 30)) as pilot:
            await pilot.pause()
            for pid in OPTIONAL_PANELS:
                widget = pilot.app.query_one(pid)
                assert widget.display is False, (
                    f"{pid} should be hidden at 50 cols (tiny)"
                )

    async def test_priority_panels_visible_at_tiny(self):
        """Narrative and input always visible even at tiny."""
        async with SidequestApp().run_test(size=(50, 30)) as pilot:
            await pilot.pause()
            for pid in PRIORITY_PANELS:
                widget = pilot.app.query_one(pid)
                assert widget.display is True, (
                    f"{pid} should be visible at tiny (50 cols)"
                )

    async def test_info_bar_hidden_at_tiny(self):
        """Info bar should be hidden at tiny to save vertical space."""
        async with SidequestApp().run_test(size=(50, 30)) as pilot:
            await pilot.pause()
            widget = pilot.app.query_one("#info-bar")
            assert widget.display is False, (
                "Info bar should be hidden at 50 cols (tiny)"
            )


# ---------------------------------------------------------------------------
# AC6: Priority panels always visible (redundant but explicit)
# ---------------------------------------------------------------------------


class TestPriorityPanelsAlwaysVisible:
    """Narrative and input must remain visible at every breakpoint."""

    @pytest.mark.parametrize("width", [140, 100, 70, 50, 30])
    async def test_narrative_visible_at_all_widths(self, width):
        async with SidequestApp().run_test(size=(width, 30)) as pilot:
            await pilot.pause()
            widget = pilot.app.query_one("#narrative")
            assert widget.display is True, (
                f"Narrative must be visible at {width} cols"
            )

    @pytest.mark.parametrize("width", [140, 100, 70, 50, 30])
    async def test_input_visible_at_all_widths(self, width):
        async with SidequestApp().run_test(size=(width, 30)) as pilot:
            await pilot.pause()
            widget = pilot.app.query_one("#input-widget")
            assert widget.display is True, (
                f"Input must be visible at {width} cols"
            )


# ---------------------------------------------------------------------------
# AC7: Terminal resize triggers visibility updates
# ---------------------------------------------------------------------------


class TestResizeTriggersUpdate:
    """Resizing the terminal should dynamically show/hide panels."""

    async def test_resize_wide_to_narrow_hides_panels(self):
        """Shrinking from wide to narrow should hide optional panels."""
        async with SidequestApp().run_test(size=(140, 40)) as pilot:
            await pilot.pause()
            # All optional panels visible at wide
            for pid in OPTIONAL_PANELS:
                assert pilot.app.query_one(pid).display is True

            # Resize to narrow
            await pilot.app.resize(70, 40)
            await pilot.pause()

            # Optional panels should now be hidden
            for pid in OPTIONAL_PANELS:
                assert pilot.app.query_one(pid).display is False, (
                    f"{pid} should hide after resize to 70 cols"
                )

    async def test_resize_narrow_to_wide_shows_panels(self):
        """Growing from narrow to wide should restore optional panels."""
        async with SidequestApp().run_test(size=(70, 40)) as pilot:
            await pilot.pause()
            # Optional panels hidden at narrow
            for pid in OPTIONAL_PANELS:
                assert pilot.app.query_one(pid).display is False

            # Resize to wide
            await pilot.app.resize(140, 40)
            await pilot.pause()

            # Optional panels should now be visible
            for pid in OPTIONAL_PANELS:
                assert pilot.app.query_one(pid).display is True, (
                    f"{pid} should reappear after resize to 140 cols"
                )

    async def test_resize_medium_to_tiny(self):
        """Shrinking from medium to tiny should hide all optional panels."""
        async with SidequestApp().run_test(size=(100, 40)) as pilot:
            await pilot.pause()
            # Party status visible at medium
            assert pilot.app.query_one("#party-status").display is True

            # Resize to tiny
            await pilot.app.resize(50, 30)
            await pilot.pause()

            assert pilot.app.query_one("#party-status").display is False, (
                "Party status should hide after resize to tiny"
            )


# ---------------------------------------------------------------------------
# AC8: Combat mode — action bar stays visible in constrained sizes
# ---------------------------------------------------------------------------


class TestCombatResponsive:
    """Action bar must remain usable even in tight terminal sizes."""

    async def test_action_bar_visible_in_combat_at_narrow(self):
        """Action bar should stay visible during combat even at narrow width."""
        gs = _combat_game_state()
        async with SidequestApp(game_state=gs).run_test(size=(70, 40)) as pilot:
            await pilot.pause()
            widget = pilot.app.query_one("#action-bar")
            assert widget.display is True, (
                "Action bar must remain visible in combat at narrow width"
            )

    async def test_action_bar_visible_in_combat_at_tiny(self):
        """Action bar should stay visible during combat even at tiny width."""
        gs = _combat_game_state()
        async with SidequestApp(game_state=gs).run_test(size=(50, 30)) as pilot:
            await pilot.pause()
            widget = pilot.app.query_one("#action-bar")
            assert widget.display is True, (
                "Action bar must remain visible in combat at tiny width"
            )

    async def test_turn_order_hidden_at_tiny_combat(self):
        """Turn order can be hidden at tiny even during combat to save space."""
        gs = _combat_game_state()
        async with SidequestApp(game_state=gs).run_test(size=(50, 30)) as pilot:
            await pilot.pause()
            widget = pilot.app.query_one("#turn-order")
            assert widget.display is False, (
                "Turn order should hide at tiny width even in combat"
            )


# ---------------------------------------------------------------------------
# AC9: No crashes at extreme sizes
# ---------------------------------------------------------------------------


class TestExtremeSizes:
    """App should not crash at extreme terminal dimensions."""

    async def test_very_narrow_no_crash(self):
        """App should handle a 20-column terminal without crashing."""
        async with SidequestApp().run_test(size=(20, 10)) as pilot:
            await pilot.pause()
            assert pilot.app.is_running

    async def test_very_wide_no_crash(self):
        """App should handle a 300-column terminal without crashing."""
        async with SidequestApp().run_test(size=(300, 80)) as pilot:
            await pilot.pause()
            assert pilot.app.is_running

    async def test_single_row_no_crash(self):
        """App should handle a 1-row terminal without crashing."""
        async with SidequestApp().run_test(size=(80, 1)) as pilot:
            await pilot.pause()
            assert pilot.app.is_running

    async def test_narrative_functional_at_minimum(self):
        """Narrative panel should still accept text at minimum viable size."""
        async with SidequestApp().run_test(size=(40, 10)) as pilot:
            await pilot.pause()
            pilot.app.append_narrative("Test message at min size")
            # Should not raise


# ---------------------------------------------------------------------------
# AC10: Hidden panels use display=none (no layout space consumed)
# ---------------------------------------------------------------------------


class TestDisplayNone:
    """Hidden panels must use display=False, not just styles.visibility='hidden'."""

    async def test_hidden_panels_use_display_false(self):
        """At narrow width, hidden panels should have display=False."""
        async with SidequestApp().run_test(size=(70, 40)) as pilot:
            await pilot.pause()
            for pid in ["#image-panel", "#quest-log", "#party-status"]:
                widget = pilot.app.query_one(pid)
                assert widget.display is False, (
                    f"{pid} should use display=False, not visibility hidden"
                )
                # Also verify not just visually hidden
                assert widget.styles.display != "block", (
                    f"{pid} styles.display should not be 'block' when hidden"
                )


# ---------------------------------------------------------------------------
# Unit tests for breakpoint logic (no Pilot needed)
# ---------------------------------------------------------------------------


class TestBreakpointLogic:
    """Pure logic tests for the width→visible-panels mapping."""

    def test_wide_includes_all_optional(self):
        from sidequest.ui.responsive import get_visible_panels

        visible = get_visible_panels(140)
        assert "image-panel" in visible
        assert "quest-log" in visible
        assert "party-status" in visible

    def test_medium_excludes_image_and_quest(self):
        from sidequest.ui.responsive import get_visible_panels

        visible = get_visible_panels(100)
        assert "image-panel" not in visible
        assert "quest-log" not in visible
        assert "party-status" in visible

    def test_narrow_excludes_all_optional(self):
        from sidequest.ui.responsive import get_visible_panels

        visible = get_visible_panels(70)
        assert "image-panel" not in visible
        assert "quest-log" not in visible
        assert "party-status" not in visible

    def test_tiny_excludes_info_bar(self):
        from sidequest.ui.responsive import get_visible_panels

        visible = get_visible_panels(50)
        assert "info-bar" not in visible

    def test_priority_always_in_visible(self):
        from sidequest.ui.responsive import get_visible_panels

        for width in [140, 100, 70, 50, 20]:
            visible = get_visible_panels(width)
            assert "narrative" in visible, f"narrative missing at {width}"
            assert "input-widget" in visible, f"input-widget missing at {width}"

    def test_boundary_wide_at_exactly_120(self):
        from sidequest.ui.responsive import get_visible_panels

        visible = get_visible_panels(120)
        assert "image-panel" in visible
        assert "quest-log" in visible

    def test_boundary_medium_at_exactly_80(self):
        from sidequest.ui.responsive import get_visible_panels

        visible = get_visible_panels(80)
        assert "image-panel" not in visible
        assert "party-status" in visible

    def test_boundary_narrow_at_exactly_60(self):
        from sidequest.ui.responsive import get_visible_panels

        visible = get_visible_panels(60)
        assert "party-status" not in visible

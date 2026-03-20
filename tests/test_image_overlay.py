"""Tests for Image Panel Responsive Overlay — viewable below 120 cols.

Story 25-4: Image panel responsive overlay — viewable below 120 cols
TDD RED — all tests should fail until implementation exists.

The image panel currently vanishes below 120 columns. This story adds an
overlay screen (like CharacterSheetScreen) that lets the player view the
current scene image on demand at any terminal width.

Acceptance criteria:
  AC1: An ImageOverlayScreen exists and is a Textual Screen
  AC2: The overlay displays the current image panel content (imgcat or text description)
  AC3: The overlay is dismissible with Escape
  AC4: A keybinding or /image command opens the overlay from the app
  AC5: The overlay is accessible at medium (80-119) terminal widths
  AC6: The overlay is accessible at narrow (60-79) terminal widths
  AC7: The overlay is accessible at tiny (<60) terminal widths
  AC8: At wide (120+), /image still works (overlay available at all sizes)
  AC9: The overlay reflects the latest image (not stale data)
  AC10: The app shows an indicator/hint that the image is viewable when panel is hidden
  AC11: No crashes opening overlay when no image is loaded
  AC12: responsive.py exposes overlay-availability logic
"""

import pytest

from sidequest.ui.app import SidequestApp
from sidequest.ui.image_panel import ImagePanel

pytestmark = pytest.mark.asyncio


# ---------------------------------------------------------------------------
# AC1: ImageOverlayScreen exists and is a Textual Screen
# ---------------------------------------------------------------------------


class TestImageOverlayScreenExists:
    """An overlay screen for viewing images must exist."""

    def test_import_image_overlay_screen(self):
        """ImageOverlayScreen should be importable from image_panel module."""
        from sidequest.ui.image_panel import ImageOverlayScreen  # noqa: F401

    def test_is_textual_screen(self):
        """ImageOverlayScreen must be a Textual Screen subclass."""
        from textual.screen import Screen

        from sidequest.ui.image_panel import ImageOverlayScreen

        assert issubclass(ImageOverlayScreen, Screen)

    def test_accepts_image_panel_reference(self):
        """ImageOverlayScreen should accept an ImagePanel to display its content."""
        from sidequest.ui.image_panel import ImageOverlayScreen

        panel = ImagePanel(id="image-panel")
        # Should not raise — overlay takes a reference to the panel's state
        screen = ImageOverlayScreen(panel)
        assert screen is not None


# ---------------------------------------------------------------------------
# AC2: Overlay displays current image panel content
# ---------------------------------------------------------------------------


class TestOverlayDisplaysContent:
    """The overlay must show the image panel's current content."""

    async def test_overlay_shows_description_text(self):
        """Overlay should display the image description when in fallback mode."""
        from sidequest.ui.image_panel import ImageOverlayScreen

        panel = ImagePanel(id="image-panel")
        panel.fallback_mode = True
        panel.current_description = "A dark cavern with glowing mushrooms"
        panel.has_image = True

        async with SidequestApp().run_test(size=(100, 40)) as pilot:
            screen = ImageOverlayScreen(panel)
            pilot.app.push_screen(screen)
            await pilot.pause()

            # The overlay should contain the description text
            overlay = pilot.app.screen
            assert "dark cavern" in overlay.get_display_text()

    async def test_overlay_shows_placeholder_when_no_image(self):
        """Overlay should show placeholder text when no image is loaded."""
        from sidequest.ui.image_panel import ImageOverlayScreen

        panel = ImagePanel(id="image-panel")
        panel.has_image = False

        async with SidequestApp().run_test(size=(100, 40)) as pilot:
            screen = ImageOverlayScreen(panel)
            pilot.app.push_screen(screen)
            await pilot.pause()

            overlay = pilot.app.screen
            display = overlay.get_display_text()
            # Should indicate no image available, not crash
            assert display  # non-empty


# ---------------------------------------------------------------------------
# AC3: Overlay is dismissible with Escape
# ---------------------------------------------------------------------------


class TestOverlayDismissible:
    """The overlay must be closable with Escape key."""

    async def test_escape_dismisses_overlay(self):
        """Pressing Escape on the overlay should return to the main app screen."""
        from sidequest.ui.image_panel import ImageOverlayScreen

        panel = ImagePanel(id="image-panel")

        async with SidequestApp().run_test(size=(100, 40)) as pilot:
            screen = ImageOverlayScreen(panel)
            pilot.app.push_screen(screen)
            await pilot.pause()

            # Verify overlay is the active screen
            assert isinstance(pilot.app.screen, ImageOverlayScreen)

            # Press Escape
            await pilot.press("escape")
            await pilot.pause()

            # Should be back on the main screen
            assert not isinstance(pilot.app.screen, ImageOverlayScreen)


# ---------------------------------------------------------------------------
# AC4: /image command or keybinding opens the overlay
# ---------------------------------------------------------------------------


class TestImageCommand:
    """A command or keybinding must open the image overlay."""

    async def test_app_has_view_image_action(self):
        """SidequestApp should have an action to view the image overlay."""
        async with SidequestApp().run_test(size=(100, 40)) as pilot:
            await pilot.pause()
            # The app should expose an action_view_image method
            assert hasattr(pilot.app, "action_view_image"), (
                "SidequestApp must have an action_view_image method"
            )

    async def test_view_image_action_pushes_overlay(self):
        """Calling action_view_image should push the ImageOverlayScreen."""
        from sidequest.ui.image_panel import ImageOverlayScreen

        async with SidequestApp().run_test(size=(100, 40)) as pilot:
            await pilot.pause()
            pilot.app.action_view_image()
            await pilot.pause()

            assert isinstance(pilot.app.screen, ImageOverlayScreen)

    async def test_slash_image_command_opens_overlay(self):
        """Typing /image in the command input should open the overlay."""
        from sidequest.ui.image_panel import ImageOverlayScreen

        async with SidequestApp().run_test(size=(100, 40)) as pilot:
            await pilot.pause()
            # Type /image command
            input_widget = pilot.app.query_one("#input-widget")
            input_widget.value = "/image"
            await input_widget.action_submit()
            await pilot.pause()

            assert isinstance(pilot.app.screen, ImageOverlayScreen)

    async def test_keybinding_opens_overlay(self):
        """A keybinding (e.g., 'i' or ctrl+i) should open the image overlay."""
        from sidequest.ui.image_panel import ImageOverlayScreen

        async with SidequestApp().run_test(size=(100, 40)) as pilot:
            await pilot.pause()

            # Check that a binding exists for viewing the image
            bindings = pilot.app.BINDINGS
            image_binding_keys = [
                b.key for b in bindings if "image" in (b.action or "").lower()
            ]
            assert image_binding_keys, (
                "SidequestApp should have a keybinding for viewing image overlay"
            )


# ---------------------------------------------------------------------------
# AC5-AC7: Overlay accessible at medium, narrow, and tiny widths
# ---------------------------------------------------------------------------


class TestOverlayAtAllWidths:
    """The overlay must be accessible regardless of terminal width."""

    @pytest.mark.parametrize(
        "width,label",
        [
            (100, "medium"),
            (70, "narrow"),
            (50, "tiny"),
            (30, "very tiny"),
        ],
    )
    async def test_overlay_opens_at_width(self, width, label):
        """Image overlay should open successfully at {label} ({width} cols)."""
        from sidequest.ui.image_panel import ImageOverlayScreen

        async with SidequestApp().run_test(size=(width, 30)) as pilot:
            await pilot.pause()

            # Image panel should be hidden at this width
            panel = pilot.app.query_one("#image-panel")
            assert panel.display is False, (
                f"Image panel should be hidden at {width} cols"
            )

            # But overlay should still work
            pilot.app.action_view_image()
            await pilot.pause()

            assert isinstance(pilot.app.screen, ImageOverlayScreen), (
                f"Overlay should open at {width} cols ({label})"
            )


# ---------------------------------------------------------------------------
# AC8: At wide (120+), overlay still works
# ---------------------------------------------------------------------------


class TestOverlayAtWide:
    """Overlay should still work at wide widths where image panel is inline."""

    async def test_overlay_works_when_panel_visible(self):
        """Even at 120+ cols where image panel is inline, overlay should work."""
        from sidequest.ui.image_panel import ImageOverlayScreen

        async with SidequestApp().run_test(size=(140, 40)) as pilot:
            await pilot.pause()

            # Panel is visible inline
            panel = pilot.app.query_one("#image-panel")
            assert panel.display is True

            # Overlay still works
            pilot.app.action_view_image()
            await pilot.pause()

            assert isinstance(pilot.app.screen, ImageOverlayScreen)


# ---------------------------------------------------------------------------
# AC9: Overlay reflects latest image, not stale data
# ---------------------------------------------------------------------------


class TestOverlayFreshness:
    """The overlay must show the current image, not stale cached data."""

    async def test_overlay_reflects_updated_description(self):
        """If the image changes while overlay is closed, re-opening shows new image."""
        from sidequest.ui.image_panel import ImageOverlayScreen

        async with SidequestApp().run_test(size=(100, 40)) as pilot:
            await pilot.pause()

            # Set initial image description
            panel = pilot.app.query_one("#image-panel", ImagePanel)
            panel.current_description = "A sunlit forest"
            panel.has_image = True
            panel.fallback_mode = True

            # Open overlay, check content, close
            pilot.app.action_view_image()
            await pilot.pause()
            text1 = pilot.app.screen.get_display_text()
            assert "sunlit forest" in text1
            await pilot.press("escape")
            await pilot.pause()

            # Update image
            panel.current_description = "A moonlit swamp"

            # Re-open — should show new content
            pilot.app.action_view_image()
            await pilot.pause()
            text2 = pilot.app.screen.get_display_text()
            assert "moonlit swamp" in text2
            assert "sunlit forest" not in text2


# ---------------------------------------------------------------------------
# AC10: Visual indicator when image panel is hidden but image available
# ---------------------------------------------------------------------------


class TestImageAvailableIndicator:
    """When the image panel is hidden, users should know an image is viewable."""

    async def test_hint_shown_when_image_available_and_panel_hidden(self):
        """At <120 cols with an image loaded, a hint should appear in the UI."""
        async with SidequestApp().run_test(size=(100, 40)) as pilot:
            await pilot.pause()

            # Load an image into the panel
            panel = pilot.app.query_one("#image-panel", ImagePanel)
            panel.current_description = "A dark dungeon"
            panel.has_image = True

            # Trigger layout update so hint logic runs
            await pilot.app.resize(100, 40)
            await pilot.pause()

            # There should be a visible indicator/hint about the image
            # This could be in the info-bar, a badge, or a status line
            assert pilot.app.query_one("#image-panel").display is False
            # The app should expose whether image hint is shown
            assert hasattr(pilot.app, "_image_hint_visible"), (
                "App should track image hint visibility"
            )
            assert pilot.app._image_hint_visible is True

    async def test_no_hint_when_no_image(self):
        """No hint should appear if no image is loaded."""
        async with SidequestApp().run_test(size=(100, 40)) as pilot:
            await pilot.pause()

            panel = pilot.app.query_one("#image-panel", ImagePanel)
            assert panel.has_image is False

            await pilot.app.resize(100, 40)
            await pilot.pause()

            assert hasattr(pilot.app, "_image_hint_visible")
            assert pilot.app._image_hint_visible is False


# ---------------------------------------------------------------------------
# AC11: No crash opening overlay with no image
# ---------------------------------------------------------------------------


class TestOverlayNoImageNoCrash:
    """Opening the overlay when no image is loaded must not crash."""

    async def test_open_overlay_no_image(self):
        """Overlay should open gracefully when no image is loaded."""
        from sidequest.ui.image_panel import ImageOverlayScreen

        async with SidequestApp().run_test(size=(100, 40)) as pilot:
            await pilot.pause()

            panel = pilot.app.query_one("#image-panel", ImagePanel)
            assert panel.has_image is False

            # Should not raise
            pilot.app.action_view_image()
            await pilot.pause()

            assert isinstance(pilot.app.screen, ImageOverlayScreen)

    async def test_overlay_no_image_shows_meaningful_text(self):
        """Overlay with no image should show a meaningful message, not empty."""
        from sidequest.ui.image_panel import ImageOverlayScreen

        async with SidequestApp().run_test(size=(100, 40)) as pilot:
            await pilot.pause()

            pilot.app.action_view_image()
            await pilot.pause()

            assert isinstance(pilot.app.screen, ImageOverlayScreen)
            text = pilot.app.screen.get_display_text()
            assert text  # not empty
            assert len(text.strip()) > 0


# ---------------------------------------------------------------------------
# AC12: responsive.py exposes overlay-availability logic
# ---------------------------------------------------------------------------


class TestResponsiveOverlayLogic:
    """responsive.py should indicate when image overlay is the right UX."""

    def test_should_use_overlay_below_wide(self):
        """At widths below WIDE_MIN, image should use overlay mode."""
        from sidequest.ui.responsive import should_use_image_overlay

        assert should_use_image_overlay(100) is True  # medium
        assert should_use_image_overlay(70) is True  # narrow
        assert should_use_image_overlay(50) is True  # tiny

    def test_should_not_require_overlay_at_wide(self):
        """At WIDE_MIN or above, inline panel is sufficient (overlay optional)."""
        from sidequest.ui.responsive import should_use_image_overlay

        # At wide, overlay is not *required* — panel is inline
        assert should_use_image_overlay(120) is False
        assert should_use_image_overlay(140) is False

    def test_image_overlay_available_at_all_widths(self):
        """Image overlay should be *available* (not just required) at all widths."""
        from sidequest.ui.responsive import is_image_overlay_available

        for width in [140, 120, 100, 70, 50, 30]:
            assert is_image_overlay_available(width) is True, (
                f"Image overlay should be available at {width} cols"
            )


# ---------------------------------------------------------------------------
# Edge cases: overlay lifecycle
# ---------------------------------------------------------------------------


class TestOverlayEdgeCases:
    """Edge cases for overlay behavior."""

    async def test_double_open_does_not_stack(self):
        """Calling action_view_image twice should not stack two overlays."""
        from sidequest.ui.image_panel import ImageOverlayScreen

        async with SidequestApp().run_test(size=(100, 40)) as pilot:
            await pilot.pause()

            pilot.app.action_view_image()
            await pilot.pause()
            assert isinstance(pilot.app.screen, ImageOverlayScreen)

            # Second call should not push another overlay
            pilot.app.action_view_image()
            await pilot.pause()

            # Press escape once — should return to main screen
            await pilot.press("escape")
            await pilot.pause()
            assert not isinstance(pilot.app.screen, ImageOverlayScreen)

    async def test_overlay_works_after_resize(self):
        """Overlay should work after terminal resizes from wide to narrow."""
        from sidequest.ui.image_panel import ImageOverlayScreen

        async with SidequestApp().run_test(size=(140, 40)) as pilot:
            await pilot.pause()

            # Start wide — panel is inline
            assert pilot.app.query_one("#image-panel").display is True

            # Resize to narrow
            await pilot.app.resize(80, 40)
            await pilot.pause()
            assert pilot.app.query_one("#image-panel").display is False

            # Overlay should still work
            pilot.app.action_view_image()
            await pilot.pause()
            assert isinstance(pilot.app.screen, ImageOverlayScreen)

    async def test_overlay_with_degraded_image_service(self):
        """Overlay should handle degraded image service gracefully."""
        from sidequest.ui.image_panel import ImageOverlayScreen

        async with SidequestApp().run_test(size=(100, 40)) as pilot:
            await pilot.pause()

            panel = pilot.app.query_one("#image-panel", ImagePanel)
            panel.set_degraded(reason="API unavailable")

            pilot.app.action_view_image()
            await pilot.pause()

            assert isinstance(pilot.app.screen, ImageOverlayScreen)
            text = pilot.app.screen.get_display_text()
            assert "unavailable" in text.lower()

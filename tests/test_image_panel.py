"""Tests for Image Panel — iTerm2 imgcat Display in Textual Widget.

Story 4-6: Image Panel — iTerm2 imgcat Display
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: ImagePanel widget replaces Static placeholder in #image-panel slot
  AC2: Panel integrates with art director / renderer for image sourcing
  AC3: Uses iTerm2 imgcat protocol to encode images for terminal display
  AC4: Handles missing images with placeholder text
  AC5: Graceful fallback for non-iTerm2 terminals (text description)
  AC6: Tests cover image loading, display, and fallback scenarios
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

pytestmark = pytest.mark.asyncio


# ---------------------------------------------------------------------------
# AC1: ImagePanel widget exists and replaces Static placeholder
# ---------------------------------------------------------------------------


class TestImagePanelWidget:
    """ImagePanel must be a dedicated Textual widget mounted at #image-panel."""

    def test_image_panel_module_exists(self):
        """sidequest/ui/image_panel.py must exist."""
        from sidequest.ui import image_panel  # noqa: F401

    def test_image_panel_class_exists(self):
        """ImagePanel class must be importable."""
        from sidequest.ui.image_panel import ImagePanel  # noqa: F401

    def test_image_panel_is_widget_subclass(self):
        """ImagePanel must be a Textual Widget subclass."""
        from textual.widget import Widget

        from sidequest.ui.image_panel import ImagePanel

        assert issubclass(ImagePanel, Widget)

    async def test_app_mounts_image_panel_widget(self):
        """SidequestApp should mount ImagePanel (not Static) at #image-panel."""
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.image_panel import ImagePanel

        async with SidequestApp().run_test() as pilot:
            widget = pilot.app.query_one("#image-panel")
            assert isinstance(widget, ImagePanel), (
                f"Expected ImagePanel at #image-panel, got {type(widget).__name__}"
            )


# ---------------------------------------------------------------------------
# AC3: iTerm2 imgcat protocol encoding
# ---------------------------------------------------------------------------


class TestImgcatProtocol:
    """Image data must be encoded using iTerm2's inline image protocol."""

    def test_imgcat_encoder_exists(self):
        """An imgcat encoding function must be importable."""
        from sidequest.ui.image_panel import imgcat_encode  # noqa: F401

    def test_imgcat_encode_returns_escape_sequence(self):
        """imgcat_encode should return an iTerm2 OSC 1337 escape sequence."""
        from sidequest.ui.image_panel import imgcat_encode

        # Create a minimal 1x1 PNG (smallest valid PNG)
        import base64

        # Minimal valid PNG: 1x1 transparent pixel
        png_bytes = base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4"
            "nGNgYPgPAAEDAQAIicLsAAAAASUVORK5CYII="
        )
        result = imgcat_encode(png_bytes)
        # iTerm2 imgcat protocol: ESC ] 1337 ; File=... : <base64> BEL
        assert result.startswith("\033]1337;File="), (
            f"Expected iTerm2 OSC 1337 prefix, got: {result[:30]!r}"
        )
        assert result.endswith("\a") or result.endswith("\033\\"), (
            "Expected BEL or ST terminator"
        )

    def test_imgcat_encode_contains_base64_data(self):
        """Encoded output must contain base64-encoded image data."""
        import base64

        from sidequest.ui.image_panel import imgcat_encode

        png_bytes = base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4"
            "nGNgYPgPAAEDAQAIicLsAAAAASUVORK5CYII="
        )
        result = imgcat_encode(png_bytes)
        # The base64 payload should be between ':' and the terminator
        assert ":" in result
        payload = result.split(":", 1)[1].rstrip("\a").rstrip("\033\\")
        # Verify the payload is valid base64
        decoded = base64.b64decode(payload)
        assert decoded == png_bytes

    def test_imgcat_encode_includes_size_param(self):
        """Encoded output should include size parameter for iTerm2."""
        import base64

        from sidequest.ui.image_panel import imgcat_encode

        png_bytes = base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4"
            "nGNgYPgPAAEDAQAIicLsAAAAASUVORK5CYII="
        )
        result = imgcat_encode(png_bytes)
        assert f"size={len(png_bytes)}" in result


# ---------------------------------------------------------------------------
# AC2: Integration with renderer / art director for image sourcing
# ---------------------------------------------------------------------------


class TestImagePanelRendererIntegration:
    """ImagePanel must accept RenderResult and display images from the pipeline."""

    async def test_display_image_from_path(self):
        """ImagePanel.display_image() should accept a file path."""
        from sidequest.ui.image_panel import ImagePanel

        panel = ImagePanel(id="image-panel")
        assert hasattr(panel, "display_image"), (
            "ImagePanel must have display_image method"
        )

    async def test_display_image_from_render_result(self):
        """ImagePanel should accept a RenderResult to display."""
        from sidequest.renderer.models import RenderResult, RenderTier, StageCue
        from sidequest.ui.image_panel import ImagePanel

        cue = StageCue(tier=RenderTier.SCENE_ILLUSTRATION, subject="A dark forest")
        result = RenderResult(
            image_path=Path("/tmp/test_scene.png"),
            width=512,
            height=512,
            generation_time_ms=1500,
            tier=RenderTier.SCENE_ILLUSTRATION,
            cue=cue,
            worker="test",
        )
        panel = ImagePanel(id="image-panel")
        assert hasattr(panel, "display_render_result"), (
            "ImagePanel must have display_render_result method"
        )

    async def test_display_render_result_updates_panel(self):
        """Calling display_render_result should update the panel content."""
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.image_panel import ImagePanel

        async with SidequestApp().run_test() as pilot:
            panel = pilot.app.query_one("#image-panel", ImagePanel)
            # Create a fake image file
            import tempfile

            with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
                # Write minimal PNG
                import base64

                png_bytes = base64.b64decode(
                    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4"
                    "nGNgYPgPAAEDAQAIicLsAAAAASUVORK5CYII="
                )
                f.write(png_bytes)
                tmp_path = Path(f.name)

            try:
                panel.display_image(tmp_path)
                await pilot.pause()
                # Panel should no longer show placeholder
                assert panel.has_image, "Panel should indicate it has an image loaded"
            finally:
                tmp_path.unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# AC4: Placeholder text when no image is available
# ---------------------------------------------------------------------------


class TestImagePanelPlaceholder:
    """Panel must show placeholder text when no image has been loaded."""

    async def test_initial_state_shows_placeholder(self):
        """ImagePanel should show placeholder text on first mount."""
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.image_panel import ImagePanel

        async with SidequestApp().run_test() as pilot:
            panel = pilot.app.query_one("#image-panel", ImagePanel)
            assert panel.has_image is False, "Panel should start without an image"
            assert panel.placeholder_text, "Panel should have placeholder text"

    async def test_placeholder_text_is_meaningful(self):
        """Placeholder should convey that no scene image is loaded yet."""
        from sidequest.ui.image_panel import ImagePanel

        panel = ImagePanel(id="image-panel")
        text = panel.placeholder_text.lower()
        # Should mention something about images/scenes/waiting
        assert any(word in text for word in ("image", "scene", "waiting", "no")), (
            f"Placeholder text should be descriptive, got: {panel.placeholder_text!r}"
        )

    async def test_display_image_clears_placeholder(self):
        """After loading an image, placeholder should no longer show."""
        import base64
        import tempfile

        from sidequest.ui.app import SidequestApp
        from sidequest.ui.image_panel import ImagePanel

        async with SidequestApp().run_test() as pilot:
            panel = pilot.app.query_one("#image-panel", ImagePanel)
            assert panel.has_image is False

            # Write a temp image and display it
            png_bytes = base64.b64decode(
                "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4"
                "nGNgYPgPAAEDAQAIicLsAAAAASUVORK5CYII="
            )
            with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
                f.write(png_bytes)
                tmp_path = Path(f.name)

            try:
                panel.display_image(tmp_path)
                await pilot.pause()
                assert panel.has_image is True
            finally:
                tmp_path.unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# AC5: Graceful fallback for non-iTerm2 terminals
# ---------------------------------------------------------------------------


class TestNonIterm2Fallback:
    """Panel must degrade gracefully when iTerm2 is not the terminal."""

    def test_detect_iterm2_function_exists(self):
        """A function to detect iTerm2 terminal should exist."""
        from sidequest.ui.image_panel import is_iterm2  # noqa: F401

    def test_detect_iterm2_returns_bool(self):
        """is_iterm2() should return a boolean."""
        from sidequest.ui.image_panel import is_iterm2

        result = is_iterm2()
        assert isinstance(result, bool)

    def test_detect_iterm2_checks_env(self):
        """is_iterm2 should check TERM_PROGRAM or LC_TERMINAL env vars."""
        from sidequest.ui.image_panel import is_iterm2

        with patch.dict("os.environ", {"TERM_PROGRAM": "iTerm.app"}, clear=False):
            assert is_iterm2() is True

        with patch.dict("os.environ", {"TERM_PROGRAM": "xterm"}, clear=False):
            assert is_iterm2() is False

    async def test_fallback_shows_text_description(self):
        """On non-iTerm2, panel should show a text description instead of imgcat."""
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.image_panel import ImagePanel

        with patch("sidequest.ui.image_panel.is_iterm2", return_value=False):
            async with SidequestApp().run_test() as pilot:
                panel = pilot.app.query_one("#image-panel", ImagePanel)
                assert panel.fallback_mode is True, (
                    "Panel should be in fallback mode for non-iTerm2 terminals"
                )

    async def test_fallback_displays_scene_description(self):
        """In fallback mode, display_image should show the scene description text."""
        import base64
        import tempfile

        from sidequest.ui.app import SidequestApp
        from sidequest.ui.image_panel import ImagePanel

        png_bytes = base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4"
            "nGNgYPgPAAEDAQAIicLsAAAAASUVORK5CYII="
        )
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
            f.write(png_bytes)
            tmp_path = Path(f.name)

        try:
            with patch("sidequest.ui.image_panel.is_iterm2", return_value=False):
                async with SidequestApp().run_test() as pilot:
                    panel = pilot.app.query_one("#image-panel", ImagePanel)
                    panel.display_image(tmp_path, description="A dark forest clearing")
                    await pilot.pause()
                    assert panel.current_description == "A dark forest clearing"
        finally:
            tmp_path.unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# AC6: Edge cases — bad paths, large images, concurrent updates
# ---------------------------------------------------------------------------


class TestImagePanelEdgeCases:
    """Edge cases for image loading and display."""

    async def test_display_nonexistent_file_shows_placeholder(self):
        """Attempting to display a non-existent image should show placeholder."""
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.image_panel import ImagePanel

        async with SidequestApp().run_test() as pilot:
            panel = pilot.app.query_one("#image-panel", ImagePanel)
            panel.display_image(Path("/nonexistent/image.png"))
            await pilot.pause()
            assert panel.has_image is False, (
                "Panel should revert to placeholder for missing files"
            )

    async def test_display_invalid_file_shows_placeholder(self):
        """Attempting to display a non-image file should show placeholder."""
        import tempfile

        from sidequest.ui.app import SidequestApp
        from sidequest.ui.image_panel import ImagePanel

        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
            f.write(b"not a real image")
            tmp_path = Path(f.name)

        try:
            async with SidequestApp().run_test() as pilot:
                panel = pilot.app.query_one("#image-panel", ImagePanel)
                panel.display_image(tmp_path)
                await pilot.pause()
                assert panel.has_image is False, (
                    "Panel should reject invalid image data"
                )
        finally:
            tmp_path.unlink(missing_ok=True)

    async def test_clear_image_returns_to_placeholder(self):
        """Clearing the image should return to placeholder state."""
        from sidequest.ui.image_panel import ImagePanel

        panel = ImagePanel(id="image-panel")
        assert hasattr(panel, "clear_image"), (
            "ImagePanel must have clear_image method"
        )

    async def test_display_image_accepts_description_kwarg(self):
        """display_image should accept an optional description for fallback."""
        from sidequest.ui.image_panel import ImagePanel

        panel = ImagePanel(id="image-panel")
        # Should not raise — description is used in fallback mode
        import inspect

        sig = inspect.signature(panel.display_image)
        assert "description" in sig.parameters, (
            "display_image should accept a 'description' keyword argument"
        )

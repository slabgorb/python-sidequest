"""Tests for ImageDisplay — inline terminal image via iTerm2 imgcat protocol.

Story 3-7: Inline terminal image display — iTerm2 imgcat protocol

ImageDisplay lives in sidequest/renderer/display.py and is used by GameLoop
to show render results inline in the terminal. It uses imgcat for iTerm2 and
falls back to text for other terminals.

Acceptance criteria covered:
  AC1: ImageDisplay importable from sidequest.renderer.display
  AC2: show() with iTerm2 env produces OSC 1337 escape sequence
  AC3: show() without iTerm2 prints fallback text with cue subject
  AC4: show() skips NullRenderer results (worker == "null") — no output
  AC5: show() with missing image file prints fallback, doesn't raise
  AC6: show() with corrupt image data prints fallback, doesn't raise
  AC7: _imgcat_encode includes width and height params in escape sequence
  AC8: supported() returns True for iTerm2 env, False otherwise
  AC9: GameLoop uses ImageDisplay in its render callback
"""

from __future__ import annotations

import base64
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from sidequest.renderer.models import RenderResult, RenderTier, StageCue

# Minimal valid 1x1 PNG
TINY_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4"
    "nGNgYPgPAAEDAQAIicLsAAAAASUVORK5CYII="
)

# Minimal valid JPEG (smallest valid JFIF)
TINY_JPEG = base64.b64decode(
    "/9j/4AAQSkZJRgABAQEASABIAAD/2wBDAP"
    "//////////////////////////////////////////////////////////////////////////////////////"
    "2wBDAf//////////////////////////////////////////////////////////////////////////////////////"
    "wAARCAABAAEDASIAAhEBAxEB/8QAFAABAAAAAAAAAAAAAAAAAAAACf"
    "/EABQQAQAAAAAAAAAAAAAAAAAAAAD/xAAUAQEAAAAAAAAAAAAAAAAAAAAA/8QAFBEBAAAAAAAAAAAAAAAAAAAAAP/aAAwDAQACEQMRAD8AKwA//9k="
)


def _make_cue(subject: str = "A dark forest") -> StageCue:
    return StageCue(tier=RenderTier.SCENE_ILLUSTRATION, subject=subject)


def _make_result(
    image_path: Path | None = None,
    worker: str = "test",
    subject: str = "A dark forest",
) -> RenderResult:
    return RenderResult(
        image_path=image_path or Path("/tmp/nonexistent.png"),
        width=512,
        height=512,
        generation_time_ms=1500,
        tier=RenderTier.SCENE_ILLUSTRATION,
        cue=_make_cue(subject),
        worker=worker,
    )


def _write_temp_image(data: bytes = TINY_PNG, suffix: str = ".png") -> Path:
    """Write image data to a temp file, return the path. Caller must clean up."""
    f = tempfile.NamedTemporaryFile(suffix=suffix, delete=False)
    f.write(data)
    f.close()
    return Path(f.name)


# ---------------------------------------------------------------------------
# AC1: ImageDisplay importable from sidequest.renderer.display
# ---------------------------------------------------------------------------


class TestImageDisplayImport:
    """ImageDisplay must be importable from sidequest.renderer.display."""

    def test_module_exists(self):
        from sidequest.renderer import display  # noqa: F401

    def test_class_exists(self):
        from sidequest.renderer.display import ImageDisplay  # noqa: F401

    def test_init_accepts_console(self):
        from sidequest.renderer.display import ImageDisplay

        console = MagicMock()
        display = ImageDisplay(console)
        assert display is not None

    def test_has_show_method(self):
        from sidequest.renderer.display import ImageDisplay

        console = MagicMock()
        display = ImageDisplay(console)
        assert callable(getattr(display, "show", None))

    def test_has_supported_classmethod(self):
        from sidequest.renderer.display import ImageDisplay

        assert callable(getattr(ImageDisplay, "supported", None))


# ---------------------------------------------------------------------------
# AC2: show() with iTerm2 env produces OSC 1337 escape sequence
# ---------------------------------------------------------------------------


class TestImgcatDisplay:
    """In iTerm2 mode, show() should produce imgcat escape sequences."""

    def test_show_iterm2_outputs_osc_1337(self):
        """show() should write an OSC 1337 escape sequence for iTerm2."""
        from sidequest.renderer.display import ImageDisplay

        tmp = _write_temp_image(TINY_PNG)
        try:
            console = MagicMock()
            with patch("sidequest.renderer.display._is_iterm2", return_value=True):
                display = ImageDisplay(console)
                result = _make_result(image_path=tmp, subject="Battle scene")
                display.show(result)

            # Console should have been called with something containing OSC 1337
            assert console.method_calls or console.call_args_list, (
                "Console should have been used for output"
            )
            all_output = " ".join(
                str(call) for call in console.method_calls + console.call_args_list
            )
            assert "1337" in all_output or "\033]1337" in all_output, (
                f"Expected OSC 1337 in output, got: {all_output[:200]}"
            )
        finally:
            tmp.unlink(missing_ok=True)

    def test_show_iterm2_includes_inline_param(self):
        """imgcat output must include inline=1 parameter."""
        from sidequest.renderer.display import ImageDisplay

        tmp = _write_temp_image(TINY_PNG)
        try:
            console = MagicMock()
            # Capture raw writes by tracking file.write calls
            mock_file = MagicMock()
            console.file = mock_file

            with patch("sidequest.renderer.display._is_iterm2", return_value=True):
                display = ImageDisplay(console)
                result = _make_result(image_path=tmp)
                display.show(result)

            all_output = " ".join(
                str(call)
                for call in (
                    console.method_calls
                    + console.call_args_list
                    + mock_file.method_calls
                )
            )
            assert "inline=1" in all_output, (
                f"Expected inline=1 in imgcat output, got: {all_output[:200]}"
            )
        finally:
            tmp.unlink(missing_ok=True)

    def test_show_iterm2_png(self):
        """show() should handle PNG images."""
        from sidequest.renderer.display import ImageDisplay

        tmp = _write_temp_image(TINY_PNG, suffix=".png")
        try:
            console = MagicMock()
            console.file = MagicMock()
            with patch("sidequest.renderer.display._is_iterm2", return_value=True):
                display = ImageDisplay(console)
                result = _make_result(image_path=tmp)
                # Should not raise
                display.show(result)
        finally:
            tmp.unlink(missing_ok=True)

    def test_show_iterm2_jpeg(self):
        """show() should handle JPEG images."""
        from sidequest.renderer.display import ImageDisplay

        tmp = _write_temp_image(TINY_JPEG, suffix=".jpg")
        try:
            console = MagicMock()
            console.file = MagicMock()
            with patch("sidequest.renderer.display._is_iterm2", return_value=True):
                display = ImageDisplay(console)
                result = _make_result(image_path=tmp)
                # Should not raise
                display.show(result)
        finally:
            tmp.unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# AC3: show() without iTerm2 prints fallback text with cue subject
# ---------------------------------------------------------------------------


class TestFallbackDisplay:
    """Without iTerm2, show() should print a text description."""

    def test_fallback_prints_cue_subject(self):
        """Fallback should include the cue's subject text."""
        from sidequest.renderer.display import ImageDisplay

        tmp = _write_temp_image(TINY_PNG)
        try:
            console = MagicMock()
            with patch("sidequest.renderer.display._is_iterm2", return_value=False):
                display = ImageDisplay(console)
                result = _make_result(image_path=tmp, subject="A moonlit glade")
                display.show(result)

            all_output = " ".join(str(call) for call in console.method_calls)
            assert "A moonlit glade" in all_output, (
                f"Expected cue subject in fallback output, got: {all_output[:200]}"
            )
        finally:
            tmp.unlink(missing_ok=True)

    def test_fallback_prints_image_path(self):
        """Fallback should include the image file path."""
        from sidequest.renderer.display import ImageDisplay

        tmp = _write_temp_image(TINY_PNG)
        try:
            console = MagicMock()
            with patch("sidequest.renderer.display._is_iterm2", return_value=False):
                display = ImageDisplay(console)
                result = _make_result(image_path=tmp, subject="Forest clearing")
                display.show(result)

            all_output = " ".join(str(call) for call in console.method_calls)
            assert str(tmp) in all_output, (
                f"Expected image path in fallback output, got: {all_output[:200]}"
            )
        finally:
            tmp.unlink(missing_ok=True)

    def test_fallback_no_escape_sequences(self):
        """Fallback output must NOT contain OSC 1337 escape sequences."""
        from sidequest.renderer.display import ImageDisplay

        tmp = _write_temp_image(TINY_PNG)
        try:
            console = MagicMock()
            with patch("sidequest.renderer.display._is_iterm2", return_value=False):
                display = ImageDisplay(console)
                result = _make_result(image_path=tmp)
                display.show(result)

            all_output = " ".join(str(call) for call in console.method_calls)
            assert "\033]1337" not in all_output, (
                "Fallback mode should not produce imgcat escape sequences"
            )
        finally:
            tmp.unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# AC4: show() skips NullRenderer results (worker == "null")
# ---------------------------------------------------------------------------


class TestNullRendererSkip:
    """show() should produce no output for NullRenderer results."""

    def test_skip_null_worker(self):
        """Results with worker='null' should be silently skipped."""
        from sidequest.renderer.display import ImageDisplay

        console = MagicMock()
        with patch("sidequest.renderer.display._is_iterm2", return_value=True):
            display = ImageDisplay(console)
            result = _make_result(worker="null")
            display.show(result)

        # No console output at all
        assert not console.print.called, (
            "Console.print should not be called for null worker"
        )
        assert not console.out.called, (
            "Console.out should not be called for null worker"
        )

    def test_skip_null_worker_fallback_mode(self):
        """Null worker should also be skipped in fallback mode."""
        from sidequest.renderer.display import ImageDisplay

        console = MagicMock()
        with patch("sidequest.renderer.display._is_iterm2", return_value=False):
            display = ImageDisplay(console)
            result = _make_result(worker="null")
            display.show(result)

        assert not console.print.called


# ---------------------------------------------------------------------------
# AC5: show() with missing image file prints fallback, doesn't raise
# ---------------------------------------------------------------------------


class TestMissingImageFallback:
    """show() must not crash when the image file doesn't exist."""

    def test_missing_file_no_exception(self):
        """show() should not raise when image_path doesn't exist."""
        from sidequest.renderer.display import ImageDisplay

        console = MagicMock()
        with patch("sidequest.renderer.display._is_iterm2", return_value=True):
            display = ImageDisplay(console)
            result = _make_result(
                image_path=Path("/nonexistent/missing_scene.png"),
                subject="Ghost town",
            )
            # Must not raise
            display.show(result)

    def test_missing_file_prints_fallback(self):
        """Missing file should trigger fallback text output."""
        from sidequest.renderer.display import ImageDisplay

        console = MagicMock()
        with patch("sidequest.renderer.display._is_iterm2", return_value=True):
            display = ImageDisplay(console)
            result = _make_result(
                image_path=Path("/nonexistent/missing_scene.png"),
                subject="Ghost town",
            )
            display.show(result)

        # Should have printed something (fallback text)
        assert console.print.called, "Should print fallback text for missing file"


# ---------------------------------------------------------------------------
# AC6: show() with corrupt image data prints fallback, doesn't raise
# ---------------------------------------------------------------------------


class TestCorruptImageFallback:
    """show() must not crash with invalid image data."""

    def test_corrupt_data_no_exception(self):
        """show() should not raise when file contains non-image data."""
        from sidequest.renderer.display import ImageDisplay

        tmp = _write_temp_image(b"this is not a valid image at all", suffix=".png")
        try:
            console = MagicMock()
            with patch("sidequest.renderer.display._is_iterm2", return_value=True):
                display = ImageDisplay(console)
                result = _make_result(image_path=tmp, subject="Broken scene")
                # Must not raise
                display.show(result)
        finally:
            tmp.unlink(missing_ok=True)

    def test_corrupt_data_prints_fallback(self):
        """Corrupt image data should trigger fallback text."""
        from sidequest.renderer.display import ImageDisplay

        tmp = _write_temp_image(b"not-an-image", suffix=".png")
        try:
            console = MagicMock()
            with patch("sidequest.renderer.display._is_iterm2", return_value=True):
                display = ImageDisplay(console)
                result = _make_result(image_path=tmp, subject="Broken scene")
                display.show(result)

            # Should print fallback rather than imgcat
            all_output = " ".join(str(call) for call in console.method_calls)
            assert "\033]1337" not in all_output, (
                "Corrupt images should not produce imgcat sequences"
            )
        finally:
            tmp.unlink(missing_ok=True)

    def test_empty_file_no_exception(self):
        """show() should not raise on an empty file."""
        from sidequest.renderer.display import ImageDisplay

        tmp = _write_temp_image(b"", suffix=".png")
        try:
            console = MagicMock()
            with patch("sidequest.renderer.display._is_iterm2", return_value=True):
                display = ImageDisplay(console)
                result = _make_result(image_path=tmp)
                display.show(result)
        finally:
            tmp.unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# AC7: _imgcat_encode includes width and height params
# ---------------------------------------------------------------------------


class TestImgcatEncode:
    """_imgcat_encode must produce correct iTerm2 escape sequences with sizing."""

    def test_encode_function_exists(self):
        from sidequest.renderer.display import _imgcat_encode  # noqa: F401

    def test_encode_returns_string(self):
        from sidequest.renderer.display import _imgcat_encode

        result = _imgcat_encode(TINY_PNG)
        assert isinstance(result, str)

    def test_encode_starts_with_osc_1337(self):
        from sidequest.renderer.display import _imgcat_encode

        result = _imgcat_encode(TINY_PNG)
        assert result.startswith("\033]1337;File="), (
            f"Expected OSC 1337 prefix, got: {result[:40]!r}"
        )

    def test_encode_ends_with_terminator(self):
        from sidequest.renderer.display import _imgcat_encode

        result = _imgcat_encode(TINY_PNG)
        assert result.endswith("\a") or result.endswith("\033\\"), (
            f"Expected BEL or ST terminator, got: {result[-5:]!r}"
        )

    def test_encode_includes_inline_param(self):
        from sidequest.renderer.display import _imgcat_encode

        result = _imgcat_encode(TINY_PNG)
        assert "inline=1" in result

    def test_encode_includes_size_param(self):
        from sidequest.renderer.display import _imgcat_encode

        result = _imgcat_encode(TINY_PNG)
        assert f"size={len(TINY_PNG)}" in result

    def test_encode_includes_width_param(self):
        """Width parameter should appear when provided."""
        from sidequest.renderer.display import _imgcat_encode

        result = _imgcat_encode(TINY_PNG, width=60)
        assert "width=60" in result, (
            f"Expected width=60 in output, got: {result[:100]!r}"
        )

    def test_encode_includes_height_param(self):
        """Height parameter should appear when provided."""
        from sidequest.renderer.display import _imgcat_encode

        result = _imgcat_encode(TINY_PNG, height=20)
        assert "height=20" in result, (
            f"Expected height=20 in output, got: {result[:100]!r}"
        )

    def test_encode_default_height_auto(self):
        """When no height is given, height should be auto."""
        from sidequest.renderer.display import _imgcat_encode

        result = _imgcat_encode(TINY_PNG, width=80)
        assert "height=auto" in result, (
            f"Expected height=auto by default, got: {result[:100]!r}"
        )

    def test_encode_contains_base64_payload(self):
        """The encoded string must contain base64 of the image data."""
        from sidequest.renderer.display import _imgcat_encode

        result = _imgcat_encode(TINY_PNG)
        expected_b64 = base64.b64encode(TINY_PNG).decode("ascii")
        assert expected_b64 in result, "Base64 payload should be present in output"


# ---------------------------------------------------------------------------
# AC8: supported() returns True for iTerm2, False otherwise
# ---------------------------------------------------------------------------


class TestSupported:
    """ImageDisplay.supported() checks for iTerm2 terminal availability."""

    def test_supported_true_with_term_program(self):
        from sidequest.renderer.display import ImageDisplay

        with patch.dict("os.environ", {"TERM_PROGRAM": "iTerm.app"}, clear=False):
            assert ImageDisplay.supported() is True

    def test_supported_true_with_lc_terminal(self):
        from sidequest.renderer.display import ImageDisplay

        env = {"LC_TERMINAL": "iTerm2", "TERM_PROGRAM": ""}
        with patch.dict("os.environ", env, clear=False):
            assert ImageDisplay.supported() is True

    def test_supported_false_with_xterm(self):
        from sidequest.renderer.display import ImageDisplay

        env = {"TERM_PROGRAM": "xterm", "LC_TERMINAL": ""}
        with patch.dict("os.environ", env, clear=False):
            assert ImageDisplay.supported() is False

    def test_supported_false_with_no_env(self):
        from sidequest.renderer.display import ImageDisplay

        env = {"TERM_PROGRAM": "", "LC_TERMINAL": ""}
        with patch.dict("os.environ", env, clear=False):
            assert ImageDisplay.supported() is False

    def test_supported_returns_bool(self):
        from sidequest.renderer.display import ImageDisplay

        assert isinstance(ImageDisplay.supported(), bool)


# ---------------------------------------------------------------------------
# AC9: GameLoop uses ImageDisplay in render callback
# ---------------------------------------------------------------------------


class TestGameLoopIntegration:
    """GameLoop should use ImageDisplay instead of direct console.print."""

    def test_gameloop_has_display_attribute(self):
        """GameLoop should store an ImageDisplay instance."""
        from sidequest.game.loop import GameLoop
        from sidequest.renderer.display import ImageDisplay
        from sidequest.renderer.null import NullRenderer

        orchestrator = MagicMock()
        orchestrator.stop = MagicMock()
        renderer = NullRenderer()
        console = MagicMock()

        loop = GameLoop(orchestrator=orchestrator, renderer=renderer, console=console)
        assert hasattr(loop, "_display"), "GameLoop should have _display attribute"
        assert isinstance(loop._display, ImageDisplay), (
            f"Expected ImageDisplay, got {type(loop._display).__name__}"
        )

    @pytest.mark.asyncio
    async def test_render_callback_uses_display(self):
        """_on_render_complete should delegate to ImageDisplay.show()."""
        from sidequest.game.loop import GameLoop
        from sidequest.renderer.null import NullRenderer

        orchestrator = MagicMock()
        orchestrator.stop = MagicMock()
        renderer = NullRenderer()
        console = MagicMock()

        tmp = _write_temp_image(TINY_PNG)
        try:
            loop = GameLoop(
                orchestrator=orchestrator, renderer=renderer, console=console
            )

            with patch.object(loop._display, "show") as mock_show:
                result = _make_result(image_path=tmp, worker="test")
                await loop._on_render_complete(result)
                mock_show.assert_called_once_with(result)
        finally:
            tmp.unlink(missing_ok=True)

    @pytest.mark.asyncio
    async def test_render_callback_null_worker_delegates(self):
        """Even null worker results should go through ImageDisplay (it handles skip)."""
        from sidequest.game.loop import GameLoop
        from sidequest.renderer.null import NullRenderer

        orchestrator = MagicMock()
        orchestrator.stop = MagicMock()
        renderer = NullRenderer()
        console = MagicMock()

        loop = GameLoop(orchestrator=orchestrator, renderer=renderer, console=console)
        with patch.object(loop._display, "show") as mock_show:
            result = _make_result(worker="null")
            await loop._on_render_complete(result)
            mock_show.assert_called_once_with(result)


# ---------------------------------------------------------------------------
# _is_iterm2 helper
# ---------------------------------------------------------------------------


class TestIsIterm2Helper:
    """_is_iterm2() checks environment for iTerm2 terminal."""

    def test_function_exists(self):
        from sidequest.renderer.display import _is_iterm2  # noqa: F401

    def test_returns_bool(self):
        from sidequest.renderer.display import _is_iterm2

        assert isinstance(_is_iterm2(), bool)

    def test_true_for_iterm_app(self):
        from sidequest.renderer.display import _is_iterm2

        with patch.dict("os.environ", {"TERM_PROGRAM": "iTerm.app"}, clear=False):
            assert _is_iterm2() is True

    def test_true_for_lc_terminal(self):
        from sidequest.renderer.display import _is_iterm2

        env = {"LC_TERMINAL": "iTerm2", "TERM_PROGRAM": ""}
        with patch.dict("os.environ", env, clear=False):
            assert _is_iterm2() is True

    def test_false_for_other_terminal(self):
        from sidequest.renderer.display import _is_iterm2

        env = {"TERM_PROGRAM": "Apple_Terminal", "LC_TERMINAL": ""}
        with patch.dict("os.environ", env, clear=False):
            assert _is_iterm2() is False


# ---------------------------------------------------------------------------
# _validate_image helper
# ---------------------------------------------------------------------------


class TestValidateImage:
    """_validate_image checks PNG/JPEG magic bytes."""

    def test_function_exists(self):
        from sidequest.renderer.display import _validate_image  # noqa: F401

    def test_valid_png(self):
        from sidequest.renderer.display import _validate_image

        assert _validate_image(TINY_PNG) is True

    def test_valid_jpeg(self):
        from sidequest.renderer.display import _validate_image

        assert _validate_image(TINY_JPEG) is True

    def test_invalid_data(self):
        from sidequest.renderer.display import _validate_image

        assert _validate_image(b"not an image") is False

    def test_empty_data(self):
        from sidequest.renderer.display import _validate_image

        assert _validate_image(b"") is False

    def test_partial_png_magic(self):
        """Data starting with partial PNG magic should be rejected."""
        from sidequest.renderer.display import _validate_image

        # Only first 4 bytes of PNG magic
        assert _validate_image(b"\x89PNG") is False

    def test_partial_jpeg_magic(self):
        """Data starting with partial JPEG magic should be rejected."""
        from sidequest.renderer.display import _validate_image

        # Only first 2 bytes of JPEG magic
        assert _validate_image(b"\xff\xd8") is False


# ---------------------------------------------------------------------------
# Edge cases: VERIFY phase additions
# ---------------------------------------------------------------------------


class TestImgcatEncodeEdgeCases:
    """Additional edge-case tests for _imgcat_encode."""

    def test_encode_both_width_and_height(self):
        """When both width and height are given, both should appear."""
        from sidequest.renderer.display import _imgcat_encode

        result = _imgcat_encode(TINY_PNG, width=40, height=20)
        assert "width=40" in result
        assert "height=20" in result

    def test_encode_default_width_auto(self):
        """When no width is given, width should be auto."""
        from sidequest.renderer.display import _imgcat_encode

        result = _imgcat_encode(TINY_PNG)
        assert "width=auto" in result

    def test_encode_no_params_both_auto(self):
        """Default (no width/height) should set both to auto."""
        from sidequest.renderer.display import _imgcat_encode

        result = _imgcat_encode(TINY_PNG)
        assert "width=auto" in result
        assert "height=auto" in result


class TestShowOutputMechanism:
    """Verify show() writes imgcat via file.write to bypass Rich markup."""

    def test_iterm2_writes_to_console_file(self):
        """iTerm2 mode should write escape sequence to console.file, not print."""
        from sidequest.renderer.display import ImageDisplay

        tmp = _write_temp_image(TINY_PNG)
        try:
            console = MagicMock()
            mock_file = MagicMock()
            console.file = mock_file

            with patch("sidequest.renderer.display._is_iterm2", return_value=True):
                display = ImageDisplay(console)
                result = _make_result(image_path=tmp)
                display.show(result)

            # file.write should have been called (not console.print)
            assert mock_file.write.called, (
                "imgcat should write to console.file to bypass Rich markup"
            )
            written = mock_file.write.call_args[0][0]
            assert "\033]1337" in written
        finally:
            tmp.unlink(missing_ok=True)

    def test_iterm2_flushes_after_write(self):
        """After writing imgcat sequence, file should be flushed."""
        from sidequest.renderer.display import ImageDisplay

        tmp = _write_temp_image(TINY_PNG)
        try:
            console = MagicMock()
            mock_file = MagicMock()
            console.file = mock_file

            with patch("sidequest.renderer.display._is_iterm2", return_value=True):
                display = ImageDisplay(console)
                result = _make_result(image_path=tmp)
                display.show(result)

            assert mock_file.flush.called, "file should be flushed after imgcat write"
        finally:
            tmp.unlink(missing_ok=True)

    def test_iterm2_no_file_attr_uses_out(self):
        """If console has no file attribute, fallback to console.out()."""
        from sidequest.renderer.display import ImageDisplay

        tmp = _write_temp_image(TINY_PNG)
        try:
            console = MagicMock(spec=["out", "print"])
            # spec= limits attributes, so console.file won't exist

            with patch("sidequest.renderer.display._is_iterm2", return_value=True):
                display = ImageDisplay(console)
                result = _make_result(image_path=tmp)
                display.show(result)

            assert console.out.called or console.print.called, (
                "Should fall back to console.out when file attr missing"
            )
        finally:
            tmp.unlink(missing_ok=True)


class TestShowWithPermissionError:
    """show() must handle permission-denied errors gracefully."""

    def test_unreadable_file_no_exception(self):
        """show() should not crash when file permissions prevent reading."""
        from sidequest.renderer.display import ImageDisplay

        tmp = _write_temp_image(TINY_PNG)
        try:
            tmp.chmod(0o000)
            console = MagicMock()
            with patch("sidequest.renderer.display._is_iterm2", return_value=True):
                display = ImageDisplay(console)
                result = _make_result(image_path=tmp)
                # Must not raise
                display.show(result)

            # Should print fallback
            assert console.print.called, "Should print fallback for unreadable file"
        finally:
            tmp.chmod(0o644)
            tmp.unlink(missing_ok=True)


class TestFallbackContentFormat:
    """Verify the fallback output format matches design spec."""

    def test_fallback_uses_dim_markup(self):
        """Fallback text should use Rich [dim] markup."""
        from sidequest.renderer.display import ImageDisplay

        tmp = _write_temp_image(TINY_PNG)
        try:
            console = MagicMock()
            with patch("sidequest.renderer.display._is_iterm2", return_value=False):
                display = ImageDisplay(console)
                result = _make_result(image_path=tmp, subject="Tavern interior")
                display.show(result)

            call_args = console.print.call_args[0][0]
            assert "[dim]" in call_args, "Fallback should use [dim] markup"
        finally:
            tmp.unlink(missing_ok=True)

    def test_fallback_subject_and_path_in_single_call(self):
        """Subject and path should both be in the same print call."""
        from sidequest.renderer.display import ImageDisplay

        tmp = _write_temp_image(TINY_PNG)
        try:
            console = MagicMock()
            with patch("sidequest.renderer.display._is_iterm2", return_value=False):
                display = ImageDisplay(console)
                result = _make_result(image_path=tmp, subject="Dragon's lair")
                display.show(result)

            assert console.print.call_count == 1, (
                f"Expected 1 print call for fallback, got {console.print.call_count}"
            )
            call_text = console.print.call_args[0][0]
            assert "Dragon's lair" in call_text
            assert str(tmp) in call_text
        finally:
            tmp.unlink(missing_ok=True)

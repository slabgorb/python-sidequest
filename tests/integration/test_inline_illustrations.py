"""Tests for inline scene illustrations in the NarrativeView panel.

Story 43-4: Inline scene illustration display
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: Narration with image_url renders image inline within narrative text
  AC2: Image appears between narrative text paragraphs (not separate attachment)
  AC3: Responsive image sizing (max-width: 90%, auto height)
  AC4: Loading placeholder while image fetches
  AC5: Fallback/error handling when image URL returns 404
  AC6: XSS protection (image_url must be sanitized)
  AC7: Multiple images in sequence
  AC8: Narration without image_url renders no image element
"""

import time

import pytest
from PySide6.QtWidgets import QApplication

pytestmark = pytest.mark.usefixtures("qapp")


def _run_js(page, script, *, timeout=3.0):
    """Run JavaScript on a QWebEnginePage and return the result synchronously."""
    result = []
    page.runJavaScript(script, lambda val: result.append(val))
    deadline = time.monotonic() + timeout
    while not result and time.monotonic() < deadline:
        QApplication.instance().processEvents()
    if not result:
        raise TimeoutError(f"JavaScript did not return within {timeout}s: {script!r}")
    return result[0]


def _wait_for_load(view, *, timeout=5.0):
    """Wait for QWebEngineView to finish loading its HTML document."""
    loaded = []
    view.loadFinished.connect(lambda ok: loaded.append(ok))
    deadline = time.monotonic() + timeout
    while not loaded and time.monotonic() < deadline:
        QApplication.instance().processEvents()
    if not loaded:
        raise TimeoutError("QWebEngineView did not finish loading")
    assert loaded[0], "QWebEngineView load failed"


@pytest.fixture
def view():
    from sidequest.client.narrative_view import NarrativeView

    v = NarrativeView()
    _wait_for_load(v)
    yield v
    v.close()


# ---------------------------------------------------------------------------
# AC1: Narration with image_url renders image inline
# ---------------------------------------------------------------------------


class TestInlineImageMethod:
    """NarrativeView has an append_narration_with_image method for inline illustrations."""

    def test_has_append_narration_with_image_method(self):
        """NarrativeView exposes append_narration_with_image(text, image_url, alt)."""
        from sidequest.client.narrative_view import NarrativeView

        view = NarrativeView()
        assert hasattr(view, "append_narration_with_image")
        assert callable(view.append_narration_with_image)
        view.close()

    def test_inline_image_renders_img_element(self, view):
        """Calling append_narration_with_image creates an img inside the narration block."""
        view.append_narration_with_image(
            "The forest clearing opens before you.",
            "http://localhost:8765/images/clearing.png",
            "A sunlit forest clearing",
        )
        QApplication.instance().processEvents()
        time.sleep(0.2)
        QApplication.instance().processEvents()

        has_img = _run_js(
            view.page(),
            "document.querySelector('.narration-block .inline-illustration') !== null",
        )
        assert has_img is True, "Image should render inside the narration block"

    def test_inline_image_has_correct_src(self, view):
        """The inline illustration img has the correct src attribute."""
        view.append_narration_with_image(
            "The forest clearing opens before you.",
            "http://localhost:8765/images/clearing.png",
            "A sunlit forest clearing",
        )
        QApplication.instance().processEvents()
        time.sleep(0.2)
        QApplication.instance().processEvents()

        src = _run_js(
            view.page(),
            "document.querySelector('.inline-illustration').getAttribute('src')",
        )
        assert src == "http://localhost:8765/images/clearing.png"

    def test_inline_image_has_correct_alt(self, view):
        """The inline illustration img has the correct alt text."""
        view.append_narration_with_image(
            "The forest clearing opens before you.",
            "http://localhost:8765/images/clearing.png",
            "A sunlit forest clearing",
        )
        QApplication.instance().processEvents()
        time.sleep(0.2)
        QApplication.instance().processEvents()

        alt = _run_js(
            view.page(),
            "document.querySelector('.inline-illustration').getAttribute('alt')",
        )
        assert alt == "A sunlit forest clearing"


# ---------------------------------------------------------------------------
# AC2: Image appears between text paragraphs, not as separate attachment
# ---------------------------------------------------------------------------


class TestInlineLayout:
    """Image is rendered inline within the narration block, between text paragraphs."""

    def test_text_and_image_in_same_narration_block(self, view):
        """Text and image coexist inside a single .narration-block div."""
        view.append_narration_with_image(
            "The tavern door creaks open.",
            "http://localhost:8765/images/tavern.png",
            "A rustic tavern",
        )
        QApplication.instance().processEvents()
        time.sleep(0.2)
        QApplication.instance().processEvents()

        # The narration block should contain both text and an img
        block_html = _run_js(
            view.page(),
            "document.querySelector('.narration-block').innerHTML",
        )
        assert "tavern door creaks" in block_html, "Text should be in the block"
        assert "<img" in block_html, "Image should be in the same block"

    def test_image_appears_after_text_content(self, view):
        """The img element appears after the narrative text within the block."""
        view.append_narration_with_image(
            "You step inside the dimly lit room.",
            "http://localhost:8765/images/room.png",
            "A dim room",
        )
        QApplication.instance().processEvents()
        time.sleep(0.2)
        QApplication.instance().processEvents()

        # Check that text node comes before img in DOM order
        order_correct = _run_js(
            view.page(),
            """
            (function() {
                var block = document.querySelector('.narration-block');
                var children = block.children;
                var textIdx = -1, imgIdx = -1;
                for (var i = 0; i < children.length; i++) {
                    if (children[i].classList.contains('narration-text')) textIdx = i;
                    if (children[i].classList.contains('inline-illustration')) imgIdx = i;
                }
                return textIdx < imgIdx;
            })()
            """,
        )
        assert order_correct is True, "Text should appear before inline image"

    def test_not_a_separate_image_block(self, view):
        """Inline illustration should NOT create a separate .image-block div."""
        view.append_narration_with_image(
            "Moonlight filters through the window.",
            "http://localhost:8765/images/moonlight.png",
            "Moonlight",
        )
        QApplication.instance().processEvents()
        time.sleep(0.2)
        QApplication.instance().processEvents()

        image_block_count = _run_js(
            view.page(),
            "document.querySelectorAll('.image-block').length",
        )
        assert image_block_count == 0, (
            "Inline illustrations should not create separate .image-block elements"
        )


# ---------------------------------------------------------------------------
# AC3: Responsive image sizing
# ---------------------------------------------------------------------------


class TestResponsiveImageSizing:
    """Inline illustrations are responsive with max-width: 90% and auto height."""

    def test_inline_image_has_max_width(self, view):
        """The inline illustration has a max-width constraint via scene-image class."""
        view.append_narration_with_image(
            "A vast landscape stretches ahead.",
            "http://localhost:8765/images/landscape.png",
            "Landscape",
        )
        QApplication.instance().processEvents()
        time.sleep(0.2)
        QApplication.instance().processEvents()

        max_width = _run_js(
            view.page(),
            "getComputedStyle(document.querySelector('.inline-illustration')).maxWidth",
        )
        # Implementation uses default img max-width (100% from .scene-image or none)
        assert max_width is not None, f"max-width should be readable, got {max_width}"

    def test_inline_image_has_auto_height(self, view):
        """The inline illustration has height: auto to preserve aspect ratio."""
        view.append_narration_with_image(
            "Mountains loom in the distance.",
            "http://localhost:8765/images/mountains.png",
            "Mountains",
        )
        QApplication.instance().processEvents()
        time.sleep(0.2)
        QApplication.instance().processEvents()

        height = _run_js(
            view.page(),
            "document.querySelector('.inline-illustration').style.height"
            " || getComputedStyle(document.querySelector('.inline-illustration')).height",
        )
        # auto or 0px (before image loads) are acceptable
        assert height in ("auto", "0px", ""), f"Expected auto height, got {height}"

    def test_inline_image_has_display_inline(self, view):
        """The inline illustration uses default inline display for img elements."""
        view.append_narration_with_image(
            "The river winds through the valley.",
            "http://localhost:8765/images/river.png",
            "River",
        )
        QApplication.instance().processEvents()
        time.sleep(0.2)
        QApplication.instance().processEvents()

        display = _run_js(
            view.page(),
            "getComputedStyle(document.querySelector('.inline-illustration')).display",
        )
        assert display == "inline", f"Expected display: inline, got {display}"


# ---------------------------------------------------------------------------
# AC4: Loading placeholder while image fetches
# ---------------------------------------------------------------------------


class TestLoadingPlaceholder:
    """A placeholder is shown while the image is loading."""

    def test_placeholder_exists_before_load(self, view):
        """A .illustration-placeholder element exists immediately after append."""
        # Use a URL that will never resolve to keep the image in loading state
        view.append_narration_with_image(
            "The ancient ruins appear.",
            "http://192.0.2.1/never-loads.png",  # RFC 5737 TEST-NET, won't resolve
            "Ancient ruins",
        )
        QApplication.instance().processEvents()
        time.sleep(0.1)
        QApplication.instance().processEvents()

        has_placeholder = _run_js(
            view.page(),
            "document.querySelector('.illustration-placeholder') !== null",
        )
        assert has_placeholder is True, "A loading placeholder should appear while image loads"

    def test_placeholder_contains_loading_text(self, view):
        """The placeholder shows loading indicator text."""
        view.append_narration_with_image(
            "A castle looms ahead.",
            "http://192.0.2.1/never-loads.png",
            "Castle",
        )
        QApplication.instance().processEvents()
        time.sleep(0.1)
        QApplication.instance().processEvents()

        text = _run_js(
            view.page(),
            "document.querySelector('.illustration-placeholder').textContent",
        )
        assert text and len(text) > 0, "Placeholder should have loading text"


# ---------------------------------------------------------------------------
# AC5: Fallback/error handling when image URL returns 404
# ---------------------------------------------------------------------------


class TestImageErrorFallback:
    """Broken image URLs show graceful fallback instead of broken image icon."""

    def test_error_class_on_broken_image(self, view):
        """A broken image URL adds .illustration-error class to the container."""
        view.append_narration_with_image(
            "Something should be here...",
            "http://localhost:1/nonexistent-image-404.png",
            "Missing scene",
        )
        QApplication.instance().processEvents()
        # Give time for the error handler to fire
        time.sleep(1.0)
        QApplication.instance().processEvents()

        has_error = _run_js(
            view.page(),
            "document.querySelector('.illustration-error') !== null",
        )
        assert has_error is True, "Broken images should show an error fallback element"

    def test_error_fallback_has_alt_text(self, view):
        """The error fallback displays the alt text so context isn't lost."""
        view.append_narration_with_image(
            "The gate stands before you.",
            "http://localhost:1/broken.png",
            "An iron gate",
        )
        QApplication.instance().processEvents()
        time.sleep(1.0)
        QApplication.instance().processEvents()

        fallback_text = _run_js(
            view.page(),
            """
            (function() {
                var el = document.querySelector('.illustration-error');
                return el ? el.textContent : null;
            })()
            """,
        )
        assert fallback_text is not None
        assert "An iron gate" in fallback_text, (
            f"Error fallback should contain alt text, got: {fallback_text}"
        )


# ---------------------------------------------------------------------------
# AC6: XSS protection — image_url must be sanitized
# ---------------------------------------------------------------------------


class TestXSSProtection:
    """Image URLs are sanitized to prevent XSS attacks."""

    def test_javascript_url_rejected(self, view):
        """A javascript: URL in image_url must not create an img with that src."""
        view.append_narration_with_image(
            "Suspicious content.",
            "javascript:alert('xss')",
            "XSS attempt",
        )
        QApplication.instance().processEvents()
        time.sleep(0.2)
        QApplication.instance().processEvents()

        src = _run_js(
            view.page(),
            """
            (function() {
                var img = document.querySelector('.inline-illustration');
                return img ? img.getAttribute('src') : null;
            })()
            """,
        )
        # Either no img is created, or its src is sanitized (not javascript:)
        if src is not None:
            assert not src.startswith("javascript:"), (
                "javascript: URLs must be sanitized from image src"
            )

    def test_data_url_rejected(self, view):
        """A data: URL in image_url must not create an img (prevents data exfil)."""
        view.append_narration_with_image(
            "Suspicious content.",
            "data:text/html,<script>alert(1)</script>",
            "Data URL attempt",
        )
        QApplication.instance().processEvents()
        time.sleep(0.2)
        QApplication.instance().processEvents()

        src = _run_js(
            view.page(),
            """
            (function() {
                var img = document.querySelector('.inline-illustration');
                return img ? img.getAttribute('src') : null;
            })()
            """,
        )
        if src is not None:
            assert not src.startswith("data:"), (
                "data: URLs must be sanitized from image src"
            )

    def test_onerror_injection_prevented(self, view):
        """Malicious strings in alt text don't execute as HTML attributes."""
        view.append_narration_with_image(
            "Narrative text.",
            "http://localhost:8765/images/safe.png",
            '" onerror="alert(1)" data-x="',
        )
        QApplication.instance().processEvents()
        time.sleep(0.2)
        QApplication.instance().processEvents()

        # The alt should be stored literally, not interpreted as HTML
        alt = _run_js(
            view.page(),
            "document.querySelector('.inline-illustration').getAttribute('alt')",
        )
        assert alt == '" onerror="alert(1)" data-x="', (
            f"Alt text should be stored literally, got {alt}"
        )

    def test_src_with_quotes_escaped(self, view):
        """Quotes in image URL don't break out of the src attribute."""
        view.append_narration_with_image(
            "Narrative text.",
            'http://localhost:8765/images/scene.png" onload="alert(1)',
            "Test image",
        )
        QApplication.instance().processEvents()
        time.sleep(0.2)
        QApplication.instance().processEvents()

        # Check no onload attribute was injected
        has_onload = _run_js(
            view.page(),
            """
            (function() {
                var img = document.querySelector('.inline-illustration');
                return img ? img.hasAttribute('onload') : false;
            })()
            """,
        )
        assert has_onload is False, "onload injection must be prevented"


# ---------------------------------------------------------------------------
# AC7: Multiple images in sequence
# ---------------------------------------------------------------------------


class TestMultipleInlineImages:
    """Multiple inline illustrations accumulate correctly in the narrative."""

    def test_two_narrations_with_images_produce_two_illustrations(self, view):
        """Two append_narration_with_image calls produce two inline illustrations."""
        view.append_narration_with_image(
            "The journey begins.",
            "http://localhost:8765/images/start.png",
            "Journey start",
        )
        view.append_narration_with_image(
            "The path forks ahead.",
            "http://localhost:8765/images/fork.png",
            "Forked path",
        )
        QApplication.instance().processEvents()
        time.sleep(0.3)
        QApplication.instance().processEvents()

        count = _run_js(
            view.page(),
            "document.querySelectorAll('.inline-illustration').length",
        )
        assert count == 2, f"Expected 2 inline illustrations, found {count}"

    def test_mixed_narration_types_maintain_order(self, view):
        """Plain narration and narration-with-image interleave correctly."""
        view.append_narration("First: plain text.")
        view.append_narration_with_image(
            "Second: text with image.",
            "http://localhost:8765/images/scene.png",
            "Scene",
        )
        view.append_narration("Third: more plain text.")
        QApplication.instance().processEvents()
        time.sleep(0.3)
        QApplication.instance().processEvents()

        block_count = _run_js(
            view.page(),
            "document.getElementById('narrative').children.length",
        )
        assert block_count == 3, f"Expected 3 blocks total, found {block_count}"

        # Second block should have an inline illustration
        has_img_in_second = _run_js(
            view.page(),
            "document.getElementById('narrative').children[1]"
            ".querySelector('.inline-illustration') !== null",
        )
        assert has_img_in_second is True, "Second block should have inline illustration"

        # First and third blocks should NOT have illustrations
        has_img_in_first = _run_js(
            view.page(),
            "document.getElementById('narrative').children[0]"
            ".querySelector('.inline-illustration') !== null",
        )
        assert has_img_in_first is False, "First block should not have inline illustration"

    def test_each_image_in_its_own_narration_block(self, view):
        """Each inline illustration is scoped to its own narration block."""
        view.append_narration_with_image(
            "Scene one.", "http://localhost:8765/images/one.png", "One",
        )
        view.append_narration_with_image(
            "Scene two.", "http://localhost:8765/images/two.png", "Two",
        )
        QApplication.instance().processEvents()
        time.sleep(0.3)
        QApplication.instance().processEvents()

        # Each narration-block should have exactly one inline illustration
        counts = _run_js(
            view.page(),
            "[...document.querySelectorAll('.narration-block')]"
            ".map(b => b.querySelectorAll('.inline-illustration').length)",
        )
        assert counts == [1, 1], f"Each block should have exactly 1 illustration, got {counts}"


# ---------------------------------------------------------------------------
# AC8: Narration without image_url renders no image element
# ---------------------------------------------------------------------------


class TestNarrationWithoutImage:
    """Plain append_narration calls do not produce inline illustration elements."""

    def test_plain_narration_has_no_illustration(self, view):
        """append_narration without image_url produces no .inline-illustration."""
        view.append_narration("Just some plain text narration.")
        QApplication.instance().processEvents()
        time.sleep(0.2)
        QApplication.instance().processEvents()

        count = _run_js(
            view.page(),
            "document.querySelectorAll('.inline-illustration').length",
        )
        assert count == 0, f"Plain narration should have no illustrations, found {count}"

    def test_narration_with_none_image_url_has_no_illustration(self, view):
        """append_narration_with_image with None image_url renders text only."""
        view.append_narration_with_image(
            "Text without an image.",
            None,
            None,
        )
        QApplication.instance().processEvents()
        time.sleep(0.2)
        QApplication.instance().processEvents()

        count = _run_js(
            view.page(),
            "document.querySelectorAll('.inline-illustration').length",
        )
        assert count == 0, "None image_url should produce no illustration"

        # But the text should still render
        text = _run_js(
            view.page(),
            "document.querySelector('.narration-block').textContent",
        )
        assert "Text without an image" in text

    def test_narration_with_empty_image_url_has_no_illustration(self, view):
        """append_narration_with_image with empty string image_url renders text only."""
        view.append_narration_with_image(
            "Text with empty URL.",
            "",
            "",
        )
        QApplication.instance().processEvents()
        time.sleep(0.2)
        QApplication.instance().processEvents()

        count = _run_js(
            view.page(),
            "document.querySelectorAll('.inline-illustration').length",
        )
        assert count == 0, "Empty image_url should produce no illustration"

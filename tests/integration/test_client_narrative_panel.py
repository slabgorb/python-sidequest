"""Tests for PySide6 client NarrativeView panel.

Story 42-2: QWebEngineView narrative panel with base HTML document
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: NarrativeView renders in the main window without crashing
  AC2: append_narration adds content as div.narration-block elements
  AC3: HTML is escaped — script tags render as text, not executed
  AC4: set_genre_theme applies CSS via the #genre-theme style element
  AC5: Multiple appends accumulate in #narrative container
  AC6: append_image creates img.scene-image with correct src and alt
"""

import time

import pytest
from PySide6.QtWidgets import QApplication

pytestmark = pytest.mark.usefixtures("qapp")


def _run_js(page, script, *, timeout=3.0):
    """Run JavaScript on a QWebEnginePage and return the result synchronously.

    Spins the Qt event loop until the callback fires or timeout expires.
    """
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


# ---------------------------------------------------------------------------
# AC1: NarrativeView renders in the main window
# ---------------------------------------------------------------------------


class TestNarrativeViewExists:
    """NarrativeView class exists and is a QWebEngineView subclass."""

    def test_narrative_view_importable(self):
        """NarrativeView can be imported from sidequest.client.narrative_view."""
        from sidequest.client.narrative_view import NarrativeView

        assert NarrativeView is not None

    def test_narrative_view_is_qwebengineview(self):
        """NarrativeView subclasses QWebEngineView."""
        from PySide6.QtWebEngineWidgets import QWebEngineView

        from sidequest.client.narrative_view import NarrativeView

        assert issubclass(NarrativeView, QWebEngineView)

    def test_narrative_view_instantiates(self):
        """NarrativeView can be instantiated without crashing."""
        from sidequest.client.narrative_view import NarrativeView

        view = NarrativeView()
        assert view is not None


class TestMainWindowIntegration:
    """NarrativeView is integrated into SidequestClientApp as central widget."""

    def test_central_widget_contains_webengine(self):
        """SidequestClientApp central widget contains a QWebEngineView."""
        from PySide6.QtWebEngineWidgets import QWebEngineView

        from sidequest.client.app import SidequestClientApp

        window = SidequestClientApp()
        web_views = window.findChildren(QWebEngineView)
        assert len(web_views) >= 1, (
            "SidequestClientApp should contain at least one QWebEngineView"
        )
        window.close()

    def test_central_widget_is_narrative_view(self):
        """The QWebEngineView in the main window is a NarrativeView instance."""
        from sidequest.client.app import SidequestClientApp
        from sidequest.client.narrative_view import NarrativeView

        window = SidequestClientApp()
        narrative_views = window.findChildren(NarrativeView)
        assert len(narrative_views) == 1, (
            "SidequestClientApp should contain exactly one NarrativeView"
        )
        window.close()

    def test_placeholder_label_removed(self):
        """The 42-1 placeholder 'Connecting...' label is replaced by NarrativeView."""
        from PySide6.QtWidgets import QLabel

        from sidequest.client.app import SidequestClientApp

        window = SidequestClientApp()
        labels = window.findChildren(QLabel)
        label_texts = [label.text() for label in labels]
        assert not any("Connecting" in t for t in label_texts), (
            "Placeholder label should be replaced by NarrativeView"
        )
        window.close()


# ---------------------------------------------------------------------------
# AC1 + Base HTML: The web view loads a base HTML document
# ---------------------------------------------------------------------------


class TestBaseHTMLDocument:
    """NarrativeView loads a base HTML document with required structure."""

    @pytest.fixture
    def view(self):
        from sidequest.client.narrative_view import NarrativeView

        v = NarrativeView()
        _wait_for_load(v)
        yield v
        v.close()

    def test_html_loaded_not_blank(self, view):
        """The NarrativeView loads HTML content, not a blank page."""
        html = _run_js(view.page(), "document.documentElement.outerHTML")
        assert html is not None
        assert len(html) > 50, "Base HTML should be a non-trivial document"

    def test_has_narrative_container(self, view):
        """Base HTML has a div with id='narrative'."""
        exists = _run_js(
            view.page(),
            "document.getElementById('narrative') !== null",
        )
        assert exists is True, "Base HTML must contain <div id='narrative'>"

    def test_has_base_styles_element(self, view):
        """Base HTML has a <style id='base-styles'> element."""
        exists = _run_js(
            view.page(),
            "document.getElementById('base-styles') !== null",
        )
        assert exists is True, "Base HTML must contain <style id='base-styles'>"

    def test_has_genre_theme_element(self, view):
        """Base HTML has a <style id='genre-theme'> element for CSS injection."""
        exists = _run_js(
            view.page(),
            "document.getElementById('genre-theme') !== null",
        )
        assert exists is True, "Base HTML must contain <style id='genre-theme'>"

    def test_narrative_container_initially_empty(self, view):
        """The #narrative container starts with no children."""
        count = _run_js(
            view.page(),
            "document.getElementById('narrative').children.length",
        )
        assert count == 0, "Narrative container should be empty on load"


# ---------------------------------------------------------------------------
# AC2: append_narration adds content
# ---------------------------------------------------------------------------


class TestAppendNarration:
    """append_narration() adds div.narration-block elements to #narrative."""

    @pytest.fixture
    def view(self):
        from sidequest.client.narrative_view import NarrativeView

        v = NarrativeView()
        _wait_for_load(v)
        yield v
        v.close()

    def test_has_append_narration_method(self):
        """NarrativeView has an append_narration method."""
        from sidequest.client.narrative_view import NarrativeView

        view = NarrativeView()
        assert hasattr(view, "append_narration")
        assert callable(view.append_narration)
        view.close()

    def test_append_narration_adds_block(self, view):
        """append_narration adds a div.narration-block to #narrative."""
        view.append_narration("The tavern smells of smoke.")
        QApplication.instance().processEvents()
        time.sleep(0.1)
        QApplication.instance().processEvents()

        count = _run_js(
            view.page(),
            "document.querySelectorAll('.narration-block').length",
        )
        assert count == 1, f"Expected 1 narration-block, found {count}"

    def test_append_narration_contains_text(self, view):
        """The narration block contains the provided text."""
        view.append_narration("The tavern smells of smoke.")
        QApplication.instance().processEvents()
        time.sleep(0.1)
        QApplication.instance().processEvents()

        text = _run_js(
            view.page(),
            "document.querySelector('.narration-block').textContent",
        )
        assert "The tavern smells of smoke." in text


# ---------------------------------------------------------------------------
# AC3: HTML is escaped
# ---------------------------------------------------------------------------


class TestHTMLEscaping:
    """append_narration escapes HTML to prevent XSS."""

    @pytest.fixture
    def view(self):
        from sidequest.client.narrative_view import NarrativeView

        v = NarrativeView()
        _wait_for_load(v)
        yield v
        v.close()

    def test_script_tag_is_escaped(self, view):
        """Script tags in narration text appear as literal text, not executed."""
        view.append_narration("<script>alert(1)</script>")
        QApplication.instance().processEvents()
        time.sleep(0.1)
        QApplication.instance().processEvents()

        text = _run_js(
            view.page(),
            "document.querySelector('.narration-block').textContent",
        )
        assert "<script>" in text or "&lt;script&gt;" in text, (
            "Script tags should be escaped, not executed"
        )

    def test_html_tags_are_escaped(self, view):
        """HTML tags in narration text render as literal text."""
        view.append_narration("<b>bold</b> and <img src=x onerror=alert(1)>")
        QApplication.instance().processEvents()
        time.sleep(0.1)
        QApplication.instance().processEvents()

        # Should NOT have an actual <b> or <img> element inside the narration block
        has_img = _run_js(
            view.page(),
            "document.querySelector('.narration-block img') !== null",
        )
        assert has_img is False, "HTML tags should be escaped, not rendered"


# ---------------------------------------------------------------------------
# AC4: set_genre_theme applies CSS
# ---------------------------------------------------------------------------


class TestGenreTheme:
    """set_genre_theme() injects CSS into the #genre-theme style element."""

    @pytest.fixture
    def view(self):
        from sidequest.client.narrative_view import NarrativeView

        v = NarrativeView()
        _wait_for_load(v)
        yield v
        v.close()

    def test_has_set_genre_theme_method(self):
        """NarrativeView has a set_genre_theme method."""
        from sidequest.client.narrative_view import NarrativeView

        view = NarrativeView()
        assert hasattr(view, "set_genre_theme")
        assert callable(view.set_genre_theme)
        view.close()

    def test_genre_theme_applies_background(self, view):
        """set_genre_theme can change the body background color."""
        view.set_genre_theme("body { background-color: rgb(255, 0, 0) !important; }")
        QApplication.instance().processEvents()
        time.sleep(0.2)
        QApplication.instance().processEvents()

        bg = _run_js(
            view.page(),
            "getComputedStyle(document.body).backgroundColor",
        )
        assert bg == "rgb(255, 0, 0)", f"Expected red background, got {bg}"

    def test_genre_theme_replaces_previous(self, view):
        """Calling set_genre_theme twice replaces the first theme."""
        view.set_genre_theme("body { background-color: rgb(255, 0, 0) !important; }")
        QApplication.instance().processEvents()
        time.sleep(0.1)
        QApplication.instance().processEvents()

        view.set_genre_theme("body { background-color: rgb(0, 0, 255) !important; }")
        QApplication.instance().processEvents()
        time.sleep(0.2)
        QApplication.instance().processEvents()

        bg = _run_js(
            view.page(),
            "getComputedStyle(document.body).backgroundColor",
        )
        assert bg == "rgb(0, 0, 255)", f"Expected blue background after replace, got {bg}"


# ---------------------------------------------------------------------------
# AC5: Multiple appends accumulate
# ---------------------------------------------------------------------------


class TestMultipleAppends:
    """Multiple append_narration calls accumulate in #narrative."""

    @pytest.fixture
    def view(self):
        from sidequest.client.narrative_view import NarrativeView

        v = NarrativeView()
        _wait_for_load(v)
        yield v
        v.close()

    def test_three_appends_produce_three_blocks(self, view):
        """Three append_narration calls produce three narration-block divs."""
        view.append_narration("First passage.")
        view.append_narration("Second passage.")
        view.append_narration("Third passage.")
        QApplication.instance().processEvents()
        time.sleep(0.2)
        QApplication.instance().processEvents()

        count = _run_js(
            view.page(),
            "document.querySelectorAll('.narration-block').length",
        )
        assert count == 3, f"Expected 3 narration-blocks, found {count}"

    def test_appends_preserve_order(self, view):
        """Narration blocks appear in the order they were appended."""
        view.append_narration("Alpha")
        view.append_narration("Beta")
        view.append_narration("Gamma")
        QApplication.instance().processEvents()
        time.sleep(0.2)
        QApplication.instance().processEvents()

        texts = _run_js(
            view.page(),
            "[...document.querySelectorAll('.narration-block')]"
            ".map(el => el.textContent)",
        )
        assert texts[0] == "Alpha"
        assert texts[1] == "Beta"
        assert texts[2] == "Gamma"


# ---------------------------------------------------------------------------
# AC5 continued: Auto-scroll on new content
# ---------------------------------------------------------------------------


class TestAutoScroll:
    """New narration content triggers auto-scroll to bottom."""

    @pytest.fixture
    def view(self):
        from sidequest.client.narrative_view import NarrativeView

        v = NarrativeView()
        v.resize(400, 200)  # Small viewport to force scrollbar
        _wait_for_load(v)
        yield v
        v.close()

    def test_scroll_to_bottom_after_many_appends(self, view):
        """After many appends, the view is scrolled near the bottom."""
        for i in range(30):
            view.append_narration(f"Long narration passage number {i}. " * 5)
        QApplication.instance().processEvents()
        time.sleep(0.5)
        QApplication.instance().processEvents()

        at_bottom = _run_js(
            view.page(),
            "(window.innerHeight + window.scrollY) >= (document.body.scrollHeight - 50)",
        )
        assert at_bottom is True, "View should auto-scroll to bottom after appends"


# ---------------------------------------------------------------------------
# AC6: append_image creates img.scene-image
# ---------------------------------------------------------------------------


class TestAppendImage:
    """append_image() adds img.scene-image elements."""

    @pytest.fixture
    def view(self):
        from sidequest.client.narrative_view import NarrativeView

        v = NarrativeView()
        _wait_for_load(v)
        yield v
        v.close()

    def test_has_append_image_method(self):
        """NarrativeView has an append_image method."""
        from sidequest.client.narrative_view import NarrativeView

        view = NarrativeView()
        assert hasattr(view, "append_image")
        assert callable(view.append_image)
        view.close()

    def test_append_image_creates_img(self, view):
        """append_image adds an img.scene-image element."""
        view.append_image("http://localhost:8765/images/scene.png", "A foggy tavern")
        QApplication.instance().processEvents()
        time.sleep(0.1)
        QApplication.instance().processEvents()

        count = _run_js(
            view.page(),
            "document.querySelectorAll('.scene-image').length",
        )
        assert count == 1, f"Expected 1 scene-image, found {count}"

    def test_append_image_has_correct_src(self, view):
        """The img element has the correct src attribute."""
        view.append_image("http://localhost:8765/images/scene.png", "A foggy tavern")
        QApplication.instance().processEvents()
        time.sleep(0.1)
        QApplication.instance().processEvents()

        src = _run_js(
            view.page(),
            "document.querySelector('.scene-image').getAttribute('src')",
        )
        assert src == "http://localhost:8765/images/scene.png"

    def test_append_image_has_correct_alt(self, view):
        """The img element has the correct alt attribute."""
        view.append_image("http://localhost:8765/images/scene.png", "A foggy tavern")
        QApplication.instance().processEvents()
        time.sleep(0.1)
        QApplication.instance().processEvents()

        alt = _run_js(
            view.page(),
            "document.querySelector('.scene-image').getAttribute('alt')",
        )
        assert alt == "A foggy tavern"

    def test_append_image_wrapped_in_div(self, view):
        """The img is wrapped in a div.image-block container."""
        view.append_image("http://localhost:8765/images/scene.png", "A foggy tavern")
        QApplication.instance().processEvents()
        time.sleep(0.1)
        QApplication.instance().processEvents()

        has_wrapper = _run_js(
            view.page(),
            "document.querySelector('.image-block') !== null",
        )
        assert has_wrapper is True, "Image should be wrapped in div.image-block"

    def test_append_image_js_escape_sequences(self, view):
        """JS escape sequences in src/alt don't break out of JS strings."""
        malicious_src = "http://evil.com/\\x27);alert(1);//"
        malicious_alt = "\\u0027);alert(1);//"
        view.append_image(malicious_src, malicious_alt)
        QApplication.instance().processEvents()
        time.sleep(0.1)
        QApplication.instance().processEvents()

        src = _run_js(
            view.page(),
            "document.querySelector('.scene-image').getAttribute('src')",
        )
        assert src == malicious_src, f"src should be stored literally, got {src}"

        alt = _run_js(
            view.page(),
            "document.querySelector('.scene-image').getAttribute('alt')",
        )
        assert alt == malicious_alt, f"alt should be stored literally, got {alt}"

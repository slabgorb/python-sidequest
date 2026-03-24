"""Tests for whisper text blocks in the narrative panel.

Story 44-3: Whisper text blocks styled differently for private narration
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: NarrativeView has append_whisper(text, player_id) that renders whisper-styled HTML
  AC2: Whisper blocks have CSS class "whisper-block" with visual differentiation
  AC3: HTML template includes CSS rules for .whisper-block styling
  AC4: app.py handles NarrationSegment with audience=SPECIFIC_PLAYER via append_whisper
"""

import time
from unittest.mock import MagicMock, patch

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


# ---------------------------------------------------------------------------
# AC1: NarrativeView has append_whisper(text, player_id)
# ---------------------------------------------------------------------------


class TestAppendWhisperMethod:
    """NarrativeView exposes an append_whisper method for private narration."""

    def test_has_append_whisper_method(self):
        """NarrativeView has an append_whisper method."""
        from sidequest.client.narrative_view import NarrativeView

        view = NarrativeView()
        assert hasattr(view, "append_whisper"), (
            "NarrativeView must have an append_whisper method"
        )
        assert callable(view.append_whisper)
        view.close()

    def test_append_whisper_accepts_text_and_player_id(self):
        """append_whisper accepts text and player_id arguments."""
        from sidequest.client.narrative_view import NarrativeView

        view = NarrativeView()
        _wait_for_load(view)
        # Should not raise
        view.append_whisper("You hear a faint voice...", "player-123")
        QApplication.instance().processEvents()
        view.close()

    @pytest.fixture
    def view(self):
        from sidequest.client.narrative_view import NarrativeView

        v = NarrativeView()
        _wait_for_load(v)
        yield v
        v.close()

    def test_append_whisper_adds_block_to_dom(self, view):
        """append_whisper adds an element to the #narrative container."""
        view.append_whisper("A secret whispered in your ear.", "player-abc")
        QApplication.instance().processEvents()
        time.sleep(0.1)
        QApplication.instance().processEvents()

        count = _run_js(
            view.page(),
            "document.getElementById('narrative').children.length",
        )
        assert count >= 1, "append_whisper should add content to #narrative"

    def test_append_whisper_contains_text(self, view):
        """The whisper block contains the provided text."""
        view.append_whisper("Only you can see this message.", "player-xyz")
        QApplication.instance().processEvents()
        time.sleep(0.1)
        QApplication.instance().processEvents()

        text = _run_js(
            view.page(),
            "document.getElementById('narrative').textContent",
        )
        assert "Only you can see this message." in text


# ---------------------------------------------------------------------------
# AC2: Whisper blocks have CSS class "whisper-block" with visual styling
# ---------------------------------------------------------------------------


class TestWhisperBlockStyling:
    """Whisper blocks use the 'whisper-block' CSS class with distinct visuals."""

    @pytest.fixture
    def view(self):
        from sidequest.client.narrative_view import NarrativeView

        v = NarrativeView()
        _wait_for_load(v)
        yield v
        v.close()

    def test_whisper_block_has_css_class(self, view):
        """append_whisper creates an element with class 'whisper-block'."""
        view.append_whisper("Secret information.", "player-1")
        QApplication.instance().processEvents()
        time.sleep(0.1)
        QApplication.instance().processEvents()

        count = _run_js(
            view.page(),
            "document.querySelectorAll('.whisper-block').length",
        )
        assert count == 1, f"Expected 1 whisper-block, found {count}"

    def test_whisper_block_has_italic_text(self, view):
        """Whisper blocks render with italic font style."""
        view.append_whisper("A quiet murmur.", "player-1")
        QApplication.instance().processEvents()
        time.sleep(0.1)
        QApplication.instance().processEvents()

        style = _run_js(
            view.page(),
            "getComputedStyle(document.querySelector('.whisper-block')).fontStyle",
        )
        assert style == "italic", f"Expected italic font style, got {style}"

    def test_whisper_block_has_left_border(self, view):
        """Whisper blocks have a visible left border for accent indication."""
        view.append_whisper("Whispered words.", "player-1")
        QApplication.instance().processEvents()
        time.sleep(0.1)
        QApplication.instance().processEvents()

        border = _run_js(
            view.page(),
            "getComputedStyle(document.querySelector('.whisper-block')).borderLeftStyle",
        )
        assert border == "solid", f"Expected solid left border, got {border}"

        width = _run_js(
            view.page(),
            "getComputedStyle(document.querySelector('.whisper-block')).borderLeftWidth",
        )
        # Border should be at least 2px
        px_value = float(width.replace("px", ""))
        assert px_value >= 2, f"Expected left border >= 2px, got {width}"

    def test_whisper_block_background_differs_from_body(self, view):
        """Whisper blocks have a background color distinct from the page body."""
        view.append_whisper("Hidden narration.", "player-1")
        QApplication.instance().processEvents()
        time.sleep(0.1)
        QApplication.instance().processEvents()

        body_bg = _run_js(
            view.page(),
            "getComputedStyle(document.body).backgroundColor",
        )
        whisper_bg = _run_js(
            view.page(),
            "getComputedStyle(document.querySelector('.whisper-block')).backgroundColor",
        )
        assert whisper_bg != body_bg, (
            f"Whisper background ({whisper_bg}) should differ from body ({body_bg})"
        )

    def test_multiple_whispers_each_have_class(self, view):
        """Multiple append_whisper calls each produce a whisper-block."""
        view.append_whisper("First secret.", "player-1")
        view.append_whisper("Second secret.", "player-1")
        QApplication.instance().processEvents()
        time.sleep(0.2)
        QApplication.instance().processEvents()

        count = _run_js(
            view.page(),
            "document.querySelectorAll('.whisper-block').length",
        )
        assert count == 2, f"Expected 2 whisper-blocks, found {count}"


# ---------------------------------------------------------------------------
# AC3: HTML template includes CSS rules for .whisper-block
# ---------------------------------------------------------------------------


class TestWhisperBlockCSS:
    """The base HTML template includes CSS rules for .whisper-block styling."""

    def test_base_html_contains_whisper_block_rule(self):
        """_BASE_HTML includes a CSS rule targeting .whisper-block."""
        from sidequest.client.narrative_view import _BASE_HTML

        assert ".whisper-block" in _BASE_HTML, (
            "_BASE_HTML must include a .whisper-block CSS rule"
        )

    def test_whisper_css_includes_font_style(self):
        """The .whisper-block CSS rule sets font-style: italic."""
        from sidequest.client.narrative_view import _BASE_HTML

        # Find .whisper-block rule and check for italic within it
        whisper_idx = _BASE_HTML.find(".whisper-block")
        if whisper_idx == -1:
            pytest.fail("No .whisper-block rule found in _BASE_HTML")
        rule_section = _BASE_HTML[whisper_idx:whisper_idx + 300]
        assert "font-style" in rule_section and "italic" in rule_section, (
            ".whisper-block CSS must set font-style: italic"
        )

    def test_whisper_css_includes_border(self):
        """The .whisper-block CSS rule includes a border property."""
        from sidequest.client.narrative_view import _BASE_HTML

        # The CSS should reference border-left for whisper-block
        assert "border-left" in _BASE_HTML, (
            ".whisper-block CSS must include a border-left property"
        )

    def test_whisper_css_includes_background(self):
        """The .whisper-block CSS rule includes a background property."""
        from sidequest.client.narrative_view import _BASE_HTML

        # Check that there's a background rule associated with whisper styling
        # We look for background in the context of the whisper styling section
        whisper_idx = _BASE_HTML.find(".whisper-block")
        if whisper_idx == -1:
            pytest.fail("No .whisper-block rule found in _BASE_HTML")
        # Check that background appears after the whisper-block selector
        # (within a reasonable range — the rule body)
        rule_section = _BASE_HTML[whisper_idx:whisper_idx + 300]
        assert "background" in rule_section, (
            ".whisper-block CSS must include a background property"
        )


# ---------------------------------------------------------------------------
# AC4: app.py routes SPECIFIC_PLAYER segments to append_whisper
# ---------------------------------------------------------------------------


class TestAppWhisperRouting:
    """SidequestClientApp routes NarrationSegment with SPECIFIC_PLAYER to append_whisper."""

    def test_on_narration_calls_append_whisper_for_specific_player(self):
        """When payload contains a segment with audience='player', append_whisper is called."""
        from sidequest.client.app import SidequestClientApp

        window = SidequestClientApp()
        window._player_id = "player-1"
        window._player_name = "Aberu"
        window.narrative_view.append_whisper = MagicMock()

        # Simulate a narration payload with audience info
        payload = {
            "text": "You notice a hidden passage behind the bookshelf.",
            "audience": "player",
            "target_player": "player-1",
        }
        window._on_narration(payload)

        window.narrative_view.append_whisper.assert_called_once_with(
            "You notice a hidden passage behind the bookshelf.",
            "player-1",
        )
        window.close()

    def test_on_narration_uses_append_markdown_for_all_audience(self):
        """When payload has audience='all' or no audience, append_markdown is used."""
        from sidequest.client.app import SidequestClientApp

        window = SidequestClientApp()
        window._player_id = "player-1"
        window._player_name = "Aberu"
        window.narrative_view.append_markdown = MagicMock()
        window.narrative_view.append_whisper = MagicMock()

        payload = {
            "text": "The sun sets over the valley.",
            "audience": "all",
        }
        window._on_narration(payload)

        window.narrative_view.append_markdown.assert_called_once()
        window.narrative_view.append_whisper.assert_not_called()
        window.close()

    def test_on_narration_no_audience_field_defaults_to_markdown(self):
        """When payload has no audience field, it falls back to append_markdown."""
        from sidequest.client.app import SidequestClientApp

        window = SidequestClientApp()
        window._player_id = "player-1"
        window._player_name = "Aberu"
        window.narrative_view.append_markdown = MagicMock()
        window.narrative_view.append_whisper = MagicMock()

        payload = {"text": "The wind howls through the pass."}
        window._on_narration(payload)

        window.narrative_view.append_markdown.assert_called_once()
        window.narrative_view.append_whisper.assert_not_called()
        window.close()

    def test_whisper_only_shown_to_target_player(self):
        """A whisper targeted at a different player does NOT call append_whisper."""
        from sidequest.client.app import SidequestClientApp

        window = SidequestClientApp()
        window._player_id = "player-1"
        window._player_name = "Aberu"
        window.narrative_view.append_whisper = MagicMock()
        window.narrative_view.append_markdown = MagicMock()

        # Targeted at player-2, not player-1
        payload = {
            "text": "Something meant for another player.",
            "audience": "player",
            "target_player": "player-2",
        }
        window._on_narration(payload)

        # Should NOT render at all — not as whisper, not as markdown
        window.narrative_view.append_whisper.assert_not_called()
        window.narrative_view.append_markdown.assert_not_called()
        window.close()


# ---------------------------------------------------------------------------
# Edge cases: HTML escaping in whispers
# ---------------------------------------------------------------------------


class TestWhisperEscaping:
    """Whisper content is properly escaped to prevent XSS."""

    @pytest.fixture
    def view(self):
        from sidequest.client.narrative_view import NarrativeView

        v = NarrativeView()
        _wait_for_load(v)
        yield v
        v.close()

    def test_whisper_escapes_html_tags(self, view):
        """Script tags in whisper text are escaped, not executed."""
        view.append_whisper("<script>alert('xss')</script>", "player-1")
        QApplication.instance().processEvents()
        time.sleep(0.1)
        QApplication.instance().processEvents()

        # The script tag should appear as text, not as an actual script element
        has_script = _run_js(
            view.page(),
            "document.querySelector('.whisper-block script') !== null",
        )
        assert has_script is False, "Script tags in whisper text must be escaped"

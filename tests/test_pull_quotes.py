"""Tests for pull quote rendering system.

Story 55-4: Pull quotes — narrator-tagged dramatic lines styled as decorative callouts
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: Blockquote syntax (> text) renders as styled pull quote
  AC2: Consecutive > lines render as single pull quote block
  AC3: Genre-themed styling — border color, quote mark glyph, font size
  AC4: Pull quotes are own visual block — centered, with spacing
  AC5: Edge cases — empty or single-char blockquotes render without error
"""

import sys

from PySide6.QtWidgets import QApplication

from sidequest.genre.models import GenreTheme

_qapp = QApplication.instance() or QApplication(sys.argv)


# ---------------------------------------------------------------------------
# AC1: Blockquote syntax renders as pull quote CSS
# ---------------------------------------------------------------------------


class TestPullQuoteCSSExists:
    """Generated CSS includes .pull-quote rules."""

    def test_pull_quote_class_in_css(self):
        """CSS contains .pull-quote rule."""
        from sidequest.ui.theme import generate_web_theme_css

        css = generate_web_theme_css(GenreTheme())

        assert ".pull-quote" in css

    def test_pull_quote_font_size(self):
        """Pull quotes have larger font size (~1.2em)."""
        from sidequest.ui.theme import generate_web_theme_css

        css = generate_web_theme_css(GenreTheme())

        # Find the .pull-quote rule and check font-size
        idx = css.find(".pull-quote")
        assert idx >= 0
        brace_start = css.index("{", idx)
        brace_end = css.index("}", brace_start)
        rule = css[brace_start:brace_end]
        assert "font-size" in rule

    def test_pull_quote_centered_or_indented(self):
        """Pull quotes are visually distinct — centered or indented."""
        from sidequest.ui.theme import generate_web_theme_css

        css = generate_web_theme_css(GenreTheme())

        idx = css.find(".pull-quote")
        assert idx >= 0
        brace_start = css.index("{", idx)
        brace_end = css.index("}", brace_start)
        rule = css[brace_start:brace_end]

        # Should have either text-align: center or margin for indentation
        has_centering = "text-align" in rule
        has_margin = "margin" in rule
        has_max_width = "max-width" in rule
        assert has_centering or has_margin or has_max_width

    def test_pull_quote_spacing(self):
        """Pull quotes have spacing above and below."""
        from sidequest.ui.theme import generate_web_theme_css

        css = generate_web_theme_css(GenreTheme())

        idx = css.find(".pull-quote")
        assert idx >= 0
        brace_start = css.index("{", idx)
        brace_end = css.index("}", brace_start)
        rule = css[brace_start:brace_end]

        # Should have margin or padding for spacing
        assert "margin" in rule or "padding" in rule


# ---------------------------------------------------------------------------
# AC3: Genre-themed styling
# ---------------------------------------------------------------------------


class TestPullQuoteGenreTheme:
    """Pull quote styling uses genre theme accent color."""

    def test_accent_color_in_pull_quote(self):
        """Pull quote uses var(--accent) for border or decoration."""
        from sidequest.ui.theme import generate_web_theme_css

        css = generate_web_theme_css(GenreTheme())

        # The .pull-quote rule should reference the accent color variable
        idx = css.find(".pull-quote")
        assert idx >= 0
        brace_start = css.index("{", idx)
        brace_end = css.index("}", brace_start)
        rule = css[brace_start:brace_end]

        assert "var(--accent)" in rule

    def test_different_themes_produce_different_pull_quotes(self):
        """Two different themes produce different pull quote styling via CSS vars."""
        from sidequest.ui.theme import generate_web_theme_css

        low_fantasy = GenreTheme(accent="#CD853F")
        neon = GenreTheme(accent="#39FF14")

        css_lf = generate_web_theme_css(low_fantasy)
        css_neon = generate_web_theme_css(neon)

        # Both should have .pull-quote
        assert ".pull-quote" in css_lf
        assert ".pull-quote" in css_neon

        # The accent colors in :root should differ
        assert "#CD853F" in css_lf
        assert "#39FF14" in css_neon

    def test_pull_quote_border_style(self):
        """Pull quote has a left border (similar to whisper but distinct)."""
        from sidequest.ui.theme import generate_web_theme_css

        css = generate_web_theme_css(GenreTheme())

        idx = css.find(".pull-quote")
        assert idx >= 0
        brace_start = css.index("{", idx)
        brace_end = css.index("}", brace_start)
        rule = css[brace_start:brace_end]

        assert "border-left" in rule or "border" in rule


# ---------------------------------------------------------------------------
# AC3: Theme config for quote mark glyph
# ---------------------------------------------------------------------------


class TestPullQuoteThemeConfig:
    """pull_quote config block in GenreTheme via extra='allow'."""

    def test_genre_theme_accepts_pull_quote_config(self):
        """GenreTheme extra='allow' accepts pull_quote configuration."""
        theme = GenreTheme(
            pull_quote={
                "glyph": "\u201c",
                "style": "centered",
            }
        )

        assert theme.pull_quote["glyph"] == "\u201c"

    def test_default_theme_has_no_pull_quote_config(self):
        """Default GenreTheme has no pull_quote key."""
        theme = GenreTheme()
        assert not hasattr(theme, "pull_quote") or getattr(theme, "pull_quote", None) is None


# ---------------------------------------------------------------------------
# AC1 / AC2: simpleMarkdown blockquote parsing
# ---------------------------------------------------------------------------


class TestSimpleMarkdownBlockquote:
    """simpleMarkdown() JS parses > blockquote syntax into pull-quote HTML."""

    def _run_simple_markdown(self, md_text: str) -> str:
        """Execute simpleMarkdown() in the NarrativeView JS engine and return HTML."""
        from sidequest.client.narrative_view import NarrativeView

        view = NarrativeView()
        # Execute simpleMarkdown and capture result
        result = view.page().runJavaScript(
            f"simpleMarkdown({_js_string(md_text)})",
            0,
        )
        # runJavaScript is async — use blocking variant for tests
        return _run_js_sync(view, f"simpleMarkdown({_js_string(md_text)})")

    def test_single_blockquote_becomes_pull_quote(self):
        """Single > line renders as pull-quote element."""
        html = _render_markdown("> The river does not push. It flows.")

        assert "pull-quote" in html
        assert "The river does not push. It flows." in html

    def test_blockquote_not_plain_paragraph(self):
        """Blockquote should NOT render as plain <p> tag."""
        html = _render_markdown("> The river does not push.")

        # Should not be a bare <p> wrapping the quote text
        assert "<p>&gt;" not in html

    def test_multiline_blockquote_single_block(self):
        """Consecutive > lines render as single pull-quote block."""
        md = "> The river does not push.\n> It flows. And in flowing,\n> it arrives."
        html = _render_markdown(md)

        # Should produce exactly one pull-quote element
        assert html.count("pull-quote") == 1
        assert "The river does not push." in html
        assert "it arrives." in html

    def test_blockquote_strips_prefix(self):
        """The > prefix is stripped from rendered text."""
        html = _render_markdown("> Wisdom of the ancients.")

        assert "Wisdom of the ancients." in html
        # The > character should be consumed, not visible
        assert "&gt; Wisdom" not in html

    def test_mixed_content_paragraph_then_quote(self):
        """Paragraph followed by blockquote renders as separate blocks."""
        md = "The sensei spoke softly.\n\n> The river does not push."
        html = _render_markdown(md)

        assert "The sensei spoke softly." in html
        assert "pull-quote" in html
        assert "The river does not push." in html

    def test_mixed_content_quote_then_paragraph(self):
        """Blockquote followed by paragraph renders as separate blocks."""
        md = "> The prophecy was spoken.\n\nSilence followed."
        html = _render_markdown(md)

        assert "pull-quote" in html
        assert "The prophecy was spoken." in html
        assert "Silence followed." in html


# ---------------------------------------------------------------------------
# AC4: Pull quotes are own visual block
# ---------------------------------------------------------------------------


class TestPullQuoteVisualBlock:
    """Pull quotes break out of paragraph flow as distinct blocks."""

    def test_pull_quote_is_not_inline(self):
        """Pull quote is a block-level element, not inline."""
        html = _render_markdown("> Stand and deliver.")

        # Should be a div or blockquote, not inside a <p>
        assert '<div class="pull-quote"' in html or "<blockquote" in html

    def test_pull_quote_between_paragraphs(self):
        """Quote between paragraphs creates three distinct blocks."""
        md = "Before the quote.\n\n> The prophecy.\n\nAfter the quote."
        html = _render_markdown(md)

        # All three pieces should be present
        assert "Before the quote." in html
        assert "The prophecy." in html
        assert "After the quote." in html
        assert "pull-quote" in html


# ---------------------------------------------------------------------------
# AC5: Edge cases
# ---------------------------------------------------------------------------


class TestPullQuoteEdgeCases:
    """Edge cases don't crash the renderer."""

    def test_empty_blockquote(self):
        """Empty blockquote (> with nothing after) renders without error."""
        html = _render_markdown("> ")

        # Should not raise, should produce some output
        assert html is not None

    def test_single_char_blockquote(self):
        """Single character blockquote (> x) renders without error."""
        html = _render_markdown("> x")

        assert html is not None
        assert "x" in html

    def test_blockquote_with_bold(self):
        """Blockquote containing **bold** text preserves formatting."""
        html = _render_markdown("> The **ancient** prophecy.")

        assert "pull-quote" in html
        assert "<b>ancient</b>" in html or "<strong>ancient</strong>" in html

    def test_blockquote_with_italic(self):
        """Blockquote containing *italic* text preserves formatting."""
        html = _render_markdown("> *Whispered words* of power.")

        assert "pull-quote" in html
        assert "<i>Whispered words</i>" in html or "<em>Whispered words</em>" in html

    def test_multiple_separate_blockquotes(self):
        """Two blockquotes separated by text render as two pull-quotes."""
        md = "> First prophecy.\n\nSome text.\n\n> Second prophecy."
        html = _render_markdown(md)

        assert html.count("pull-quote") == 2


# ---------------------------------------------------------------------------
# Test helpers: JS execution in QWebEngineView
# ---------------------------------------------------------------------------


def _js_string(s: str) -> str:
    """Escape a Python string for JS embedding."""
    import json

    return json.dumps(s)


def _render_markdown(md_text: str) -> str:
    """Render markdown through NarrativeView's simpleMarkdown and return HTML.

    Uses a QWebEngineView to execute the actual JS function,
    ensuring we test the real rendering pipeline.
    """
    import json

    from PySide6.QtCore import QEventLoop, QTimer
    from PySide6.QtWebEngineWidgets import QWebEngineView

    from sidequest.client.narrative_view import NarrativeView

    view = NarrativeView()

    # Wait for initial page load
    loop = QEventLoop()
    view.loadFinished.connect(loop.quit)
    QTimer.singleShot(5000, loop.quit)  # 5s timeout
    loop.exec()

    # Run simpleMarkdown and capture result
    result_container: list[str] = []
    js_code = f"simpleMarkdown({json.dumps(md_text)})"

    inner_loop = QEventLoop()

    def callback(result: str) -> None:
        result_container.append(result if result else "")
        inner_loop.quit()

    view.page().runJavaScript(js_code, callback)
    QTimer.singleShot(3000, inner_loop.quit)
    inner_loop.exec()

    return result_container[0] if result_container else ""

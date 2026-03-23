"""Tests for genre pack CSS theme engine.

Story 42-6: Genre pack CSS theme engine
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: generate_web_theme_css() exists and is importable
  AC2: CSS output contains correct color custom properties
  AC3: generate_theme_css() (TUI) is unaffected
  AC4: CSS applied to NarrativeView matches genre colors
  AC5: client_theme.css appended when present in genre pack dir
  AC6: Extra fields (web_font_family) included in CSS output
"""

import sys
import tempfile
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from sidequest.genre.models import GenreTheme

_qapp = QApplication.instance() or QApplication(sys.argv)


# ---------------------------------------------------------------------------
# AC1: Function exists and is importable
# ---------------------------------------------------------------------------


class TestWebThemeCSSImport:
    """generate_web_theme_css function exists."""

    def test_function_importable(self):
        """generate_web_theme_css can be imported from sidequest.ui.theme."""
        from sidequest.ui.theme import generate_web_theme_css

        assert callable(generate_web_theme_css)

    def test_accepts_genre_theme(self):
        """Function accepts a GenreTheme and returns a string."""
        from sidequest.ui.theme import generate_web_theme_css

        theme = GenreTheme()
        result = generate_web_theme_css(theme)
        assert isinstance(result, str)
        assert len(result) > 0


# ---------------------------------------------------------------------------
# AC2: CSS contains correct color custom properties
# ---------------------------------------------------------------------------


class TestCSSColorProperties:
    """Generated CSS includes color values from GenreTheme."""

    def test_primary_color_in_css(self):
        """CSS contains --primary custom property with theme value."""
        from sidequest.ui.theme import generate_web_theme_css

        theme = GenreTheme(primary="#8B0000")
        css = generate_web_theme_css(theme)
        assert "--primary: #8B0000" in css

    def test_background_color_in_css(self):
        """CSS contains --background custom property."""
        from sidequest.ui.theme import generate_web_theme_css

        theme = GenreTheme(background="#0a0a0a")
        css = generate_web_theme_css(theme)
        assert "--background: #0a0a0a" in css

    def test_text_color_in_css(self):
        """CSS contains --text custom property."""
        from sidequest.ui.theme import generate_web_theme_css

        theme = GenreTheme(text="#d4c5a9")
        css = generate_web_theme_css(theme)
        assert "--text: #d4c5a9" in css

    def test_accent_color_in_css(self):
        """CSS contains --accent custom property."""
        from sidequest.ui.theme import generate_web_theme_css

        theme = GenreTheme(accent="#CD853F")
        css = generate_web_theme_css(theme)
        assert "--accent: #CD853F" in css

    def test_secondary_color_in_css(self):
        """CSS contains --secondary custom property."""
        from sidequest.ui.theme import generate_web_theme_css

        theme = GenreTheme(secondary="#6B4423")
        css = generate_web_theme_css(theme)
        assert "--secondary: #6B4423" in css

    def test_surface_color_in_css(self):
        """CSS contains --surface custom property."""
        from sidequest.ui.theme import generate_web_theme_css

        theme = GenreTheme(surface="#2d2d2d")
        css = generate_web_theme_css(theme)
        assert "--surface: #2d2d2d" in css

    def test_body_uses_css_variables(self):
        """Body rule references CSS custom properties, not hardcoded values."""
        from sidequest.ui.theme import generate_web_theme_css

        css = generate_web_theme_css(GenreTheme())
        assert "var(--background)" in css
        assert "var(--text)" in css


# ---------------------------------------------------------------------------
# AC2 continued: CSS includes layout rules
# ---------------------------------------------------------------------------


class TestCSSLayoutRules:
    """Generated CSS includes required layout and component rules."""

    def test_narration_block_rule(self):
        """CSS contains .narration-block styling."""
        from sidequest.ui.theme import generate_web_theme_css

        css = generate_web_theme_css(GenreTheme())
        assert ".narration-block" in css

    def test_whisper_rule(self):
        """CSS contains .whisper styling with accent border."""
        from sidequest.ui.theme import generate_web_theme_css

        css = generate_web_theme_css(GenreTheme())
        assert ".whisper" in css
        assert "var(--accent)" in css

    def test_scene_image_rule(self):
        """CSS contains .scene-image styling."""
        from sidequest.ui.theme import generate_web_theme_css

        css = generate_web_theme_css(GenreTheme())
        assert ".scene-image" in css

    def test_body_max_width(self):
        """Body has max-width for readable line length."""
        from sidequest.ui.theme import generate_web_theme_css

        css = generate_web_theme_css(GenreTheme())
        assert "max-width" in css

    def test_default_font_family(self):
        """Default CSS includes Georgia serif font stack."""
        from sidequest.ui.theme import generate_web_theme_css

        css = generate_web_theme_css(GenreTheme())
        assert "Georgia" in css


# ---------------------------------------------------------------------------
# AC4: Fallback/default theme
# ---------------------------------------------------------------------------


class TestDefaultTheme:
    """Default GenreTheme produces valid CSS without any customization."""

    def test_default_theme_produces_css(self):
        """GenreTheme with all defaults produces non-empty CSS."""
        from sidequest.ui.theme import generate_web_theme_css

        css = generate_web_theme_css(GenreTheme())
        assert len(css) > 100, "Default theme should produce substantial CSS"

    def test_default_theme_has_root_block(self):
        """Default CSS contains :root block with custom properties."""
        from sidequest.ui.theme import generate_web_theme_css

        css = generate_web_theme_css(GenreTheme())
        assert ":root" in css

    def test_default_theme_has_body_rule(self):
        """Default CSS contains a body rule."""
        from sidequest.ui.theme import generate_web_theme_css

        css = generate_web_theme_css(GenreTheme())
        assert "body" in css


# ---------------------------------------------------------------------------
# AC6: Extra fields (web_font_family) in CSS
# ---------------------------------------------------------------------------


class TestExtraThemeFields:
    """GenreTheme extra fields are included in CSS when present."""

    def test_web_font_family_in_css(self):
        """Extra field web_font_family overrides the default font."""
        from sidequest.ui.theme import generate_web_theme_css

        theme = GenreTheme(web_font_family="Cinzel")
        css = generate_web_theme_css(theme)
        assert "Cinzel" in css

    def test_missing_web_font_uses_default(self):
        """Without web_font_family, the default font stack is used."""
        from sidequest.ui.theme import generate_web_theme_css

        theme = GenreTheme()  # No extra fields
        css = generate_web_theme_css(theme)
        assert "Georgia" in css
        # Should NOT contain 'Cinzel' or any custom font
        assert "Cinzel" not in css


# ---------------------------------------------------------------------------
# AC5: client_theme.css appended when present
# ---------------------------------------------------------------------------


class TestClientThemeCSSOverride:
    """client_theme.css file contents appended to generated CSS."""

    def test_client_theme_css_appended(self, tmp_path):
        """When client_theme.css exists, its contents are appended."""
        from sidequest.ui.theme import generate_web_theme_css

        # Create a fake genre pack dir with client_theme.css
        css_file = tmp_path / "client_theme.css"
        css_file.write_text(".custom-rule { color: purple; }")

        theme = GenreTheme()
        css = generate_web_theme_css(theme, pack_dir=tmp_path)
        assert ".custom-rule" in css
        assert "color: purple" in css

    def test_no_client_theme_css_still_works(self, tmp_path):
        """Without client_theme.css, function works normally."""
        from sidequest.ui.theme import generate_web_theme_css

        theme = GenreTheme()
        css = generate_web_theme_css(theme, pack_dir=tmp_path)
        assert len(css) > 0
        assert ".custom-rule" not in css

    def test_client_theme_css_after_generated(self, tmp_path):
        """client_theme.css content appears AFTER the generated CSS."""
        from sidequest.ui.theme import generate_web_theme_css

        css_file = tmp_path / "client_theme.css"
        css_file.write_text("/* OVERRIDE MARKER */")

        theme = GenreTheme()
        css = generate_web_theme_css(theme, pack_dir=tmp_path)
        root_pos = css.index(":root")
        override_pos = css.index("/* OVERRIDE MARKER */")
        assert override_pos > root_pos, (
            "client_theme.css should appear after generated CSS"
        )


# ---------------------------------------------------------------------------
# AC2 continued: Different genre packs produce different CSS
# ---------------------------------------------------------------------------


class TestGenrePackVariation:
    """Different GenreTheme configs produce different CSS output."""

    def test_low_fantasy_vs_wasteland(self):
        """Two different themes produce different CSS."""
        from sidequest.ui.theme import generate_web_theme_css

        low_fantasy = GenreTheme(
            primary="#8B7355",
            background="#1a1a1a",
            text="#d4c5a9",
        )
        wasteland = GenreTheme(
            primary="#4a7c59",
            background="#0d0d0d",
            text="#a8b5a0",
        )

        css_lf = generate_web_theme_css(low_fantasy)
        css_wl = generate_web_theme_css(wasteland)

        assert css_lf != css_wl, "Different themes should produce different CSS"
        assert "#8B7355" in css_lf
        assert "#4a7c59" in css_wl


# ---------------------------------------------------------------------------
# Story 55-3: Genre typography — @font-face and local font loading
# ---------------------------------------------------------------------------


class TestFontFaceGeneration:
    """@font-face CSS generated from genre pack font files."""

    def test_font_face_with_woff2_file(self, tmp_path):
        """AC1: When web_font_family set and font file exists, CSS has @font-face."""
        from sidequest.ui.theme import generate_web_theme_css

        fonts_dir = tmp_path / "assets" / "fonts"
        fonts_dir.mkdir(parents=True)
        font_file = fonts_dir / "CrimsonText-Regular.woff2"
        font_file.write_bytes(b"\x00")  # dummy woff2

        theme = GenreTheme(web_font_family="Crimson Text")
        css = generate_web_theme_css(theme, pack_dir=tmp_path)

        assert "@font-face" in css
        assert "'Crimson Text'" in css
        assert "format('woff2')" in css

    def test_font_face_uses_file_url(self, tmp_path):
        """AC3: @font-face src uses file:// URL pointing to genre pack assets."""
        from sidequest.ui.theme import generate_web_theme_css

        fonts_dir = tmp_path / "assets" / "fonts"
        fonts_dir.mkdir(parents=True)
        font_file = fonts_dir / "TestFont-Regular.woff2"
        font_file.write_bytes(b"\x00")

        theme = GenreTheme(web_font_family="Test Font")
        css = generate_web_theme_css(theme, pack_dir=tmp_path)

        assert "file://" in css
        assert str(font_file.name) in css

    def test_no_font_face_without_web_font_family(self, tmp_path):
        """AC2: No @font-face when web_font_family absent."""
        from sidequest.ui.theme import generate_web_theme_css

        fonts_dir = tmp_path / "assets" / "fonts"
        fonts_dir.mkdir(parents=True)
        (fonts_dir / "SomeFont.woff2").write_bytes(b"\x00")

        theme = GenreTheme()  # no web_font_family
        css = generate_web_theme_css(theme, pack_dir=tmp_path)

        assert "@font-face" not in css
        assert "Georgia" in css

    def test_no_font_face_without_font_files(self, tmp_path):
        """No @font-face when web_font_family set but no font files exist."""
        from sidequest.ui.theme import generate_web_theme_css

        theme = GenreTheme(web_font_family="Missing Font")
        css = generate_web_theme_css(theme, pack_dir=tmp_path)

        assert "@font-face" not in css
        # Font family still in body rule as fallback
        assert "Missing Font" in css

    def test_multiple_font_files(self, tmp_path):
        """Multiple woff2 files each get their own @font-face block."""
        from sidequest.ui.theme import generate_web_theme_css

        fonts_dir = tmp_path / "assets" / "fonts"
        fonts_dir.mkdir(parents=True)
        (fonts_dir / "MyFont-Regular.woff2").write_bytes(b"\x00")
        (fonts_dir / "MyFont-Bold.woff2").write_bytes(b"\x00")

        theme = GenreTheme(web_font_family="My Font")
        css = generate_web_theme_css(theme, pack_dir=tmp_path)

        assert css.count("@font-face") == 2

    def test_font_face_before_root(self, tmp_path):
        """@font-face declarations appear before :root block."""
        from sidequest.ui.theme import generate_web_theme_css

        fonts_dir = tmp_path / "assets" / "fonts"
        fonts_dir.mkdir(parents=True)
        (fonts_dir / "TestFont.woff2").write_bytes(b"\x00")

        theme = GenreTheme(web_font_family="Test Font")
        css = generate_web_theme_css(theme, pack_dir=tmp_path)

        font_face_pos = css.index("@font-face")
        root_pos = css.index(":root")
        assert font_face_pos < root_pos

    def test_no_pack_dir_no_font_face(self):
        """No @font-face when pack_dir is None even with web_font_family."""
        from sidequest.ui.theme import generate_web_theme_css

        theme = GenreTheme(web_font_family="Some Font")
        css = generate_web_theme_css(theme)

        assert "@font-face" not in css
        assert "Some Font" in css

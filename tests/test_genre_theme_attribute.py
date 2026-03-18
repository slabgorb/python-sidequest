"""Tests for Story 8-25: Replace GenreTheme descriptor with dedicated attribute.

TDD RED — these tests define the expected behavior after the descriptor
is replaced with a plain `genre_theme` attribute on SidequestApp.

All tests should FAIL until the implementation is complete.
"""

import pytest

from sidequest.genre.models import (
    GenrePack,
    GenreTheme,
    Lore,
    PackMeta,
    PromptExtensions,
    RulesConfig,
)

pytestmark = pytest.mark.asyncio


def _make_theme(**overrides: str) -> GenreTheme:
    """Build a GenreTheme with low-fantasy defaults, optionally overridden."""
    defaults = {
        "primary": "#8B7355",
        "secondary": "#6B4423",
        "accent": "#CD853F",
        "background": "#1a1a1a",
        "surface": "#2d2d2d",
        "text": "#d4c5a9",
    }
    defaults.update(overrides)
    return GenreTheme(**defaults)


def _make_pack(theme: GenreTheme | None = None) -> GenrePack:
    """Build a minimal GenrePack, optionally with a theme."""
    kwargs: dict = {
        "meta": PackMeta(name="Test", version="1.0.0", description="D"),
        "lore": Lore(world_name="W"),
        "rules": RulesConfig(),
        "prompts": PromptExtensions(),
    }
    if theme is not None:
        kwargs["theme"] = theme
    return GenrePack(**kwargs)


# ---------------------------------------------------------------------------
# 1. Descriptor is removed
# ---------------------------------------------------------------------------


class TestDescriptorRemoved:
    """_GenreThemeDescriptor must no longer exist on SidequestApp."""

    def test_no_descriptor_class_in_module(self):
        """The _GenreThemeDescriptor class should not exist in sidequest.ui.app."""
        import sidequest.ui.app as app_module

        assert not hasattr(app_module, "_GenreThemeDescriptor"), (
            "_GenreThemeDescriptor class still exists — it should be deleted"
        )

    def test_theme_attr_is_not_descriptor(self):
        """SidequestApp.theme should not be a custom descriptor instance."""
        from sidequest.ui.app import SidequestApp

        # After removal, 'theme' on the class should be Textual's reactive,
        # not our custom descriptor.
        cls_attr = type.__getattribute__(SidequestApp, "theme")
        # It should NOT be an instance of _GenreThemeDescriptor (or any
        # custom descriptor with __set_name__).
        assert not hasattr(cls_attr, "__set_name__") or type(cls_attr).__name__ != "_GenreThemeDescriptor", (
            "SidequestApp.theme is still the _GenreThemeDescriptor"
        )


# ---------------------------------------------------------------------------
# 2. Dedicated genre_theme attribute
# ---------------------------------------------------------------------------


class TestGenreThemeAttribute:
    """SidequestApp must expose genre_theme as a plain instance attribute."""

    async def test_constructor_accepts_genre_theme_kwarg(self):
        """SidequestApp(genre_theme=...) must work."""
        from sidequest.ui.app import SidequestApp

        theme = _make_theme()
        app = SidequestApp(genre_theme=theme)
        assert app.genre_theme is theme

    async def test_genre_theme_none_by_default(self):
        """When no genre_theme is passed, app.genre_theme should be None."""
        from sidequest.ui.app import SidequestApp

        app = SidequestApp()
        assert app.genre_theme is None

    async def test_genre_theme_stores_full_object(self):
        """genre_theme must preserve all fields of the GenreTheme."""
        from sidequest.ui.app import SidequestApp

        theme = _make_theme(accent="#FFD700", border_style="heavy")
        app = SidequestApp(genre_theme=theme)
        assert app.genre_theme.accent == "#FFD700"
        assert app.genre_theme.border_style == "heavy"


# ---------------------------------------------------------------------------
# 3. Textual's theme is no longer shadowed
# ---------------------------------------------------------------------------


class TestTextualThemeUnshadowed:
    """app.theme must return Textual's own theme string, not a GenreTheme."""

    async def test_theme_returns_string_when_genre_theme_set(self):
        """Even with a genre_theme, app.theme should be a Textual theme name string."""
        from sidequest.ui.app import SidequestApp

        theme = _make_theme()
        app = SidequestApp(genre_theme=theme)
        # Textual's theme is a string like "textual-dark"
        assert isinstance(app.theme, str), (
            f"app.theme should be a string, got {type(app.theme).__name__}"
        )

    async def test_theme_returns_string_without_genre_theme(self):
        """Without genre_theme, app.theme should still be a Textual theme string."""
        from sidequest.ui.app import SidequestApp

        app = SidequestApp()
        assert isinstance(app.theme, str)


# ---------------------------------------------------------------------------
# 4. current_theme property override is removed
# ---------------------------------------------------------------------------


class TestCurrentThemeOverrideRemoved:
    """The current_theme property override should be removed from SidequestApp."""

    def test_no_current_theme_override(self):
        """SidequestApp should NOT define its own current_theme property.

        The override only existed to work around the descriptor. With the
        descriptor gone, Textual's default current_theme should work.
        """
        from sidequest.ui.app import SidequestApp

        # Check if current_theme is defined directly on SidequestApp (not inherited)
        assert "current_theme" not in SidequestApp.__dict__, (
            "SidequestApp still overrides current_theme — "
            "this override should be removed with the descriptor"
        )


# ---------------------------------------------------------------------------
# 5. CSS generation still works via genre_theme
# ---------------------------------------------------------------------------


class TestCSSGenerationWithGenreTheme:
    """Theme CSS should still be generated and injected when genre_theme is set."""

    async def test_css_includes_theme_when_genre_theme_set(self):
        """App CSS should include genre theme styles when genre_theme is provided."""
        from sidequest.ui.app import SidequestApp

        theme = _make_theme(background="#1a1a1a")
        app = SidequestApp(genre_theme=theme)
        css = app.css
        assert "#1a1a1a" in css, "Theme CSS not injected into app.css"

    async def test_css_excludes_theme_when_no_genre_theme(self):
        """App CSS should not contain genre-specific colors without a genre_theme."""
        from sidequest.ui.app import SidequestApp

        app = SidequestApp()
        css = app.css
        # Default theme colors should not appear in CSS
        assert "#8B7355" not in css


# ---------------------------------------------------------------------------
# 6. App still renders correctly with genre_theme
# ---------------------------------------------------------------------------


class TestAppRendersWithGenreTheme:
    """SidequestApp should mount and render with the new genre_theme attribute."""

    async def test_app_mounts_with_genre_theme(self):
        """App should start and compose widgets when genre_theme is provided."""
        from sidequest.ui.app import SidequestApp

        theme = _make_theme()
        app = SidequestApp(genre_theme=theme)
        async with app.run_test() as pilot:
            assert pilot.app.is_running
            narrative = pilot.app.query_one("#narrative")
            assert narrative is not None

    async def test_app_mounts_without_genre_theme(self):
        """App should still work without a genre_theme (backwards compat)."""
        from sidequest.ui.app import SidequestApp

        app = SidequestApp()
        async with app.run_test() as pilot:
            assert pilot.app.is_running
            narrative = pilot.app.query_one("#narrative")
            assert narrative is not None


# ---------------------------------------------------------------------------
# 7. Old 'theme' constructor parameter no longer accepted as GenreTheme
# ---------------------------------------------------------------------------


class TestOldThemeParamRemoved:
    """The old 'theme' parameter should no longer accept GenreTheme objects."""

    async def test_old_theme_param_not_accepted(self):
        """Passing theme=GenreTheme(...) should NOT set genre_theme.

        After the refactor, the 'theme' param is gone. If someone passes
        theme=<GenreTheme>, it should either error or not set genre_theme.
        """
        from sidequest.ui.app import SidequestApp

        theme = _make_theme()
        # The old 'theme' keyword should no longer be accepted
        # This test verifies the parameter was renamed
        try:
            app = SidequestApp(theme=theme)
            # If it doesn't error, genre_theme should NOT be set from it
            assert app.genre_theme is None or app.genre_theme is not theme, (
                "Old 'theme' parameter still sets genre_theme"
            )
        except TypeError:
            # TypeError expected — 'theme' is no longer a valid kwarg
            pass

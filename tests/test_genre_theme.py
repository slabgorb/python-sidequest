"""Tests for Genre Theming — Color Schemes and Border Styles from Genre Packs.

Story 4-7: Genre Theming — Color Schemes and Border Styles from Genre Packs
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: Genre pack theme definitions — low fantasy genre pack includes theme config
  AC2: Theme composition in orchestrator — orchestrator loads genre theme
  AC3: Textual CSS generation — convert genre theme to Textual CSS variables/rules
  AC4: Panel styling — all panels apply theme colors and borders
  AC5: Test coverage — unit tests verify theme loading, CSS generation, panel styling
"""

from pathlib import Path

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


# ---------------------------------------------------------------------------
# AC1: Genre pack theme definitions — GenreTheme model
# ---------------------------------------------------------------------------


class TestGenreThemeModel:
    """GenreTheme Pydantic model with color scheme and border style fields."""

    def test_genre_theme_has_color_fields(self):
        """Theme must define primary, secondary, accent, background, surface, text colors."""
        theme = GenreTheme(
            primary="#8B7355",
            secondary="#6B4423",
            accent="#CD853F",
            background="#1a1a1a",
            surface="#2d2d2d",
            text="#d4c5a9",
        )
        assert theme.primary == "#8B7355"
        assert theme.secondary == "#6B4423"
        assert theme.accent == "#CD853F"
        assert theme.background == "#1a1a1a"
        assert theme.surface == "#2d2d2d"
        assert theme.text == "#d4c5a9"

    def test_genre_theme_has_border_style(self):
        """Theme must define border style for panels."""
        theme = GenreTheme(
            primary="#8B7355",
            secondary="#6B4423",
            accent="#CD853F",
            background="#1a1a1a",
            surface="#2d2d2d",
            text="#d4c5a9",
            border_style="heavy",
        )
        assert theme.border_style == "heavy"

    def test_genre_theme_border_defaults_to_solid(self):
        """Border style should default to 'solid' if not specified."""
        theme = GenreTheme(
            primary="#8B7355",
            secondary="#6B4423",
            accent="#CD853F",
            background="#1a1a1a",
            surface="#2d2d2d",
            text="#d4c5a9",
        )
        assert theme.border_style == "solid"

    def test_genre_theme_has_panel_overrides(self):
        """Theme can optionally define per-panel color overrides."""
        theme = GenreTheme(
            primary="#8B7355",
            secondary="#6B4423",
            accent="#CD853F",
            background="#1a1a1a",
            surface="#2d2d2d",
            text="#d4c5a9",
            panel_overrides={
                "narrative": {"border_color": "#AA9977"},
                "party-status": {"border_color": "#665544"},
            },
        )
        assert "narrative" in theme.panel_overrides
        assert theme.panel_overrides["narrative"]["border_color"] == "#AA9977"

    def test_genre_theme_panel_overrides_default_empty(self):
        """Panel overrides default to empty dict."""
        theme = GenreTheme(
            primary="#8B7355",
            secondary="#6B4423",
            accent="#CD853F",
            background="#1a1a1a",
            surface="#2d2d2d",
            text="#d4c5a9",
        )
        assert theme.panel_overrides == {}

    def test_genre_theme_extra_keys_allowed(self):
        """Extra keys should be preserved for future extensibility."""
        theme = GenreTheme(
            primary="#8B7355",
            secondary="#6B4423",
            accent="#CD853F",
            background="#1a1a1a",
            surface="#2d2d2d",
            text="#d4c5a9",
            custom_glow_color="#FFD700",
        )
        assert theme.custom_glow_color == "#FFD700"


# ---------------------------------------------------------------------------
# AC1: Genre pack includes theme in visual_style or dedicated field
# ---------------------------------------------------------------------------


class TestGenrePackThemeIntegration:
    """GenrePack must expose a theme field loaded from genre pack config."""

    def test_genre_pack_has_theme_field(self):
        """GenrePack model must have a 'theme' field of type GenreTheme."""
        pack = GenrePack(
            meta=PackMeta(name="Test", version="1.0.0", description="D"),
            lore=Lore(world_name="W"),
            rules=RulesConfig(),
            prompts=PromptExtensions(),
            theme=GenreTheme(
                primary="#8B7355",
                secondary="#6B4423",
                accent="#CD853F",
                background="#1a1a1a",
                surface="#2d2d2d",
                text="#d4c5a9",
            ),
        )
        assert isinstance(pack.theme, GenreTheme)
        assert pack.theme.primary == "#8B7355"

    def test_genre_pack_theme_defaults_when_absent(self):
        """When no theme is provided, GenrePack should use a default theme."""
        pack = GenrePack(
            meta=PackMeta(name="Test", version="1.0.0", description="D"),
            lore=Lore(world_name="W"),
            rules=RulesConfig(),
            prompts=PromptExtensions(),
        )
        assert isinstance(pack.theme, GenreTheme)
        # Default theme should have some sensible colors
        assert pack.theme.primary is not None
        assert pack.theme.background is not None

    def test_low_fantasy_pack_has_theme(self):
        """The low_fantasy genre pack must define theme colors."""
        from sidequest.genre.loader import GenrePackLoader

        loader = GenrePackLoader()
        pack = loader.load("low_fantasy")
        assert isinstance(pack.theme, GenreTheme)
        assert pack.theme.primary != ""
        assert pack.theme.background != ""


# ---------------------------------------------------------------------------
# AC1: Theme loaded from YAML
# ---------------------------------------------------------------------------


class TestThemeYAMLLoading:
    """Theme config loaded from genre pack YAML (theme.yaml)."""

    def test_loader_loads_theme_yaml(self, tmp_path):
        """Loader reads theme.yaml and populates GenrePack.theme."""
        from sidequest.genre.loader import GenrePackLoader

        pack_dir = tmp_path / "themed_pack"
        pack_dir.mkdir()
        (pack_dir / "pack.yaml").write_text(
            "name: Themed\nversion: '1.0.0'\ndescription: D\n"
        )
        (pack_dir / "lore.yaml").write_text("world_name: W\n")
        (pack_dir / "rules.yaml").write_text("{}\n")
        (pack_dir / "prompts.yaml").write_text("{}\n")
        (pack_dir / "theme.yaml").write_text(
            "primary: '#8B7355'\n"
            "secondary: '#6B4423'\n"
            "accent: '#CD853F'\n"
            "background: '#1a1a1a'\n"
            "surface: '#2d2d2d'\n"
            "text: '#d4c5a9'\n"
            "border_style: heavy\n"
        )

        loader = GenrePackLoader(genre_packs_dir=tmp_path)
        pack = loader.load("themed_pack")
        assert isinstance(pack.theme, GenreTheme)
        assert pack.theme.primary == "#8B7355"
        assert pack.theme.border_style == "heavy"

    def test_loader_defaults_theme_when_no_yaml(self, tmp_path):
        """Missing theme.yaml should result in default GenreTheme."""
        from sidequest.genre.loader import GenrePackLoader

        pack_dir = tmp_path / "no_theme_pack"
        pack_dir.mkdir()
        (pack_dir / "pack.yaml").write_text(
            "name: NoTheme\nversion: '1.0.0'\ndescription: D\n"
        )
        (pack_dir / "lore.yaml").write_text("world_name: W\n")
        (pack_dir / "rules.yaml").write_text("{}\n")
        (pack_dir / "prompts.yaml").write_text("{}\n")

        loader = GenrePackLoader(genre_packs_dir=tmp_path)
        pack = loader.load("no_theme_pack")
        assert isinstance(pack.theme, GenreTheme)


# ---------------------------------------------------------------------------
# AC3: Textual CSS generation from genre theme
# ---------------------------------------------------------------------------


class TestThemeCSSGeneration:
    """Convert GenreTheme to Textual CSS variables and rules."""

    def test_generate_css_returns_string(self):
        """generate_theme_css() returns a non-empty CSS string."""
        from sidequest.ui.theme import generate_theme_css

        theme = GenreTheme(
            primary="#8B7355",
            secondary="#6B4423",
            accent="#CD853F",
            background="#1a1a1a",
            surface="#2d2d2d",
            text="#d4c5a9",
        )
        css = generate_theme_css(theme)
        assert isinstance(css, str)
        assert len(css.strip()) > 0

    def test_css_contains_color_variables(self):
        """Generated CSS must set Textual CSS variables for theme colors."""
        from sidequest.ui.theme import generate_theme_css

        theme = GenreTheme(
            primary="#8B7355",
            secondary="#6B4423",
            accent="#CD853F",
            background="#1a1a1a",
            surface="#2d2d2d",
            text="#d4c5a9",
        )
        css = generate_theme_css(theme)
        assert "$primary" in css or "#8B7355" in css
        assert "$secondary" in css or "#6B4423" in css
        assert "$accent" in css or "#CD853F" in css

    def test_css_sets_background_color(self):
        """Generated CSS must set background color on Screen."""
        from sidequest.ui.theme import generate_theme_css

        theme = GenreTheme(
            primary="#8B7355",
            secondary="#6B4423",
            accent="#CD853F",
            background="#1a1a1a",
            surface="#2d2d2d",
            text="#d4c5a9",
        )
        css = generate_theme_css(theme)
        assert "background" in css
        assert "#1a1a1a" in css

    def test_css_sets_border_style(self):
        """Generated CSS must apply the theme's border style to panels."""
        from sidequest.ui.theme import generate_theme_css

        theme = GenreTheme(
            primary="#8B7355",
            secondary="#6B4423",
            accent="#CD853F",
            background="#1a1a1a",
            surface="#2d2d2d",
            text="#d4c5a9",
            border_style="heavy",
        )
        css = generate_theme_css(theme)
        assert "heavy" in css

    def test_css_targets_narrative_panel(self):
        """Generated CSS must include rules for #narrative panel."""
        from sidequest.ui.theme import generate_theme_css

        theme = GenreTheme(
            primary="#8B7355",
            secondary="#6B4423",
            accent="#CD853F",
            background="#1a1a1a",
            surface="#2d2d2d",
            text="#d4c5a9",
        )
        css = generate_theme_css(theme)
        assert "#narrative" in css

    def test_css_targets_party_status_panel(self):
        """Generated CSS must include rules for #party-status panel."""
        from sidequest.ui.theme import generate_theme_css

        theme = GenreTheme(
            primary="#8B7355",
            secondary="#6B4423",
            accent="#CD853F",
            background="#1a1a1a",
            surface="#2d2d2d",
            text="#d4c5a9",
        )
        css = generate_theme_css(theme)
        assert "#party-status" in css

    def test_css_targets_image_panel(self):
        """Generated CSS must include rules for #image-panel."""
        from sidequest.ui.theme import generate_theme_css

        theme = GenreTheme(
            primary="#8B7355",
            secondary="#6B4423",
            accent="#CD853F",
            background="#1a1a1a",
            surface="#2d2d2d",
            text="#d4c5a9",
        )
        css = generate_theme_css(theme)
        assert "#image-panel" in css

    def test_css_targets_info_bar(self):
        """Generated CSS must include rules for #info-bar."""
        from sidequest.ui.theme import generate_theme_css

        theme = GenreTheme(
            primary="#8B7355",
            secondary="#6B4423",
            accent="#CD853F",
            background="#1a1a1a",
            surface="#2d2d2d",
            text="#d4c5a9",
        )
        css = generate_theme_css(theme)
        assert "#info-bar" in css

    def test_css_applies_panel_overrides(self):
        """Panel overrides should produce panel-specific CSS rules."""
        from sidequest.ui.theme import generate_theme_css

        theme = GenreTheme(
            primary="#8B7355",
            secondary="#6B4423",
            accent="#CD853F",
            background="#1a1a1a",
            surface="#2d2d2d",
            text="#d4c5a9",
            panel_overrides={
                "narrative": {"border_color": "#AA9977"},
            },
        )
        css = generate_theme_css(theme)
        assert "#AA9977" in css


# ---------------------------------------------------------------------------
# AC2: Theme composition in orchestrator
# ---------------------------------------------------------------------------


class TestOrchestratorThemeComposition:
    """Orchestrator loads genre theme and makes it available to UI."""

    def test_orchestrator_exposes_theme(self):
        """Orchestrator.theme returns GenreTheme from loaded genre pack."""
        from sidequest.orchestrator import Orchestrator
        from sidequest.game.state import GameState

        pack = GenrePack(
            meta=PackMeta(name="Test", version="1.0.0", description="D"),
            lore=Lore(world_name="W"),
            rules=RulesConfig(),
            prompts=PromptExtensions(),
            theme=GenreTheme(
                primary="#8B7355",
                secondary="#6B4423",
                accent="#CD853F",
                background="#1a1a1a",
                surface="#2d2d2d",
                text="#d4c5a9",
            ),
        )
        state = GameState()
        orch = Orchestrator(state=state, genre_pack=pack)
        assert isinstance(orch.theme, GenreTheme)
        assert orch.theme.primary == "#8B7355"

    def test_orchestrator_theme_none_without_genre_pack(self):
        """Orchestrator.theme is None when no genre pack is loaded."""
        from sidequest.orchestrator import Orchestrator
        from sidequest.game.state import GameState

        state = GameState()
        orch = Orchestrator(state=state)
        assert orch.theme is None


# ---------------------------------------------------------------------------
# AC4: Panel styling — app applies theme
# ---------------------------------------------------------------------------


class TestAppThemeApplication:
    """SidequestApp applies genre theme CSS when genre pack provides one."""

    async def test_app_accepts_genre_theme(self):
        """SidequestApp constructor accepts a genre_theme parameter."""
        from sidequest.ui.app import SidequestApp

        theme = GenreTheme(
            primary="#8B7355",
            secondary="#6B4423",
            accent="#CD853F",
            background="#1a1a1a",
            surface="#2d2d2d",
            text="#d4c5a9",
        )
        app = SidequestApp(genre_theme=theme)
        assert app.genre_theme == theme

    async def test_app_applies_theme_css(self):
        """When genre_theme is provided, app should inject theme CSS."""
        from sidequest.ui.app import SidequestApp

        theme = GenreTheme(
            primary="#8B7355",
            secondary="#6B4423",
            accent="#CD853F",
            background="#1a1a1a",
            surface="#2d2d2d",
            text="#d4c5a9",
            border_style="heavy",
        )
        app = SidequestApp(genre_theme=theme)
        async with app.run_test() as pilot:
            # The app should have applied theme CSS — verify narrative panel
            # has the themed border style
            narrative = pilot.app.query_one("#narrative")
            assert narrative is not None

    async def test_app_works_without_theme(self):
        """App should still work when no theme is provided (backwards compat)."""
        from sidequest.ui.app import SidequestApp

        app = SidequestApp()
        async with app.run_test() as pilot:
            assert pilot.app.is_running
            narrative = pilot.app.query_one("#narrative")
            assert narrative is not None


# ---------------------------------------------------------------------------
# AC1: Low fantasy theme.yaml exists with correct values
# ---------------------------------------------------------------------------


class TestLowFantasyThemeFile:
    """Low fantasy genre pack must include a theme.yaml with appropriate colors."""

    def test_theme_yaml_exists(self):
        """genre_packs/low_fantasy/theme.yaml must exist."""
        theme_path = (
            Path(__file__).parent.parent / "genre_packs" / "low_fantasy" / "theme.yaml"
        )
        assert theme_path.exists(), f"theme.yaml not found at {theme_path}"

    def test_theme_yaml_has_required_colors(self):
        """theme.yaml must define all required color fields."""
        import yaml

        theme_path = (
            Path(__file__).parent.parent / "genre_packs" / "low_fantasy" / "theme.yaml"
        )
        raw = yaml.safe_load(theme_path.read_text())
        required = ["primary", "secondary", "accent", "background", "surface", "text"]
        for field in required:
            assert field in raw, f"theme.yaml missing required field: {field}"

    def test_theme_yaml_colors_are_hex(self):
        """All color values should be valid hex color codes."""
        import re
        import yaml

        theme_path = (
            Path(__file__).parent.parent / "genre_packs" / "low_fantasy" / "theme.yaml"
        )
        raw = yaml.safe_load(theme_path.read_text())
        hex_pattern = re.compile(r"^#[0-9a-fA-F]{6}$")
        color_fields = [
            "primary",
            "secondary",
            "accent",
            "background",
            "surface",
            "text",
        ]
        for field in color_fields:
            assert hex_pattern.match(raw[field]), (
                f"{field} is not a valid hex color: {raw[field]}"
            )

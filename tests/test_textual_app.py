"""Tests for Textual App Skeleton with CSS Layout.

Story 4-1: Textual App Skeleton with CSS Layout
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1:  SidequestApp extends textual.app.App with custom CSS-based layout
  AC2:  CSS layout file at sidequest/ui/styles.css defines main screen structure
  AC3:  Five panels defined: narrative, party_status, input_widget, image_panel, info_bar
  AC4:  Narrative panel — RichLog-style output structure
  AC5:  Party status panel — character/party info display structure
  AC6:  Input widget — text input capture structure
  AC7:  Image panel — image display placeholder structure
  AC8:  Info bar — footer status indicator panel
  AC9:  Responsive CSS — layout adapts to terminal resize via CSS media queries
  AC10: App runs from sidequest/__main__.py or CLI with no arguments
  AC11: No external game loop — UI structure only
"""

from pathlib import Path

import pytest

from sidequest.ui.app import SidequestApp

pytestmark = pytest.mark.asyncio

# ---------------------------------------------------------------------------
# AC1: SidequestApp extends textual.app.App
# ---------------------------------------------------------------------------


class TestSidequestAppClass:
    """SidequestApp must be a proper Textual App subclass."""

    def test_is_textual_app_subclass(self):
        from textual.app import App

        assert issubclass(SidequestApp, App)

    def test_app_has_title(self):
        app = SidequestApp()
        assert app.title == "SideQuest"

    def test_app_has_css_path(self):
        """App should reference styles.css for layout."""
        # CSS_PATH should be set on the class
        assert SidequestApp.CSS_PATH is not None


# ---------------------------------------------------------------------------
# AC2: CSS layout file exists and is valid
# ---------------------------------------------------------------------------


class TestCSSLayout:
    """CSS file must exist and define the panel layout."""

    def test_css_file_exists(self):
        css_path = Path(__file__).parent.parent / "sidequest" / "ui" / "styles.css"
        assert css_path.exists(), f"CSS file not found at {css_path}"

    def test_css_file_not_empty(self):
        css_path = Path(__file__).parent.parent / "sidequest" / "ui" / "styles.css"
        content = css_path.read_text()
        assert len(content.strip()) > 0, "CSS file is empty"

    def test_css_defines_narrative_panel(self):
        css_path = Path(__file__).parent.parent / "sidequest" / "ui" / "styles.css"
        content = css_path.read_text()
        assert "#narrative" in content or ".narrative" in content

    def test_css_defines_party_status_panel(self):
        css_path = Path(__file__).parent.parent / "sidequest" / "ui" / "styles.css"
        content = css_path.read_text()
        assert "#party-status" in content or ".party-status" in content

    def test_css_defines_input_widget(self):
        css_path = Path(__file__).parent.parent / "sidequest" / "ui" / "styles.css"
        content = css_path.read_text()
        assert "#input-widget" in content or ".input-widget" in content

    def test_css_defines_image_panel(self):
        css_path = Path(__file__).parent.parent / "sidequest" / "ui" / "styles.css"
        content = css_path.read_text()
        assert "#image-panel" in content or ".image-panel" in content

    def test_css_defines_info_bar(self):
        css_path = Path(__file__).parent.parent / "sidequest" / "ui" / "styles.css"
        content = css_path.read_text()
        assert "#info-bar" in content or ".info-bar" in content


# ---------------------------------------------------------------------------
# AC3–AC8: Panel structure — five panels present when app composes
# ---------------------------------------------------------------------------


class TestPanelStructure:
    """App compose() must yield all five panels with correct IDs."""

    @pytest.fixture
    def app(self):
        return SidequestApp()

    async def test_app_mounts_successfully(self):
        """App should mount without errors."""
        async with SidequestApp().run_test() as pilot:
            assert pilot.app is not None

    async def test_narrative_panel_exists(self):
        """AC4: Narrative panel is present in the DOM."""
        async with SidequestApp().run_test() as pilot:
            widget = pilot.app.query_one("#narrative")
            assert widget is not None

    async def test_party_status_panel_exists(self):
        """AC5: Party status panel is present in the DOM."""
        async with SidequestApp().run_test() as pilot:
            widget = pilot.app.query_one("#party-status")
            assert widget is not None

    async def test_input_widget_exists(self):
        """AC6: Input widget is present in the DOM."""
        async with SidequestApp().run_test() as pilot:
            widget = pilot.app.query_one("#input-widget")
            assert widget is not None

    async def test_image_panel_exists(self):
        """AC7: Image panel is present in the DOM."""
        async with SidequestApp().run_test() as pilot:
            widget = pilot.app.query_one("#image-panel")
            assert widget is not None

    async def test_info_bar_exists(self):
        """AC8: Info bar is present in the DOM."""
        async with SidequestApp().run_test() as pilot:
            widget = pilot.app.query_one("#info-bar")
            assert widget is not None

    async def test_all_five_panels_present(self):
        """AC3: All five panels co-exist in the composed app."""
        async with SidequestApp().run_test() as pilot:
            panel_ids = [
                "#narrative",
                "#party-status",
                "#input-widget",
                "#image-panel",
                "#info-bar",
            ]
            for pid in panel_ids:
                widget = pilot.app.query_one(pid)
                assert widget is not None, f"Panel {pid} not found"


# ---------------------------------------------------------------------------
# AC4: Narrative panel specifics
# ---------------------------------------------------------------------------


class TestNarrativePanel:
    """Narrative panel should be a VerticalScroll with typed message widgets."""

    async def test_narrative_panel_is_richlog(self):
        """Narrative panel should use VerticalScroll for scrollable narrative output."""
        from textual.containers import VerticalScroll

        async with SidequestApp().run_test() as pilot:
            widget = pilot.app.query_one("#narrative")
            assert isinstance(widget, VerticalScroll)


# ---------------------------------------------------------------------------
# AC6: Input widget specifics
# ---------------------------------------------------------------------------


class TestInputWidget:
    """Input widget should accept text input."""

    async def test_input_widget_is_command_input(self):
        """Input widget should be a CommandInput (story 4-4 upgrade)."""
        from sidequest.ui.command_input import CommandInput

        async with SidequestApp().run_test() as pilot:
            widget = pilot.app.query_one("#input-widget")
            assert isinstance(widget, CommandInput)

    async def test_input_has_placeholder(self):
        """Inner Input should have a placeholder hint."""
        from textual.widgets import Input

        async with SidequestApp().run_test() as pilot:
            widget = pilot.app.query_one("#input-widget")
            inner = list(widget.query(Input))[0]
            assert inner.placeholder, "Input should have placeholder text"


# ---------------------------------------------------------------------------
# AC8: Info bar specifics
# ---------------------------------------------------------------------------


class TestInfoBar:
    """Info bar should be a footer-style status indicator."""

    async def test_info_bar_is_static_or_footer(self):
        """Info bar should be a Static widget or Footer."""
        from textual.widgets import Footer, Static

        async with SidequestApp().run_test() as pilot:
            widget = pilot.app.query_one("#info-bar")
            assert isinstance(widget, (Static, Footer))


# ---------------------------------------------------------------------------
# AC9: Responsive CSS — layout adapts to resize
# ---------------------------------------------------------------------------


class TestResponsiveLayout:
    """CSS should include media queries or responsive rules."""

    def test_css_has_responsive_rules(self):
        """CSS file should contain responsive/media-query rules for resize."""
        css_path = Path(__file__).parent.parent / "sidequest" / "ui" / "styles.css"
        content = css_path.read_text()
        # Textual uses size constraints, min/max width, or fr units for responsive layout
        has_responsive = any(
            keyword in content
            for keyword in [
                "min-width",
                "max-width",
                "fr",
                "1fr",
                "auto",
                "height: 100%",
            ]
        )
        assert has_responsive, "CSS should include responsive layout rules"


# ---------------------------------------------------------------------------
# AC10: App runs from __main__.py
# ---------------------------------------------------------------------------


class TestAppEntryPoint:
    """App must be launchable via python -m sidequest."""

    def test_dunder_main_exists(self):
        """sidequest/__main__.py must exist."""
        main_path = Path(__file__).parent.parent / "sidequest" / "__main__.py"
        assert main_path.exists(), "__main__.py not found"

    def test_dunder_main_imports_app(self):
        """__main__.py should import or reference SidequestApp."""
        main_path = Path(__file__).parent.parent / "sidequest" / "__main__.py"
        content = main_path.read_text()
        assert "SidequestApp" in content, "__main__.py should reference SidequestApp"

    def test_ui_module_has_init(self):
        """sidequest/ui/__init__.py must exist for proper packaging."""
        init_path = Path(__file__).parent.parent / "sidequest" / "ui" / "__init__.py"
        assert init_path.exists(), "sidequest/ui/__init__.py not found"


# ---------------------------------------------------------------------------
# AC11: No external game loop — UI structure only
# ---------------------------------------------------------------------------


class TestNoGameLoop:
    """App should not wire up game logic in this story."""

    async def test_app_starts_without_game_state(self):
        """App should be constructable with no game state arguments."""
        app = SidequestApp()
        async with app.run_test() as pilot:
            # App should display without errors, no game state required
            assert pilot.app.is_running

    async def test_app_has_no_orchestrator(self):
        """App should not have orchestrator wired up yet."""
        app = SidequestApp()
        assert not hasattr(app, "orchestrator") or app.orchestrator is None

"""Integration tests for illustrated book pipeline wiring (story 55-6).

These tests verify that existing components (SessionOpener, DropCapResolver,
DinkusResolver) are actually CONNECTED to the live pipeline — not just that
they work in isolation (that's covered by test_session_opener.py,
test_drop_caps.py, test_dinkus.py).

Each test targets a specific AC from story 55-6.
"""

from __future__ import annotations

import ast
import inspect
import textwrap
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
import yaml

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
_REPO = Path(__file__).resolve().parent.parent
_ORCHESTRATOR_PY = _REPO / "sidequest" / "orchestrator.py"
_SESSION_OPENER_PY = _REPO / "sidequest" / "session_opener.py"
_NARRATIVE_VIEW_PY = _REPO / "sidequest" / "client" / "narrative_view.py"
_LOW_FANTASY_THEME = _REPO / "genre_packs" / "low_fantasy" / "theme.yaml"


# ===========================================================================
# AC 1 — SessionOpener imported and called in orchestrator.py
# ===========================================================================
class TestAC1_OrchestratorImportsSessionOpener:
    """SessionOpener must be imported and instantiated in the orchestrator."""

    def test_orchestrator_imports_session_opener(self):
        """orchestrator.py must import SessionOpener."""
        source = _ORCHESTRATOR_PY.read_text()
        tree = ast.parse(source)

        imported_names: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                for alias in node.names:
                    imported_names.add(alias.asname or alias.name)
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    imported_names.add(alias.asname or alias.name)

        assert "SessionOpener" in imported_names, (
            "orchestrator.py does not import SessionOpener — "
            "the session opener component is not wired into the live pipeline"
        )

    def test_orchestrator_instantiates_session_opener(self):
        """Orchestrator.__init__ or start() must create a SessionOpener instance."""
        source = _ORCHESTRATOR_PY.read_text()
        # Look for SessionOpener( being called somewhere in the orchestrator
        assert "SessionOpener(" in source, (
            "orchestrator.py never instantiates SessionOpener — "
            "the opener is defined but never constructed in the pipeline"
        )

    def test_orchestrator_calls_session_opener_compose(self):
        """Orchestrator must call SessionOpener.compose() during session start."""
        source = _ORCHESTRATOR_PY.read_text()
        # The compose method should be called somewhere in the orchestrator
        has_compose_call = (
            ".compose(" in source
            and "session_opener" in source.lower()
        )
        assert has_compose_call, (
            "orchestrator.py never calls SessionOpener.compose() — "
            "the cinematic opener is never triggered during session start"
        )


# ===========================================================================
# AC 2 — NarrationSegment tags preserved through display layer
# ===========================================================================
class TestAC2_TagsPreservedThroughDisplayLayer:
    """drop_cap:X and dinkus:Y tags must survive through the display layer."""

    def test_narrative_view_has_segment_aware_method(self):
        """NarrativeView must have a method that accepts NarrationSegment(s)."""
        source = _NARRATIVE_VIEW_PY.read_text()
        # Should have a method that processes segments with their tags intact
        has_segment_method = (
            "NarrationSegment" in source
            or "def append_segment" in source
            or "def render_segment" in source
            or "def display_segment" in source
        )
        assert has_segment_method, (
            "NarrativeView has no segment-aware method — "
            "tags are stripped when narration is converted to plain text"
        )

    def test_narrative_view_checks_drop_cap_tag(self):
        """NarrativeView must inspect segment tags for drop_cap: prefix."""
        source = _NARRATIVE_VIEW_PY.read_text()
        assert "drop_cap" in source, (
            "NarrativeView never references 'drop_cap' — "
            "drop cap tags are ignored in the display layer"
        )

    def test_narrative_view_checks_dinkus_tag(self):
        """NarrativeView must inspect segment tags for dinkus: prefix."""
        source = _NARRATIVE_VIEW_PY.read_text()
        assert "dinkus" in source, (
            "NarrativeView never references 'dinkus' — "
            "dinkus tags are ignored in the display layer"
        )


# ===========================================================================
# AC 3 — DinkusResolver.maybe_apply() called in SessionOpener compose methods
# ===========================================================================
class TestAC3_DinkusResolverCalledInSessionOpener:
    """SessionOpener compose methods must call DinkusResolver.maybe_apply()."""

    def test_compose_recap_calls_dinkus_resolver(self):
        """_compose_recap must call _dinkus_resolver.maybe_apply()."""
        source = _SESSION_OPENER_PY.read_text()
        # Find the _compose_recap method body
        recap_start = source.find("def _compose_recap")
        assert recap_start != -1, "_compose_recap method not found"

        # Find the next method definition to delimit the body
        next_def = source.find("\n    def ", recap_start + 1)
        recap_body = source[recap_start:next_def] if next_def != -1 else source[recap_start:]

        assert "_dinkus_resolver.maybe_apply" in recap_body, (
            "_compose_recap does not call _dinkus_resolver.maybe_apply() — "
            "dinkus ornaments are never applied during recap openers"
        )

    def test_compose_cold_open_calls_dinkus_resolver(self):
        """_compose_cold_open must call _dinkus_resolver.maybe_apply()."""
        source = _SESSION_OPENER_PY.read_text()
        cold_start = source.find("def _compose_cold_open")
        assert cold_start != -1, "_compose_cold_open method not found"

        next_def = source.find("\n    def ", cold_start + 1)
        cold_body = source[cold_start:next_def] if next_def != -1 else source[cold_start:]

        assert "_dinkus_resolver.maybe_apply" in cold_body, (
            "_compose_cold_open does not call _dinkus_resolver.maybe_apply() — "
            "dinkus ornaments are never applied during cold open openers"
        )

    def test_compose_wisdom_quote_calls_dinkus_resolver(self):
        """_compose_wisdom_quote must call _dinkus_resolver.maybe_apply()."""
        source = _SESSION_OPENER_PY.read_text()
        quote_start = source.find("def _compose_wisdom_quote")
        assert quote_start != -1, "_compose_wisdom_quote method not found"

        next_def = source.find("\n    def ", quote_start + 1)
        quote_body = source[quote_start:next_def] if next_def != -1 else source[quote_start:]

        assert "_dinkus_resolver.maybe_apply" in quote_body, (
            "_compose_wisdom_quote does not call _dinkus_resolver.maybe_apply() — "
            "dinkus ornaments are never applied during wisdom quote openers"
        )


# ===========================================================================
# AC 4 — Genre pack theme.yaml includes config blocks
# ===========================================================================
class TestAC4_GenrePackConfigBlocks:
    """theme.yaml must include drop_caps, dinkus, and session_opener config."""

    @pytest.fixture()
    def theme_data(self):
        return yaml.safe_load(_LOW_FANTASY_THEME.read_text())

    def test_theme_has_drop_caps_config(self, theme_data):
        """theme.yaml must include a drop_caps configuration block."""
        assert "drop_caps" in theme_data, (
            "low_fantasy/theme.yaml has no 'drop_caps' config block — "
            "DropCapResolver will fall back to defaults with no genre customization"
        )

    def test_drop_caps_config_has_enabled(self, theme_data):
        """drop_caps config must have an 'enabled' field."""
        drop_caps = theme_data.get("drop_caps", {})
        assert "enabled" in drop_caps, (
            "drop_caps config missing 'enabled' field"
        )

    def test_theme_has_dinkus_config(self, theme_data):
        """theme.yaml must include a dinkus configuration block."""
        assert "dinkus" in theme_data, (
            "low_fantasy/theme.yaml has no 'dinkus' config block — "
            "DinkusResolver will fall back to defaults with no genre customization"
        )

    def test_dinkus_config_has_enabled(self, theme_data):
        """dinkus config must have an 'enabled' field."""
        dinkus = theme_data.get("dinkus", {})
        assert "enabled" in dinkus, (
            "dinkus config missing 'enabled' field"
        )

    def test_theme_has_session_opener_config(self, theme_data):
        """theme.yaml must include a session_opener configuration block."""
        assert "session_opener" in theme_data, (
            "low_fantasy/theme.yaml has no 'session_opener' config block — "
            "SessionOpener will fall back to defaults with no genre customization"
        )

    def test_session_opener_config_has_enabled(self, theme_data):
        """session_opener config must have an 'enabled' field."""
        opener = theme_data.get("session_opener", {})
        assert "enabled" in opener, (
            "session_opener config missing 'enabled' field"
        )


# ===========================================================================
# AC 5 — NarrativeView processes drop_cap and dinkus tags
# ===========================================================================
class TestAC5_NarrativeViewRendering:
    """NarrativeView must call render functions for drop_cap and dinkus tags."""

    def test_narrative_view_imports_drop_cap_renderer(self):
        """NarrativeView must import render_drop_cap_html or equivalent."""
        source = _NARRATIVE_VIEW_PY.read_text()
        has_drop_cap_import = (
            "render_drop_cap_html" in source
            or "from sidequest.drop_caps" in source
            or "DropCapResolver" in source
        )
        assert has_drop_cap_import, (
            "NarrativeView does not import any drop cap rendering — "
            "drop cap tags are present but never rendered visually"
        )

    def test_narrative_view_imports_dinkus_renderer(self):
        """NarrativeView must import render_dinkus_html or equivalent."""
        source = _NARRATIVE_VIEW_PY.read_text()
        has_dinkus_import = (
            "render_dinkus_html" in source
            or "from sidequest.dinkus" in source
            or "DinkusResolver" in source
        )
        assert has_dinkus_import, (
            "NarrativeView does not import any dinkus rendering — "
            "dinkus tags are present but never rendered as scene breaks"
        )

    def test_narrative_view_has_drop_cap_css(self):
        """NarrativeView base HTML must include drop-cap CSS classes."""
        source = _NARRATIVE_VIEW_PY.read_text()
        assert "drop-cap" in source or "drop_cap" in source, (
            "NarrativeView base HTML has no drop-cap CSS styling — "
            "even if tags arrive, they won't render distinctly"
        )

    def test_narrative_view_has_dinkus_css(self):
        """NarrativeView base HTML must include dinkus CSS classes."""
        source = _NARRATIVE_VIEW_PY.read_text()
        assert ".dinkus" in source or "dinkus" in source.split("_BASE_HTML")[1] if "_BASE_HTML" in source else False, (
            "NarrativeView base HTML has no dinkus CSS styling — "
            "scene break ornaments won't render distinctly"
        )

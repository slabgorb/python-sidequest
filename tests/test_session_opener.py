"""Tests for session opener — cinematic entry composition.

Story 55-5: Session opener — cinematic entry via drop cap + dinkus + pull quote
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: Session resume triggers a styled opener (SESSION_OPENER message, .session-opener CSS)
  AC2: Narrator selects format (recap, cold open, wisdom quote) — output is one of three
  AC3: Opener integrates with drop caps (session_open is a diamond moment)
  AC4: New sessions (no prior save) skip the opener entirely
  AC5: Opener is visually elevated (larger font, accent color, distinct spacing)
"""

import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from PySide6.QtWidgets import QApplication

from sidequest.game.narration_segment import Audience, NarrationSegment
from sidequest.genre.models import GenreTheme

_qapp = QApplication.instance() or QApplication(sys.argv)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_drop_cap_dir(tmp_path: Path) -> Path:
    """Create drop cap assets for session opener testing."""
    caps_dir = tmp_path / "assets" / "drop_caps"
    caps_dir.mkdir(parents=True)
    for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        (caps_dir / f"{letter}.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    return tmp_path


def _make_dinkus_dir(tmp_path: Path) -> Path:
    """Create dinkus assets for session opener testing."""
    dinkus_dir = tmp_path / "assets" / "dinkus"
    dinkus_dir.mkdir(parents=True)
    for weight in ("light", "medium", "heavy"):
        (dinkus_dir / f"{weight}.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    return tmp_path


def _make_full_asset_dir(tmp_path: Path) -> Path:
    """Create both drop cap and dinkus assets."""
    _make_drop_cap_dir(tmp_path)
    _make_dinkus_dir(tmp_path)
    return tmp_path


# ---------------------------------------------------------------------------
# AC1: SessionOpener importable and triggers on session resume
# ---------------------------------------------------------------------------


class TestSessionOpenerExists:
    """SessionOpener can be imported and constructed."""

    def test_session_opener_importable(self):
        """SessionOpener can be imported from sidequest.session_opener."""
        from sidequest.session_opener import SessionOpener

        assert SessionOpener is not None

    def test_opener_format_enum_importable(self):
        """OpenerFormat enum (recap/cold_open/wisdom_quote) is importable."""
        from sidequest.session_opener import OpenerFormat

        assert hasattr(OpenerFormat, "RECAP")
        assert hasattr(OpenerFormat, "COLD_OPEN")
        assert hasattr(OpenerFormat, "WISDOM_QUOTE")


class TestSessionOpenerTrigger:
    """Session opener fires on session resume with prior state."""

    def test_generates_opener_for_resumed_session(self, tmp_path):
        """Resumed session with narrative history produces an opener."""
        from sidequest.session_opener import SessionOpener

        pack_dir = _make_full_asset_dir(tmp_path)
        opener = SessionOpener(pack_dir=pack_dir, theme=GenreTheme())

        result = opener.compose(
            narrative_history=[
                {"description": "The party entered the dark forest."},
                {"description": "They defeated the goblin warband."},
            ],
            location="Thornwood Clearing",
        )

        assert result is not None
        assert result.text is not None
        assert len(result.text) > 0

    def test_opener_result_has_format(self, tmp_path):
        """Opener result indicates which format was used."""
        from sidequest.session_opener import OpenerFormat, SessionOpener

        pack_dir = _make_full_asset_dir(tmp_path)
        opener = SessionOpener(pack_dir=pack_dir, theme=GenreTheme())

        result = opener.compose(
            narrative_history=[
                {"description": "The ancient door sealed behind them."},
            ],
            location="The Vault",
        )

        assert result.format in (
            OpenerFormat.RECAP,
            OpenerFormat.COLD_OPEN,
            OpenerFormat.WISDOM_QUOTE,
        )

    def test_opener_result_has_segments(self, tmp_path):
        """Opener result contains NarrationSegments for rendering."""
        from sidequest.session_opener import SessionOpener

        pack_dir = _make_full_asset_dir(tmp_path)
        opener = SessionOpener(pack_dir=pack_dir, theme=GenreTheme())

        result = opener.compose(
            narrative_history=[
                {"description": "They found the hidden temple."},
            ],
            location="Hidden Temple",
        )

        assert result.segments is not None
        assert len(result.segments) > 0
        assert all(isinstance(s, NarrationSegment) for s in result.segments)


# ---------------------------------------------------------------------------
# AC3: Opener integrates with drop caps
# ---------------------------------------------------------------------------


class TestSessionOpenerDropCap:
    """Session opener is a diamond moment — gets drop cap treatment."""

    def test_opener_segment_has_drop_cap_tag(self, tmp_path):
        """Opening narration segment gets a drop_cap tag."""
        from sidequest.session_opener import SessionOpener

        pack_dir = _make_full_asset_dir(tmp_path)
        opener = SessionOpener(pack_dir=pack_dir, theme=GenreTheme())

        result = opener.compose(
            narrative_history=[
                {"description": "The battle raged on."},
            ],
            location="Battlefield",
        )

        # At least one segment should have a drop cap tag
        has_drop_cap = any(
            any(t.startswith("drop_cap:") for t in seg.tags)
            for seg in result.segments
        )
        assert has_drop_cap

    def test_opener_drop_cap_uses_session_open_trigger(self, tmp_path):
        """Drop cap is applied via session_open trigger."""
        from sidequest.session_opener import SessionOpener

        pack_dir = _make_full_asset_dir(tmp_path)
        opener = SessionOpener(pack_dir=pack_dir, theme=GenreTheme())

        result = opener.compose(
            narrative_history=[
                {"description": "The road stretched endlessly."},
            ],
            location="The Long Road",
        )

        # The first segment should have the drop cap
        first_seg = result.segments[0]
        assert any(t.startswith("drop_cap:") for t in first_seg.tags)

    def test_opener_no_drop_cap_when_disabled(self, tmp_path):
        """When drop caps disabled in theme, opener skips drop cap."""
        from sidequest.session_opener import SessionOpener

        pack_dir = _make_full_asset_dir(tmp_path)
        theme = GenreTheme(drop_caps={"enabled": False})
        opener = SessionOpener(pack_dir=pack_dir, theme=theme)

        result = opener.compose(
            narrative_history=[
                {"description": "The party rested by the fire."},
            ],
            location="Campsite",
        )

        has_drop_cap = any(
            any(t.startswith("drop_cap:") for t in seg.tags)
            for seg in result.segments
        )
        assert not has_drop_cap

    def test_opener_no_drop_cap_when_no_assets(self, tmp_path):
        """When no drop cap assets exist, opener gracefully skips."""
        from sidequest.session_opener import SessionOpener

        # Only dinkus assets, no drop caps
        _make_dinkus_dir(tmp_path)
        opener = SessionOpener(pack_dir=tmp_path, theme=GenreTheme())

        result = opener.compose(
            narrative_history=[
                {"description": "Footsteps echoed in the hall."},
            ],
            location="Grand Hall",
        )

        # Should still produce an opener, just without drop cap
        assert result is not None
        assert len(result.segments) > 0


# ---------------------------------------------------------------------------
# AC4: New sessions skip opener
# ---------------------------------------------------------------------------


class TestSessionOpenerNewSession:
    """Brand-new sessions (no prior save) skip the opener."""

    def test_no_history_returns_none(self, tmp_path):
        """Empty narrative history means no opener."""
        from sidequest.session_opener import SessionOpener

        pack_dir = _make_full_asset_dir(tmp_path)
        opener = SessionOpener(pack_dir=pack_dir, theme=GenreTheme())

        result = opener.compose(
            narrative_history=[],
            location="Starting Village",
        )

        assert result is None

    def test_none_history_returns_none(self, tmp_path):
        """None narrative history means no opener."""
        from sidequest.session_opener import SessionOpener

        pack_dir = _make_full_asset_dir(tmp_path)
        opener = SessionOpener(pack_dir=pack_dir, theme=GenreTheme())

        result = opener.compose(
            narrative_history=None,
            location="Starting Village",
        )

        assert result is None


# ---------------------------------------------------------------------------
# AC5: CSS — session opener is visually elevated
# ---------------------------------------------------------------------------


class TestSessionOpenerCSS:
    """Generated CSS includes .session-opener rules."""

    def test_session_opener_class_in_css(self):
        """CSS contains .session-opener rule."""
        from sidequest.ui.theme import generate_web_theme_css

        css = generate_web_theme_css(GenreTheme())

        assert ".session-opener" in css

    def test_session_opener_font_size(self):
        """Session opener has elevated font size."""
        from sidequest.ui.theme import generate_web_theme_css

        css = generate_web_theme_css(GenreTheme())

        idx = css.find(".session-opener")
        assert idx >= 0
        brace_start = css.index("{", idx)
        brace_end = css.index("}", brace_start)
        rule = css[brace_start:brace_end]
        assert "font-size" in rule

    def test_session_opener_spacing(self):
        """Session opener has generous bottom spacing (32px+)."""
        from sidequest.ui.theme import generate_web_theme_css

        css = generate_web_theme_css(GenreTheme())

        idx = css.find(".session-opener")
        assert idx >= 0
        brace_start = css.index("{", idx)
        brace_end = css.index("}", brace_start)
        rule = css[brace_start:brace_end]
        assert "margin" in rule or "padding" in rule

    def test_session_opener_uses_accent(self):
        """Session opener uses genre accent color."""
        from sidequest.ui.theme import generate_web_theme_css

        css = generate_web_theme_css(GenreTheme())

        idx = css.find(".session-opener")
        assert idx >= 0
        brace_start = css.index("{", idx)
        brace_end = css.index("}", brace_start)
        rule = css[brace_start:brace_end]
        assert "var(--accent)" in rule


# ---------------------------------------------------------------------------
# AC2: Opener format selection
# ---------------------------------------------------------------------------


class TestSessionOpenerFormatSelection:
    """Narrator selects format based on prior session context."""

    def test_recap_format_structure(self, tmp_path):
        """Recap format produces italic body with 'Previously' style."""
        from sidequest.session_opener import OpenerFormat, SessionOpener

        pack_dir = _make_full_asset_dir(tmp_path)
        opener = SessionOpener(pack_dir=pack_dir, theme=GenreTheme())

        result = opener.compose_with_format(
            format=OpenerFormat.RECAP,
            narrative_history=[
                {"description": "The party crossed the mountains."},
                {"description": "They arrived at the coastal city."},
                {"description": "A mysterious stranger offered a quest."},
            ],
            location="Port Haven",
        )

        assert result is not None
        assert result.format == OpenerFormat.RECAP
        assert len(result.segments) > 0

    def test_cold_open_format_structure(self, tmp_path):
        """Cold open drops into action — regular narration with drop cap."""
        from sidequest.session_opener import OpenerFormat, SessionOpener

        pack_dir = _make_full_asset_dir(tmp_path)
        opener = SessionOpener(pack_dir=pack_dir, theme=GenreTheme())

        result = opener.compose_with_format(
            format=OpenerFormat.COLD_OPEN,
            narrative_history=[
                {"description": "Arrows flew past as the ambush began."},
            ],
            location="Mountain Pass",
        )

        assert result is not None
        assert result.format == OpenerFormat.COLD_OPEN
        # Cold open should have a drop cap (cinematic entry)
        has_drop_cap = any(
            any(t.startswith("drop_cap:") for t in seg.tags)
            for seg in result.segments
        )
        assert has_drop_cap

    def test_wisdom_quote_format_uses_blockquote(self, tmp_path):
        """Wisdom quote format includes a blockquote/pull-quote element."""
        from sidequest.session_opener import OpenerFormat, SessionOpener

        pack_dir = _make_full_asset_dir(tmp_path)
        opener = SessionOpener(pack_dir=pack_dir, theme=GenreTheme())

        result = opener.compose_with_format(
            format=OpenerFormat.WISDOM_QUOTE,
            narrative_history=[
                {"description": "The sensei spoke: 'The river does not push.'"},
            ],
            location="Monastery",
            quote_text="The river does not push. It flows.",
        )

        assert result is not None
        assert result.format == OpenerFormat.WISDOM_QUOTE
        # Should contain the quote text
        all_text = " ".join(seg.text for seg in result.segments)
        assert "river" in all_text.lower()


# ---------------------------------------------------------------------------
# Composition: elements work together
# ---------------------------------------------------------------------------


class TestSessionOpenerComposition:
    """All three elements (drop cap, dinkus, pull quote) compose correctly."""

    def test_opener_has_session_opener_tag(self, tmp_path):
        """Opener segments include session_opener tag for CSS styling."""
        from sidequest.session_opener import SessionOpener

        pack_dir = _make_full_asset_dir(tmp_path)
        opener = SessionOpener(pack_dir=pack_dir, theme=GenreTheme())

        result = opener.compose(
            narrative_history=[
                {"description": "The storm broke at dawn."},
            ],
            location="Windswept Cliffs",
        )

        has_session_opener_tag = any(
            "session_opener" in seg.tags for seg in result.segments
        )
        assert has_session_opener_tag

    def test_opener_segments_are_all_audience(self, tmp_path):
        """All opener segments are ALL audience (not whispers)."""
        from sidequest.session_opener import SessionOpener

        pack_dir = _make_full_asset_dir(tmp_path)
        opener = SessionOpener(pack_dir=pack_dir, theme=GenreTheme())

        result = opener.compose(
            narrative_history=[
                {"description": "The king summoned the heroes."},
            ],
            location="Throne Room",
        )

        for seg in result.segments:
            assert seg.audience == Audience.ALL

    def test_opener_with_no_dinkus_assets_still_works(self, tmp_path):
        """Opener works even without dinkus assets (fallback glyph)."""
        from sidequest.session_opener import SessionOpener

        # Only drop cap assets
        _make_drop_cap_dir(tmp_path)
        opener = SessionOpener(pack_dir=tmp_path, theme=GenreTheme())

        result = opener.compose(
            narrative_history=[
                {"description": "The map led them deeper."},
            ],
            location="Forgotten Depths",
        )

        assert result is not None
        assert len(result.segments) > 0

    def test_opener_with_no_assets_at_all(self, tmp_path):
        """Opener works with zero decorative assets — pure text fallback."""
        from sidequest.session_opener import SessionOpener

        opener = SessionOpener(pack_dir=tmp_path, theme=GenreTheme())

        result = opener.compose(
            narrative_history=[
                {"description": "Night fell over the camp."},
            ],
            location="The Wilds",
        )

        assert result is not None
        assert len(result.segments) > 0
        # No drop cap tags when no assets
        has_drop_cap = any(
            any(t.startswith("drop_cap:") for t in seg.tags)
            for seg in result.segments
        )
        assert not has_drop_cap


# ---------------------------------------------------------------------------
# Theme config
# ---------------------------------------------------------------------------


class TestSessionOpenerThemeConfig:
    """Session opener config in GenreTheme via extra='allow'."""

    def test_genre_theme_accepts_session_opener_config(self):
        """GenreTheme extra='allow' accepts session_opener configuration."""
        theme = GenreTheme(
            session_opener={
                "enabled": True,
                "preferred_format": "recap",
            }
        )

        assert theme.session_opener["enabled"] is True

    def test_opener_disabled_via_config(self, tmp_path):
        """When session_opener.enabled=false, compose returns None."""
        from sidequest.session_opener import SessionOpener

        theme = GenreTheme(session_opener={"enabled": False})
        opener = SessionOpener(pack_dir=tmp_path, theme=theme)

        result = opener.compose(
            narrative_history=[
                {"description": "Something happened."},
            ],
            location="Somewhere",
        )

        assert result is None

    def test_default_theme_has_no_opener_config(self):
        """Default GenreTheme has no session_opener key."""
        theme = GenreTheme()
        assert not hasattr(theme, "session_opener") or getattr(theme, "session_opener", None) is None

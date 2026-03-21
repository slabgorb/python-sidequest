"""Tests for drama-weighted narrative panel visuals (Story 29-8).

Verifies that drama_class_for() maps drama_weight to the correct CSS
class and that DramaVisual has the expected values for CSS integration.

PRD: docs/prd-combat-pacing.md §Downstream Consumers
"""

from __future__ import annotations

import pytest

from sidequest.ui.delivery import DramaVisual, drama_class_for


# ---------------------------------------------------------------------------
# drama_class_for mapping
# ---------------------------------------------------------------------------


class TestDramaClassMapping:
    """drama_class_for maps drama_weight to CSS classes."""

    def test_none_returns_calm(self):
        assert drama_class_for(None) == DramaVisual.CALM

    def test_zero_returns_calm(self):
        assert drama_class_for(0.0) == DramaVisual.CALM

    def test_low_drama_returns_calm(self):
        assert drama_class_for(0.10) == DramaVisual.CALM
        assert drama_class_for(0.29) == DramaVisual.CALM

    def test_mid_drama_returns_rising(self):
        assert drama_class_for(0.30) == DramaVisual.RISING
        assert drama_class_for(0.50) == DramaVisual.RISING
        assert drama_class_for(0.70) == DramaVisual.RISING

    def test_high_drama_returns_intense(self):
        assert drama_class_for(0.71) == DramaVisual.INTENSE
        assert drama_class_for(0.85) == DramaVisual.INTENSE
        assert drama_class_for(1.0) == DramaVisual.INTENSE


# ---------------------------------------------------------------------------
# DramaVisual CSS class values
# ---------------------------------------------------------------------------


class TestDramaVisualValues:
    """DramaVisual enum values are valid CSS class names."""

    def test_calm_value(self):
        assert DramaVisual.CALM.value == "drama-calm"

    def test_rising_value(self):
        assert DramaVisual.RISING.value == "drama-rising"

    def test_intense_value(self):
        assert DramaVisual.INTENSE.value == "drama-intense"

    def test_all_values_are_css_safe(self):
        """All values should be lowercase with hyphens only."""
        import re
        for member in DramaVisual:
            assert re.match(r"^[a-z][a-z0-9-]*$", member.value), (
                f"{member.name} has invalid CSS class: {member.value}"
            )

    def test_values_are_distinct(self):
        values = [m.value for m in DramaVisual]
        assert len(values) == len(set(values))


# ---------------------------------------------------------------------------
# CSS rules exist
# ---------------------------------------------------------------------------


class TestCSSRulesExist:
    """The styles.css file contains rules for each drama class."""

    @pytest.fixture(autouse=True)
    def _load_css(self):
        from pathlib import Path
        css_path = Path(__file__).resolve().parent.parent / "sidequest" / "ui" / "styles.css"
        self.css = css_path.read_text()

    def test_drama_calm_in_css(self):
        assert "drama-calm" in self.css

    def test_drama_rising_in_css(self):
        assert "drama-rising" in self.css

    def test_drama_intense_in_css(self):
        assert "drama-intense" in self.css

    def test_intense_uses_bold(self):
        """High-drama messages should use bold text styling."""
        assert "drama-intense" in self.css
        # Find the drama-intense rule block and verify bold
        idx = self.css.index("drama-intense")
        block = self.css[idx:idx + 200]
        assert "bold" in block

    def test_intense_uses_wide_or_thick_border(self):
        """High-drama messages should have a prominent border."""
        idx = self.css.index("drama-intense")
        block = self.css[idx:idx + 200]
        assert "wide" in block or "thick" in block


# ---------------------------------------------------------------------------
# Alignment with DeliveryMode bands
# ---------------------------------------------------------------------------


class TestDramaVisualAlignedWithDelivery:
    """Drama visual bands match delivery mode bands exactly."""

    from sidequest.ui.delivery import DeliveryMode

    @pytest.mark.parametrize("dw,expected_mode,expected_visual", [
        (None, DeliveryMode.INSTANT, DramaVisual.CALM),
        (0.10, DeliveryMode.INSTANT, DramaVisual.CALM),
        (0.50, DeliveryMode.SENTENCE, DramaVisual.RISING),
        (0.85, DeliveryMode.STREAMING, DramaVisual.INTENSE),
    ])
    def test_bands_align(self, dw, expected_mode, expected_visual):
        from sidequest.ui.delivery import NarrativeDelivery
        assert NarrativeDelivery.mode_for(dw) == expected_mode
        assert drama_class_for(dw) == expected_visual

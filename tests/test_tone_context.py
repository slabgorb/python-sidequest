"""Tests for tone context composition — format_tone_context().

Story 26-3: Tone context composition
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: axis value < 0.35 → first pole modifier only
  AC2: axis value > 0.65 → second pole modifier only
  AC3: axis value 0.35–0.65 → blend of both poles
  AC4: multiple axes composed into single [TONE] block
  AC5: empty/None inputs → empty string; output wrapped in HTML comment markers
  AC6: token budget < 400 tokens for 4 fully-blended axes
"""

import pytest

from sidequest.genre.models import AxisDefinition, AxisValue
from sidequest.genre.axes import format_tone_context


# ---------------------------------------------------------------------------
# Helpers — reusable axis definitions and modifiers
# ---------------------------------------------------------------------------

def _axis_def(axis_id: str, name: str, pole_a: str, pole_b: str) -> AxisDefinition:
    return AxisDefinition(
        id=axis_id,
        name=name,
        description=f"The {name} axis",
        poles=[pole_a, pole_b],
    )


def _make_modifiers(axis_id: str, pole_a: str, text_a: str, pole_b: str, text_b: str) -> dict:
    """Return a modifiers dict for a single axis: {axis_id: {pole_a: text_a, pole_b: text_b}}."""
    return {axis_id: {pole_a: text_a, pole_b: text_b}}


# Shared fixtures
GRAVITY_DEF = _axis_def("gravity", "Gravity", "grim", "lighthearted")
GRAVITY_MODS = _make_modifiers(
    "gravity", "grim",
    "Emphasize consequence and weight in every scene.",
    "lighthearted",
    "Keep the tone breezy and comedic.",
)

MAGIC_DEF = _axis_def("magic", "Magic Level", "mundane", "high_magic")
MAGIC_MODS = _make_modifiers(
    "magic", "mundane",
    "Magic is rare and feared; prefer grounded solutions.",
    "high_magic",
    "Magic is commonplace; lean into arcane spectacle.",
)

VIOLENCE_DEF = _axis_def("violence", "Violence", "restrained", "visceral")
VIOLENCE_MODS = _make_modifiers(
    "violence", "restrained",
    "Combat is understated and brief.",
    "visceral",
    "Describe combat with unflinching, vivid detail.",
)

PACING_DEF = _axis_def("pacing", "Pacing", "slow_burn", "breakneck")
PACING_MODS = _make_modifiers(
    "pacing", "slow_burn",
    "Let scenes breathe; favour atmosphere over urgency.",
    "breakneck",
    "Drive relentless momentum; keep stakes immediate.",
)

ALL_DEFS = [GRAVITY_DEF, MAGIC_DEF, VIOLENCE_DEF, PACING_DEF]
ALL_MODS = {**GRAVITY_MODS, **MAGIC_MODS, **VIOLENCE_MODS, **PACING_MODS}


# ===================================================================
# AC1 — axis value < 0.35 → first pole modifier only
# ===================================================================

class TestAC1FirstPoleOnly:
    """When axis value < 0.35, only the first pole's modifier text appears."""

    def test_low_value_includes_first_pole(self):
        axis_values = [AxisValue(axis_id="gravity", value=0.1)]
        result = format_tone_context(axis_values, [GRAVITY_DEF], GRAVITY_MODS)
        assert "Emphasize consequence" in result
        assert "breezy" not in result

    def test_zero_value_includes_first_pole(self):
        axis_values = [AxisValue(axis_id="gravity", value=0.0)]
        result = format_tone_context(axis_values, [GRAVITY_DEF], GRAVITY_MODS)
        assert "Emphasize consequence" in result
        assert "breezy" not in result

    def test_just_below_threshold(self):
        axis_values = [AxisValue(axis_id="gravity", value=0.34)]
        result = format_tone_context(axis_values, [GRAVITY_DEF], GRAVITY_MODS)
        assert "Emphasize consequence" in result
        assert "breezy" not in result


# ===================================================================
# AC2 — axis value > 0.65 → second pole modifier only
# ===================================================================

class TestAC2SecondPoleOnly:
    """When axis value > 0.65, only the second pole's modifier text appears."""

    def test_high_value_includes_second_pole(self):
        axis_values = [AxisValue(axis_id="gravity", value=0.9)]
        result = format_tone_context(axis_values, [GRAVITY_DEF], GRAVITY_MODS)
        assert "breezy" in result
        assert "Emphasize consequence" not in result

    def test_max_value_includes_second_pole(self):
        axis_values = [AxisValue(axis_id="gravity", value=1.0)]
        result = format_tone_context(axis_values, [GRAVITY_DEF], GRAVITY_MODS)
        assert "breezy" in result
        assert "Emphasize consequence" not in result

    def test_just_above_threshold(self):
        axis_values = [AxisValue(axis_id="gravity", value=0.66)]
        result = format_tone_context(axis_values, [GRAVITY_DEF], GRAVITY_MODS)
        assert "breezy" in result
        assert "Emphasize consequence" not in result


# ===================================================================
# AC3 — axis value 0.35–0.65 → blend of both poles
# ===================================================================

class TestAC3BlendBothPoles:
    """When axis value is 0.35–0.65, both poles appear with blend framing."""

    def test_midpoint_includes_both_poles(self):
        axis_values = [AxisValue(axis_id="gravity", value=0.5)]
        result = format_tone_context(axis_values, [GRAVITY_DEF], GRAVITY_MODS)
        assert "Emphasize consequence" in result
        assert "breezy" in result

    def test_blend_has_framing_phrase(self):
        """Output should contain a transition/blend phrase."""
        axis_values = [AxisValue(axis_id="gravity", value=0.5)]
        result = format_tone_context(axis_values, [GRAVITY_DEF], GRAVITY_MODS)
        result_lower = result.lower()
        assert "balance" in result_lower or "blend" in result_lower

    def test_at_lower_boundary(self):
        axis_values = [AxisValue(axis_id="gravity", value=0.35)]
        result = format_tone_context(axis_values, [GRAVITY_DEF], GRAVITY_MODS)
        assert "Emphasize consequence" in result
        assert "breezy" in result

    def test_at_upper_boundary(self):
        axis_values = [AxisValue(axis_id="gravity", value=0.65)]
        result = format_tone_context(axis_values, [GRAVITY_DEF], GRAVITY_MODS)
        assert "Emphasize consequence" in result
        assert "breezy" in result


# ===================================================================
# AC4 — multiple axes composed into single [TONE] block
# ===================================================================

class TestAC4MultipleAxes:
    """All axes are composed into a single [TONE] block."""

    def test_four_axes_all_present(self):
        axis_values = [
            AxisValue(axis_id="gravity", value=0.1),
            AxisValue(axis_id="magic", value=0.9),
            AxisValue(axis_id="violence", value=0.5),
            AxisValue(axis_id="pacing", value=0.2),
        ]
        result = format_tone_context(axis_values, ALL_DEFS, ALL_MODS)
        # First pole for gravity (low)
        assert "Emphasize consequence" in result
        # Second pole for magic (high)
        assert "arcane spectacle" in result
        # Both poles for violence (mid)
        assert "understated" in result
        assert "unflinching" in result
        # First pole for pacing (low)
        assert "breathe" in result

    def test_single_tone_header(self):
        axis_values = [
            AxisValue(axis_id="gravity", value=0.1),
            AxisValue(axis_id="magic", value=0.9),
        ]
        result = format_tone_context(axis_values, ALL_DEFS[:2], ALL_MODS)
        assert result.count("[TONE]") == 1

    def test_each_axis_has_named_subsection(self):
        axis_values = [
            AxisValue(axis_id="gravity", value=0.5),
            AxisValue(axis_id="magic", value=0.5),
        ]
        result = format_tone_context(axis_values, ALL_DEFS[:2], ALL_MODS)
        assert "Gravity" in result
        assert "Magic Level" in result


# ===================================================================
# AC5 — empty/None inputs → empty string; HTML comment markers
# ===================================================================

class TestAC5EdgeCasesAndMarkers:
    """Empty inputs return empty string; non-empty output has comment markers."""

    def test_empty_axis_values_returns_empty(self):
        result = format_tone_context([], [GRAVITY_DEF], GRAVITY_MODS)
        assert result == ""

    def test_empty_axis_defs_returns_empty(self):
        axis_values = [AxisValue(axis_id="gravity", value=0.5)]
        result = format_tone_context(axis_values, [], ALL_MODS)
        assert result == ""

    def test_no_matching_axis_returns_empty(self):
        """axis_values reference an id not in axis_defs."""
        axis_values = [AxisValue(axis_id="nonexistent", value=0.5)]
        result = format_tone_context(axis_values, [GRAVITY_DEF], GRAVITY_MODS)
        assert result == ""

    def test_output_has_start_marker(self):
        axis_values = [AxisValue(axis_id="gravity", value=0.5)]
        result = format_tone_context(axis_values, [GRAVITY_DEF], GRAVITY_MODS)
        assert "<!-- START: tone -->" in result

    def test_output_has_end_marker(self):
        axis_values = [AxisValue(axis_id="gravity", value=0.5)]
        result = format_tone_context(axis_values, [GRAVITY_DEF], GRAVITY_MODS)
        assert "<!-- END: tone -->" in result

    def test_output_has_tone_header(self):
        axis_values = [AxisValue(axis_id="gravity", value=0.5)]
        result = format_tone_context(axis_values, [GRAVITY_DEF], GRAVITY_MODS)
        assert "[TONE]" in result


# ===================================================================
# AC6 — token budget < 400 tokens for 4 fully-blended axes
# ===================================================================

class TestAC6TokenBudget:
    """Total [TONE] block must stay under 400 tokens for 4 blended axes."""

    def test_four_blended_axes_under_400_tokens(self):
        """All 4 axes at 0.5 (max blend text) should be under 400 tokens.

        Approximate tokens as ceil(word_count * 1.3) — conservative estimate.
        """
        import math

        axis_values = [
            AxisValue(axis_id="gravity", value=0.5),
            AxisValue(axis_id="magic", value=0.5),
            AxisValue(axis_id="violence", value=0.5),
            AxisValue(axis_id="pacing", value=0.5),
        ]
        result = format_tone_context(axis_values, ALL_DEFS, ALL_MODS)
        word_count = len(result.split())
        estimated_tokens = math.ceil(word_count * 1.3)
        assert estimated_tokens < 400, (
            f"Token estimate {estimated_tokens} (from {word_count} words) exceeds 400"
        )

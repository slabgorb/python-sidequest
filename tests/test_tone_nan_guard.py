"""Tests for Story 32-9: Guard tone command against NaN/Inf input.

`float("nan")` passes the range check `value < 0.0 or value > 1.0`
because NaN comparisons always return False. These tests verify that
NaN, Inf, and -Inf are rejected with an appropriate error message.

TDD RED — tests should fail until math.isfinite() guard is added.
"""

from __future__ import annotations

import pytest

from sidequest.game.state import GameState
from sidequest.genre.models import AxisConfig, AxisDefinition
from sidequest.slash_commands.tone import handle_tone_set


def _make_axis_config() -> AxisConfig:
    """Create a minimal AxisConfig with one axis for testing."""
    return AxisConfig(
        definitions=[
            AxisDefinition(
                id="humor",
                name="Humor",
                description="How comedic the tone is",
                poles=["Serious", "Comedic"],
                default=0.5,
            )
        ],
        presets=[],
    )


def _make_state() -> GameState:
    return GameState()


class TestToneNanGuard:
    """NaN/Inf values must be rejected by handle_tone_set."""

    def test_nan_is_rejected(self) -> None:
        """float('nan') should be rejected, not silently accepted."""
        state = _make_state()
        config = _make_axis_config()
        result = handle_tone_set(state, "humor", float("nan"), config)
        assert "out of range" in result.lower() or "invalid" in result.lower()

    def test_positive_inf_is_rejected(self) -> None:
        """float('inf') should be rejected."""
        state = _make_state()
        config = _make_axis_config()
        result = handle_tone_set(state, "humor", float("inf"), config)
        assert "out of range" in result.lower() or "invalid" in result.lower()

    def test_negative_inf_is_rejected(self) -> None:
        """float('-inf') should be rejected."""
        state = _make_state()
        config = _make_axis_config()
        result = handle_tone_set(state, "humor", float("-inf"), config)
        assert "out of range" in result.lower() or "invalid" in result.lower()

    def test_valid_value_still_accepted(self) -> None:
        """A normal float in [0.0, 1.0] should still work."""
        state = _make_state()
        config = _make_axis_config()
        result = handle_tone_set(state, "humor", 0.7, config)
        assert "set" in result.lower()

    def test_nan_via_parse_and_set(self) -> None:
        """NaN passed as string 'nan' through _parse_and_set should be rejected."""
        from sidequest.slash_commands.tone import handle_tone

        state = _make_state()
        config = _make_axis_config()
        result = handle_tone(state, "set humor nan", config)
        assert "out of range" in result.lower() or "invalid" in result.lower()

    def test_inf_via_parse_and_set(self) -> None:
        """Inf passed as string 'inf' through _parse_and_set should be rejected."""
        from sidequest.slash_commands.tone import handle_tone

        state = _make_state()
        config = _make_axis_config()
        result = handle_tone(state, "set humor inf", config)
        assert "out of range" in result.lower() or "invalid" in result.lower()

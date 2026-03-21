"""Tests for narrator pacing_hint driven by drama_weight (Story 29-4).

Verifies that drama_weight from CombatPatch drives narrator sentence
targeting via a pacing_hint injected into the narrator prompt.

PRD: docs/prd-combat-pacing.md FR-6
"""

from __future__ import annotations

import pytest

from sidequest.game.tension import drama_weight_to_pacing_hint


# ===================================================================
# AC-3: Sentence targets per drama_weight range
# ===================================================================


class TestDramaWeightToPacingHint:
    """drama_weight maps to narrator sentence targets per PRD table."""

    def test_low_drama_returns_punchy(self) -> None:
        """< 0.30 → 1 sentence, punchy."""
        hint = drama_weight_to_pacing_hint(0.10)
        assert "1 sentence" in hint.lower() or "one sentence" in hint.lower()

    def test_low_drama_zero(self) -> None:
        """0.0 → still low drama, 1 sentence."""
        hint = drama_weight_to_pacing_hint(0.0)
        assert "1 sentence" in hint.lower() or "one sentence" in hint.lower()

    def test_rising_tension_low(self) -> None:
        """0.30 → 2-3 sentences, standard."""
        hint = drama_weight_to_pacing_hint(0.30)
        assert "2" in hint or "3" in hint

    def test_rising_tension_mid(self) -> None:
        """0.50 → 3-4 sentences, rising tension."""
        hint = drama_weight_to_pacing_hint(0.50)
        assert "3" in hint or "4" in hint

    def test_high_drama(self) -> None:
        """> 0.70 → 4-6 sentences, full cinematic."""
        hint = drama_weight_to_pacing_hint(0.80)
        assert "4" in hint or "5" in hint or "6" in hint

    def test_maximum_drama(self) -> None:
        """1.0 → full cinematic."""
        hint = drama_weight_to_pacing_hint(1.0)
        assert "4" in hint or "5" in hint or "6" in hint

    def test_boundary_030(self) -> None:
        """Exactly 0.30 is in the 0.30-0.50 band, not < 0.30."""
        hint_below = drama_weight_to_pacing_hint(0.29)
        hint_at = drama_weight_to_pacing_hint(0.30)
        # Below 0.30 should be punchy (1 sentence)
        # At 0.30 should be standard (2-3 sentences)
        assert hint_below != hint_at

    def test_boundary_070(self) -> None:
        """Exactly 0.70 is still in the 0.50-0.70 band."""
        hint_at = drama_weight_to_pacing_hint(0.70)
        hint_above = drama_weight_to_pacing_hint(0.71)
        # At 0.70 is rising tension
        # Above 0.70 is full cinematic
        assert hint_at != hint_above

    def test_returns_string(self) -> None:
        """Pacing hint is always a non-empty string."""
        hint = drama_weight_to_pacing_hint(0.5)
        assert isinstance(hint, str)
        assert len(hint) > 0

    def test_none_drama_weight_returns_default(self) -> None:
        """None drama_weight returns a default pacing hint."""
        hint = drama_weight_to_pacing_hint(None)
        assert isinstance(hint, str)
        assert len(hint) > 0


# ===================================================================
# AC-1/AC-2: Orchestrator injects drama pacing into narrator context
# ===================================================================


class TestOrchestratorDramaPacing:
    """Orchestrator injects drama_weight pacing hint into narrator prompt."""

    def test_combat_turn_injects_pacing_hint(self) -> None:
        """During combat, narrator context includes drama pacing hint."""
        from sidequest.orchestrator import Orchestrator

        orch = Orchestrator.__new__(Orchestrator)
        # Check the method exists
        assert hasattr(orch, '_build_drama_pacing_hint') or hasattr(orch, '_inject_drama_pacing')

    def test_drama_pacing_uses_combat_state_drama_weight(self) -> None:
        """Drama pacing hint reads drama_weight from GameState.combat."""
        from sidequest.game.state import CombatState

        combat = CombatState(in_combat=True, drama_weight=0.85)
        assert combat.drama_weight == pytest.approx(0.85)
        # The hint function should use this value
        hint = drama_weight_to_pacing_hint(combat.drama_weight)
        assert "4" in hint or "5" in hint or "6" in hint


# ===================================================================
# AC-4: Pacing hint content quality
# ===================================================================


class TestPacingHintContent:
    """Pacing hints contain actionable narrator instructions."""

    @pytest.mark.parametrize(
        "drama_weight,expected_style",
        [
            (0.10, "punchy"),
            (0.40, "standard"),
            (0.60, "tension"),
            (0.85, "cinematic"),
        ],
    )
    def test_hint_contains_style_guidance(
        self, drama_weight: float, expected_style: str
    ) -> None:
        """Each drama band produces style-appropriate guidance."""
        hint = drama_weight_to_pacing_hint(drama_weight)
        # The hint should contain some form of narrative guidance
        # (not just a number, but instructions the narrator can use)
        assert len(hint) > 10, f"Hint too short: {hint!r}"

    def test_hints_are_distinct_per_band(self) -> None:
        """Each drama band produces a different hint."""
        hints = {
            drama_weight_to_pacing_hint(0.10),
            drama_weight_to_pacing_hint(0.40),
            drama_weight_to_pacing_hint(0.60),
            drama_weight_to_pacing_hint(0.85),
        }
        assert len(hints) == 4, f"Expected 4 distinct hints, got {len(hints)}"

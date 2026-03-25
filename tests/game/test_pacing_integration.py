"""Tests for pacing integration — chase tempo talks to scene weight system (Story 59-12).

Chases are heavy scenes. Chase aftermath is a heavy scene. Quiet follows loud.
The scene weight system should never schedule another high-intensity scene
immediately after a chase. This story wires the chase engine into the existing
scene weight gating from Epic 18-6.

Builds on ChaseState/ChaseOutcome from 59-1, chase_consequence from 59-10,
compute_scene_weight from transition.py, prompt_composer scene_weight usage.

AC coverage:
1. Chase system integrates with scene weight tracker
2. Chase completion triggers heavy scene weight marker
3. Chase aftermath is rendered as a scene moment
4. Scene scheduler respects chase aftermath weight
5. Tests verify pacing constraints across multi-beat chases

Epic: sprint/epic-59.yaml
"""

from __future__ import annotations

import pytest

from sidequest.game.chase import (
    ChaseOutcome,
    ChasePhase,
    ChaseState,
    RigStats,
    RigType,
)
from sidequest.game.chase_pacing import (
    ChaseSceneWeight,
    chase_scene_weight,
    chase_aftermath_weight,
    should_suppress_high_intensity,
    chase_pacing_signal,
    ChaseWeightHistory,
    record_chase_weight,
    beats_since_last_chase,
    format_pacing_context,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _rig(**kwargs) -> RigStats:
    defaults = {
        "rig_hp": 12, "max_rig_hp": 20, "speed": 3, "armor": 2,
        "maneuver": 2, "fuel": 4, "max_fuel": 10, "rig_type": RigType.INTERCEPTOR,
    }
    defaults.update(kwargs)
    return RigStats(**defaults)


def _chase_state(
    outcome: ChaseOutcome | None = None,
    phase: ChasePhase = ChasePhase.ESCALATION,
    **kwargs,
) -> ChaseState:
    defaults = {
        "in_chase": True,
        "pursuer": "War Boys",
        "quarry": "Furiosa",
        "separation": 5,
        "phase": phase,
        "outcome": outcome,
        "beat_number": 4,
        "rig": _rig(),
    }
    defaults.update(kwargs)
    return ChaseState(**defaults)


# ===================================================================
# AC-1: ChaseSceneWeight Model
# ===================================================================


class TestChaseSceneWeight:
    """ChaseSceneWeight captures weight data for the pacing system."""

    def test_has_weight(self) -> None:
        """Weight has a numeric value [0.0, 1.0]."""
        state = _chase_state(phase=ChasePhase.ESCALATION)
        weight = chase_scene_weight(state)
        assert isinstance(weight, ChaseSceneWeight)
        assert 0.0 <= weight.value <= 1.0

    def test_has_label(self) -> None:
        """Weight has a human-readable label."""
        state = _chase_state(phase=ChasePhase.ESCALATION)
        weight = chase_scene_weight(state)
        assert isinstance(weight.label, str)
        assert len(weight.label) > 0

    def test_has_source(self) -> None:
        """Weight identifies its source as 'chase'."""
        state = _chase_state()
        weight = chase_scene_weight(state)
        assert weight.source == "chase"

    def test_is_pydantic_model(self) -> None:
        """ChaseSceneWeight is a Pydantic BaseModel."""
        from pydantic import BaseModel

        assert issubclass(ChaseSceneWeight, BaseModel)


# ===================================================================
# AC-1: chase_scene_weight — During Chase
# ===================================================================


class TestChaseSceneWeightDuringChase:
    """chase_scene_weight returns weight based on active chase state."""

    def test_active_chase_is_heavy(self) -> None:
        """An active chase always registers as heavy (>= 0.7)."""
        state = _chase_state(phase=ChasePhase.ESCALATION)
        weight = chase_scene_weight(state)
        assert weight.value >= 0.7

    def test_climax_is_heaviest(self) -> None:
        """Chase at CLIMAX phase is the heaviest weight."""
        escalation = chase_scene_weight(_chase_state(phase=ChasePhase.ESCALATION))
        climax = chase_scene_weight(_chase_state(phase=ChasePhase.CLIMAX))
        assert climax.value >= escalation.value

    def test_setup_is_lighter_than_escalation(self) -> None:
        """Chase at SETUP is lighter than ESCALATION."""
        setup = chase_scene_weight(_chase_state(phase=ChasePhase.SETUP))
        escalation = chase_scene_weight(_chase_state(phase=ChasePhase.ESCALATION))
        assert setup.value <= escalation.value

    def test_opening_is_mid_weight(self) -> None:
        """Chase at OPENING is moderate weight."""
        weight = chase_scene_weight(_chase_state(phase=ChasePhase.OPENING))
        assert 0.5 <= weight.value <= 0.9

    def test_resolution_is_still_heavy(self) -> None:
        """Chase at RESOLUTION is still heavy — the tension hasn't drained yet."""
        weight = chase_scene_weight(
            _chase_state(phase=ChasePhase.RESOLUTION, outcome=ChaseOutcome.ESCAPE)
        )
        assert weight.value >= 0.6

    def test_not_in_chase_returns_zero(self) -> None:
        """When not in chase, weight is 0.0."""
        state = ChaseState(in_chase=False)
        weight = chase_scene_weight(state)
        assert weight.value == 0.0

    def test_drama_weight_influences_scene_weight(self) -> None:
        """Higher drama_weight pushes scene weight higher."""
        low_drama = chase_scene_weight(
            _chase_state(drama_weight=0.2, phase=ChasePhase.ESCALATION)
        )
        high_drama = chase_scene_weight(
            _chase_state(drama_weight=0.9, phase=ChasePhase.ESCALATION)
        )
        assert high_drama.value >= low_drama.value


# ===================================================================
# AC-2: Chase Aftermath Weight
# ===================================================================


class TestChaseAftermathWeight:
    """chase_aftermath_weight marks the post-chase scene as heavy."""

    def test_returns_chase_scene_weight(self) -> None:
        """Returns a ChaseSceneWeight."""
        state = _chase_state(
            outcome=ChaseOutcome.ESCAPE,
            phase=ChasePhase.RESOLUTION,
        )
        weight = chase_aftermath_weight(state)
        assert isinstance(weight, ChaseSceneWeight)

    def test_aftermath_is_always_heavy(self) -> None:
        """Chase aftermath is always heavy (>= 0.7) regardless of outcome."""
        for outcome in ChaseOutcome:
            state = _chase_state(outcome=outcome, phase=ChasePhase.RESOLUTION)
            weight = chase_aftermath_weight(state)
            assert weight.value >= 0.7, (
                f"Aftermath for {outcome.value} should be heavy, got {weight.value}"
            )

    def test_crashed_aftermath_is_heaviest(self) -> None:
        """Crash aftermath is heavier than escape aftermath."""
        escape = chase_aftermath_weight(
            _chase_state(outcome=ChaseOutcome.ESCAPE, phase=ChasePhase.RESOLUTION)
        )
        crashed = chase_aftermath_weight(
            _chase_state(outcome=ChaseOutcome.CRASHED, phase=ChasePhase.RESOLUTION)
        )
        assert crashed.value >= escape.value

    def test_longer_chase_heavier_aftermath(self) -> None:
        """Longer chases (more beats) produce heavier aftermath."""
        short = chase_aftermath_weight(
            _chase_state(
                outcome=ChaseOutcome.ESCAPE, phase=ChasePhase.RESOLUTION,
                beat_number=2,
            )
        )
        long = chase_aftermath_weight(
            _chase_state(
                outcome=ChaseOutcome.ESCAPE, phase=ChasePhase.RESOLUTION,
                beat_number=7,
            )
        )
        assert long.value >= short.value

    def test_aftermath_source_is_chase_aftermath(self) -> None:
        """Aftermath weight source is 'chase_aftermath'."""
        state = _chase_state(outcome=ChaseOutcome.ESCAPE, phase=ChasePhase.RESOLUTION)
        weight = chase_aftermath_weight(state)
        assert weight.source == "chase_aftermath"


# ===================================================================
# AC-4: Suppression of High-Intensity Scheduling
# ===================================================================


class TestShouldSuppressHighIntensity:
    """should_suppress_high_intensity prevents back-to-back heavy scenes."""

    def test_returns_bool(self) -> None:
        """Returns a boolean."""
        history = ChaseWeightHistory()
        result = should_suppress_high_intensity(history, current_beat=5)
        assert isinstance(result, bool)

    def test_suppresses_immediately_after_chase(self) -> None:
        """Should suppress high-intensity immediately after a chase."""
        history = ChaseWeightHistory()
        record_chase_weight(history, beat_number=3, weight_value=0.9)
        assert should_suppress_high_intensity(history, current_beat=4) is True

    def test_suppresses_for_cooldown_period(self) -> None:
        """Suppression lasts for a cooldown period after chase."""
        history = ChaseWeightHistory()
        record_chase_weight(history, beat_number=3, weight_value=0.9)
        # 1 beat after chase should still suppress
        assert should_suppress_high_intensity(history, current_beat=4) is True
        # 2 beats after should still suppress
        assert should_suppress_high_intensity(history, current_beat=5) is True

    def test_allows_after_cooldown(self) -> None:
        """High-intensity is allowed after sufficient cooldown."""
        history = ChaseWeightHistory()
        record_chase_weight(history, beat_number=3, weight_value=0.9)
        # After enough beats, suppression lifts
        assert should_suppress_high_intensity(history, current_beat=10) is False

    def test_no_history_no_suppression(self) -> None:
        """No chase history means no suppression."""
        history = ChaseWeightHistory()
        assert should_suppress_high_intensity(history, current_beat=1) is False

    def test_light_chase_shorter_cooldown(self) -> None:
        """A short/light chase has shorter cooldown than a heavy one."""
        light_history = ChaseWeightHistory()
        record_chase_weight(light_history, beat_number=3, weight_value=0.6)

        heavy_history = ChaseWeightHistory()
        record_chase_weight(heavy_history, beat_number=3, weight_value=1.0)

        # At the same beat distance, heavy might still suppress while light doesn't
        mid_beat = 6
        light_suppressed = should_suppress_high_intensity(light_history, current_beat=mid_beat)
        heavy_suppressed = should_suppress_high_intensity(heavy_history, current_beat=mid_beat)
        # Heavy should suppress for at least as long as light
        if not light_suppressed:
            # If light doesn't suppress, that's fine
            pass
        if light_suppressed:
            assert heavy_suppressed, "Heavy chase should suppress at least as long as light"


# ===================================================================
# AC-1: Chase Weight History
# ===================================================================


class TestChaseWeightHistory:
    """ChaseWeightHistory tracks chase weights across the session."""

    def test_starts_empty(self) -> None:
        """New history has no entries."""
        history = ChaseWeightHistory()
        assert len(history.entries) == 0

    def test_record_adds_entry(self) -> None:
        """record_chase_weight adds an entry."""
        history = ChaseWeightHistory()
        record_chase_weight(history, beat_number=3, weight_value=0.8)
        assert len(history.entries) == 1

    def test_multiple_records(self) -> None:
        """Multiple chases are tracked."""
        history = ChaseWeightHistory()
        record_chase_weight(history, beat_number=3, weight_value=0.8)
        record_chase_weight(history, beat_number=10, weight_value=0.9)
        assert len(history.entries) == 2

    def test_beats_since_last_chase(self) -> None:
        """beats_since_last_chase returns distance from last chase."""
        history = ChaseWeightHistory()
        record_chase_weight(history, beat_number=3, weight_value=0.8)
        assert beats_since_last_chase(history, current_beat=7) == 4

    def test_beats_since_no_chase_returns_none(self) -> None:
        """beats_since_last_chase returns None when no chases recorded."""
        history = ChaseWeightHistory()
        result = beats_since_last_chase(history, current_beat=5)
        assert result is None

    def test_is_pydantic_model(self) -> None:
        """ChaseWeightHistory is a Pydantic BaseModel."""
        from pydantic import BaseModel

        assert issubclass(ChaseWeightHistory, BaseModel)


# ===================================================================
# AC-5: Pacing Signal for Multi-Beat Chases
# ===================================================================


class TestChasePacingSignal:
    """chase_pacing_signal provides pacing data during active chase."""

    def test_returns_dict(self) -> None:
        """Pacing signal is a dict with weight and phase info."""
        state = _chase_state(phase=ChasePhase.ESCALATION)
        signal = chase_pacing_signal(state)
        assert isinstance(signal, dict)

    def test_has_weight_key(self) -> None:
        """Signal includes a 'weight' key."""
        state = _chase_state(phase=ChasePhase.ESCALATION)
        signal = chase_pacing_signal(state)
        assert "weight" in signal

    def test_has_phase_key(self) -> None:
        """Signal includes a 'phase' key."""
        state = _chase_state(phase=ChasePhase.ESCALATION)
        signal = chase_pacing_signal(state)
        assert "phase" in signal

    def test_has_beat_number(self) -> None:
        """Signal includes beat number."""
        state = _chase_state(beat_number=3)
        signal = chase_pacing_signal(state)
        assert "beat_number" in signal
        assert signal["beat_number"] == 3

    def test_has_suppress_flag(self) -> None:
        """Signal indicates whether to suppress other high-intensity systems."""
        state = _chase_state(phase=ChasePhase.CLIMAX)
        signal = chase_pacing_signal(state)
        assert "suppress_other_intensity" in signal

    def test_climax_suppresses_other_intensity(self) -> None:
        """During CLIMAX, other high-intensity systems should be suppressed."""
        state = _chase_state(phase=ChasePhase.CLIMAX)
        signal = chase_pacing_signal(state)
        assert signal["suppress_other_intensity"] is True

    def test_not_in_chase_returns_minimal(self) -> None:
        """When not in chase, signal is minimal."""
        state = ChaseState(in_chase=False)
        signal = chase_pacing_signal(state)
        assert signal["weight"] == 0.0


# ===================================================================
# AC-3: Format Pacing Context
# ===================================================================


class TestFormatPacingContext:
    """format_pacing_context builds narrator-injectable pacing block."""

    def test_returns_string(self) -> None:
        """Context is always a string."""
        state = _chase_state(phase=ChasePhase.ESCALATION)
        weight = chase_scene_weight(state)
        ctx = format_pacing_context(weight)
        assert isinstance(ctx, str)

    def test_has_boundary_markers(self) -> None:
        """Context is wrapped in START/END boundary markers."""
        state = _chase_state(phase=ChasePhase.ESCALATION)
        weight = chase_scene_weight(state)
        ctx = format_pacing_context(weight)
        assert "<!-- START: chase_pacing -->" in ctx
        assert "<!-- END: chase_pacing -->" in ctx

    def test_includes_weight_value(self) -> None:
        """Context includes the numeric weight."""
        state = _chase_state(phase=ChasePhase.ESCALATION)
        weight = chase_scene_weight(state)
        ctx = format_pacing_context(weight)
        assert str(round(weight.value, 2)) in ctx or "heavy" in ctx.lower()

    def test_includes_label(self) -> None:
        """Context includes the weight label."""
        state = _chase_state(phase=ChasePhase.ESCALATION)
        weight = chase_scene_weight(state)
        ctx = format_pacing_context(weight)
        assert weight.label.lower() in ctx.lower()

    def test_zero_weight_returns_empty(self) -> None:
        """Zero-weight pacing returns empty string — no context to add."""
        weight = ChaseSceneWeight(value=0.0, label="none", source="chase")
        ctx = format_pacing_context(weight)
        assert ctx == ""

    def test_aftermath_context_mentions_cooldown(self) -> None:
        """Aftermath pacing context mentions cooldown/quiet period."""
        state = _chase_state(
            outcome=ChaseOutcome.ESCAPE, phase=ChasePhase.RESOLUTION
        )
        weight = chase_aftermath_weight(state)
        ctx = format_pacing_context(weight)
        ctx_lower = ctx.lower()
        assert any(
            term in ctx_lower
            for term in [
                "cool", "quiet", "rest", "breath", "settle",
                "aftermath", "heavy", "recovery", "ease",
            ]
        )


# ===================================================================
# Integration
# ===================================================================


class TestPacingIntegration:
    """Integration: chase pacing works with the scene weight system."""

    def test_chase_weight_compatible_with_compute_scene_weight(self) -> None:
        """Chase weight value is compatible with compute_scene_weight scale."""
        from sidequest.game.transition import compute_scene_weight

        state = _chase_state(phase=ChasePhase.ESCALATION)
        chase_weight = chase_scene_weight(state)
        # Both use 0.0-1.0 scale
        assert 0.0 <= chase_weight.value <= 1.0
        # compute_scene_weight also returns 0.0-1.0
        scene_w = compute_scene_weight(None, chase_weight.value, False)
        assert 0.0 <= scene_w <= 1.0

    def test_chase_weight_dominates_scene_weight(self) -> None:
        """Active chase weight should dominate overall scene weight."""
        from sidequest.game.transition import compute_scene_weight

        state = _chase_state(phase=ChasePhase.CLIMAX)
        chase_weight = chase_scene_weight(state)
        # Using chase weight as tension signal
        scene_w = compute_scene_weight(None, chase_weight.value, False)
        assert scene_w >= 0.7

    def test_full_chase_lifecycle_pacing(self) -> None:
        """A full chase through all phases maintains coherent pacing."""
        weights = []
        for phase in [
            ChasePhase.SETUP, ChasePhase.OPENING,
            ChasePhase.ESCALATION, ChasePhase.CLIMAX,
            ChasePhase.RESOLUTION,
        ]:
            state = _chase_state(phase=phase)
            if phase == ChasePhase.RESOLUTION:
                state = _chase_state(phase=phase, outcome=ChaseOutcome.ESCAPE)
            w = chase_scene_weight(state)
            weights.append(w.value)

        # Should generally increase through escalation/climax
        assert weights[3] >= weights[0], "CLIMAX should be heavier than SETUP"


# ===================================================================
# Edge Cases
# ===================================================================


class TestEdgeCases:
    """Edge cases and defensive checks."""

    def test_chase_scene_weight_type_annotations(self) -> None:
        """chase_scene_weight has type annotations."""
        import inspect

        sig = inspect.signature(chase_scene_weight)
        assert sig.return_annotation is not inspect.Parameter.empty

    def test_chase_aftermath_weight_type_annotations(self) -> None:
        """chase_aftermath_weight has type annotations."""
        import inspect

        sig = inspect.signature(chase_aftermath_weight)
        assert sig.return_annotation is not inspect.Parameter.empty

    def test_format_pacing_context_type_annotations(self) -> None:
        """format_pacing_context has type annotations."""
        import inspect

        sig = inspect.signature(format_pacing_context)
        assert sig.return_annotation is not inspect.Parameter.empty

    def test_weight_value_clamped(self) -> None:
        """Weight value is always clamped to [0.0, 1.0]."""
        for phase in ChasePhase:
            state = _chase_state(phase=phase)
            if phase == ChasePhase.RESOLUTION:
                state = _chase_state(phase=phase, outcome=ChaseOutcome.ESCAPE)
            w = chase_scene_weight(state)
            assert 0.0 <= w.value <= 1.0

    def test_history_entries_are_ordered(self) -> None:
        """History entries are in chronological order."""
        history = ChaseWeightHistory()
        record_chase_weight(history, beat_number=3, weight_value=0.8)
        record_chase_weight(history, beat_number=7, weight_value=0.9)
        record_chase_weight(history, beat_number=12, weight_value=0.7)
        beats = [e["beat_number"] for e in history.entries]
        assert beats == sorted(beats)

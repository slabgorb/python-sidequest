"""Tests for chase cinematography — narrator rendering modes for chase beats (Story 59-2).

Verifies that ChaseState drives narrator rendering via:
- Phase-based camera/style instructions (ChaseRenderingMode)
- Chase-specific pacing hints (drama_weight + phase → sentence targets + style)
- Chase context formatting for narrator prompt injection
- Decision point rendering for player display

Builds on ChaseState/ChaseBeat/ChasePhase from sidequest.game.chase (Story 59-1).

Epic: sprint/epic-59.yaml
"""

from __future__ import annotations

import pytest

from sidequest.game.chase import (
    ChaseBeat,
    ChaseEvent,
    ChaseOutcome,
    ChasePhase,
    ChaseState,
    DecisionOption,
    DecisionPoint,
)
from sidequest.game.chase_cinematography import (
    ChaseRenderingMode,
    chase_pacing_hint,
    format_chase_context,
    format_decision_prompt,
    rendering_mode_for_phase,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _state(**kwargs) -> ChaseState:
    """Create a ChaseState with sensible active-chase defaults."""
    defaults = {
        "in_chase": True,
        "pursuer": "Sheriff",
        "quarry": "Bandit",
        "separation": 3,
        "phase": ChasePhase.OPENING,
        "beat_number": 1,
    }
    defaults.update(kwargs)
    return ChaseState(**defaults)


def _decision() -> DecisionPoint:
    """Create a standard 3-option decision point."""
    return DecisionPoint(
        prompt="The alley forks ahead!",
        options=[
            DecisionOption(label="Go left through the market", separation_delta=-1),
            DecisionOption(label="Go right over the rooftops", separation_delta=1),
            DecisionOption(label="Duck into the tavern", separation_delta=0, risk="high"),
        ],
    )


# ===================================================================
# Chase Rendering Mode
# ===================================================================


class TestChaseRenderingMode:
    """ChaseRenderingMode maps phase to camera angle, pace, and style."""

    def test_rendering_mode_has_camera(self) -> None:
        """Each rendering mode specifies a camera angle."""
        mode = rendering_mode_for_phase(ChasePhase.OPENING)
        assert isinstance(mode.camera, str)
        assert len(mode.camera) > 0

    def test_rendering_mode_has_pace(self) -> None:
        """Each rendering mode specifies a narrative pace."""
        mode = rendering_mode_for_phase(ChasePhase.ESCALATION)
        assert isinstance(mode.pace, str)
        assert len(mode.pace) > 0

    def test_rendering_mode_has_style(self) -> None:
        """Each rendering mode specifies a prose style instruction."""
        mode = rendering_mode_for_phase(ChasePhase.CLIMAX)
        assert isinstance(mode.style, str)
        assert len(mode.style) > 0

    def test_all_phases_have_modes(self) -> None:
        """Every ChasePhase maps to a rendering mode."""
        for phase in ChasePhase:
            mode = rendering_mode_for_phase(phase)
            assert isinstance(mode, ChaseRenderingMode)

    def test_opening_is_establishing(self) -> None:
        """OPENING phase uses wide/establishing shot, moderate pace."""
        mode = rendering_mode_for_phase(ChasePhase.OPENING)
        camera_lower = mode.camera.lower()
        assert "wide" in camera_lower or "establishing" in camera_lower

    def test_escalation_tightens_focus(self) -> None:
        """ESCALATION phase tightens camera, faster pace."""
        mode = rendering_mode_for_phase(ChasePhase.ESCALATION)
        camera_lower = mode.camera.lower()
        assert "tracking" in camera_lower or "medium" in camera_lower or "tight" in camera_lower

    def test_climax_is_close_up(self) -> None:
        """CLIMAX phase uses close-up or slow-motion, maximum intensity."""
        mode = rendering_mode_for_phase(ChasePhase.CLIMAX)
        camera_lower = mode.camera.lower()
        assert "close" in camera_lower or "slow" in camera_lower

    def test_resolution_pulls_back(self) -> None:
        """RESOLUTION phase pulls camera back, slower pace."""
        mode = rendering_mode_for_phase(ChasePhase.RESOLUTION)
        camera_lower = mode.camera.lower()
        assert "wide" in camera_lower or "pull" in camera_lower or "aerial" in camera_lower

    def test_setup_is_pre_chase(self) -> None:
        """SETUP phase has a pre-chase establishing mode."""
        mode = rendering_mode_for_phase(ChasePhase.SETUP)
        assert isinstance(mode, ChaseRenderingMode)


# ===================================================================
# Chase Pacing Hint
# ===================================================================


class TestChasePacingHint:
    """chase_pacing_hint maps drama_weight + phase to narrator instructions.

    Like drama_weight_to_pacing_hint but chase-specific: includes camera
    direction and phase-aware style, not just sentence count.
    """

    def test_returns_string(self) -> None:
        """Pacing hint is always a non-empty string."""
        hint = chase_pacing_hint(0.5, ChasePhase.ESCALATION)
        assert isinstance(hint, str)
        assert len(hint) > 0

    def test_low_drama_opening_is_brief(self) -> None:
        """Low drama in OPENING → brief, establishing narration."""
        hint = chase_pacing_hint(0.15, ChasePhase.OPENING)
        hint_lower = hint.lower()
        assert "1" in hint or "2" in hint or "brief" in hint_lower or "short" in hint_lower

    def test_high_drama_climax_is_cinematic(self) -> None:
        """High drama in CLIMAX → full cinematic treatment."""
        hint = chase_pacing_hint(0.90, ChasePhase.CLIMAX)
        hint_lower = hint.lower()
        assert "cinematic" in hint_lower or "4" in hint or "5" in hint or "6" in hint

    def test_mid_drama_escalation(self) -> None:
        """Mid drama in ESCALATION → rising tension narration."""
        hint = chase_pacing_hint(0.55, ChasePhase.ESCALATION)
        hint_lower = hint.lower()
        assert "tension" in hint_lower or "3" in hint or "4" in hint

    def test_includes_camera_direction(self) -> None:
        """Chase pacing hints include camera direction, unlike combat hints."""
        hint = chase_pacing_hint(0.70, ChasePhase.ESCALATION)
        hint_lower = hint.lower()
        # Should reference visual framing
        assert any(
            term in hint_lower
            for term in ["camera", "shot", "frame", "track", "close", "wide", "angle"]
        )

    def test_resolution_phase_is_denouement(self) -> None:
        """RESOLUTION phase produces aftermath/denouement pacing."""
        hint = chase_pacing_hint(0.30, ChasePhase.RESOLUTION)
        hint_lower = hint.lower()
        assert any(
            term in hint_lower
            for term in ["aftermath", "settle", "breath", "slow", "pull", "denouement"]
        )

    def test_none_drama_weight_returns_default(self) -> None:
        """None drama_weight returns a sensible default hint."""
        hint = chase_pacing_hint(None, ChasePhase.OPENING)
        assert isinstance(hint, str)
        assert len(hint) > 0

    def test_different_phases_produce_different_hints(self) -> None:
        """Same drama_weight in different phases produces different hints."""
        dw = 0.50
        hint_opening = chase_pacing_hint(dw, ChasePhase.OPENING)
        hint_climax = chase_pacing_hint(dw, ChasePhase.CLIMAX)
        assert hint_opening != hint_climax

    def test_different_drama_weights_produce_different_hints(self) -> None:
        """Different drama_weights in the same phase produce different hints."""
        phase = ChasePhase.ESCALATION
        hint_low = chase_pacing_hint(0.10, phase)
        hint_high = chase_pacing_hint(0.90, phase)
        assert hint_low != hint_high

    @pytest.mark.parametrize(
        "drama_weight",
        [0.0, 0.15, 0.30, 0.50, 0.70, 0.85, 1.0],
    )
    def test_all_drama_weight_values_produce_hints(self, drama_weight: float) -> None:
        """Every drama_weight value produces a valid hint for every phase."""
        for phase in ChasePhase:
            hint = chase_pacing_hint(drama_weight, phase)
            assert isinstance(hint, str)
            assert len(hint) > 0


# ===================================================================
# Format Chase Context
# ===================================================================


class TestFormatChaseContext:
    """format_chase_context builds a narrator-injectable context block.

    Like format_trope_context and format_topology_context, this produces
    a <!-- START/END --> bounded section for prompt composition.
    """

    def test_returns_empty_when_not_in_chase(self) -> None:
        """No context block when chase is inactive."""
        state = ChaseState()  # in_chase=False
        result = format_chase_context(state)
        assert result == ""

    def test_returns_non_empty_when_in_chase(self) -> None:
        """Active chase produces a non-empty context block."""
        state = _state()
        result = format_chase_context(state)
        assert len(result) > 0

    def test_has_boundary_markers(self) -> None:
        """Context block is wrapped in HTML comment boundaries."""
        state = _state()
        result = format_chase_context(state)
        assert "<!-- START: chase -->" in result
        assert "<!-- END: chase -->" in result

    def test_includes_pursuer_and_quarry(self) -> None:
        """Context includes who is chasing whom."""
        state = _state(pursuer="Wolf Pack", quarry="Merchant Caravan")
        result = format_chase_context(state)
        assert "Wolf Pack" in result
        assert "Merchant Caravan" in result

    def test_includes_separation(self) -> None:
        """Context includes the current gap distance."""
        state = _state(separation=7)
        result = format_chase_context(state)
        assert "7" in result

    def test_includes_phase(self) -> None:
        """Context includes the current chase phase."""
        state = _state(phase=ChasePhase.ESCALATION)
        result = format_chase_context(state)
        result_lower = result.lower()
        assert "escalation" in result_lower

    def test_includes_terrain_tags(self) -> None:
        """Context includes terrain tags when present."""
        state = _state(terrain_tags=["rooftops", "rain", "night"])
        result = format_chase_context(state)
        assert "rooftops" in result
        assert "rain" in result

    def test_omits_terrain_when_empty(self) -> None:
        """No terrain section when tags are empty."""
        state = _state(terrain_tags=[])
        result = format_chase_context(state)
        # Should still have chase context, just no terrain line
        assert "<!-- START: chase -->" in result

    def test_includes_rendering_mode(self) -> None:
        """Context includes camera/style instructions from the rendering mode."""
        state = _state(phase=ChasePhase.CLIMAX)
        result = format_chase_context(state)
        result_lower = result.lower()
        # Climax mode should reference close-up or slow-motion
        assert any(
            term in result_lower
            for term in ["camera", "close", "slow", "shot", "cinematic"]
        )

    def test_includes_pacing_hint(self) -> None:
        """Context includes pacing guidance based on drama_weight."""
        state = _state(drama_weight=0.80, phase=ChasePhase.CLIMAX)
        result = format_chase_context(state)
        result_lower = result.lower()
        # High drama climax should have cinematic pacing
        assert "pacing" in result_lower or "sentence" in result_lower

    def test_includes_drama_weight_when_set(self) -> None:
        """Context mentions the drama weight when present."""
        state = _state(drama_weight=0.65)
        result = format_chase_context(state)
        assert "0.65" in result or "65" in result or "drama" in result.lower()

    def test_includes_decision_when_active(self) -> None:
        """Context includes decision prompt when a decision is pending."""
        state = _state(active_decision=_decision())
        result = format_chase_context(state)
        assert "alley forks" in result.lower() or "decision" in result.lower()

    def test_includes_latest_beat(self) -> None:
        """Context includes the most recent beat's narrative context."""
        beat = ChaseBeat(
            at=0.5,
            event="near_catch",
            stakes="almost cornered",
            chase_events=[ChaseEvent.NEAR_CATCH],
        )
        state = _state(beats=[beat])
        result = format_chase_context(state)
        assert "near_catch" in result or "almost cornered" in result

    def test_includes_outcome_when_resolved(self) -> None:
        """Context includes outcome when chase has ended."""
        state = _state(
            in_chase=False,
            pursuer=None,
            quarry=None,
            separation=0,
            outcome=ChaseOutcome.CAUGHT,
            phase=ChasePhase.RESOLUTION,
        )
        # Not in chase but has outcome — should still format resolution context
        # Actually, format_chase_context returns "" when not in_chase
        # but resolution is a special case...
        # Let's test both: in_chase=True with outcome, and resolution phase
        state_resolving = ChaseState(
            in_chase=True,
            pursuer="Guard",
            quarry="Thief",
            separation=0,
            outcome=ChaseOutcome.CAUGHT,
            phase=ChasePhase.RESOLUTION,
        )
        result = format_chase_context(state_resolving)
        result_lower = result.lower()
        assert "caught" in result_lower or "resolution" in result_lower


# ===================================================================
# Format Decision Prompt
# ===================================================================


class TestFormatDecisionPrompt:
    """format_decision_prompt renders decision options for player display."""

    def test_returns_empty_when_no_decision(self) -> None:
        """No output when there's no active decision."""
        result = format_decision_prompt(None)
        assert result == ""

    def test_includes_prompt_text(self) -> None:
        """Output includes the narrative prompt."""
        dp = _decision()
        result = format_decision_prompt(dp)
        assert "alley forks" in result.lower()

    def test_includes_all_option_labels(self) -> None:
        """Output includes every option's label."""
        dp = _decision()
        result = format_decision_prompt(dp)
        assert "market" in result.lower()
        assert "rooftops" in result.lower()
        assert "tavern" in result.lower()

    def test_options_are_numbered(self) -> None:
        """Options are numbered for player selection."""
        dp = _decision()
        result = format_decision_prompt(dp)
        assert "1" in result
        assert "2" in result
        assert "3" in result

    def test_includes_risk_when_present(self) -> None:
        """High-risk options show their risk level."""
        dp = _decision()  # Third option has risk="high"
        result = format_decision_prompt(dp)
        result_lower = result.lower()
        assert "risk" in result_lower or "high" in result_lower

    def test_two_option_decision(self) -> None:
        """Minimum 2-option decision renders correctly."""
        dp = DecisionPoint(
            prompt="Jump or slide?",
            options=[
                DecisionOption(label="Jump over the cart", separation_delta=-1),
                DecisionOption(label="Slide under the cart", separation_delta=0),
            ],
        )
        result = format_decision_prompt(dp)
        assert "jump" in result.lower()
        assert "slide" in result.lower()

    def test_returns_string(self) -> None:
        """format_decision_prompt always returns a string."""
        dp = _decision()
        result = format_decision_prompt(dp)
        assert isinstance(result, str)


# ===================================================================
# Integration — Chase Context in Narrator Prompt
# ===================================================================


class TestChaseContextIntegration:
    """Chase context integrates with narrator prompt composition."""

    def test_chase_context_composable_with_narrator_prompt(self) -> None:
        """Chase context can be appended to the narrator system prompt."""
        from sidequest.agents.narrator import NARRATOR_SYSTEM_PROMPT

        state = _state(
            phase=ChasePhase.ESCALATION,
            drama_weight=0.65,
            terrain_tags=["rooftops"],
        )
        chase_section = format_chase_context(state)

        # Should be appendable to narrator prompt without breaking it
        full_prompt = f"{NARRATOR_SYSTEM_PROMPT}\n\n{chase_section}"
        assert "<!-- START: chase -->" in full_prompt
        assert "<!-- END: chase -->" in full_prompt
        assert "<system>" in full_prompt  # Narrator prompt intact

    def test_agency_rules_preserved(self) -> None:
        """Chase context doesn't override narrator agency rules."""
        from sidequest.agents.narrator import NARRATOR_SYSTEM_PROMPT

        state = _state(phase=ChasePhase.CLIMAX, drama_weight=0.90)
        chase_section = format_chase_context(state)
        full_prompt = f"{NARRATOR_SYSTEM_PROMPT}\n\n{chase_section}"

        # Agency rules must still be present
        assert "Agency Rules" in full_prompt
        assert "Never control the player character" in full_prompt

    def test_chase_context_changes_with_phase(self) -> None:
        """Different phases produce different context blocks."""
        state_opening = _state(phase=ChasePhase.OPENING, drama_weight=0.20)
        state_climax = _state(phase=ChasePhase.CLIMAX, drama_weight=0.90)

        ctx_opening = format_chase_context(state_opening)
        ctx_climax = format_chase_context(state_climax)

        assert ctx_opening != ctx_climax

    def test_multiple_beats_provide_escalation_context(self) -> None:
        """Multiple recorded beats give the narrator escalation context."""
        beats = [
            ChaseBeat(at=0.2, event="chase_begins", stakes="treasure at risk"),
            ChaseBeat(at=0.4, event="shortcut", stakes="gap narrows"),
            ChaseBeat(
                at=0.7,
                event="near_catch",
                stakes="almost cornered",
                chase_events=[ChaseEvent.NEAR_CATCH],
            ),
        ]
        state = _state(
            phase=ChasePhase.ESCALATION,
            beat_number=3,
            beats=beats,
            drama_weight=0.70,
        )
        result = format_chase_context(state)
        # Should reference the escalation arc
        assert len(result) > 50  # Substantial context


# ===================================================================
# Edge Cases
# ===================================================================


class TestEdgeCases:
    """Edge cases and Python lang-review rule enforcement."""

    def test_format_chase_context_return_type(self) -> None:
        """format_chase_context always returns a string."""
        assert isinstance(format_chase_context(ChaseState()), str)
        assert isinstance(format_chase_context(_state()), str)

    def test_chase_pacing_hint_return_type(self) -> None:
        """chase_pacing_hint always returns a string."""
        result = chase_pacing_hint(0.5, ChasePhase.OPENING)
        assert isinstance(result, str)

    def test_rendering_mode_fields_are_strings(self) -> None:
        """ChaseRenderingMode fields are all strings."""
        mode = rendering_mode_for_phase(ChasePhase.OPENING)
        assert isinstance(mode.camera, str)
        assert isinstance(mode.pace, str)
        assert isinstance(mode.style, str)

    def test_format_decision_prompt_with_none(self) -> None:
        """format_decision_prompt(None) returns empty string, not None."""
        result = format_decision_prompt(None)
        assert result == ""
        assert isinstance(result, str)

    def test_chase_context_special_characters_in_names(self) -> None:
        """Names with special characters don't break formatting."""
        state = _state(
            pursuer="O'Brien the Swift",
            quarry='The "Shadow" Thief',
        )
        result = format_chase_context(state)
        assert "O'Brien" in result
        assert "Shadow" in result

    def test_chase_context_with_zero_separation(self) -> None:
        """Zero separation (catch imminent) renders correctly."""
        state = _state(separation=0, phase=ChasePhase.CLIMAX, drama_weight=0.95)
        result = format_chase_context(state)
        assert len(result) > 0

    def test_chase_context_with_all_terrain_tags(self) -> None:
        """Multiple terrain tags all appear in context."""
        tags = ["rooftops", "rain", "night", "crowded_market", "narrow_alleys"]
        state = _state(terrain_tags=tags)
        result = format_chase_context(state)
        for tag in tags:
            assert tag in result

    import inspect

    def test_format_chase_context_annotations(self) -> None:
        """format_chase_context has proper type annotations."""
        import inspect as _inspect

        sig = _inspect.signature(format_chase_context)
        assert sig.return_annotation is not _inspect.Parameter.empty
        for name, param in sig.parameters.items():
            assert param.annotation is not _inspect.Parameter.empty, (
                f"Parameter '{name}' must have a type annotation"
            )

    def test_chase_pacing_hint_annotations(self) -> None:
        """chase_pacing_hint has proper type annotations."""
        import inspect as _inspect

        sig = _inspect.signature(chase_pacing_hint)
        assert sig.return_annotation is not _inspect.Parameter.empty
        for name, param in sig.parameters.items():
            assert param.annotation is not _inspect.Parameter.empty, (
                f"Parameter '{name}' must have a type annotation"
            )

"""Tests for chase terrain escalation — environment as rising threat (Story 59-14).

Terrain gets worse as a chase progresses. Roads narrow, weather worsens,
obstacles multiply. Environment is an antagonist that escalates independently
of the pursuers.

Builds on ChaseState/ChaseBeat from sidequest.game.chase (59-1),
chase_attrition (59-13), and chase_cinematography (59-2) patterns.

Epic: sprint/epic-59.yaml
"""

from __future__ import annotations

import pytest

from sidequest.game.chase import (
    ChasePhase,
    ChaseState,
    RigStats,
    RigType,
)
from sidequest.game.chase_terrain import (
    TerrainHazard,
    TerrainSeverity,
    TerrainThreat,
    escalate_terrain,
    format_terrain_context,
    terrain_decision_point,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _rig(**kwargs) -> RigStats:
    """Create a RigStats with sensible defaults."""
    defaults = {
        "rig_hp": 20,
        "max_rig_hp": 30,
        "speed": 3,
        "armor": 2,
        "maneuver": 3,
        "fuel": 10,
        "max_fuel": 12,
        "rig_type": RigType.WAR_RIG,
    }
    defaults.update(kwargs)
    return RigStats(**defaults)


def _state(**kwargs) -> ChaseState:
    """Create a ChaseState with sensible active-chase defaults."""
    defaults = {
        "in_chase": True,
        "pursuer": "War Party",
        "quarry": "Convoy",
        "separation": 4,
        "phase": ChasePhase.ESCALATION,
        "beat_number": 5,
        "rig": _rig(),
    }
    defaults.update(kwargs)
    return ChaseState(**defaults)


def _threat(**kwargs) -> TerrainThreat:
    """Create a TerrainThreat with sensible defaults."""
    defaults: dict = {
        "danger_level": 1,
        "active_hazards": [],
        "speed_modifier": 0,
        "maneuver_modifier": 0,
        "rig_damage_per_beat": 0,
        "description": "Open road, clear skies.",
    }
    defaults.update(kwargs)
    return TerrainThreat(**defaults)


# ===================================================================
# TerrainHazard enum
# ===================================================================


class TestTerrainHazard:
    """TerrainHazard categorizes environmental dangers."""

    def test_has_narrow_road(self) -> None:
        assert TerrainHazard.NARROW_ROAD.value == "narrow_road"

    def test_has_rockfall(self) -> None:
        assert TerrainHazard.ROCKFALL.value == "rockfall"

    def test_has_flooding(self) -> None:
        assert TerrainHazard.FLOODING.value == "flooding"

    def test_has_sandstorm(self) -> None:
        assert TerrainHazard.SANDSTORM.value == "sandstorm"

    def test_has_ice(self) -> None:
        assert TerrainHazard.ICE.value == "ice"

    def test_has_fire(self) -> None:
        assert TerrainHazard.FIRE.value == "fire"

    def test_has_debris(self) -> None:
        assert TerrainHazard.DEBRIS.value == "debris"

    def test_has_cliff_edge(self) -> None:
        assert TerrainHazard.CLIFF_EDGE.value == "cliff_edge"


# ===================================================================
# TerrainSeverity enum
# ===================================================================


class TestTerrainSeverity:
    """TerrainSeverity grades how dangerous the terrain is."""

    def test_has_mild(self) -> None:
        assert TerrainSeverity.MILD.value == "mild"

    def test_has_moderate(self) -> None:
        assert TerrainSeverity.MODERATE.value == "moderate"

    def test_has_severe(self) -> None:
        assert TerrainSeverity.SEVERE.value == "severe"

    def test_has_extreme(self) -> None:
        assert TerrainSeverity.EXTREME.value == "extreme"


# ===================================================================
# TerrainThreat model
# ===================================================================


class TestTerrainThreat:
    """TerrainThreat tracks current terrain danger level and hazards."""

    def test_has_required_fields(self) -> None:
        threat = _threat()
        assert threat.danger_level == 1
        assert threat.active_hazards == []
        assert threat.speed_modifier == 0
        assert threat.maneuver_modifier == 0
        assert threat.rig_damage_per_beat == 0
        assert threat.description == "Open road, clear skies."

    def test_danger_level_must_be_non_negative(self) -> None:
        with pytest.raises(ValueError):
            _threat(danger_level=-1)

    def test_danger_level_has_max(self) -> None:
        """Danger level caps at 5 (extreme terrain)."""
        with pytest.raises(ValueError):
            _threat(danger_level=6)

    def test_speed_modifier_is_non_positive(self) -> None:
        """Speed modifier should be <= 0 (terrain slows you down)."""
        with pytest.raises(ValueError):
            _threat(speed_modifier=1)

    def test_maneuver_modifier_is_non_positive(self) -> None:
        """Maneuver modifier should be <= 0 (terrain restricts movement)."""
        with pytest.raises(ValueError):
            _threat(maneuver_modifier=1)

    def test_rig_damage_per_beat_non_negative(self) -> None:
        with pytest.raises(ValueError):
            _threat(rig_damage_per_beat=-1)

    def test_description_must_not_be_blank(self) -> None:
        with pytest.raises(ValueError, match="blank"):
            _threat(description="  ")

    def test_accepts_active_hazards(self) -> None:
        threat = _threat(active_hazards=[TerrainHazard.ROCKFALL, TerrainHazard.NARROW_ROAD])
        assert len(threat.active_hazards) == 2
        assert TerrainHazard.ROCKFALL in threat.active_hazards

    def test_negative_modifiers_accepted(self) -> None:
        """Terrain can legitimately reduce speed and maneuverability."""
        threat = _threat(speed_modifier=-2, maneuver_modifier=-1)
        assert threat.speed_modifier == -2
        assert threat.maneuver_modifier == -1


# ===================================================================
# escalate_terrain — terrain gets worse each beat
# ===================================================================


class TestEscalateTerrain:
    """escalate_terrain produces progressively worse terrain each beat."""

    def test_returns_terrain_threat(self) -> None:
        threat = _threat()
        state = _state(beat_number=3)
        result = escalate_terrain(state.beat_number, threat, state.phase)
        assert isinstance(result, TerrainThreat)

    def test_early_beats_are_mild(self) -> None:
        """Beats 1-2 should keep terrain mild."""
        threat = _threat()
        result = escalate_terrain(1, threat, ChasePhase.OPENING)
        assert result.danger_level <= 1
        assert result.active_hazards == []

    def test_terrain_escalates_with_beat(self) -> None:
        """Higher beat numbers produce higher danger levels."""
        threat = _threat()
        result_early = escalate_terrain(2, threat, ChasePhase.OPENING)
        result_mid = escalate_terrain(5, threat, ChasePhase.ESCALATION)
        result_late = escalate_terrain(8, threat, ChasePhase.ESCALATION)
        assert result_late.danger_level > result_early.danger_level

    def test_hazards_accumulate_with_escalation(self) -> None:
        """More hazards appear as beats progress."""
        threat = _threat()
        result_early = escalate_terrain(2, threat, ChasePhase.OPENING)
        result_late = escalate_terrain(7, threat, ChasePhase.ESCALATION)
        assert len(result_late.active_hazards) > len(result_early.active_hazards)

    def test_climax_triggers_peak_danger(self) -> None:
        """CLIMAX phase should produce maximum terrain danger."""
        threat = _threat(danger_level=3)
        result = escalate_terrain(7, threat, ChasePhase.CLIMAX)
        assert result.danger_level >= 4

    def test_climax_adds_extra_hazards(self) -> None:
        """CLIMAX should introduce additional hazards beyond normal escalation."""
        threat = _threat()
        result_esc = escalate_terrain(7, threat, ChasePhase.ESCALATION)
        result_climax = escalate_terrain(7, threat, ChasePhase.CLIMAX)
        assert len(result_climax.active_hazards) >= len(result_esc.active_hazards)

    def test_resolution_calms_terrain(self) -> None:
        """RESOLUTION phase reduces terrain danger — the chase is winding down."""
        threat = _threat(
            danger_level=4,
            active_hazards=[TerrainHazard.ROCKFALL, TerrainHazard.SANDSTORM],
            speed_modifier=-2,
            maneuver_modifier=-1,
            rig_damage_per_beat=2,
            description="Treacherous terrain.",
        )
        result = escalate_terrain(9, threat, ChasePhase.RESOLUTION)
        assert result.danger_level < threat.danger_level

    def test_speed_modifier_worsens_with_danger(self) -> None:
        """Higher danger levels produce worse speed penalties."""
        threat = _threat()
        result_mild = escalate_terrain(2, threat, ChasePhase.OPENING)
        result_severe = escalate_terrain(7, threat, ChasePhase.ESCALATION)
        assert result_severe.speed_modifier <= result_mild.speed_modifier

    def test_maneuver_modifier_worsens_with_danger(self) -> None:
        """Higher danger levels produce worse maneuver penalties."""
        threat = _threat()
        result_mild = escalate_terrain(2, threat, ChasePhase.OPENING)
        result_severe = escalate_terrain(7, threat, ChasePhase.ESCALATION)
        assert result_severe.maneuver_modifier <= result_mild.maneuver_modifier

    def test_rig_damage_increases_with_danger(self) -> None:
        """Higher danger levels deal more rig damage per beat."""
        threat = _threat()
        result_mild = escalate_terrain(2, threat, ChasePhase.OPENING)
        result_severe = escalate_terrain(8, threat, ChasePhase.CLIMAX)
        assert result_severe.rig_damage_per_beat >= result_mild.rig_damage_per_beat

    def test_description_updates(self) -> None:
        """Escalation should update the terrain description."""
        threat = _threat()
        result = escalate_terrain(6, threat, ChasePhase.ESCALATION)
        assert result.description != threat.description
        assert len(result.description.strip()) > 0

    def test_does_not_mutate_input(self) -> None:
        """escalate_terrain returns a new TerrainThreat, doesn't modify the input."""
        threat = _threat()
        original_level = threat.danger_level
        _ = escalate_terrain(5, threat, ChasePhase.ESCALATION)
        assert threat.danger_level == original_level


# ===================================================================
# terrain_decision_point — forced choices from terrain danger
# ===================================================================


class TestTerrainDecisionPoint:
    """terrain_decision_point generates route choices when terrain is dangerous."""

    def test_no_decision_when_danger_low(self) -> None:
        """Low danger terrain doesn't force route decisions."""
        threat = _threat(danger_level=1)
        state = _state(beat_number=3)
        result = terrain_decision_point(threat, state)
        assert result is None

    def test_decision_when_danger_high(self) -> None:
        """High danger terrain forces a route decision."""
        threat = _threat(
            danger_level=4,
            active_hazards=[TerrainHazard.CLIFF_EDGE, TerrainHazard.ROCKFALL],
            description="The road crumbles at the edge of a cliff.",
        )
        state = _state(beat_number=6)
        result = terrain_decision_point(threat, state)
        assert result is not None
        assert len(result.options) >= 2

    def test_decision_prompt_references_terrain(self) -> None:
        """Decision prompt should describe the terrain danger."""
        threat = _threat(
            danger_level=4,
            active_hazards=[TerrainHazard.FLOODING],
            description="Flash flood across the road.",
        )
        state = _state(beat_number=6)
        result = terrain_decision_point(threat, state)
        assert result is not None
        prompt_lower = result.prompt.lower()
        assert any(
            term in prompt_lower
            for term in ["terrain", "road", "flood", "hazard", "path", "route"]
        )

    def test_options_have_separation_deltas(self) -> None:
        """Route choices affect the gap — risky shortcuts vs safe detours."""
        threat = _threat(
            danger_level=4,
            active_hazards=[TerrainHazard.NARROW_ROAD, TerrainHazard.DEBRIS],
            description="Narrow passage choked with wreckage.",
        )
        state = _state(beat_number=6)
        result = terrain_decision_point(threat, state)
        assert result is not None
        deltas = [opt.separation_delta for opt in result.options]
        # At least one option should have a non-zero separation effect
        assert any(d != 0 for d in deltas)

    def test_no_decision_during_resolution(self) -> None:
        """No forced terrain decisions during RESOLUTION."""
        threat = _threat(danger_level=5, active_hazards=[TerrainHazard.FIRE])
        state = _state(beat_number=9, phase=ChasePhase.RESOLUTION)
        result = terrain_decision_point(threat, state)
        assert result is None


# ===================================================================
# format_terrain_context — narrator-injectable block
# ===================================================================


class TestFormatTerrainContext:
    """format_terrain_context builds narrator prompt injection for terrain."""

    def test_returns_empty_when_terrain_calm(self) -> None:
        """No context needed when terrain is mild and uneventful."""
        threat = _threat(danger_level=0)
        result = format_terrain_context(threat)
        assert result == ""

    def test_returns_non_empty_when_danger_exists(self) -> None:
        """Dangerous terrain produces narrator context."""
        threat = _threat(
            danger_level=3,
            active_hazards=[TerrainHazard.SANDSTORM],
            description="Sand blinds the drivers.",
        )
        result = format_terrain_context(threat)
        assert len(result) > 0

    def test_has_boundary_markers(self) -> None:
        """Context block uses <!-- START/END: terrain --> markers."""
        threat = _threat(danger_level=2, active_hazards=[TerrainHazard.ICE])
        result = format_terrain_context(threat)
        assert "<!-- START: terrain -->" in result
        assert "<!-- END: terrain -->" in result

    def test_includes_hazard_names(self) -> None:
        """Context should mention active hazards."""
        threat = _threat(
            danger_level=3,
            active_hazards=[TerrainHazard.ROCKFALL, TerrainHazard.NARROW_ROAD],
            description="Rocks tumble onto a narrowing road.",
        )
        result = format_terrain_context(threat)
        result_lower = result.lower()
        assert "rockfall" in result_lower or "rock" in result_lower
        assert "narrow" in result_lower

    def test_includes_description(self) -> None:
        """Context should include the terrain description."""
        threat = _threat(
            danger_level=2,
            active_hazards=[TerrainHazard.FLOODING],
            description="Rising water covers the road ahead.",
        )
        result = format_terrain_context(threat)
        assert "rising water" in result.lower() or "water" in result.lower()

    def test_severity_language_escalates(self) -> None:
        """Higher danger produces more urgent narrator language."""
        mild = format_terrain_context(
            _threat(danger_level=1, active_hazards=[TerrainHazard.DEBRIS])
        )
        extreme = format_terrain_context(
            _threat(
                danger_level=5,
                active_hazards=[TerrainHazard.CLIFF_EDGE, TerrainHazard.FIRE, TerrainHazard.ROCKFALL],
                speed_modifier=-3,
                maneuver_modifier=-2,
                rig_damage_per_beat=3,
                description="The road collapses into a fiery chasm.",
            )
        )
        assert len(extreme) > len(mild)

    def test_returns_string(self) -> None:
        """Always returns a string."""
        assert isinstance(format_terrain_context(_threat()), str)
        assert isinstance(
            format_terrain_context(_threat(danger_level=3, active_hazards=[TerrainHazard.ICE])),
            str,
        )

    def test_includes_modifier_info(self) -> None:
        """Context communicates speed/maneuver penalties when present."""
        threat = _threat(
            danger_level=3,
            active_hazards=[TerrainHazard.ICE],
            speed_modifier=-2,
            maneuver_modifier=-1,
            description="Black ice covers the road.",
        )
        result = format_terrain_context(threat)
        result_lower = result.lower()
        assert "speed" in result_lower or "slow" in result_lower
        assert "maneuver" in result_lower or "handling" in result_lower or "control" in result_lower


# ===================================================================
# Integration — terrain hooks into chase state
# ===================================================================


class TestTerrainChaseIntegration:
    """Terrain integrates with the chase beat engine."""

    def test_terrain_can_live_on_chase_state(self) -> None:
        """ChaseState should accept an optional terrain field."""
        threat = _threat(danger_level=2, active_hazards=[TerrainHazard.DEBRIS])
        state = ChaseState(
            in_chase=True,
            pursuer="Raiders",
            quarry="Settlers",
            separation=3,
            phase=ChasePhase.ESCALATION,
            beat_number=4,
            terrain=threat,
        )
        assert state.terrain is not None
        assert state.terrain.danger_level == 2

    def test_chase_state_terrain_defaults_to_none(self) -> None:
        """Terrain is optional — defaults to None for backward compat."""
        state = ChaseState()
        assert state.terrain is None

    def test_format_terrain_context_composable_with_chase_context(self) -> None:
        """Terrain context can be appended alongside chase + attrition context."""
        from sidequest.game.chase_cinematography import format_chase_context

        threat = _threat(
            danger_level=3,
            active_hazards=[TerrainHazard.SANDSTORM],
            description="Visibility drops to nothing.",
        )
        state = _state()
        chase_ctx = format_chase_context(state)
        terrain_ctx = format_terrain_context(threat)

        combined = f"{chase_ctx}\n\n{terrain_ctx}"
        assert "<!-- START: chase -->" in combined
        assert "<!-- START: terrain -->" in combined

    def test_format_terrain_context_composable_with_attrition_context(self) -> None:
        """Terrain and attrition contexts are independently composable."""
        from sidequest.game.chase_attrition import AttritionTracker, format_attrition_context

        threat = _threat(
            danger_level=3,
            active_hazards=[TerrainHazard.ROCKFALL],
            description="Boulders crash down from above.",
        )
        tracker = AttritionTracker(crew_count=6, crew_injured=2, supplies=60)
        terrain_ctx = format_terrain_context(threat)
        attrition_ctx = format_attrition_context(tracker)

        combined = f"{terrain_ctx}\n\n{attrition_ctx}"
        assert "<!-- START: terrain -->" in combined
        assert "<!-- START: attrition -->" in combined

    def test_terrain_escalates_across_multiple_beats(self) -> None:
        """Simulating multiple beats produces increasingly dangerous terrain."""
        threat = _threat()
        phases = [
            (2, ChasePhase.OPENING),
            (4, ChasePhase.ESCALATION),
            (6, ChasePhase.ESCALATION),
            (8, ChasePhase.CLIMAX),
        ]
        danger_levels = []
        for beat_num, phase in phases:
            threat = escalate_terrain(beat_num, threat, phase)
            danger_levels.append(threat.danger_level)

        # Danger should generally increase across beats
        assert danger_levels[-1] > danger_levels[0]

    def test_resolution_after_climax_reduces_danger(self) -> None:
        """After climax peak, resolution terrain calms down."""
        threat = _threat()
        # Escalate to climax
        threat = escalate_terrain(7, threat, ChasePhase.CLIMAX)
        peak_danger = threat.danger_level
        # Then resolve
        threat = escalate_terrain(9, threat, ChasePhase.RESOLUTION)
        assert threat.danger_level < peak_danger

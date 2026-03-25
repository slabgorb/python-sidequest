"""Tests for chase attrition — progressive loss during extended chases (Story 59-13).

Verifies that extended chases produce escalating attrition: crew injuries,
vehicle damage, supply depletion. Attrition generates narrator cues and
can force player decision points (abandon cargo, leave wounded behind).

Builds on ChaseState/ChaseBeat from sidequest.game.chase (59-1),
RigStats/apply_rig_damage from sidequest.game.chase_rig (59-5),
and chase_cinematography patterns (59-2).

Epic: sprint/epic-59.yaml
"""

from __future__ import annotations

import pytest

from sidequest.game.chase import (
    ChaseBeat,
    ChaseEvent,
    ChasePhase,
    ChaseState,
    DecisionOption,
    DecisionPoint,
    RigStats,
    RigType,
)
from sidequest.game.chase_attrition import (
    AttritionEvent,
    AttritionSeverity,
    AttritionTracker,
    AttritionType,
    attrition_decision_point,
    attrition_for_beat,
    format_attrition_context,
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


def _tracker(**kwargs) -> AttritionTracker:
    """Create an AttritionTracker with sensible defaults."""
    defaults: dict = {
        "crew_count": 6,
        "crew_injured": 0,
        "crew_dead": 0,
        "supplies": 100,
        "events": [],
    }
    defaults.update(kwargs)
    return AttritionTracker(**defaults)


# ===================================================================
# AttritionType enum
# ===================================================================


class TestAttritionType:
    """AttritionType categorizes the kind of loss."""

    def test_has_crew_injury(self) -> None:
        assert AttritionType.CREW_INJURY.value == "crew_injury"

    def test_has_vehicle_damage(self) -> None:
        assert AttritionType.VEHICLE_DAMAGE.value == "vehicle_damage"

    def test_has_supply_loss(self) -> None:
        assert AttritionType.SUPPLY_LOSS.value == "supply_loss"

    def test_has_crew_death(self) -> None:
        assert AttritionType.CREW_DEATH.value == "crew_death"


# ===================================================================
# AttritionSeverity enum
# ===================================================================


class TestAttritionSeverity:
    """AttritionSeverity grades how bad an attrition event is."""

    def test_has_minor(self) -> None:
        assert AttritionSeverity.MINOR.value == "minor"

    def test_has_moderate(self) -> None:
        assert AttritionSeverity.MODERATE.value == "moderate"

    def test_has_severe(self) -> None:
        assert AttritionSeverity.SEVERE.value == "severe"

    def test_has_critical(self) -> None:
        assert AttritionSeverity.CRITICAL.value == "critical"


# ===================================================================
# AttritionEvent model
# ===================================================================


class TestAttritionEvent:
    """AttritionEvent records a single loss during the chase."""

    def test_has_required_fields(self) -> None:
        event = AttritionEvent(
            beat_number=3,
            attrition_type=AttritionType.CREW_INJURY,
            severity=AttritionSeverity.MINOR,
            description="A crew member is grazed by debris.",
        )
        assert event.beat_number == 3
        assert event.attrition_type == AttritionType.CREW_INJURY
        assert event.severity == AttritionSeverity.MINOR
        assert event.description == "A crew member is grazed by debris."

    def test_description_must_not_be_blank(self) -> None:
        with pytest.raises(ValueError, match="blank"):
            AttritionEvent(
                beat_number=1,
                attrition_type=AttritionType.SUPPLY_LOSS,
                severity=AttritionSeverity.MINOR,
                description="  ",
            )

    def test_beat_number_non_negative(self) -> None:
        with pytest.raises(ValueError):
            AttritionEvent(
                beat_number=-1,
                attrition_type=AttritionType.CREW_INJURY,
                severity=AttritionSeverity.MINOR,
                description="Something happened.",
            )


# ===================================================================
# AttritionTracker model
# ===================================================================


class TestAttritionTracker:
    """AttritionTracker holds cumulative loss state during a chase."""

    def test_initial_state_has_no_losses(self) -> None:
        tracker = _tracker()
        assert tracker.crew_injured == 0
        assert tracker.crew_dead == 0
        assert tracker.supplies == 100
        assert tracker.events == []

    def test_crew_count_positive(self) -> None:
        with pytest.raises(ValueError):
            AttritionTracker(crew_count=0, crew_injured=0, crew_dead=0, supplies=100, events=[])

    def test_injured_cannot_exceed_crew_count(self) -> None:
        with pytest.raises(ValueError):
            AttritionTracker(crew_count=4, crew_injured=5, crew_dead=0, supplies=100, events=[])

    def test_dead_plus_injured_cannot_exceed_crew_count(self) -> None:
        with pytest.raises(ValueError):
            AttritionTracker(crew_count=4, crew_injured=2, crew_dead=3, supplies=100, events=[])

    def test_supplies_non_negative(self) -> None:
        with pytest.raises(ValueError):
            AttritionTracker(crew_count=6, crew_injured=0, crew_dead=0, supplies=-10, events=[])

    def test_supplies_cannot_exceed_100(self) -> None:
        with pytest.raises(ValueError):
            AttritionTracker(crew_count=6, crew_injured=0, crew_dead=0, supplies=150, events=[])

    def test_total_losses_property(self) -> None:
        """total_losses = injured + dead."""
        tracker = _tracker(crew_injured=2, crew_dead=1)
        assert tracker.total_losses == 3

    def test_able_crew_property(self) -> None:
        """able_crew = crew_count - injured - dead."""
        tracker = _tracker(crew_count=6, crew_injured=2, crew_dead=1)
        assert tracker.able_crew == 3

    def test_attrition_ratio_property(self) -> None:
        """attrition_ratio = total_losses / crew_count."""
        tracker = _tracker(crew_count=6, crew_injured=2, crew_dead=1)
        assert tracker.attrition_ratio == pytest.approx(0.5)

    def test_attrition_ratio_zero_when_no_losses(self) -> None:
        tracker = _tracker()
        assert tracker.attrition_ratio == 0.0


# ===================================================================
# attrition_for_beat — generate attrition events per chase beat
# ===================================================================


class TestAttritionForBeat:
    """attrition_for_beat checks thresholds and produces loss events."""

    def test_no_attrition_on_early_beats(self) -> None:
        """First 2 beats should not produce attrition (chase is still fresh)."""
        tracker = _tracker()
        state = _state(beat_number=1)
        events = attrition_for_beat(tracker, state)
        assert events == []

    def test_no_attrition_on_beat_2(self) -> None:
        tracker = _tracker()
        state = _state(beat_number=2)
        events = attrition_for_beat(tracker, state)
        assert events == []

    def test_attrition_possible_from_beat_3(self) -> None:
        """Beat 3+ should start generating attrition events."""
        tracker = _tracker()
        state = _state(beat_number=3, phase=ChasePhase.ESCALATION)
        events = attrition_for_beat(tracker, state)
        assert len(events) >= 1

    def test_attrition_escalates_with_beat_number(self) -> None:
        """Higher beats produce more severe attrition."""
        tracker = _tracker()
        events_early = attrition_for_beat(tracker, _state(beat_number=3))
        events_late = attrition_for_beat(tracker, _state(beat_number=8))
        # Later beats should produce more or higher-severity events
        early_severity = sum(1 for e in events_early if e.severity != AttritionSeverity.MINOR)
        late_severity = sum(1 for e in events_late if e.severity != AttritionSeverity.MINOR)
        assert late_severity >= early_severity

    def test_climax_phase_increases_severity(self) -> None:
        """CLIMAX phase makes attrition worse."""
        tracker = _tracker()
        events = attrition_for_beat(tracker, _state(beat_number=5, phase=ChasePhase.CLIMAX))
        severities = [e.severity for e in events]
        # At least one event should be moderate or worse during climax
        assert any(s != AttritionSeverity.MINOR for s in severities)

    def test_returns_list_of_attrition_events(self) -> None:
        tracker = _tracker()
        events = attrition_for_beat(tracker, _state(beat_number=5))
        assert isinstance(events, list)
        for event in events:
            assert isinstance(event, AttritionEvent)

    def test_event_beat_number_matches_state(self) -> None:
        """Generated events should reference the correct beat number."""
        tracker = _tracker()
        events = attrition_for_beat(tracker, _state(beat_number=4))
        for event in events:
            assert event.beat_number == 4

    def test_events_have_descriptions(self) -> None:
        """Every event has a non-empty narrative description."""
        tracker = _tracker()
        events = attrition_for_beat(tracker, _state(beat_number=5))
        for event in events:
            assert len(event.description.strip()) > 0

    def test_damaged_rig_increases_attrition(self) -> None:
        """A badly damaged rig should produce more/worse attrition."""
        tracker = _tracker()
        healthy_rig = _rig(rig_hp=28, max_rig_hp=30)
        damaged_rig = _rig(rig_hp=5, max_rig_hp=30)
        events_healthy = attrition_for_beat(tracker, _state(beat_number=5, rig=healthy_rig))
        events_damaged = attrition_for_beat(tracker, _state(beat_number=5, rig=damaged_rig))
        assert len(events_damaged) >= len(events_healthy)

    def test_no_crew_injury_when_all_dead_or_injured(self) -> None:
        """Cannot injure crew if everyone is already down."""
        tracker = _tracker(crew_count=4, crew_injured=2, crew_dead=2)
        events = attrition_for_beat(tracker, _state(beat_number=6))
        crew_events = [e for e in events if e.attrition_type == AttritionType.CREW_INJURY]
        assert crew_events == []

    def test_no_supply_loss_when_supplies_at_zero(self) -> None:
        """Cannot lose supplies when already at zero."""
        tracker = _tracker(supplies=0)
        events = attrition_for_beat(tracker, _state(beat_number=6))
        supply_events = [e for e in events if e.attrition_type == AttritionType.SUPPLY_LOSS]
        assert supply_events == []

    def test_resolution_phase_produces_no_attrition(self) -> None:
        """RESOLUTION phase is aftermath — no new losses."""
        tracker = _tracker()
        events = attrition_for_beat(tracker, _state(beat_number=7, phase=ChasePhase.RESOLUTION))
        assert events == []


# ===================================================================
# attrition_decision_point — forced choices from attrition pressure
# ===================================================================


class TestAttritionDecisionPoint:
    """attrition_decision_point generates hard choices when losses mount."""

    def test_no_decision_when_losses_low(self) -> None:
        """No forced decision when attrition is minor."""
        tracker = _tracker(crew_injured=0, supplies=90)
        result = attrition_decision_point(tracker, _state(beat_number=4))
        assert result is None

    def test_decision_when_crew_heavily_injured(self) -> None:
        """Forces a decision when many crew are hurt."""
        tracker = _tracker(crew_count=6, crew_injured=3, crew_dead=1)
        result = attrition_decision_point(tracker, _state(beat_number=5))
        assert result is not None
        assert isinstance(result, DecisionPoint)

    def test_decision_when_supplies_critically_low(self) -> None:
        """Forces a decision when supplies are almost gone."""
        tracker = _tracker(supplies=10)
        result = attrition_decision_point(tracker, _state(beat_number=5))
        assert result is not None
        assert isinstance(result, DecisionPoint)

    def test_decision_has_at_least_two_options(self) -> None:
        """Attrition decisions always have at least 2 options."""
        tracker = _tracker(crew_count=6, crew_injured=4)
        result = attrition_decision_point(tracker, _state(beat_number=5))
        assert result is not None
        assert len(result.options) >= 2

    def test_decision_prompt_references_losses(self) -> None:
        """Decision prompt text should reference the losses driving it."""
        tracker = _tracker(crew_count=6, crew_injured=3, crew_dead=1)
        result = attrition_decision_point(tracker, _state(beat_number=5))
        assert result is not None
        prompt_lower = result.prompt.lower()
        assert any(
            term in prompt_lower
            for term in ["crew", "injured", "wounded", "hurt", "loss"]
        )

    def test_decision_options_have_trade_offs(self) -> None:
        """Options should represent meaningful trade-offs (not all positive)."""
        tracker = _tracker(crew_count=6, crew_injured=4)
        result = attrition_decision_point(tracker, _state(beat_number=6))
        assert result is not None
        # At least one option should have a risk annotation
        risks = [opt.risk for opt in result.options]
        assert any(r is not None for r in risks)

    def test_no_decision_during_resolution(self) -> None:
        """No forced decisions during RESOLUTION phase."""
        tracker = _tracker(crew_count=6, crew_injured=4, crew_dead=1)
        result = attrition_decision_point(
            tracker, _state(beat_number=7, phase=ChasePhase.RESOLUTION)
        )
        assert result is None


# ===================================================================
# format_attrition_context — narrator-injectable context block
# ===================================================================


class TestFormatAttritionContext:
    """format_attrition_context builds narrator prompt injection text."""

    def test_returns_empty_when_no_losses(self) -> None:
        """No context needed when there's no attrition."""
        tracker = _tracker()
        result = format_attrition_context(tracker)
        assert result == ""

    def test_returns_non_empty_when_losses_exist(self) -> None:
        """Losses produce narrator context."""
        tracker = _tracker(crew_injured=2, supplies=60)
        result = format_attrition_context(tracker)
        assert len(result) > 0

    def test_has_boundary_markers(self) -> None:
        """Context block uses <!-- START/END --> markers."""
        tracker = _tracker(crew_injured=1)
        result = format_attrition_context(tracker)
        assert "<!-- START: attrition -->" in result
        assert "<!-- END: attrition -->" in result

    def test_includes_crew_status(self) -> None:
        """Context includes crew injury/death count."""
        tracker = _tracker(crew_count=6, crew_injured=2, crew_dead=1)
        result = format_attrition_context(tracker)
        # Should communicate that crew is diminished
        assert "injured" in result.lower() or "wounded" in result.lower()

    def test_includes_supply_status(self) -> None:
        """Context includes supply level when depleted."""
        tracker = _tracker(supplies=25)
        result = format_attrition_context(tracker)
        assert "supplies" in result.lower() or "supply" in result.lower()

    def test_severity_language_escalates(self) -> None:
        """Higher losses produce more desperate narrator language."""
        mild = format_attrition_context(_tracker(crew_injured=1, supplies=80))
        severe = format_attrition_context(
            _tracker(crew_count=6, crew_injured=3, crew_dead=2, supplies=10)
        )
        # Severe context should be longer / more detailed
        assert len(severe) > len(mild)

    def test_includes_recent_events(self) -> None:
        """Context includes the most recent attrition events."""
        event = AttritionEvent(
            beat_number=4,
            attrition_type=AttritionType.CREW_INJURY,
            severity=AttritionSeverity.MODERATE,
            description="The navigator is thrown from the rig.",
        )
        tracker = _tracker(crew_injured=1, events=[event])
        result = format_attrition_context(tracker)
        assert "navigator" in result.lower() or "thrown" in result.lower()

    def test_returns_string(self) -> None:
        """Always returns a string."""
        assert isinstance(format_attrition_context(_tracker()), str)
        assert isinstance(format_attrition_context(_tracker(crew_injured=2)), str)

    def test_context_with_all_loss_types(self) -> None:
        """Context handles simultaneous crew, vehicle, and supply losses."""
        events = [
            AttritionEvent(
                beat_number=3,
                attrition_type=AttritionType.CREW_INJURY,
                severity=AttritionSeverity.MINOR,
                description="Bruised ribs from a hard turn.",
            ),
            AttritionEvent(
                beat_number=4,
                attrition_type=AttritionType.SUPPLY_LOSS,
                severity=AttritionSeverity.MODERATE,
                description="Cargo straps snap — crates tumble into the dust.",
            ),
            AttritionEvent(
                beat_number=5,
                attrition_type=AttritionType.VEHICLE_DAMAGE,
                severity=AttritionSeverity.SEVERE,
                description="The axle groans and buckles.",
            ),
        ]
        tracker = _tracker(crew_injured=1, supplies=40, events=events)
        result = format_attrition_context(tracker)
        # Should be substantial with all three loss types
        assert len(result) > 100


# ===================================================================
# Integration — attrition hooks into chase beat progression
# ===================================================================


class TestAttritionChaseIntegration:
    """Attrition integrates with the chase beat engine."""

    def test_tracker_can_live_on_chase_state(self) -> None:
        """ChaseState should accept an attrition tracker field.

        This tests that the ChaseState model has been extended with
        an optional attrition field.
        """
        tracker = _tracker(crew_injured=1)
        state = ChaseState(
            in_chase=True,
            pursuer="Raiders",
            quarry="Settlers",
            separation=3,
            phase=ChasePhase.ESCALATION,
            beat_number=4,
            attrition=tracker,
        )
        assert state.attrition is not None
        assert state.attrition.crew_injured == 1

    def test_chase_state_attrition_defaults_to_none(self) -> None:
        """Attrition is optional — defaults to None for backward compat."""
        state = ChaseState()
        assert state.attrition is None

    def test_format_attrition_context_composable_with_chase_context(self) -> None:
        """Attrition context can be appended alongside chase context."""
        from sidequest.game.chase_cinematography import format_chase_context

        tracker = _tracker(crew_injured=2, supplies=50)
        state = _state()
        chase_ctx = format_chase_context(state)
        attrition_ctx = format_attrition_context(tracker)

        # Both should be non-empty and composable
        combined = f"{chase_ctx}\n\n{attrition_ctx}"
        assert "<!-- START: chase -->" in combined
        assert "<!-- START: attrition -->" in combined

    def test_attrition_events_across_multiple_beats(self) -> None:
        """Simulating multiple beats accumulates attrition."""
        tracker = _tracker()
        total_events: list[AttritionEvent] = []

        for beat_num in range(3, 8):
            state = _state(beat_number=beat_num)
            events = attrition_for_beat(tracker, state)
            total_events.extend(events)

        # Over 5 beats of escalation, should have accumulated multiple events
        assert len(total_events) >= 3

    def test_attrition_context_changes_as_losses_mount(self) -> None:
        """Context output changes as the tracker accumulates losses."""
        tracker_early = _tracker(crew_injured=1, supplies=80)
        tracker_late = _tracker(crew_count=6, crew_injured=3, crew_dead=1, supplies=20)

        ctx_early = format_attrition_context(tracker_early)
        ctx_late = format_attrition_context(tracker_late)

        assert ctx_early != ctx_late
        assert len(ctx_late) > len(ctx_early)

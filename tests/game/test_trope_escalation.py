"""Tests for active trope system — passive tick, escalation beats, between-session advancement."""

import pytest

from sidequest.game.state import GameState, TropeState, TropeStatus
from sidequest.genre.models import (
    EscalationBeat,
    PassiveProgression,
    TropeCategory,
    TropeDefinition,
)


def _make_trope_def(
    trope_id: str = "test_trope",
    rate_per_turn: float = 0.05,
    rate_per_day: float = 0.1,
    escalation_thresholds: list[float] | None = None,
) -> TropeDefinition:
    """Create a TropeDefinition with passive progression and escalation beats."""
    beats = []
    for threshold in (escalation_thresholds or [0.25, 0.5, 0.75, 1.0]):
        beats.append(
            EscalationBeat(
                at=threshold,
                event=f"Event at {threshold:.0%}",
                stakes=f"Stakes at {threshold:.0%}",
            )
        )
    return TropeDefinition(
        id=trope_id,
        name="Test Trope",
        description="A test trope",
        category=TropeCategory.CONFLICT,
        escalation=beats,
        passive_progression=PassiveProgression(
            rate_per_turn=rate_per_turn,
            rate_per_day=rate_per_day,
            accelerators=["magic", "fire"],
            decelerators=["hide", "seal"],
            accelerator_bonus=0.1,
            decelerator_penalty=0.05,
        ),
    )


def _make_state_with_active_trope(
    trope_id: str = "test_trope",
    progression: float = 0.0,
) -> GameState:
    """Create a GameState with one active trope."""
    state = GameState()
    state.active_tropes.append(
        TropeState(
            trope_definition_id=trope_id,
            status=TropeStatus.ACTIVE,
            progression=progression,
        )
    )
    return state


class TestPassiveTick:
    """tick_passive_progression advances tropes by rate_per_turn."""

    def test_basic_advancement(self):
        td = _make_trope_def(rate_per_turn=0.05)
        state = _make_state_with_active_trope(progression=0.0)

        state.tick_passive_progression([td])

        ts = state.active_tropes[0]
        assert ts.progression == pytest.approx(0.05)

    def test_capped_at_one(self):
        td = _make_trope_def(rate_per_turn=0.05)
        state = _make_state_with_active_trope(progression=0.98)

        state.tick_passive_progression([td])

        ts = state.active_tropes[0]
        assert ts.progression == pytest.approx(1.0)

    def test_dormant_trope_not_advanced(self):
        td = _make_trope_def(rate_per_turn=0.05)
        state = GameState()
        state.active_tropes.append(
            TropeState(
                trope_definition_id="test_trope",
                status=TropeStatus.DORMANT,
                progression=0.0,
            )
        )

        state.tick_passive_progression([td])

        assert state.active_tropes[0].progression == 0.0

    def test_resolved_trope_not_advanced(self):
        td = _make_trope_def(rate_per_turn=0.05)
        state = GameState()
        state.active_tropes.append(
            TropeState(
                trope_definition_id="test_trope",
                status=TropeStatus.RESOLVED,
                progression=0.5,
            )
        )

        state.tick_passive_progression([td])

        assert state.active_tropes[0].progression == 0.5

    def test_no_passive_progression_config(self):
        td = TropeDefinition(
            id="no_passive",
            name="Static Trope",
            description="No passive",
            category=TropeCategory.CONFLICT,
        )
        state = _make_state_with_active_trope(trope_id="no_passive", progression=0.3)

        state.tick_passive_progression([td])

        assert state.active_tropes[0].progression == 0.3


class TestEscalationBeats:
    """check_escalation_beats fires when thresholds are crossed."""

    def test_beat_fires_when_crossed(self):
        td = _make_trope_def(escalation_thresholds=[0.25])
        state = _make_state_with_active_trope(progression=0.3)

        fired = state.check_escalation_beats([td])

        assert len(fired) == 1
        ts, beat = fired[0]
        assert beat.at == 0.25
        assert 0.25 in ts.fired_beats

    def test_beat_not_fired_twice(self):
        td = _make_trope_def(escalation_thresholds=[0.25])
        state = _make_state_with_active_trope(progression=0.3)

        state.check_escalation_beats([td])
        fired = state.check_escalation_beats([td])

        assert len(fired) == 0

    def test_multiple_beats_fire(self):
        td = _make_trope_def(escalation_thresholds=[0.1, 0.2, 0.3])
        state = _make_state_with_active_trope(progression=0.35)

        fired = state.check_escalation_beats([td])

        assert len(fired) == 3

    def test_tick_returns_fired_beats(self):
        td = _make_trope_def(rate_per_turn=0.1, escalation_thresholds=[0.25])
        state = _make_state_with_active_trope(progression=0.2)

        fired = state.tick_passive_progression([td])

        assert len(fired) == 1


class TestBetweenSessionAdvancement:
    """advance_between_sessions uses rate_per_day * elapsed_days."""

    def test_basic_daily_advancement(self):
        td = _make_trope_def(rate_per_day=0.1)
        state = _make_state_with_active_trope(progression=0.0)

        state.advance_between_sessions([td], elapsed_days=2.0)

        ts = state.active_tropes[0]
        assert ts.progression == pytest.approx(0.2)

    def test_fractional_days(self):
        td = _make_trope_def(rate_per_day=0.1)
        state = _make_state_with_active_trope(progression=0.0)

        state.advance_between_sessions([td], elapsed_days=0.5)

        ts = state.active_tropes[0]
        assert ts.progression == pytest.approx(0.05)

    def test_between_session_fires_beats(self):
        td = _make_trope_def(rate_per_day=0.1, escalation_thresholds=[0.25])
        state = _make_state_with_active_trope(progression=0.0)

        fired = state.advance_between_sessions([td], elapsed_days=3.0)

        assert len(fired) == 1

    def test_capped_at_one(self):
        td = _make_trope_def(rate_per_day=0.5)
        state = _make_state_with_active_trope(progression=0.8)

        state.advance_between_sessions([td], elapsed_days=5.0)

        assert state.active_tropes[0].progression == pytest.approx(1.0)


class TestFiredBeatsRoundTrip:
    """fired_beats persists through JSON serialization."""

    def test_fired_beats_serialized(self):
        state = _make_state_with_active_trope(progression=0.5)
        state.active_tropes[0].fired_beats = [0.25, 0.5]

        json_str = state.model_dump_json()
        restored = GameState.model_validate_json(json_str)

        assert restored.active_tropes[0].fired_beats == [0.25, 0.5]

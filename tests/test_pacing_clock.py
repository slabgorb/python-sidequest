"""Tests for pacing clock runtime — scene budget with act structure.

Story 56-5: Pacing clock — scene budget with act structure.

TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC-1: PacingClockRuntime wraps PacingClock config, tracks scene consumption
  AC-2: current_act returns correct act based on scenes consumed
  AC-3: scenes_remaining decrements as scenes are consumed
  AC-4: pressure_events() returns triggered events at current scene count
  AC-5: is_finale() true when in final act with low scenes
  AC-6: Act transitions happen automatically based on scene count thresholds
  AC-7: Edge cases — over-advance, zero budget, single act
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from sidequest.genre.models import (
    PacingAct,
    PacingClock,
    PacingEscalationBeat,
    PressureEvent,
)

# RED: this module does not exist yet
from sidequest.scenario.pacing import PacingClockRuntime

FIXTURES_DIR = Path(__file__).parent / "fixtures" / "genre_packs"
SCENARIO_DIR = FIXTURES_DIR / "test_pack" / "scenarios" / "test_scenario"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _load_fixture_pacing() -> PacingClock:
    """Load pacing clock config from test fixtures."""
    raw = yaml.safe_load(
        (SCENARIO_DIR / "scenario.yaml").read_text(encoding="utf-8")
    )
    return PacingClock.model_validate(raw["pacing"])


def _three_act_config(
    budget: int = 14,
    act_scenes: tuple[int, int, int] = (5, 6, 3),
) -> PacingClock:
    """Build a standard three-act PacingClock for testing."""
    return PacingClock(
        scene_budget=budget,
        acts=[
            PacingAct(
                id="act_1",
                name="Discovery",
                scenes=act_scenes[0],
                trope_range=(0.0, 0.3),
                narrator_tone="Atmospheric, establishing dread",
            ),
            PacingAct(
                id="act_2",
                name="Investigation",
                scenes=act_scenes[1],
                trope_range=(0.3, 0.7),
                narrator_tone="Tense, suspicious",
            ),
            PacingAct(
                id="act_3",
                name="Confrontation",
                scenes=act_scenes[2],
                trope_range=(0.7, 1.0),
                narrator_tone="Urgent, climactic",
            ),
        ],
        pressure_events=[
            PressureEvent(at_scene=4, event="A second body is discovered."),
            PressureEvent(at_scene=10, event="The lights go out."),
        ],
        escalation_beats=[
            PacingEscalationBeat(at=0.5, inject="Halfway through."),
            PacingEscalationBeat(at=0.8, inject="Time is running out."),
        ],
    )


# ---------------------------------------------------------------------------
# AC-1: PacingClockRuntime wraps PacingClock config
# ---------------------------------------------------------------------------


class TestRuntimeInterface:
    """PacingClockRuntime accepts a PacingClock and exposes runtime state."""

    def test_instantiation(self):
        """Runtime can be created with a PacingClock config."""
        config = _three_act_config()
        runtime = PacingClockRuntime(config=config)
        assert runtime is not None

    def test_instantiation_from_fixture(self):
        """Runtime works with fixture-loaded PacingClock."""
        config = _load_fixture_pacing()
        runtime = PacingClockRuntime(config=config)
        assert runtime is not None

    def test_initial_scenes_remaining_equals_budget(self):
        """At start, scenes_remaining equals the configured budget."""
        config = _three_act_config(budget=14)
        runtime = PacingClockRuntime(config=config)
        assert runtime.scenes_remaining == 14

    def test_initial_scenes_consumed_is_zero(self):
        """At start, no scenes have been consumed."""
        config = _three_act_config()
        runtime = PacingClockRuntime(config=config)
        assert runtime.scenes_consumed == 0


# ---------------------------------------------------------------------------
# AC-2: current_act returns correct act based on scenes consumed
# ---------------------------------------------------------------------------


class TestCurrentAct:
    """current_act tracks the active act based on scene consumption."""

    def test_starts_in_first_act(self):
        """At scene 0, current_act is the first act."""
        config = _three_act_config()
        runtime = PacingClockRuntime(config=config)
        assert runtime.current_act.id == "act_1"
        assert runtime.current_act.name == "Discovery"

    def test_stays_in_first_act_during_early_scenes(self):
        """After consuming scenes within act 1's budget, still in act 1."""
        config = _three_act_config(act_scenes=(5, 6, 3))
        runtime = PacingClockRuntime(config=config)
        for _ in range(4):
            runtime.advance_scene()
        assert runtime.current_act.id == "act_1"

    def test_transitions_to_second_act(self):
        """After consuming all of act 1's scenes, transitions to act 2."""
        config = _three_act_config(act_scenes=(5, 6, 3))
        runtime = PacingClockRuntime(config=config)
        for _ in range(5):
            runtime.advance_scene()
        assert runtime.current_act.id == "act_2"
        assert runtime.current_act.name == "Investigation"

    def test_transitions_to_third_act(self):
        """After consuming acts 1 and 2, transitions to act 3."""
        config = _three_act_config(act_scenes=(5, 6, 3))
        runtime = PacingClockRuntime(config=config)
        for _ in range(11):  # 5 + 6
            runtime.advance_scene()
        assert runtime.current_act.id == "act_3"
        assert runtime.current_act.name == "Confrontation"

    @pytest.mark.parametrize(
        "scenes_consumed,expected_act_id",
        [
            (0, "act_1"),
            (1, "act_1"),
            (4, "act_1"),
            (5, "act_2"),
            (6, "act_2"),
            (10, "act_2"),
            (11, "act_3"),
            (12, "act_3"),
            (13, "act_3"),
        ],
        ids=[
            "scene_0_act_1",
            "scene_1_act_1",
            "scene_4_act_1",
            "scene_5_act_2",
            "scene_6_act_2",
            "scene_10_act_2",
            "scene_11_act_3",
            "scene_12_act_3",
            "scene_13_act_3",
        ],
    )
    def test_act_transitions_parametrized(
        self, scenes_consumed: int, expected_act_id: str
    ):
        """Act transitions happen at the correct scene thresholds."""
        config = _three_act_config(act_scenes=(5, 6, 3))
        runtime = PacingClockRuntime(config=config)
        for _ in range(scenes_consumed):
            runtime.advance_scene()
        assert runtime.current_act.id == expected_act_id


# ---------------------------------------------------------------------------
# AC-3: scenes_remaining decrements as scenes are consumed
# ---------------------------------------------------------------------------


class TestScenesRemaining:
    """scenes_remaining tracks how many scenes are left in the budget."""

    def test_decrements_on_advance(self):
        """Each advance_scene() reduces scenes_remaining by 1."""
        config = _three_act_config(budget=14)
        runtime = PacingClockRuntime(config=config)
        runtime.advance_scene()
        assert runtime.scenes_remaining == 13

    def test_multiple_advances(self):
        """Multiple advances decrement correctly."""
        config = _three_act_config(budget=14)
        runtime = PacingClockRuntime(config=config)
        for _ in range(7):
            runtime.advance_scene()
        assert runtime.scenes_remaining == 7

    def test_reaches_zero(self):
        """Advancing through full budget reaches 0."""
        config = _three_act_config(budget=14)
        runtime = PacingClockRuntime(config=config)
        for _ in range(14):
            runtime.advance_scene()
        assert runtime.scenes_remaining == 0

    def test_scenes_consumed_increments(self):
        """scenes_consumed tracks the count of consumed scenes."""
        config = _three_act_config(budget=14)
        runtime = PacingClockRuntime(config=config)
        for i in range(1, 8):
            runtime.advance_scene()
            assert runtime.scenes_consumed == i


# ---------------------------------------------------------------------------
# AC-4: pressure_events() returns triggered events at current state
# ---------------------------------------------------------------------------


class TestPressureEvents:
    """pressure_events() returns events whose at_scene threshold is met."""

    def test_no_events_at_start(self):
        """No pressure events have fired at scene 0."""
        config = _three_act_config()
        runtime = PacingClockRuntime(config=config)
        assert runtime.pressure_events() == []

    def test_event_fires_at_threshold(self):
        """Pressure event fires when scenes_consumed reaches at_scene."""
        config = _three_act_config()
        runtime = PacingClockRuntime(config=config)
        for _ in range(4):
            runtime.advance_scene()
        events = runtime.pressure_events()
        assert len(events) == 1
        assert events[0].event == "A second body is discovered."

    def test_multiple_events_fire(self):
        """Multiple pressure events fire as thresholds are crossed."""
        config = _three_act_config()
        runtime = PacingClockRuntime(config=config)
        for _ in range(10):
            runtime.advance_scene()
        events = runtime.pressure_events()
        assert len(events) == 2

    def test_event_not_yet_triggered(self):
        """Events at future scenes are not yet returned."""
        config = _three_act_config()
        runtime = PacingClockRuntime(config=config)
        for _ in range(3):
            runtime.advance_scene()
        events = runtime.pressure_events()
        assert len(events) == 0

    def test_newly_triggered_events(self):
        """newly_triggered_events() returns only events that just fired."""
        config = _three_act_config()
        runtime = PacingClockRuntime(config=config)
        for _ in range(3):
            runtime.advance_scene()
        # Scene 4 should fire the first pressure event
        new = runtime.advance_scene()
        assert len(new) == 1
        assert new[0].event == "A second body is discovered."

    def test_advance_returns_empty_when_no_new_events(self):
        """advance_scene() returns empty list when no new events fire."""
        config = _three_act_config()
        runtime = PacingClockRuntime(config=config)
        new = runtime.advance_scene()  # scene 1 — no event
        assert new == []


# ---------------------------------------------------------------------------
# AC-5: is_finale() — true when in final act with low scenes
# ---------------------------------------------------------------------------


class TestIsFinale:
    """is_finale() indicates the scenario is approaching its climax."""

    def test_not_finale_at_start(self):
        """Not in finale at the beginning."""
        config = _three_act_config()
        runtime = PacingClockRuntime(config=config)
        assert runtime.is_finale() is False

    def test_not_finale_in_second_act(self):
        """Not in finale during the investigation act."""
        config = _three_act_config(act_scenes=(5, 6, 3))
        runtime = PacingClockRuntime(config=config)
        for _ in range(8):
            runtime.advance_scene()
        assert runtime.is_finale() is False

    def test_finale_in_last_act(self):
        """In finale when in the final act."""
        config = _three_act_config(act_scenes=(5, 6, 3))
        runtime = PacingClockRuntime(config=config)
        for _ in range(11):
            runtime.advance_scene()
        assert runtime.is_finale() is True

    def test_finale_at_last_scene(self):
        """Still in finale at the very last scene."""
        config = _three_act_config(act_scenes=(5, 6, 3))
        runtime = PacingClockRuntime(config=config)
        for _ in range(13):
            runtime.advance_scene()
        assert runtime.is_finale() is True


# ---------------------------------------------------------------------------
# AC-6: Narrator tone and trope range exposed for current act
# ---------------------------------------------------------------------------


class TestActMetadata:
    """Runtime exposes narrator_tone and trope_range for the current act."""

    def test_narrator_tone_act_1(self):
        """First act has atmospheric tone."""
        config = _three_act_config()
        runtime = PacingClockRuntime(config=config)
        assert runtime.current_act.narrator_tone == "Atmospheric, establishing dread"

    def test_narrator_tone_changes_with_act(self):
        """Tone changes when act transitions."""
        config = _three_act_config(act_scenes=(5, 6, 3))
        runtime = PacingClockRuntime(config=config)
        for _ in range(5):
            runtime.advance_scene()
        assert runtime.current_act.narrator_tone == "Tense, suspicious"

    def test_trope_range_act_1(self):
        """First act has trope_range (0.0, 0.3)."""
        config = _three_act_config()
        runtime = PacingClockRuntime(config=config)
        assert runtime.current_act.trope_range == (0.0, 0.3)

    def test_trope_range_act_3(self):
        """Final act has trope_range (0.7, 1.0)."""
        config = _three_act_config(act_scenes=(5, 6, 3))
        runtime = PacingClockRuntime(config=config)
        for _ in range(11):
            runtime.advance_scene()
        assert runtime.current_act.trope_range == (0.7, 1.0)


# ---------------------------------------------------------------------------
# AC-7: Escalation beats fire based on progression fraction
# ---------------------------------------------------------------------------


class TestEscalationBeats:
    """Escalation beats fire when progression fraction crosses thresholds."""

    def test_no_beats_at_start(self):
        """No escalation beats at scene 0."""
        config = _three_act_config()
        runtime = PacingClockRuntime(config=config)
        assert runtime.active_escalation_beats() == []

    def test_beat_fires_at_half(self):
        """0.5 beat fires when 50% of scenes consumed."""
        config = _three_act_config(budget=14)
        runtime = PacingClockRuntime(config=config)
        for _ in range(7):
            runtime.advance_scene()
        beats = runtime.active_escalation_beats()
        assert len(beats) == 1
        assert beats[0].inject == "Halfway through."

    def test_both_beats_fire(self):
        """Both beats fire at 80%+ progression."""
        config = _three_act_config(budget=10)
        runtime = PacingClockRuntime(config=config)
        for _ in range(8):
            runtime.advance_scene()
        beats = runtime.active_escalation_beats()
        assert len(beats) == 2

    def test_progression_fraction(self):
        """progression property returns fraction of scenes consumed."""
        config = _three_act_config(budget=14)
        runtime = PacingClockRuntime(config=config)
        assert runtime.progression == 0.0
        for _ in range(7):
            runtime.advance_scene()
        assert runtime.progression == pytest.approx(0.5)


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


class TestEdgeCases:
    """Edge cases and boundary conditions."""

    def test_advance_past_budget_raises(self):
        """Cannot advance past the scene budget."""
        config = _three_act_config(budget=3, act_scenes=(1, 1, 1))
        runtime = PacingClockRuntime(config=config)
        for _ in range(3):
            runtime.advance_scene()
        with pytest.raises(RuntimeError, match="budget exhausted"):
            runtime.advance_scene()

    def test_single_act_scenario(self):
        """Works with a single-act scenario."""
        config = PacingClock(
            scene_budget=5,
            acts=[
                PacingAct(
                    id="only_act",
                    name="Everything",
                    scenes=5,
                    trope_range=(0.0, 1.0),
                    narrator_tone="All-in-one",
                ),
            ],
        )
        runtime = PacingClockRuntime(config=config)
        assert runtime.current_act.id == "only_act"
        for _ in range(5):
            runtime.advance_scene()
        assert runtime.scenes_remaining == 0
        assert runtime.is_finale() is True

    def test_state_snapshot(self):
        """Runtime can produce a serializable state snapshot."""
        config = _three_act_config()
        runtime = PacingClockRuntime(config=config)
        for _ in range(5):
            runtime.advance_scene()
        snapshot = runtime.snapshot()
        assert snapshot["scenes_consumed"] == 5
        assert snapshot["scenes_remaining"] == 9
        assert snapshot["current_act"] == "act_2"
        assert snapshot["is_finale"] is False
        assert "progression" in snapshot

    def test_restore_from_snapshot(self):
        """Runtime can be restored from a snapshot for session persistence."""
        config = _three_act_config()
        runtime = PacingClockRuntime(config=config)
        for _ in range(7):
            runtime.advance_scene()
        snapshot = runtime.snapshot()

        restored = PacingClockRuntime(config=config, snapshot=snapshot)
        assert restored.scenes_consumed == 7
        assert restored.scenes_remaining == 7
        assert restored.current_act.id == runtime.current_act.id

    def test_different_budgets(self):
        """Works with minimum (12) and maximum (15) scene budgets."""
        for budget in (12, 15):
            config = PacingClock(
                scene_budget=budget,
                acts=[
                    PacingAct(
                        id="a1", name="A", scenes=budget // 3,
                        trope_range=(0.0, 0.3), narrator_tone="t1",
                    ),
                    PacingAct(
                        id="a2", name="B", scenes=budget // 3,
                        trope_range=(0.3, 0.7), narrator_tone="t2",
                    ),
                    PacingAct(
                        id="a3", name="C", scenes=budget - 2 * (budget // 3),
                        trope_range=(0.7, 1.0), narrator_tone="t3",
                    ),
                ],
            )
            runtime = PacingClockRuntime(config=config)
            assert runtime.scenes_remaining == budget

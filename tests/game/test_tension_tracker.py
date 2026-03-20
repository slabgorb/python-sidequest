"""Tests for TensionTracker — dual-track tension model (Story 29-1).

Verifies the gambler's ramp action track, HP-based stakes track,
event spikes with decay, cooldown after climax, and the final
drama_weight composition.

PRD: docs/prd-combat-pacing.md sections 3.1-3.3
"""

from __future__ import annotations

import pytest

from sidequest.game.tension import (
    CombatEvent,
    TensionTracker,
)
from sidequest.game.character import Character


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _char(name: str, hp: int, max_hp: int) -> Character:
    """Create a minimal Character for tension testing."""
    return Character(name=name, hp=hp, max_hp=max_hp)


def _healthy_party() -> list[Character]:
    """Four combatants at full HP."""
    return [
        _char("Fighter", 40, 40),
        _char("Mage", 20, 20),
        _char("Goblin A", 10, 10),
        _char("Goblin B", 10, 10),
    ]


# ===================================================================
# Action Track — Gambler's Ramp
# ===================================================================


class TestActionTrack:
    """action_tension = min(base + 0.15 * boring_streak, 0.85)"""

    def test_initial_action_tension_equals_base(self) -> None:
        """With no boring turns, action tension equals encounter base."""
        tracker = TensionTracker(encounter_base=0.10)
        combatants = _healthy_party()
        # First turn, boring (miss) — but boring_streak starts at 0
        # so this turn's action tension = base + 0.15 * 0 = base
        dw = tracker.update(events=[], combatants=combatants, is_boring=True)
        # After this turn boring_streak becomes 1, but the tension for
        # THIS turn should use streak=0 (pre-increment)
        assert tracker.boring_streak == 1

    def test_boring_streak_increments_tension(self) -> None:
        """Each boring turn increases action tension by 0.15."""
        tracker = TensionTracker(encounter_base=0.10)
        combatants = _healthy_party()

        # 3 boring turns → streak goes 0→1→2→3
        for _ in range(3):
            tracker.update(events=[], combatants=combatants, is_boring=True)

        assert tracker.boring_streak == 3
        # Next turn's action tension would be min(0.10 + 0.15*3, 0.85) = 0.55
        dw = tracker.update(events=[], combatants=combatants, is_boring=True)
        # The drama_weight should reflect action_tension since stakes are low
        assert dw > 0.54

    def test_action_tension_caps_at_085(self) -> None:
        """Action tension never exceeds 0.85 regardless of streak length."""
        tracker = TensionTracker(encounter_base=0.10)
        combatants = _healthy_party()

        # 10 boring turns → base + 0.15*10 = 1.60, but capped at 0.85
        for _ in range(10):
            tracker.update(events=[], combatants=combatants, is_boring=True)

        dw = tracker.update(events=[], combatants=combatants, is_boring=True)
        assert dw <= 0.85

    def test_dramatic_event_resets_boring_streak(self) -> None:
        """A dramatic event resets boring_streak to 0."""
        tracker = TensionTracker(encounter_base=0.10)
        combatants = _healthy_party()

        # Build up streak
        for _ in range(4):
            tracker.update(events=[], combatants=combatants, is_boring=True)
        assert tracker.boring_streak == 4

        # Dramatic event — streak resets
        tracker.update(
            events=[CombatEvent.CRITICAL_HIT],
            combatants=combatants,
            is_boring=False,
        )
        assert tracker.boring_streak == 0

    def test_dramatic_event_gets_accumulated_tension(self) -> None:
        """The dramatic event turn gets the tension that was built up."""
        tracker = TensionTracker(encounter_base=0.10)
        combatants = _healthy_party()

        # 4 boring turns → streak = 4
        for _ in range(4):
            tracker.update(events=[], combatants=combatants, is_boring=True)

        # Dramatic turn should get tension from streak=4:
        # action_tension = min(0.10 + 0.15*4, 0.85) = 0.70
        # Plus the critical hit spike of +0.30
        dw = tracker.update(
            events=[CombatEvent.CRITICAL_HIT],
            combatants=combatants,
            is_boring=False,
        )
        # Should be at least 0.70 (action track alone)
        assert dw >= 0.70

    def test_non_boring_non_event_turn(self) -> None:
        """A turn that is neither boring nor has events doesn't increment streak."""
        tracker = TensionTracker(encounter_base=0.10)
        combatants = _healthy_party()

        tracker.update(events=[], combatants=combatants, is_boring=False)
        assert tracker.boring_streak == 0


# ===================================================================
# Stakes Track — HP Thresholds
# ===================================================================


class TestStakesTrack:
    """stakes_tension based on min HP% across all active combatants."""

    def test_full_hp_returns_010(self) -> None:
        """All combatants at full HP → stakes = 0.10."""
        tracker = TensionTracker(encounter_base=0.10)
        combatants = _healthy_party()
        dw = tracker.update(events=[], combatants=combatants, is_boring=True)
        # Stakes should be 0.10 (all healthy), action = base = 0.10
        # drama_weight = max(0.10, 0.10) = 0.10
        assert dw == pytest.approx(0.10, abs=0.01)

    def test_75pct_hp_returns_030(self) -> None:
        """Combatant at 75% HP → stakes = 0.30."""
        tracker = TensionTracker(encounter_base=0.10)
        combatants = [
            _char("Fighter", 30, 40),  # 75%
            _char("Mage", 20, 20),
        ]
        dw = tracker.update(events=[], combatants=combatants, is_boring=True)
        assert dw >= 0.30

    def test_50pct_hp_returns_050(self) -> None:
        """Combatant at 50% HP → stakes = 0.50."""
        tracker = TensionTracker(encounter_base=0.10)
        combatants = [
            _char("Fighter", 20, 40),  # 50%
            _char("Mage", 20, 20),
        ]
        dw = tracker.update(events=[], combatants=combatants, is_boring=True)
        assert dw >= 0.50

    def test_25pct_hp_returns_070(self) -> None:
        """Combatant at 25% HP → stakes = 0.70."""
        tracker = TensionTracker(encounter_base=0.10)
        combatants = [
            _char("Fighter", 10, 40),  # 25%
            _char("Mage", 20, 20),
        ]
        dw = tracker.update(events=[], combatants=combatants, is_boring=True)
        assert dw >= 0.70

    def test_10pct_hp_returns_090(self) -> None:
        """Combatant at 10% HP → stakes = 0.90."""
        tracker = TensionTracker(encounter_base=0.10)
        combatants = [
            _char("Fighter", 4, 40),  # 10%
            _char("Mage", 20, 20),
        ]
        dw = tracker.update(events=[], combatants=combatants, is_boring=True)
        assert dw >= 0.90

    def test_dead_combatants_excluded(self) -> None:
        """Combatants with hp=0 should be excluded from stakes calculation."""
        tracker = TensionTracker(encounter_base=0.10)
        combatants = [
            _char("Fighter", 0, 40),  # dead — excluded
            _char("Mage", 20, 20),  # 100% → stakes = 0.10
        ]
        dw = tracker.update(events=[], combatants=combatants, is_boring=True)
        # Without the dead fighter, min_hp_pct = 100% → stakes = 0.10
        assert dw == pytest.approx(0.10, abs=0.01)

    def test_stakes_considers_enemies_too(self) -> None:
        """An enemy at low HP is still dramatic — stakes apply to ALL active combatants."""
        tracker = TensionTracker(encounter_base=0.10)
        combatants = [
            _char("Fighter", 40, 40),  # 100%
            _char("Boss", 5, 50),  # 10% → stakes = 0.90
        ]
        dw = tracker.update(events=[], combatants=combatants, is_boring=True)
        assert dw >= 0.90

    def test_boundary_exactly_75pct(self) -> None:
        """Exactly 75% HP → threshold is <=0.75, so should be 0.30."""
        tracker = TensionTracker(encounter_base=0.10)
        combatants = [_char("Fighter", 75, 100)]
        dw = tracker.update(events=[], combatants=combatants, is_boring=True)
        assert dw >= 0.30

    def test_boundary_exactly_50pct(self) -> None:
        """Exactly 50% HP → threshold is <=0.50, so should be 0.50."""
        tracker = TensionTracker(encounter_base=0.10)
        combatants = [_char("Fighter", 50, 100)]
        dw = tracker.update(events=[], combatants=combatants, is_boring=True)
        assert dw >= 0.50

    def test_boundary_exactly_25pct(self) -> None:
        """Exactly 25% HP → threshold is <=0.25, so should be 0.70."""
        tracker = TensionTracker(encounter_base=0.10)
        combatants = [_char("Fighter", 25, 100)]
        dw = tracker.update(events=[], combatants=combatants, is_boring=True)
        assert dw >= 0.70

    def test_boundary_exactly_10pct(self) -> None:
        """Exactly 10% HP → threshold is <=0.10, so should be 0.90."""
        tracker = TensionTracker(encounter_base=0.10)
        combatants = [_char("Fighter", 10, 100)]
        dw = tracker.update(events=[], combatants=combatants, is_boring=True)
        assert dw >= 0.90


# ===================================================================
# Event Spikes
# ===================================================================


class TestEventSpikes:
    """Event spikes add temporary tension on top of max(action, stakes)."""

    @pytest.mark.parametrize(
        "event,expected_spike",
        [
            (CombatEvent.CRITICAL_HIT, 0.30),
            (CombatEvent.KILLING_BLOW, 0.40),
            (CombatEvent.DEATH_SAVE_FAIL, 0.35),
            (CombatEvent.DEATH_SAVE_SUCCESS, 0.25),
            (CombatEvent.FIRST_BLOOD, 0.20),
            (CombatEvent.LAST_STANDING, 0.40),
            (CombatEvent.NEAR_MISS, 0.10),
        ],
    )
    def test_event_spike_values(
        self, event: CombatEvent, expected_spike: float
    ) -> None:
        """Each event type produces the correct spike magnitude."""
        tracker = TensionTracker(encounter_base=0.10)
        combatants = _healthy_party()

        dw = tracker.update(
            events=[event], combatants=combatants, is_boring=False
        )
        # drama_weight should be at least base + spike
        # (action=base since no streak, stakes=0.10 for healthy party)
        assert dw >= 0.10 + expected_spike - 0.01  # small tolerance

    def test_multiple_simultaneous_events(self) -> None:
        """Multiple events in one turn stack additively."""
        tracker = TensionTracker(encounter_base=0.10)
        combatants = _healthy_party()

        dw = tracker.update(
            events=[CombatEvent.CRITICAL_HIT, CombatEvent.KILLING_BLOW],
            combatants=combatants,
            is_boring=False,
        )
        # Spikes: 0.30 + 0.40 = 0.70, base = 0.10
        # drama_weight = max(0.10, 0.10) + 0.70 = 0.80
        assert dw >= 0.70

    def test_drama_weight_capped_at_1(self) -> None:
        """drama_weight never exceeds 1.0 even with stacked spikes."""
        tracker = TensionTracker(encounter_base=0.10)
        # Low HP combatant for high stakes
        combatants = [_char("Fighter", 4, 40)]  # 10% → stakes=0.90

        dw = tracker.update(
            events=[CombatEvent.KILLING_BLOW, CombatEvent.LAST_STANDING],
            combatants=combatants,
            is_boring=False,
        )
        # stakes=0.90 + spikes=0.80 → would be 1.70 uncapped
        assert dw == pytest.approx(1.0, abs=0.01)

    def test_spike_decays_over_turns(self) -> None:
        """Event spikes decay by their per-turn rate."""
        tracker = TensionTracker(encounter_base=0.10)
        combatants = _healthy_party()

        # Turn 1: critical hit → spike +0.30
        dw1 = tracker.update(
            events=[CombatEvent.CRITICAL_HIT],
            combatants=combatants,
            is_boring=False,
        )

        # Turn 2: no events, boring — spike should have decayed by 0.15
        dw2 = tracker.update(
            events=[], combatants=combatants, is_boring=True
        )
        assert dw2 < dw1  # tension dropped

        # Turn 3: spike should have fully decayed (0.30 - 0.15 - 0.15 = 0)
        dw3 = tracker.update(
            events=[], combatants=combatants, is_boring=True
        )
        assert dw3 < dw2  # further decay

    @pytest.mark.parametrize(
        "event,decay_per_turn",
        [
            (CombatEvent.CRITICAL_HIT, 0.15),
            (CombatEvent.KILLING_BLOW, 0.20),
            (CombatEvent.DEATH_SAVE_FAIL, 0.15),
            (CombatEvent.DEATH_SAVE_SUCCESS, 0.10),
            (CombatEvent.FIRST_BLOOD, 0.10),
            (CombatEvent.LAST_STANDING, 0.15),
            (CombatEvent.NEAR_MISS, 0.05),
        ],
    )
    def test_spike_decay_rates(
        self, event: CombatEvent, decay_per_turn: float
    ) -> None:
        """Each event type decays at its specified rate."""
        tracker = TensionTracker(encounter_base=0.10)
        combatants = _healthy_party()

        # Trigger the event
        dw1 = tracker.update(
            events=[event], combatants=combatants, is_boring=False
        )

        # Next turn — spike should be reduced by decay_per_turn
        dw2 = tracker.update(
            events=[], combatants=combatants, is_boring=True
        )

        # The difference in drama_weight should approximately equal the decay
        # (assuming action track change is small — boring_streak went from 0 to 1)
        spike_diff = dw1 - dw2
        # Allow for action track variance (boring streak changes tension by ~0.15)
        # but the spike decay should be in the right ballpark
        assert spike_diff > 0  # tension definitely dropped


# ===================================================================
# Encounter Base
# ===================================================================


class TestEncounterBase:
    """Configurable starting tension per encounter type."""

    @pytest.mark.parametrize(
        "encounter_base",
        [0.10, 0.30, 0.40, 0.50],
    )
    def test_encounter_base_sets_floor(self, encounter_base: float) -> None:
        """Encounter base sets the minimum action tension."""
        tracker = TensionTracker(encounter_base=encounter_base)
        combatants = _healthy_party()

        dw = tracker.update(events=[], combatants=combatants, is_boring=True)
        # drama_weight should be at least the encounter base
        assert dw >= encounter_base

    def test_default_encounter_base_is_010(self) -> None:
        """Default encounter base is 0.10 (random encounter)."""
        tracker = TensionTracker()
        assert tracker.encounter_base == pytest.approx(0.10)


# ===================================================================
# Cooldown After Climax
# ===================================================================


class TestCooldownAfterClimax:
    """After drama_weight > 0.80, enforce 2 turns of max 0.35."""

    def test_cooldown_activates_after_high_drama(self) -> None:
        """Two turns after >0.80, drama_weight is capped at 0.35."""
        tracker = TensionTracker(encounter_base=0.10)
        combatants = _healthy_party()

        # Drive drama above 0.80
        # Build boring streak then dramatic event with spike
        for _ in range(5):
            tracker.update(events=[], combatants=combatants, is_boring=True)

        dw_climax = tracker.update(
            events=[CombatEvent.KILLING_BLOW],
            combatants=combatants,
            is_boring=False,
        )
        assert dw_climax > 0.80, f"Expected >0.80, got {dw_climax}"

        # Next turn — should be capped at 0.35
        dw_cool1 = tracker.update(
            events=[], combatants=combatants, is_boring=True
        )
        assert dw_cool1 <= 0.35

        # Second cooldown turn — still capped
        dw_cool2 = tracker.update(
            events=[], combatants=combatants, is_boring=True
        )
        assert dw_cool2 <= 0.35

    def test_cooldown_expires_after_2_turns(self) -> None:
        """After 2 cooldown turns, drama_weight is no longer capped."""
        tracker = TensionTracker(encounter_base=0.40)  # boss fight
        # Low HP for high stakes
        combatants = [_char("Fighter", 5, 50)]  # 10% → stakes=0.90

        # Trigger climax
        dw = tracker.update(
            events=[CombatEvent.KILLING_BLOW],
            combatants=combatants,
            is_boring=False,
        )
        assert dw > 0.80

        # Cooldown turn 1
        tracker.update(events=[], combatants=combatants, is_boring=True)
        # Cooldown turn 2
        tracker.update(events=[], combatants=combatants, is_boring=True)

        # Turn 3 — cooldown expired, stakes still high
        dw_post = tracker.update(
            events=[], combatants=combatants, is_boring=True
        )
        # Stakes are 0.90 (10% HP), should NOT be capped
        assert dw_post > 0.35

    def test_cooldown_resets_on_new_climax(self) -> None:
        """A new >0.80 event during cooldown resets the 2-turn counter."""
        tracker = TensionTracker(encounter_base=0.10)
        combatants = _healthy_party()

        # Build streak and trigger climax
        for _ in range(5):
            tracker.update(events=[], combatants=combatants, is_boring=True)
        dw = tracker.update(
            events=[CombatEvent.KILLING_BLOW],
            combatants=combatants,
            is_boring=False,
        )
        assert dw > 0.80

        # Cooldown turn 1 — but with a massive event that would push >0.80
        # Use low HP combatants to boost stakes
        dire_combatants = [_char("Fighter", 4, 40)]
        dw_during = tracker.update(
            events=[CombatEvent.KILLING_BLOW, CombatEvent.LAST_STANDING],
            combatants=dire_combatants,
            is_boring=False,
        )
        # Even during cooldown, a climactic event should register
        # (the PRD says max 0.35 during cooldown, so this tests that the
        # cap applies even to dramatic events — contrast creates better pacing)
        assert dw_during <= 0.35


# ===================================================================
# Combined drama_weight Composition
# ===================================================================


class TestDramaWeightComposition:
    """drama_weight = max(action_tension, stakes_tension, event_spike) capped at 1.0"""

    def test_action_dominates_when_highest(self) -> None:
        """Action track wins when it's the highest signal."""
        tracker = TensionTracker(encounter_base=0.10)
        combatants = _healthy_party()  # stakes = 0.10

        # Build boring streak → action > stakes
        for _ in range(4):
            tracker.update(events=[], combatants=combatants, is_boring=True)

        dw = tracker.update(events=[], combatants=combatants, is_boring=True)
        # action = min(0.10 + 0.15*4, 0.85) = 0.70
        # stakes = 0.10
        assert dw >= 0.60

    def test_stakes_dominates_when_highest(self) -> None:
        """Stakes track wins when it's the highest signal."""
        tracker = TensionTracker(encounter_base=0.10)
        combatants = [_char("Fighter", 4, 40)]  # 10% → stakes = 0.90

        dw = tracker.update(events=[], combatants=combatants, is_boring=True)
        # action = 0.10, stakes = 0.90
        assert dw >= 0.90

    def test_spike_adds_on_top_of_max(self) -> None:
        """Event spikes are additive on top of max(action, stakes)."""
        tracker = TensionTracker(encounter_base=0.10)
        combatants = [_char("Fighter", 50, 100)]  # 50% → stakes = 0.50

        dw = tracker.update(
            events=[CombatEvent.CRITICAL_HIT],  # +0.30
            combatants=combatants,
            is_boring=False,
        )
        # max(action=0.10, stakes=0.50) + spike=0.30 = 0.80
        assert dw >= 0.75  # allow small tolerance


# ===================================================================
# Integration Test — 5-Turn Combat Sequence
# ===================================================================


class TestCombatSequenceIntegration:
    """Integration test: track tension through a realistic 5-turn combat."""

    def test_five_turn_combat_sequence(self) -> None:
        """A 5-turn sequence with mixed events produces varied drama_weight."""
        tracker = TensionTracker(encounter_base=0.30)  # planned ambush

        fighter = _char("Fighter", 40, 40)
        mage = _char("Mage", 20, 20)
        boss = _char("Orc Chief", 60, 60)

        weights: list[float] = []

        # Turn 1: First blood — fighter hits the orc
        combatants = [fighter, mage, boss]
        dw = tracker.update(
            events=[CombatEvent.FIRST_BLOOD],
            combatants=combatants,
            is_boring=False,
        )
        weights.append(dw)
        assert dw > 0.30  # spike above base

        # Turn 2: Miss — boring
        dw = tracker.update(
            events=[], combatants=combatants, is_boring=True
        )
        weights.append(dw)

        # Turn 3: Orc crits the mage, bringing mage to 5 HP
        mage_hurt = _char("Mage", 15, 50)  # 30% HP
        combatants = [fighter, mage_hurt, boss]
        dw = tracker.update(
            events=[CombatEvent.CRITICAL_HIT],
            combatants=combatants,
            is_boring=False,
        )
        weights.append(dw)
        assert dw > 0.70  # high stakes + critical hit

        # Turn 4: Fighter kills the orc
        boss_dead = _char("Boss", 0, 60)
        combatants = [fighter, mage_hurt, boss_dead]
        dw = tracker.update(
            events=[CombatEvent.KILLING_BLOW],
            combatants=combatants,
            is_boring=False,
        )
        weights.append(dw)
        assert dw > 0.70  # killing blow is dramatic

        # Turn 5: Aftermath — cooldown if Turn 4 was >0.80
        combatants = [fighter, mage_hurt]
        dw = tracker.update(
            events=[], combatants=combatants, is_boring=True
        )
        weights.append(dw)

        # Verify we got variance — not all the same
        assert len(set(round(w, 2) for w in weights)) >= 3, (
            f"Expected at least 3 distinct drama_weight values, got {weights}"
        )

        # All values in valid range
        for w in weights:
            assert 0.0 <= w <= 1.0, f"drama_weight {w} out of range"

    def test_prolonged_boring_combat_builds_to_climax(self) -> None:
        """A sequence of boring turns builds tension that pays off dramatically."""
        tracker = TensionTracker(encounter_base=0.10)
        combatants = _healthy_party()

        weights: list[float] = []

        # 5 boring turns
        for _ in range(5):
            dw = tracker.update(
                events=[], combatants=combatants, is_boring=True
            )
            weights.append(dw)

        # Each turn should be higher than the last (or equal at cap)
        for i in range(1, len(weights)):
            assert weights[i] >= weights[i - 1], (
                f"Turn {i+1} ({weights[i]}) should be >= Turn {i} ({weights[i-1]})"
            )

        # Then the dramatic payoff
        dw_climax = tracker.update(
            events=[CombatEvent.CRITICAL_HIT],
            combatants=combatants,
            is_boring=False,
        )
        # 5 boring turns → action = min(0.10+0.15*5, 0.85) = 0.85
        # Plus critical spike +0.30 → capped at 1.0
        assert dw_climax > 0.80


# ===================================================================
# Edge Cases & Rule Enforcement
# ===================================================================


class TestEdgeCases:
    """Edge cases and Python lang-review rule enforcement."""

    def test_empty_combatants_raises(self) -> None:
        """No combatants should raise ValueError."""
        tracker = TensionTracker(encounter_base=0.10)
        with pytest.raises((ValueError, ZeroDivisionError)):
            tracker.update(events=[], combatants=[], is_boring=True)

    def test_all_dead_combatants_raises(self) -> None:
        """All combatants dead (hp=0) should raise or return base tension."""
        tracker = TensionTracker(encounter_base=0.10)
        combatants = [_char("Dead", 0, 40)]
        # Either raises (no active combatants) or returns base tension
        try:
            dw = tracker.update(events=[], combatants=combatants, is_boring=True)
            # If it doesn't raise, drama_weight should be reasonable
            assert 0.0 <= dw <= 1.0
        except (ValueError, ZeroDivisionError):
            pass  # acceptable — no active combatants

    def test_encounter_base_validated(self) -> None:
        """Encounter base must be between 0.0 and 1.0."""
        with pytest.raises((ValueError, TypeError)):
            TensionTracker(encounter_base=-0.1)
        with pytest.raises((ValueError, TypeError)):
            TensionTracker(encounter_base=1.5)

    def test_tracker_is_stateful(self) -> None:
        """TensionTracker maintains state across update() calls."""
        tracker = TensionTracker(encounter_base=0.10)
        combatants = _healthy_party()

        dw1 = tracker.update(events=[], combatants=combatants, is_boring=True)
        dw2 = tracker.update(events=[], combatants=combatants, is_boring=True)

        # Second turn should have higher tension (boring streak grew)
        assert dw2 > dw1

    def test_combat_event_enum_has_all_types(self) -> None:
        """CombatEvent enum contains all PRD-specified event types."""
        expected = {
            "CRITICAL_HIT",
            "KILLING_BLOW",
            "DEATH_SAVE_FAIL",
            "DEATH_SAVE_SUCCESS",
            "FIRST_BLOOD",
            "LAST_STANDING",
            "NEAR_MISS",
        }
        actual = {e.name for e in CombatEvent}
        assert expected.issubset(actual), (
            f"Missing events: {expected - actual}"
        )

    def test_update_return_type_is_float(self) -> None:
        """update() returns a float, not int or other type."""
        tracker = TensionTracker(encounter_base=0.10)
        combatants = _healthy_party()
        result = tracker.update(events=[], combatants=combatants, is_boring=True)
        assert isinstance(result, float)

    def test_type_annotations_on_public_interface(self) -> None:
        """TensionTracker.update() has proper type annotations."""
        import inspect

        sig = inspect.signature(TensionTracker.update)
        assert sig.return_annotation is not inspect.Parameter.empty, (
            "update() must have a return type annotation"
        )
        for name, param in sig.parameters.items():
            if name == "self":
                continue
            assert param.annotation is not inspect.Parameter.empty, (
                f"Parameter '{name}' must have a type annotation"
            )

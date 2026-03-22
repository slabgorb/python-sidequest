"""Tests for wiring encounter_base_tension from genre packs into TensionTracker (Story 35-1).

These tests verify that TensionTracker can receive genre-pack-defined
encounter_base_tension weights and use them to set the starting tension
floor per encounter type, making combat pacing genre-aware.

AC:
1. Genre-specific base weights affect drama_weight output
2. Fallback to defaults when config is missing
3. drama_weight output contract unchanged (0.0-1.0)
"""

from __future__ import annotations

import pytest

from sidequest.game.tension import TensionTracker
from sidequest.game.character import Character
from sidequest.genre.models import RulesConfig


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


def _horror_tension() -> dict[str, float]:
    """Horror genre: high base tension across the board."""
    return {
        "random": 0.40,
        "ambush": 0.70,
        "boss": 0.80,
        "final": 0.90,
        "social": 0.30,
    }


def _comedy_tension() -> dict[str, float]:
    """Comedy genre: low base tension — fights are farcical."""
    return {
        "random": 0.05,
        "ambush": 0.10,
        "boss": 0.20,
        "final": 0.30,
        "social": 0.02,
    }


# ===================================================================
# AC1: Genre-specific base weights affect drama_weight output
# ===================================================================


class TestGenreSpecificBaseWeights:
    """TensionTracker constructed with encounter_base_tension dict
    should use genre-specific values, not hardcoded defaults."""

    def test_horror_ambush_starts_higher_than_default(self) -> None:
        """A horror genre ambush (0.70) starts much higher than the
        hardcoded default (0.10)."""
        tracker = TensionTracker(
            encounter_base_tension=_horror_tension(),
            encounter_type="ambush",
        )
        combatants = _healthy_party()
        dw = tracker.update(events=[], combatants=combatants, is_boring=True)
        # Horror ambush base is 0.70; healthy party stakes = 0.10
        # drama_weight = max(0.70, 0.10) = 0.70
        assert dw >= 0.70, f"Horror ambush should start at 0.70+, got {dw}"

    def test_comedy_random_starts_lower_than_default(self) -> None:
        """A comedy genre random encounter (0.05) starts lower than
        the hardcoded default (0.10)."""
        tracker = TensionTracker(
            encounter_base_tension=_comedy_tension(),
            encounter_type="random",
        )
        combatants = _healthy_party()
        dw = tracker.update(events=[], combatants=combatants, is_boring=True)
        # Comedy random base is 0.05; stakes = 0.10
        # drama_weight = max(0.05, 0.10) = 0.10
        # The encounter_base itself should be 0.05
        assert tracker.encounter_base == pytest.approx(0.05), (
            f"Comedy random encounter_base should be 0.05, got {tracker.encounter_base}"
        )

    def test_same_encounter_type_different_genres(self) -> None:
        """The same encounter type ('ambush') produces different base
        tension in horror vs comedy genres."""
        horror_tracker = TensionTracker(
            encounter_base_tension=_horror_tension(),
            encounter_type="ambush",
        )
        comedy_tracker = TensionTracker(
            encounter_base_tension=_comedy_tension(),
            encounter_type="ambush",
        )
        combatants = _healthy_party()

        dw_horror = horror_tracker.update(
            events=[], combatants=combatants, is_boring=True
        )
        dw_comedy = comedy_tracker.update(
            events=[], combatants=combatants, is_boring=True
        )

        assert dw_horror > dw_comedy, (
            f"Horror ambush ({dw_horror}) should produce higher tension "
            f"than comedy ambush ({dw_comedy})"
        )

    def test_boss_encounter_uses_boss_weight(self) -> None:
        """A boss encounter type reads the 'boss' key from the dict."""
        tracker = TensionTracker(
            encounter_base_tension={"boss": 0.60, "random": 0.10},
            encounter_type="boss",
        )
        assert tracker.encounter_base == pytest.approx(0.60)

    def test_social_encounter_uses_social_weight(self) -> None:
        """A social encounter type reads the 'social' key from the dict."""
        tracker = TensionTracker(
            encounter_base_tension=_horror_tension(),
            encounter_type="social",
        )
        assert tracker.encounter_base == pytest.approx(0.30)

    def test_genre_base_affects_gambler_ramp_floor(self) -> None:
        """The genre-specific base weight is the floor for the gambler's
        ramp action track: action_tension = min(base + 0.15*streak, 0.85)."""
        tracker = TensionTracker(
            encounter_base_tension=_horror_tension(),
            encounter_type="ambush",  # base = 0.70
        )
        combatants = _healthy_party()

        # Even on the very first turn with no boring streak,
        # action_tension should be 0.70 (the genre base)
        dw = tracker.update(events=[], combatants=combatants, is_boring=True)
        assert dw >= 0.70

    def test_from_rules_config(self) -> None:
        """TensionTracker can be constructed from a RulesConfig's
        encounter_base_tension field directly."""
        rules = RulesConfig(
            encounter_base_tension={
                "random": 0.15,
                "ambush": 0.50,
                "boss": 0.60,
                "final": 0.70,
            }
        )
        tracker = TensionTracker(
            encounter_base_tension=rules.encounter_base_tension,
            encounter_type="ambush",
        )
        assert tracker.encounter_base == pytest.approx(0.50)


# ===================================================================
# AC2: Fallback to defaults when config is missing
# ===================================================================


class TestFallbackDefaults:
    """When encounter_base_tension is omitted or the encounter type
    isn't in the dict, TensionTracker falls back to hardcoded defaults."""

    def test_no_tension_dict_uses_default_base(self) -> None:
        """When encounter_base_tension is not provided, encounter_base
        defaults to 0.10 (backward compatible)."""
        tracker = TensionTracker()
        assert tracker.encounter_base == pytest.approx(0.10)

    def test_none_tension_dict_uses_default_base(self) -> None:
        """Explicitly passing None for encounter_base_tension uses defaults."""
        tracker = TensionTracker(encounter_base_tension=None)
        assert tracker.encounter_base == pytest.approx(0.10)

    def test_unknown_encounter_type_falls_back_to_random(self) -> None:
        """An encounter type not in the dict falls back to 'random' key."""
        tension = {"random": 0.15, "boss": 0.50}
        tracker = TensionTracker(
            encounter_base_tension=tension,
            encounter_type="patrol",  # not in dict
        )
        # Should fall back to "random" = 0.15
        assert tracker.encounter_base == pytest.approx(0.15)

    def test_unknown_type_no_random_key_uses_hardcoded_default(self) -> None:
        """If neither the encounter type nor 'random' is in the dict,
        fall back to the hardcoded default 0.10."""
        tension = {"boss": 0.50, "final": 0.70}  # no "random" key
        tracker = TensionTracker(
            encounter_base_tension=tension,
            encounter_type="patrol",  # not in dict
        )
        assert tracker.encounter_base == pytest.approx(0.10)

    def test_empty_tension_dict_uses_default(self) -> None:
        """An empty encounter_base_tension dict falls back to default."""
        tracker = TensionTracker(
            encounter_base_tension={},
            encounter_type="ambush",
        )
        assert tracker.encounter_base == pytest.approx(0.10)

    def test_existing_encounter_base_param_still_works(self) -> None:
        """The existing encounter_base float parameter still works for
        backward compatibility when no dict is provided."""
        tracker = TensionTracker(encounter_base=0.40)
        assert tracker.encounter_base == pytest.approx(0.40)

    def test_no_genre_pack_doesnt_break(self) -> None:
        """A TensionTracker created without any genre config produces
        valid drama_weight — no genre pack should break."""
        tracker = TensionTracker()
        combatants = _healthy_party()
        dw = tracker.update(events=[], combatants=combatants, is_boring=True)
        assert 0.0 <= dw <= 1.0


# ===================================================================
# AC3: drama_weight output contract unchanged (0.0-1.0)
# ===================================================================


class TestOutputContract:
    """Genre-specific base weights shift the starting point but the
    drama_weight output must remain in [0.0, 1.0]."""

    @pytest.mark.parametrize(
        "encounter_type,tension_dict",
        [
            ("ambush", _horror_tension()),
            ("random", _comedy_tension()),
            ("boss", _horror_tension()),
            ("social", _comedy_tension()),
            ("final", {"final": 0.90, "random": 0.10}),
        ],
    )
    def test_drama_weight_always_in_range(
        self, encounter_type: str, tension_dict: dict[str, float]
    ) -> None:
        """drama_weight is always between 0.0 and 1.0 regardless of
        genre-specific base weights."""
        tracker = TensionTracker(
            encounter_base_tension=tension_dict,
            encounter_type=encounter_type,
        )
        combatants = _healthy_party()

        # Run 10 turns with varying conditions
        for i in range(10):
            dw = tracker.update(
                events=[], combatants=combatants, is_boring=(i % 2 == 0)
            )
            assert 0.0 <= dw <= 1.0, (
                f"drama_weight {dw} out of [0.0, 1.0] on turn {i+1} "
                f"with encounter_type={encounter_type}"
            )

    def test_high_base_plus_spikes_capped_at_1(self) -> None:
        """Even with a very high genre base (0.90) plus event spikes,
        drama_weight never exceeds 1.0."""
        from sidequest.game.tension import CombatEvent

        tracker = TensionTracker(
            encounter_base_tension={"final": 0.90, "random": 0.10},
            encounter_type="final",
        )
        # Low HP for maximum stakes
        combatants = [_char("Fighter", 4, 40)]  # 10% HP → stakes=0.90

        dw = tracker.update(
            events=[CombatEvent.KILLING_BLOW, CombatEvent.LAST_STANDING],
            combatants=combatants,
            is_boring=False,
        )
        assert dw <= 1.0, f"drama_weight {dw} exceeded 1.0"

    def test_low_base_still_produces_valid_output(self) -> None:
        """A very low genre base (0.02) still produces valid drama_weight."""
        tracker = TensionTracker(
            encounter_base_tension=_comedy_tension(),
            encounter_type="social",  # 0.02
        )
        combatants = _healthy_party()
        dw = tracker.update(events=[], combatants=combatants, is_boring=True)
        assert 0.0 <= dw <= 1.0

    def test_genre_base_validation_rejects_negative(self) -> None:
        """encounter_base_tension values must be >= 0.0."""
        with pytest.raises(ValueError):
            TensionTracker(
                encounter_base_tension={"ambush": -0.5},
                encounter_type="ambush",
            )

    def test_genre_base_validation_rejects_over_1(self) -> None:
        """encounter_base_tension values must be <= 1.0."""
        with pytest.raises(ValueError):
            TensionTracker(
                encounter_base_tension={"ambush": 1.5},
                encounter_type="ambush",
            )

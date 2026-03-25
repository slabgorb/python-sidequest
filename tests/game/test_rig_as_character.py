"""Tests for rig-as-character — vehicle stats feed narrative stakes (Story 59-5).

Verifies that rigs are mechanical participants in chases: they have stats
(rig_hp, speed, armor, maneuver, fuel) that degrade during beats, damage
tiers that the narrator references, and narrative callbacks when conditions
change. The rig IS a character — Bill's battered yellow hull on the Glass Flat.

Builds on ChaseState/ChasePatch from 59-1, cinematography from 59-2,
chase modes from 59-4.

AC coverage:
1. Rig data model with stats that degrade during chase
2. Narrator receives rig state in chase context
3. Stat degradation during multi-beat chases
4. Rig condition changes trigger narrative callbacks
5. Damage callbacks integrate with existing Character model where applicable

Epic: sprint/epic-59.yaml
"""

from __future__ import annotations

import pytest

from sidequest.game.chase import (
    ChasePhase,
    ChaseState,
    ChasePatch,
)
from sidequest.game.chase_rig import (
    RigType,
    RigDamageTier,
    RigStats,
    RigProfile,
    RigDamageCallback,
    DamageResult,
    rig_damage_tier,
    rig_profile_for,
    apply_rig_damage,
    rig_narrative_condition,
    format_rig_context,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _rig(
    rig_hp: int = 20,
    max_rig_hp: int = 20,
    speed: int = 3,
    armor: int = 2,
    maneuver: int = 2,
    fuel: int = 10,
    max_fuel: int = 10,
    rig_type: RigType = RigType.INTERCEPTOR,
    **kwargs,
) -> RigStats:
    """Create a RigStats with sensible defaults."""
    return RigStats(
        rig_hp=rig_hp,
        max_rig_hp=max_rig_hp,
        speed=speed,
        armor=armor,
        maneuver=maneuver,
        fuel=fuel,
        max_fuel=max_fuel,
        rig_type=rig_type,
        **kwargs,
    )


def _chase_state(**kwargs) -> ChaseState:
    """Active chase state with defaults."""
    defaults = {
        "in_chase": True,
        "pursuer": "War Boys",
        "quarry": "Furiosa",
        "separation": 5,
        "phase": ChasePhase.ESCALATION,
    }
    defaults.update(kwargs)
    return ChaseState(**defaults)


# ===================================================================
# AC-1: Rig Type Enum
# ===================================================================


class TestRigType:
    """RigType differentiates vehicle archetypes."""

    def test_required_types_exist(self) -> None:
        """All five rig archetypes are present."""
        expected = {"INTERCEPTOR", "WAR_RIG", "BIKE", "HAULER", "FRANKENSTEIN"}
        actual = {t.name for t in RigType}
        assert expected.issubset(actual), f"Missing rig types: {expected - actual}"

    def test_types_are_str_enum(self) -> None:
        """RigType members are string-valued."""
        for rt in RigType:
            assert isinstance(rt.value, str)


# ===================================================================
# AC-1: Rig Damage Tiers
# ===================================================================


class TestRigDamageTier:
    """RigDamageTier maps HP percentage to narrative condition."""

    def test_tier_values_exist(self) -> None:
        """All five damage tiers are present."""
        expected = {"PRISTINE", "COSMETIC", "FAILING", "SKELETON", "WRECK"}
        actual = {t.name for t in RigDamageTier}
        assert expected.issubset(actual), f"Missing tiers: {expected - actual}"

    def test_tiers_are_str_enum(self) -> None:
        """RigDamageTier members are string-valued."""
        for tier in RigDamageTier:
            assert isinstance(tier.value, str)


# ===================================================================
# AC-1: Rig Stats Model
# ===================================================================


class TestRigStats:
    """RigStats holds the mechanical state of a rig."""

    def test_has_rig_hp(self) -> None:
        """Rig has current and max HP."""
        rig = _rig(rig_hp=15, max_rig_hp=20)
        assert rig.rig_hp == 15
        assert rig.max_rig_hp == 20

    def test_has_speed(self) -> None:
        """Rig has a speed stat."""
        rig = _rig(speed=4)
        assert rig.speed == 4

    def test_has_armor(self) -> None:
        """Rig has an armor stat."""
        rig = _rig(armor=3)
        assert rig.armor == 3

    def test_has_maneuver(self) -> None:
        """Rig has a maneuver stat."""
        rig = _rig(maneuver=5)
        assert rig.maneuver == 5

    def test_has_fuel(self) -> None:
        """Rig tracks current and max fuel."""
        rig = _rig(fuel=7, max_fuel=10)
        assert rig.fuel == 7
        assert rig.max_fuel == 10

    def test_has_rig_type(self) -> None:
        """Rig tracks its archetype."""
        rig = _rig(rig_type=RigType.WAR_RIG)
        assert rig.rig_type == RigType.WAR_RIG

    def test_rig_hp_non_negative(self) -> None:
        """rig_hp cannot be negative."""
        with pytest.raises(ValueError, match="(?i)rig_hp|non.?negative|>= 0"):
            _rig(rig_hp=-1)

    def test_fuel_non_negative(self) -> None:
        """Fuel cannot be negative."""
        with pytest.raises(ValueError, match="(?i)fuel|non.?negative|>= 0"):
            _rig(fuel=-1)

    def test_max_rig_hp_positive(self) -> None:
        """max_rig_hp must be > 0."""
        with pytest.raises(ValueError, match="(?i)max_rig_hp|positive|> 0"):
            _rig(max_rig_hp=0)

    def test_rig_hp_cannot_exceed_max(self) -> None:
        """rig_hp cannot exceed max_rig_hp."""
        with pytest.raises(ValueError, match="(?i)exceed|max"):
            _rig(rig_hp=25, max_rig_hp=20)

    def test_fuel_cannot_exceed_max(self) -> None:
        """fuel cannot exceed max_fuel."""
        with pytest.raises(ValueError, match="(?i)exceed|max"):
            _rig(fuel=15, max_fuel=10)


# ===================================================================
# AC-1: Rig Profiles — Base Stats per Type
# ===================================================================


class TestRigProfile:
    """RigProfile provides base stats for each rig archetype."""

    def test_all_types_have_profiles(self) -> None:
        """Every RigType maps to a RigProfile."""
        for rt in RigType:
            profile = rig_profile_for(rt)
            assert isinstance(profile, RigProfile)

    def test_profile_has_base_stats(self) -> None:
        """Profile defines base hp, speed, armor, maneuver, fuel."""
        profile = rig_profile_for(RigType.INTERCEPTOR)
        assert isinstance(profile.base_hp, int)
        assert isinstance(profile.base_speed, int)
        assert isinstance(profile.base_armor, int)
        assert isinstance(profile.base_maneuver, int)
        assert isinstance(profile.base_fuel, int)

    def test_profile_is_immutable(self) -> None:
        """RigProfile is frozen — no mutation."""
        profile = rig_profile_for(RigType.INTERCEPTOR)
        with pytest.raises((AttributeError, TypeError)):
            profile.base_hp = 999

    def test_interceptor_is_fast(self) -> None:
        """Interceptor has high speed, low armor."""
        interceptor = rig_profile_for(RigType.INTERCEPTOR)
        war_rig = rig_profile_for(RigType.WAR_RIG)
        assert interceptor.base_speed > war_rig.base_speed

    def test_war_rig_is_tough(self) -> None:
        """War rig has high armor and HP, low maneuver."""
        war_rig = rig_profile_for(RigType.WAR_RIG)
        bike = rig_profile_for(RigType.BIKE)
        assert war_rig.base_armor > bike.base_armor
        assert war_rig.base_hp > bike.base_hp

    def test_bike_is_nimble(self) -> None:
        """Bike has high maneuver, low armor."""
        bike = rig_profile_for(RigType.BIKE)
        hauler = rig_profile_for(RigType.HAULER)
        assert bike.base_maneuver > hauler.base_maneuver

    def test_hauler_has_most_fuel(self) -> None:
        """Hauler carries the most fuel — it's the tanker."""
        hauler = rig_profile_for(RigType.HAULER)
        bike = rig_profile_for(RigType.BIKE)
        assert hauler.base_fuel > bike.base_fuel

    def test_profile_has_description(self) -> None:
        """Profile has a genre-agnostic description string."""
        for rt in RigType:
            profile = rig_profile_for(rt)
            assert isinstance(profile.description, str)
            assert len(profile.description) > 0


# ===================================================================
# AC-1 + AC-3: Damage Tier Mapping
# ===================================================================


class TestRigDamageTierMapping:
    """rig_damage_tier maps HP percentage to the correct tier."""

    def test_full_hp_is_pristine(self) -> None:
        """100% HP = PRISTINE."""
        rig = _rig(rig_hp=20, max_rig_hp=20)
        assert rig_damage_tier(rig) == RigDamageTier.PRISTINE

    def test_76_percent_is_pristine(self) -> None:
        """76% HP is still PRISTINE (above 75% threshold)."""
        rig = _rig(rig_hp=16, max_rig_hp=20)
        assert rig_damage_tier(rig) == RigDamageTier.PRISTINE

    def test_75_percent_is_cosmetic(self) -> None:
        """75% HP = COSMETIC tier."""
        rig = _rig(rig_hp=15, max_rig_hp=20)
        assert rig_damage_tier(rig) == RigDamageTier.COSMETIC

    def test_51_percent_is_cosmetic(self) -> None:
        """51% HP is still COSMETIC."""
        rig = _rig(rig_hp=11, max_rig_hp=20)
        assert rig_damage_tier(rig) == RigDamageTier.COSMETIC

    def test_50_percent_is_failing(self) -> None:
        """50% HP = FAILING tier."""
        rig = _rig(rig_hp=10, max_rig_hp=20)
        assert rig_damage_tier(rig) == RigDamageTier.FAILING

    def test_26_percent_is_failing(self) -> None:
        """26% HP is still FAILING."""
        rig = _rig(rig_hp=6, max_rig_hp=20)
        assert rig_damage_tier(rig) == RigDamageTier.FAILING

    def test_25_percent_is_skeleton(self) -> None:
        """25% HP = SKELETON tier."""
        rig = _rig(rig_hp=5, max_rig_hp=20)
        assert rig_damage_tier(rig) == RigDamageTier.SKELETON

    def test_1_hp_is_skeleton(self) -> None:
        """1 HP is still SKELETON (not yet WRECK)."""
        rig = _rig(rig_hp=1, max_rig_hp=20)
        assert rig_damage_tier(rig) == RigDamageTier.SKELETON

    def test_zero_hp_is_wreck(self) -> None:
        """0 HP = WRECK."""
        rig = _rig(rig_hp=0, max_rig_hp=20)
        assert rig_damage_tier(rig) == RigDamageTier.WRECK


# ===================================================================
# AC-3: Stat Degradation via apply_rig_damage
# ===================================================================


class TestApplyRigDamage:
    """apply_rig_damage reduces HP and returns damage result."""

    def test_returns_damage_result(self) -> None:
        """apply_rig_damage returns a DamageResult."""
        rig = _rig(rig_hp=20, max_rig_hp=20)
        result = apply_rig_damage(rig, amount=5)
        assert isinstance(result, DamageResult)

    def test_reduces_rig_hp(self) -> None:
        """HP is reduced by the damage amount."""
        rig = _rig(rig_hp=20, max_rig_hp=20)
        result = apply_rig_damage(rig, amount=5)
        assert result.rig.rig_hp == 15

    def test_hp_floors_at_zero(self) -> None:
        """HP cannot go below zero — excess damage is absorbed."""
        rig = _rig(rig_hp=3, max_rig_hp=20)
        result = apply_rig_damage(rig, amount=10)
        assert result.rig.rig_hp == 0

    def test_returns_new_rig_stats(self) -> None:
        """apply_rig_damage returns new RigStats, does not mutate original."""
        rig = _rig(rig_hp=20, max_rig_hp=20)
        result = apply_rig_damage(rig, amount=5)
        assert rig.rig_hp == 20  # Original unchanged
        assert result.rig.rig_hp == 15

    def test_preserves_other_stats(self) -> None:
        """Non-HP stats are preserved through damage."""
        rig = _rig(rig_hp=20, max_rig_hp=20, speed=4, armor=3, maneuver=2, fuel=8)
        result = apply_rig_damage(rig, amount=5)
        assert result.rig.speed == 4
        assert result.rig.armor == 3
        assert result.rig.maneuver == 2
        assert result.rig.fuel == 8

    def test_zero_damage_no_op(self) -> None:
        """Zero damage returns same stats, no callbacks."""
        rig = _rig(rig_hp=20, max_rig_hp=20)
        result = apply_rig_damage(rig, amount=0)
        assert result.rig.rig_hp == 20
        assert result.callbacks == []

    def test_negative_damage_raises(self) -> None:
        """Negative damage is invalid — healing is a separate path."""
        rig = _rig(rig_hp=15, max_rig_hp=20)
        with pytest.raises(ValueError, match="(?i)negative|damage|>= 0"):
            apply_rig_damage(rig, amount=-3)


# ===================================================================
# AC-4: Narrative Callbacks on Tier Change
# ===================================================================


class TestRigDamageCallbacks:
    """Rig damage triggers narrative callbacks when tier changes."""

    def test_no_callback_within_same_tier(self) -> None:
        """Damage that stays in PRISTINE produces no callbacks."""
        rig = _rig(rig_hp=20, max_rig_hp=20)
        result = apply_rig_damage(rig, amount=3)
        # 20 -> 17, both PRISTINE (> 75%)
        assert result.callbacks == []

    def test_callback_on_tier_drop(self) -> None:
        """Crossing a tier boundary produces a callback."""
        rig = _rig(rig_hp=16, max_rig_hp=20)
        # 16 -> 14, crossing from PRISTINE to COSMETIC (75% = 15)
        result = apply_rig_damage(rig, amount=2)
        assert len(result.callbacks) >= 1

    def test_callback_has_tier_from_and_to(self) -> None:
        """Callback records which tiers were crossed."""
        rig = _rig(rig_hp=16, max_rig_hp=20)
        result = apply_rig_damage(rig, amount=2)
        cb = result.callbacks[0]
        assert isinstance(cb, RigDamageCallback)
        assert cb.tier_from == RigDamageTier.PRISTINE
        assert cb.tier_to == RigDamageTier.COSMETIC

    def test_callback_has_description(self) -> None:
        """Callback has a narrative description for the narrator."""
        rig = _rig(rig_hp=16, max_rig_hp=20)
        result = apply_rig_damage(rig, amount=2)
        cb = result.callbacks[0]
        assert isinstance(cb.description, str)
        assert len(cb.description) > 0

    def test_multiple_tier_drops_produce_multiple_callbacks(self) -> None:
        """Massive damage crossing 2+ tiers produces callbacks for each."""
        rig = _rig(rig_hp=20, max_rig_hp=20)
        # 20 -> 5, crossing PRISTINE -> COSMETIC -> FAILING -> SKELETON
        result = apply_rig_damage(rig, amount=15)
        assert len(result.callbacks) >= 3

    def test_wreck_callback_on_zero_hp(self) -> None:
        """Reaching 0 HP produces a WRECK callback."""
        rig = _rig(rig_hp=3, max_rig_hp=20)
        result = apply_rig_damage(rig, amount=10)
        wreck_callbacks = [
            cb for cb in result.callbacks if cb.tier_to == RigDamageTier.WRECK
        ]
        assert len(wreck_callbacks) == 1

    def test_wreck_description_references_crash(self) -> None:
        """WRECK callback description references crash or destruction."""
        rig = _rig(rig_hp=3, max_rig_hp=20)
        result = apply_rig_damage(rig, amount=10)
        wreck_cb = next(
            cb for cb in result.callbacks if cb.tier_to == RigDamageTier.WRECK
        )
        desc_lower = wreck_cb.description.lower()
        assert any(
            term in desc_lower
            for term in ["crash", "wreck", "destroyed", "dead", "done", "finished"]
        )


# ===================================================================
# AC-2: Rig Narrative Condition
# ===================================================================


class TestRigNarrativeCondition:
    """rig_narrative_condition provides narrator-facing rig descriptions."""

    def test_returns_string(self) -> None:
        """Condition is always a non-empty string."""
        rig = _rig()
        cond = rig_narrative_condition(rig)
        assert isinstance(cond, str)
        assert len(cond) > 0

    def test_pristine_sounds_healthy(self) -> None:
        """Full-HP rig condition sounds intact."""
        rig = _rig(rig_hp=20, max_rig_hp=20)
        cond = rig_narrative_condition(rig).lower()
        assert any(
            term in cond
            for term in ["tight", "pristine", "solid", "intact", "purr", "roar", "good"]
        )

    def test_failing_sounds_distressed(self) -> None:
        """Half-HP rig condition sounds troubled."""
        rig = _rig(rig_hp=10, max_rig_hp=20)
        cond = rig_narrative_condition(rig).lower()
        assert any(
            term in cond
            for term in [
                "labor", "strain", "groan", "fail", "smoke",
                "sputter", "struggle", "damaged", "hurt",
            ]
        )

    def test_skeleton_sounds_desperate(self) -> None:
        """Quarter-HP rig sounds barely alive."""
        rig = _rig(rig_hp=5, max_rig_hp=20)
        cond = rig_narrative_condition(rig).lower()
        assert any(
            term in cond
            for term in [
                "skeleton", "barely", "dying", "desperate",
                "stripped", "exposed", "bare", "critical",
            ]
        )

    def test_wreck_sounds_dead(self) -> None:
        """0-HP rig is a wreck."""
        rig = _rig(rig_hp=0, max_rig_hp=20)
        cond = rig_narrative_condition(rig).lower()
        assert any(
            term in cond
            for term in ["wreck", "dead", "destroyed", "ruin", "hulk", "scrap"]
        )

    def test_different_tiers_produce_different_conditions(self) -> None:
        """Each tier produces distinct narrator text."""
        conditions = set()
        for hp in [20, 15, 10, 5, 0]:
            rig = _rig(rig_hp=hp, max_rig_hp=20)
            conditions.add(rig_narrative_condition(rig))
        assert len(conditions) == 5, "Each damage tier should have distinct narrator text"

    def test_condition_includes_fuel_warning_when_low(self) -> None:
        """When fuel is critically low, condition mentions it."""
        rig = _rig(rig_hp=20, max_rig_hp=20, fuel=1, max_fuel=10)
        cond = rig_narrative_condition(rig).lower()
        assert any(
            term in cond for term in ["fuel", "fume", "empty", "running low", "dry"]
        )


# ===================================================================
# AC-2: Format Rig Context for Narrator
# ===================================================================


class TestFormatRigContext:
    """format_rig_context builds narrator-injectable context block."""

    def test_returns_string(self) -> None:
        """Context is always a string."""
        rig = _rig()
        ctx = format_rig_context(rig)
        assert isinstance(ctx, str)

    def test_has_boundary_markers(self) -> None:
        """Context is wrapped in START/END boundary markers."""
        rig = _rig()
        ctx = format_rig_context(rig)
        assert "<!-- START: rig -->" in ctx
        assert "<!-- END: rig -->" in ctx

    def test_includes_rig_type(self) -> None:
        """Context includes the rig archetype."""
        rig = _rig(rig_type=RigType.WAR_RIG)
        ctx = format_rig_context(rig).lower()
        assert "war_rig" in ctx or "war rig" in ctx

    def test_includes_hp(self) -> None:
        """Context includes current HP / max HP."""
        rig = _rig(rig_hp=12, max_rig_hp=20)
        ctx = format_rig_context(rig)
        assert "12" in ctx
        assert "20" in ctx

    def test_includes_damage_tier(self) -> None:
        """Context includes the current damage tier."""
        rig = _rig(rig_hp=10, max_rig_hp=20)
        ctx = format_rig_context(rig).lower()
        assert "failing" in ctx

    def test_includes_speed_and_maneuver(self) -> None:
        """Context includes speed and maneuver stats."""
        rig = _rig(speed=4, maneuver=3)
        ctx = format_rig_context(rig).lower()
        assert "speed" in ctx
        assert "maneuver" in ctx

    def test_includes_fuel(self) -> None:
        """Context includes fuel status."""
        rig = _rig(fuel=7, max_fuel=10)
        ctx = format_rig_context(rig)
        assert "7" in ctx

    def test_includes_narrative_condition(self) -> None:
        """Context includes the narrator-facing condition text."""
        rig = _rig(rig_hp=10, max_rig_hp=20)
        cond = rig_narrative_condition(rig)
        ctx = format_rig_context(rig)
        # The condition text should appear in the context block
        assert cond in ctx or cond.lower() in ctx.lower()

    def test_none_rig_returns_empty(self) -> None:
        """format_rig_context(None) returns empty string."""
        ctx = format_rig_context(None)
        assert ctx == ""


# ===================================================================
# AC-2 + AC-5: Chase Context Integration
# ===================================================================


class TestRigInChaseContext:
    """Rig state appears in format_chase_context when present on ChaseState."""

    def test_chase_state_accepts_rig(self) -> None:
        """ChaseState has an optional rig field."""
        rig = _rig()
        state = _chase_state(rig=rig)
        assert state.rig is not None
        assert state.rig.rig_hp == 20

    def test_chase_state_rig_defaults_none(self) -> None:
        """ChaseState.rig defaults to None (no vehicle)."""
        state = ChaseState()
        assert state.rig is None

    def test_chase_patch_accepts_rig_damage(self) -> None:
        """ChasePatch can carry rig damage from the agent."""
        patch = ChasePatch(rig_damage=5)
        assert patch.rig_damage == 5

    def test_chase_patch_rig_damage_defaults_none(self) -> None:
        """ChasePatch.rig_damage defaults to None."""
        patch = ChasePatch()
        assert patch.rig_damage is None

    def test_chase_context_includes_rig_when_present(self) -> None:
        """format_chase_context includes rig data when rig is on state."""
        from sidequest.game.chase_cinematography import format_chase_context

        rig = _rig(rig_hp=12, max_rig_hp=20, rig_type=RigType.INTERCEPTOR)
        state = _chase_state(rig=rig, drama_weight=0.50)
        result = format_chase_context(state)
        result_lower = result.lower()
        assert "rig" in result_lower
        assert "interceptor" in result_lower

    def test_chase_context_omits_rig_when_none(self) -> None:
        """format_chase_context has no rig section when rig is None."""
        from sidequest.game.chase_cinematography import format_chase_context

        state = _chase_state(rig=None, drama_weight=0.50)
        result = format_chase_context(state)
        assert "<!-- START: rig -->" not in result

    def test_chase_context_shows_damage_tier(self) -> None:
        """format_chase_context shows the current damage tier when rig present."""
        from sidequest.game.chase_cinematography import format_chase_context

        rig = _rig(rig_hp=5, max_rig_hp=20)
        state = _chase_state(rig=rig, drama_weight=0.50)
        result = format_chase_context(state).lower()
        assert "skeleton" in result


# ===================================================================
# AC-5: Character Integration
# ===================================================================


class TestCharacterRigIntegration:
    """Rig damage integrates with Character model where applicable."""

    def test_character_can_have_rig_hp_fields(self) -> None:
        """Character model supports rig_hp and rig_max_hp as dynamic stats.

        Road Warrior's stat_display_fields already lists rig_hp, rig_max_hp.
        The Character model should accept these via extra or dedicated fields.
        """
        from sidequest.game.character import Character

        # Character should be able to store rig stats for display
        char = Character(name="Max", rig_hp=20, rig_max_hp=20)
        assert char.rig_hp == 20
        assert char.rig_max_hp == 20

    def test_character_rig_hp_defaults_zero(self) -> None:
        """Characters without rigs have 0/0 rig HP."""
        from sidequest.game.character import Character

        char = Character(name="Foot Soldier")
        assert char.rig_hp == 0
        assert char.rig_max_hp == 0


# ===================================================================
# AC-3: Multi-Beat Degradation Integration
# ===================================================================


class TestMultiBeatDegradation:
    """Rig stats degrade across multiple chase beats."""

    def test_successive_damage_accumulates(self) -> None:
        """Multiple apply_rig_damage calls compound."""
        rig = _rig(rig_hp=20, max_rig_hp=20)
        result1 = apply_rig_damage(rig, amount=5)
        result2 = apply_rig_damage(result1.rig, amount=5)
        assert result2.rig.rig_hp == 10

    def test_degradation_through_all_tiers(self) -> None:
        """A rig can be beaten down through all tiers sequentially."""
        rig = _rig(rig_hp=20, max_rig_hp=20)
        tiers_seen = [rig_damage_tier(rig)]

        # Beat 1: 20 -> 14 (PRISTINE -> COSMETIC)
        result = apply_rig_damage(rig, amount=6)
        tiers_seen.append(rig_damage_tier(result.rig))

        # Beat 2: 14 -> 8 (COSMETIC -> FAILING)
        result = apply_rig_damage(result.rig, amount=6)
        tiers_seen.append(rig_damage_tier(result.rig))

        # Beat 3: 8 -> 2 (FAILING -> SKELETON)
        result = apply_rig_damage(result.rig, amount=6)
        tiers_seen.append(rig_damage_tier(result.rig))

        # Beat 4: 2 -> 0 (SKELETON -> WRECK)
        result = apply_rig_damage(result.rig, amount=6)
        tiers_seen.append(rig_damage_tier(result.rig))

        assert tiers_seen == [
            RigDamageTier.PRISTINE,
            RigDamageTier.COSMETIC,
            RigDamageTier.FAILING,
            RigDamageTier.SKELETON,
            RigDamageTier.WRECK,
        ]

    def test_callbacks_fire_at_each_tier_boundary(self) -> None:
        """Each tier boundary crossed fires a callback."""
        rig = _rig(rig_hp=20, max_rig_hp=20)
        all_callbacks: list[RigDamageCallback] = []

        for _ in range(4):
            result = apply_rig_damage(rig, amount=6)
            all_callbacks.extend(result.callbacks)
            rig = result.rig

        # Should have at least 4 callbacks (one per tier boundary)
        assert len(all_callbacks) >= 4

    def test_fuel_consumption_not_part_of_damage(self) -> None:
        """apply_rig_damage only affects HP, not fuel."""
        rig = _rig(rig_hp=20, max_rig_hp=20, fuel=10)
        result = apply_rig_damage(rig, amount=5)
        assert result.rig.fuel == 10


# ===================================================================
# Edge Cases
# ===================================================================


class TestEdgeCases:
    """Edge cases and defensive checks."""

    def test_rig_stats_is_pydantic_model(self) -> None:
        """RigStats is a Pydantic BaseModel."""
        from pydantic import BaseModel

        assert issubclass(RigStats, BaseModel)

    def test_rig_profile_is_frozen_dataclass(self) -> None:
        """RigProfile is a frozen dataclass."""
        profile = rig_profile_for(RigType.BIKE)
        with pytest.raises((AttributeError, TypeError)):
            profile.base_speed = 999

    def test_damage_callback_is_pydantic_model(self) -> None:
        """RigDamageCallback is a Pydantic BaseModel."""
        from pydantic import BaseModel

        assert issubclass(RigDamageCallback, BaseModel)

    def test_damage_result_has_rig_and_callbacks(self) -> None:
        """DamageResult has .rig (RigStats) and .callbacks (list)."""
        rig = _rig()
        result = apply_rig_damage(rig, amount=1)
        assert hasattr(result, "rig")
        assert hasattr(result, "callbacks")
        assert isinstance(result.callbacks, list)

    def test_apply_rig_damage_type_annotations(self) -> None:
        """apply_rig_damage has type annotations on all parameters and return."""
        import inspect

        sig = inspect.signature(apply_rig_damage)
        assert sig.return_annotation is not inspect.Parameter.empty
        for name, param in sig.parameters.items():
            assert param.annotation is not inspect.Parameter.empty, (
                f"Parameter '{name}' must have a type annotation"
            )

    def test_format_rig_context_type_annotations(self) -> None:
        """format_rig_context has type annotations."""
        import inspect

        sig = inspect.signature(format_rig_context)
        assert sig.return_annotation is not inspect.Parameter.empty

    def test_damage_to_wreck_from_pristine(self) -> None:
        """One massive hit can take a rig from PRISTINE to WRECK."""
        rig = _rig(rig_hp=20, max_rig_hp=20)
        result = apply_rig_damage(rig, amount=100)
        assert result.rig.rig_hp == 0
        assert rig_damage_tier(result.rig) == RigDamageTier.WRECK
        # Should have callbacks for every tier boundary crossed
        assert len(result.callbacks) >= 4

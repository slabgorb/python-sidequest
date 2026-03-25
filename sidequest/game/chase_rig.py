"""Chase rig — vehicle stats feed narrative stakes (Story 59-5).

Rigs are mechanical participants in chases with stats (integrity, speed,
armor, maneuver, fuel) that degrade during beats, damage tiers the narrator
references, and narrative callbacks when conditions change.

Epic: sprint/epic-59.yaml
"""

from __future__ import annotations

import enum
from dataclasses import dataclass

from pydantic import BaseModel, field_validator, model_validator


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------


class RigType(str, enum.Enum):
    INTERCEPTOR = "interceptor"
    WAR_RIG = "war_rig"
    BIKE = "bike"
    HAULER = "hauler"
    FRANKENSTEIN = "frankenstein"


class RigDamageTier(str, enum.Enum):
    PRISTINE = "pristine"
    COSMETIC = "cosmetic"
    FAILING = "failing"
    SKELETON = "skeleton"
    WRECK = "wreck"


# ---------------------------------------------------------------------------
# Rig Stats — mutable game state
# ---------------------------------------------------------------------------


class RigStats(BaseModel):
    """Mechanical state of a rig during a chase."""

    rig_hp: int
    max_rig_hp: int
    speed: int
    armor: int
    maneuver: int
    fuel: int
    max_fuel: int
    rig_type: RigType

    @field_validator("rig_hp")
    @classmethod
    def rig_hp_non_negative(cls, v: int) -> int:
        if v < 0:
            raise ValueError("rig_hp must be >= 0 (non-negative)")
        return v

    @field_validator("max_rig_hp")
    @classmethod
    def max_rig_hp_positive(cls, v: int) -> int:
        if v <= 0:
            raise ValueError("max_rig_hp must be > 0 (positive)")
        return v

    @field_validator("fuel")
    @classmethod
    def fuel_non_negative(cls, v: int) -> int:
        if v < 0:
            raise ValueError("fuel must be >= 0 (non-negative)")
        return v

    @model_validator(mode="after")
    def hp_within_max(self) -> RigStats:
        if self.rig_hp > self.max_rig_hp:
            raise ValueError("rig_hp cannot exceed max_rig_hp")
        return self

    @model_validator(mode="after")
    def fuel_within_max(self) -> RigStats:
        if self.fuel > self.max_fuel:
            raise ValueError("fuel cannot exceed max_fuel")
        return self


# ---------------------------------------------------------------------------
# Rig Profile — static reference data per archetype
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class RigProfile:
    """Base stats for a rig archetype."""

    base_hp: int
    base_speed: int
    base_armor: int
    base_maneuver: int
    base_fuel: int
    description: str


_RIG_PROFILES: dict[RigType, RigProfile] = {
    RigType.INTERCEPTOR: RigProfile(
        base_hp=15,
        base_speed=5,
        base_armor=1,
        base_maneuver=3,
        base_fuel=8,
        description="Fast pursuit vehicle — built for speed, light on armor.",
    ),
    RigType.WAR_RIG: RigProfile(
        base_hp=30,
        base_speed=2,
        base_armor=5,
        base_maneuver=1,
        base_fuel=12,
        description="Armored hauler — slow but nearly indestructible, a rolling fortress.",
    ),
    RigType.BIKE: RigProfile(
        base_hp=8,
        base_speed=4,
        base_armor=0,
        base_maneuver=5,
        base_fuel=5,
        description="Nimble two-wheeler — threads through anything, fragile as glass.",
    ),
    RigType.HAULER: RigProfile(
        base_hp=25,
        base_speed=2,
        base_armor=3,
        base_maneuver=1,
        base_fuel=20,
        description="Fuel tanker — carries the most fuel, the convoy's lifeline.",
    ),
    RigType.FRANKENSTEIN: RigProfile(
        base_hp=18,
        base_speed=3,
        base_armor=2,
        base_maneuver=3,
        base_fuel=10,
        description="Cobbled-together wildcard — unpredictable, held together by will and wire.",
    ),
}


def rig_profile_for(rig_type: RigType) -> RigProfile:
    """Look up the base profile for a rig archetype."""
    return _RIG_PROFILES[rig_type]


# ---------------------------------------------------------------------------
# Damage Tier Mapping
# ---------------------------------------------------------------------------


def rig_damage_tier(rig: RigStats) -> RigDamageTier:
    """Map current rig HP to a damage tier.

    Thresholds: >75% PRISTINE, 51-75% COSMETIC, 26-50% FAILING,
    1-25% SKELETON, 0% WRECK.
    """
    if rig.rig_hp == 0:
        return RigDamageTier.WRECK

    pct = rig.rig_hp / rig.max_rig_hp * 100

    if pct > 75:
        return RigDamageTier.PRISTINE
    if pct > 50:
        return RigDamageTier.COSMETIC
    if pct > 25:
        return RigDamageTier.FAILING
    return RigDamageTier.SKELETON


# ---------------------------------------------------------------------------
# Damage Callbacks
# ---------------------------------------------------------------------------


class RigDamageCallback(BaseModel):
    """Narrative callback fired when a rig crosses a damage tier boundary."""

    tier_from: RigDamageTier
    tier_to: RigDamageTier
    description: str


_TIER_DESCRIPTIONS: dict[RigDamageTier, str] = {
    RigDamageTier.COSMETIC: (
        "Dents and scratches — the bodywork is battered but the rig still runs strong."
    ),
    RigDamageTier.FAILING: (
        "The engine groans and smoke spills from damaged panels — systems are failing."
    ),
    RigDamageTier.SKELETON: (
        "Stripped to the skeleton — barely holding together, exposed frame and desperate mechanics."
    ),
    RigDamageTier.WRECK: (
        "The rig is a wreck — dead engine, crashed hull, nothing left but scrap."
    ),
}

# Ordered tier list for iteration
_TIER_ORDER = [
    RigDamageTier.PRISTINE,
    RigDamageTier.COSMETIC,
    RigDamageTier.FAILING,
    RigDamageTier.SKELETON,
    RigDamageTier.WRECK,
]


# ---------------------------------------------------------------------------
# Apply Rig Damage
# ---------------------------------------------------------------------------


class DamageResult(BaseModel):
    """Result of applying damage to a rig."""

    rig: RigStats
    callbacks: list[RigDamageCallback]


def apply_rig_damage(rig: RigStats, amount: int) -> DamageResult:
    """Apply damage to a rig, returning new stats and tier-boundary callbacks.

    Pure function — does not mutate the original rig.
    """
    if amount < 0:
        raise ValueError("damage amount must be >= 0 (negative damage is invalid)")

    new_hp = max(0, rig.rig_hp - amount)
    new_rig = rig.model_copy(update={"rig_hp": new_hp})

    # Determine tier crossings
    old_tier = rig_damage_tier(rig)
    new_tier = rig_damage_tier(new_rig)

    callbacks: list[RigDamageCallback] = []
    if old_tier != new_tier:
        old_idx = _TIER_ORDER.index(old_tier)
        new_idx = _TIER_ORDER.index(new_tier)
        # Generate a callback for each tier boundary crossed
        for i in range(old_idx, new_idx):
            from_tier = _TIER_ORDER[i]
            to_tier = _TIER_ORDER[i + 1]
            callbacks.append(
                RigDamageCallback(
                    tier_from=from_tier,
                    tier_to=to_tier,
                    description=_TIER_DESCRIPTIONS[to_tier],
                )
            )

    return DamageResult(rig=new_rig, callbacks=callbacks)


# ---------------------------------------------------------------------------
# Narrative Condition
# ---------------------------------------------------------------------------


_TIER_CONDITIONS: dict[RigDamageTier, str] = {
    RigDamageTier.PRISTINE: (
        "The rig is in pristine condition — tight, solid, engine purring with a roar of readiness."
    ),
    RigDamageTier.COSMETIC: (
        "Cosmetic damage — dented panels and chipped paint, but mechanically sound."
    ),
    RigDamageTier.FAILING: (
        "The rig is failing — engine laboring, smoke trailing, systems struggling under strain."
    ),
    RigDamageTier.SKELETON: (
        "Stripped to the skeleton — barely alive, exposed frame, desperate and critical."
    ),
    RigDamageTier.WRECK: (
        "A smoking wreck — dead, destroyed, nothing but twisted scrap and ruin."
    ),
}


def rig_narrative_condition(rig: RigStats) -> str:
    """Get narrator-facing description of the rig's current condition."""
    tier = rig_damage_tier(rig)
    condition = _TIER_CONDITIONS[tier]

    # Append fuel warning when critically low (<=10%)
    if rig.max_fuel > 0 and rig.fuel / rig.max_fuel <= 0.1:
        condition += " Running low on fuel — fumes and prayers."

    return condition


# ---------------------------------------------------------------------------
# Format Rig Context
# ---------------------------------------------------------------------------


def format_rig_context(rig: RigStats | None) -> str:
    """Build a narrator-injectable context block for a rig.

    Returns empty string when rig is None. Wrapped in
    ``<!-- START/END: rig -->`` boundary markers.
    """
    if rig is None:
        return ""

    tier = rig_damage_tier(rig)
    condition = rig_narrative_condition(rig)

    lines: list[str] = [
        "<!-- START: rig -->",
        "[RIG STATUS]",
        f"Type: {rig.rig_type.value}",
        f"Integrity: {rig.rig_hp}/{rig.max_rig_hp} ({tier.value})",
        f"Speed: {rig.speed}",
        f"Armor: {rig.armor}",
        f"Maneuver: {rig.maneuver}",
        f"Fuel: {rig.fuel}/{rig.max_fuel}",
        "",
        f"[Condition: {condition}]",
        "<!-- END: rig -->",
    ]

    return "\n".join(lines)

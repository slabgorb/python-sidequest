"""Chase state models — narrative chase sequences with decision points (Story 59-1).

Follows the CombatState / CombatPatch pattern: ChaseState is a Pydantic model
living on GameState, ChasePatch is the structured agent output, and
validate_chase_patch strips LLM artifacts before validation.

Epic: sprint/epic-59.yaml
"""

from __future__ import annotations

import enum
import json
import re
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------


class ChasePhase(str, enum.Enum):
    SETUP = "setup"
    OPENING = "opening"
    ESCALATION = "escalation"
    CLIMAX = "climax"
    RESOLUTION = "resolution"


class ChaseOutcome(str, enum.Enum):
    ESCAPE = "escape"
    CAUGHT = "caught"
    CRASHED = "crashed"
    ABANDONED = "abandoned"


class ChaseEvent(str, enum.Enum):
    GAP_WIDENS = "gap_widens"
    GAP_CLOSES = "gap_closes"
    OBSTACLE_HIT = "obstacle_hit"
    SHORTCUT_FOUND = "shortcut_found"
    NEAR_CATCH = "near_catch"
    TERRAIN_SHIFT = "terrain_shift"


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
# Rig Stats — mutable game state for vehicles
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
# Sub-models
# ---------------------------------------------------------------------------


class DecisionOption(BaseModel):
    """A single option in a player decision point."""

    label: str
    separation_delta: int = 0
    risk: str | None = None

    @field_validator("label")
    @classmethod
    def label_must_not_be_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("label must not be blank")
        return v


class DecisionPoint(BaseModel):
    """A player decision point within a chase beat."""

    prompt: str
    options: list[DecisionOption]

    @field_validator("prompt")
    @classmethod
    def prompt_must_not_be_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("prompt must not be blank")
        return v

    @model_validator(mode="after")
    def must_have_at_least_two_options(self) -> DecisionPoint:
        if len(self.options) < 2:
            raise ValueError("DecisionPoint must have at least 2 options")
        return self


class ChaseBeat(BaseModel):
    """A single narrative moment in a chase — follows EscalationBeat pattern."""

    at: float = Field(ge=0.0, le=1.0)
    event: str
    stakes: str = ""
    chase_events: list[ChaseEvent] = []
    separation_delta: int = 0

    @field_validator("event")
    @classmethod
    def event_must_not_be_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("event must not be blank")
        return v


# ---------------------------------------------------------------------------
# ChaseState — sibling to CombatState on GameState
# ---------------------------------------------------------------------------


class ChaseState(BaseModel):
    """Tracks active chase state, like CombatState tracks combat."""

    in_chase: bool = False
    pursuer: str | None = None
    quarry: str | None = None
    separation: int = 0
    phase: ChasePhase = ChasePhase.SETUP
    beat_number: int = 0
    outcome: ChaseOutcome | None = None
    drama_weight: float | None = None
    beats: list[ChaseBeat] = []
    terrain_tags: list[str] = []
    active_decision: DecisionPoint | None = None
    rig: RigStats | None = None
    attrition: Any | None = None
    terrain: Any | None = None

    @field_validator("separation")
    @classmethod
    def separation_must_be_non_negative(cls, v: int) -> int:
        if v < 0:
            raise ValueError("separation must be >= 0")
        return v

    @model_validator(mode="after")
    def names_required_when_in_chase(self) -> ChaseState:
        if self.in_chase:
            if not self.pursuer or not self.pursuer.strip():
                raise ValueError("pursuer must not be blank when in_chase is True")
            if not self.quarry or not self.quarry.strip():
                raise ValueError("quarry must not be blank when in_chase is True")
        return self


# ---------------------------------------------------------------------------
# ChasePatch — like CombatPatch
# ---------------------------------------------------------------------------


class ChasePatch(BaseModel):
    """Structured patch for chase state updates."""

    model_config = ConfigDict(extra="forbid")

    in_chase: bool | None = None
    pursuer: str | None = None
    quarry: str | None = None
    separation: int | None = None
    phase: ChasePhase | None = None
    beat_number: int | None = None
    outcome: ChaseOutcome | None = None
    drama_weight: float | None = None
    terrain_tags: list[str] | None = None
    beat: ChaseBeat | None = None
    decision: DecisionPoint | None = None
    rig_damage: int | None = None

    @field_validator("drama_weight")
    @classmethod
    def drama_weight_in_range(cls, v: float | None) -> float | None:
        if v is not None and not (0.0 <= v <= 1.0):
            raise ValueError("drama_weight must be between 0.0 and 1.0")
        return v

    @field_validator("rig_damage")
    @classmethod
    def rig_damage_non_negative(cls, v: int | None) -> int | None:
        if v is not None and v < 0:
            raise ValueError("rig_damage must be >= 0")
        return v


# ---------------------------------------------------------------------------
# Validation helper
# ---------------------------------------------------------------------------


def validate_chase_patch(raw: str | dict | Any) -> ChasePatch:
    """Validate a raw patch (dict or JSON string) and return a ChasePatch.

    Strips markdown code fences that LLMs sometimes wrap around JSON output.
    """
    if isinstance(raw, str):
        raw = re.sub(r"^```(?:json)?\s*", "", raw.strip())
        raw = re.sub(r"\s*```$", "", raw)
        if not raw.strip():
            raise ValueError("Empty response")
        try:
            raw = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON string: {exc}") from exc

    if not isinstance(raw, dict):
        raise TypeError(f"Expected dict, got {type(raw).__name__}")

    return ChasePatch(**raw)

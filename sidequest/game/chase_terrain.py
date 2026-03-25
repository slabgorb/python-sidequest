"""Chase terrain escalation — environment as rising threat (Story 59-14).

Terrain gets worse as a chase progresses. Roads narrow, weather worsens,
obstacles multiply. Environment is an antagonist that escalates independently
of the pursuers.

Builds on ChaseState/ChaseBeat from sidequest.game.chase (59-1),
chase_attrition (59-13), and chase_cinematography (59-2) patterns.

Epic: sprint/epic-59.yaml
"""

from __future__ import annotations

import enum
from typing import Any

from pydantic import BaseModel, field_validator

from sidequest.game.chase import ChasePhase, DecisionOption, DecisionPoint


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------


class TerrainHazard(str, enum.Enum):
    NARROW_ROAD = "narrow_road"
    ROCKFALL = "rockfall"
    FLOODING = "flooding"
    SANDSTORM = "sandstorm"
    ICE = "ice"
    FIRE = "fire"
    DEBRIS = "debris"
    CLIFF_EDGE = "cliff_edge"


class TerrainSeverity(str, enum.Enum):
    MILD = "mild"
    MODERATE = "moderate"
    SEVERE = "severe"
    EXTREME = "extreme"


# ---------------------------------------------------------------------------
# Hazard pool for escalation
# ---------------------------------------------------------------------------

_HAZARD_LIST = list(TerrainHazard)

_SEVERITY_THRESHOLDS = [
    (0, TerrainSeverity.MILD),
    (2, TerrainSeverity.MODERATE),
    (3, TerrainSeverity.SEVERE),
    (4, TerrainSeverity.EXTREME),
]

_DESCRIPTIONS = {
    0: "Open road, clear skies.",
    1: "The road roughens — minor obstacles ahead.",
    2: "Terrain worsens — hazards demand attention.",
    3: "Dangerous terrain — the environment fights back.",
    4: "Treacherous conditions — every move is a gamble.",
    5: "Catastrophic terrain — survival itself is in question.",
}


# ---------------------------------------------------------------------------
# TerrainThreat model
# ---------------------------------------------------------------------------


class TerrainThreat(BaseModel):
    """Tracks current terrain danger level and active hazards."""

    danger_level: int
    active_hazards: list[TerrainHazard] = []
    speed_modifier: int = 0
    maneuver_modifier: int = 0
    rig_damage_per_beat: int = 0
    description: str

    @field_validator("danger_level")
    @classmethod
    def danger_level_in_range(cls, v: int) -> int:
        if v < 0:
            raise ValueError("danger_level must be >= 0")
        if v > 5:
            raise ValueError("danger_level must be <= 5")
        return v

    @field_validator("speed_modifier")
    @classmethod
    def speed_modifier_non_positive(cls, v: int) -> int:
        if v > 0:
            raise ValueError("speed_modifier must be <= 0")
        return v

    @field_validator("maneuver_modifier")
    @classmethod
    def maneuver_modifier_non_positive(cls, v: int) -> int:
        if v > 0:
            raise ValueError("maneuver_modifier must be <= 0")
        return v

    @field_validator("rig_damage_per_beat")
    @classmethod
    def rig_damage_non_negative(cls, v: int) -> int:
        if v < 0:
            raise ValueError("rig_damage_per_beat must be >= 0")
        return v

    @field_validator("description")
    @classmethod
    def description_not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("description must not be blank")
        return v


# ---------------------------------------------------------------------------
# escalate_terrain — terrain gets worse each beat
# ---------------------------------------------------------------------------


def _danger_for_beat(beat: int, phase: ChasePhase) -> int:
    """Calculate danger level from beat number and phase."""
    if phase == ChasePhase.CLIMAX:
        return 5
    if beat <= 2:
        return min(beat - 1, 1)
    if beat <= 4:
        return 2
    if beat <= 6:
        return 3
    return 4


def _hazards_for_danger(danger: int) -> list[TerrainHazard]:
    """Pick hazards based on danger level."""
    if danger <= 1:
        return []
    count = min(danger - 1, len(_HAZARD_LIST))
    return _HAZARD_LIST[:count]


def escalate_terrain(
    beat: int, threat: TerrainThreat, phase: ChasePhase
) -> TerrainThreat:
    """Produce a new TerrainThreat reflecting escalated terrain for this beat.

    Does not mutate the input threat.
    """
    if phase == ChasePhase.RESOLUTION:
        new_danger = max(threat.danger_level - 2, 1)
        return TerrainThreat(
            danger_level=new_danger,
            active_hazards=threat.active_hazards[:1] if threat.active_hazards else [],
            speed_modifier=0 if new_danger <= 1 else -(new_danger // 2),
            maneuver_modifier=0 if new_danger <= 1 else -(new_danger // 3),
            rig_damage_per_beat=0,
            description=_DESCRIPTIONS.get(new_danger, _DESCRIPTIONS[1]),
        )

    danger = _danger_for_beat(beat, phase)
    # Don't go below current danger (terrain doesn't un-escalate mid-chase)
    danger = max(danger, threat.danger_level)
    danger = min(danger, 5)

    hazards = _hazards_for_danger(danger)
    if phase == ChasePhase.CLIMAX and len(hazards) < len(_HAZARD_LIST):
        # Add extra hazards during climax
        extra = [h for h in _HAZARD_LIST if h not in hazards]
        hazards = hazards + extra[:2]

    speed_mod = -(danger // 2)
    maneuver_mod = -(danger // 3) if danger >= 2 else 0
    rig_dmg = max(0, danger - 2)

    return TerrainThreat(
        danger_level=danger,
        active_hazards=hazards,
        speed_modifier=speed_mod,
        maneuver_modifier=maneuver_mod,
        rig_damage_per_beat=rig_dmg,
        description=_DESCRIPTIONS.get(danger, _DESCRIPTIONS[5]),
    )


# ---------------------------------------------------------------------------
# terrain_decision_point — forced choices from terrain danger
# ---------------------------------------------------------------------------


def terrain_decision_point(
    threat: TerrainThreat, state: Any
) -> DecisionPoint | None:
    """Generate a route decision when terrain danger is high.

    No decisions during RESOLUTION or when danger < 3.
    """
    if state.phase == ChasePhase.RESOLUTION:
        return None

    if threat.danger_level < 3:
        return None

    hazard_names = ", ".join(h.value.replace("_", " ") for h in threat.active_hazards)
    prompt = (
        f"The terrain ahead is treacherous — {threat.description} "
        f"Hazards: {hazard_names}. Choose your route."
    )

    options = [
        DecisionOption(
            label="Push through the hazard — risky but fast",
            separation_delta=1,
            risk="Rig takes heavy damage from terrain",
        ),
        DecisionOption(
            label="Take the safer detour — slower but intact",
            separation_delta=-1,
            risk="Pursuers close the gap",
        ),
        DecisionOption(
            label="Find an alternate path through the terrain",
            separation_delta=0,
            risk="Unknown dangers on the new route",
        ),
    ]

    return DecisionPoint(prompt=prompt, options=options)


# ---------------------------------------------------------------------------
# format_terrain_context — narrator-injectable context block
# ---------------------------------------------------------------------------


def _severity_label(danger: int) -> str:
    """Map danger level to severity language."""
    if danger <= 1:
        return "minor"
    if danger <= 2:
        return "moderate"
    if danger <= 3:
        return "serious"
    if danger <= 4:
        return "severe"
    return "catastrophic"


def format_terrain_context(threat: TerrainThreat) -> str:
    """Build narrator context block from terrain state.

    Returns empty string when terrain is calm (danger 0).
    Wrapped in <!-- START/END: terrain --> boundary markers.
    """
    if threat.danger_level == 0:
        return ""

    lines: list[str] = [
        "<!-- START: terrain -->",
        "[TERRAIN STATUS]",
    ]

    # Severity
    lines.append(f"Severity: {_severity_label(threat.danger_level)}")

    # Description
    lines.append(f"Conditions: {threat.description}")

    # Hazards
    if threat.active_hazards:
        hazard_names = ", ".join(h.value.replace("_", " ") for h in threat.active_hazards)
        lines.append(f"Active hazards: {hazard_names}")

    # Modifiers
    if threat.speed_modifier != 0 or threat.maneuver_modifier != 0:
        mod_parts = []
        if threat.speed_modifier != 0:
            mod_parts.append(f"speed {threat.speed_modifier}")
        if threat.maneuver_modifier != 0:
            mod_parts.append(f"maneuver control {threat.maneuver_modifier}")
        lines.append(f"Penalties: {', '.join(mod_parts)}")

    # Rig damage
    if threat.rig_damage_per_beat > 0:
        lines.append(f"Rig damage per beat: {threat.rig_damage_per_beat}")

    # Tone guidance based on severity
    if threat.danger_level >= 4:
        lines.append(
            "TONE: Apocalyptic. The terrain itself is trying to kill them. "
            "Narrate the environment as an active antagonist — collapsing, burning, "
            "flooding. Every second in this terrain costs something."
        )
    elif threat.danger_level >= 3:
        lines.append(
            "TONE: Dangerous. The road fights them at every turn. Show the crew "
            "struggling against the environment — dodging hazards, gripping for control."
        )
    else:
        lines.append(
            "TONE: Tense. The terrain is getting rough. Mention the slow deterioration "
            "of conditions — the road narrows, visibility drops, surfaces grow treacherous."
        )

    lines.append("<!-- END: terrain -->")
    return "\n".join(lines)

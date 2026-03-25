"""Chase attrition — progressive loss during extended chases (Story 59-13).

Crew injuries, vehicle damage, supply depletion escalate as chases drag on.
Generates narrator cues and can force player decision points.

Builds on ChaseState/ChaseBeat from sidequest.game.chase (59-1),
RigStats from sidequest.game.chase_rig (59-5).

Epic: sprint/epic-59.yaml
"""

from __future__ import annotations

import enum

from pydantic import BaseModel, field_validator, model_validator

from sidequest.game.chase import ChasePhase, ChaseState, DecisionOption, DecisionPoint


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------


class AttritionType(str, enum.Enum):
    CREW_INJURY = "crew_injury"
    VEHICLE_DAMAGE = "vehicle_damage"
    SUPPLY_LOSS = "supply_loss"
    CREW_DEATH = "crew_death"


class AttritionSeverity(str, enum.Enum):
    MINOR = "minor"
    MODERATE = "moderate"
    SEVERE = "severe"
    CRITICAL = "critical"


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------


class AttritionEvent(BaseModel):
    """A single loss event during a chase beat."""

    beat_number: int
    attrition_type: AttritionType
    severity: AttritionSeverity
    description: str

    @field_validator("beat_number")
    @classmethod
    def beat_number_non_negative(cls, v: int) -> int:
        if v < 0:
            raise ValueError("beat_number must be >= 0")
        return v

    @field_validator("description")
    @classmethod
    def description_not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("description must not be blank")
        return v


class AttritionTracker(BaseModel):
    """Cumulative loss state during a chase."""

    crew_count: int
    crew_injured: int = 0
    crew_dead: int = 0
    supplies: int = 100
    events: list[AttritionEvent] = []

    @field_validator("crew_count")
    @classmethod
    def crew_count_positive(cls, v: int) -> int:
        if v <= 0:
            raise ValueError("crew_count must be > 0")
        return v

    @field_validator("supplies")
    @classmethod
    def supplies_in_range(cls, v: int) -> int:
        if v < 0:
            raise ValueError("supplies must be >= 0")
        if v > 100:
            raise ValueError("supplies must be <= 100")
        return v

    @model_validator(mode="after")
    def injured_dead_within_crew(self) -> AttritionTracker:
        if self.crew_injured + self.crew_dead > self.crew_count:
            raise ValueError("injured + dead cannot exceed crew_count")
        return self

    @property
    def total_losses(self) -> int:
        return self.crew_injured + self.crew_dead

    @property
    def able_crew(self) -> int:
        return self.crew_count - self.crew_injured - self.crew_dead

    @property
    def attrition_ratio(self) -> float:
        return self.total_losses / self.crew_count


# ---------------------------------------------------------------------------
# Severity levels indexed by position
# ---------------------------------------------------------------------------

_SEVERITIES = [
    AttritionSeverity.MINOR,
    AttritionSeverity.MODERATE,
    AttritionSeverity.SEVERE,
    AttritionSeverity.CRITICAL,
]

# Descriptions by type and severity
_DESCRIPTIONS: dict[AttritionType, dict[AttritionSeverity, str]] = {
    AttritionType.CREW_INJURY: {
        AttritionSeverity.MINOR: "A crew member is bruised by flying debris.",
        AttritionSeverity.MODERATE: "A crew member takes a hard hit and staggers.",
        AttritionSeverity.SEVERE: "A crew member is badly wounded by shrapnel.",
        AttritionSeverity.CRITICAL: "A crew member collapses from critical injuries.",
    },
    AttritionType.VEHICLE_DAMAGE: {
        AttritionSeverity.MINOR: "The hull groans under strain.",
        AttritionSeverity.MODERATE: "A panel tears loose, exposing the frame.",
        AttritionSeverity.SEVERE: "The axle groans and buckles under impact.",
        AttritionSeverity.CRITICAL: "The engine coughs black smoke — catastrophic damage.",
    },
    AttritionType.SUPPLY_LOSS: {
        AttritionSeverity.MINOR: "A crate shifts and spills some contents.",
        AttritionSeverity.MODERATE: "Cargo straps snap — supplies tumble into the dust.",
        AttritionSeverity.SEVERE: "A whole pallet of supplies is lost to the chase.",
        AttritionSeverity.CRITICAL: "The cargo hold breaches — most supplies are gone.",
    },
    AttritionType.CREW_DEATH: {
        AttritionSeverity.MINOR: "A crew member is struck and falls still.",
        AttritionSeverity.MODERATE: "A crew member doesn't get back up.",
        AttritionSeverity.SEVERE: "A crew member is killed in the chaos.",
        AttritionSeverity.CRITICAL: "A devastating blow claims a life.",
    },
}


# ---------------------------------------------------------------------------
# attrition_for_beat — generate attrition events per chase beat
# ---------------------------------------------------------------------------


def _severity_for_beat(beat: int, phase: ChasePhase, rig_ratio: float) -> AttritionSeverity:
    """Pick severity based on beat number, phase, and rig health."""
    # Base index from beat progression
    if beat <= 4:
        idx = 0
    elif beat <= 6:
        idx = 1
    elif beat <= 8:
        idx = 2
    else:
        idx = 3

    # CLIMAX bumps severity
    if phase == ChasePhase.CLIMAX and idx < 3:
        idx += 1

    # Damaged rig bumps severity
    if rig_ratio < 0.3 and idx < 3:
        idx += 1

    return _SEVERITIES[min(idx, 3)]


def attrition_for_beat(tracker: AttritionTracker, state: ChaseState) -> list[AttritionEvent]:
    """Generate attrition events for a given chase beat.

    No attrition on beats 1-2 or during RESOLUTION.
    Escalates with beat number; CLIMAX and damaged rig worsen outcomes.
    Respects boundaries (no crew injury when all down, no supply loss at zero).
    """
    beat = state.beat_number

    # No attrition early or during resolution
    if beat <= 2:
        return []
    if state.phase == ChasePhase.RESOLUTION:
        return []

    rig_ratio = 1.0
    if state.rig and state.rig.max_rig_hp > 0:
        rig_ratio = state.rig.rig_hp / state.rig.max_rig_hp

    severity = _severity_for_beat(beat, state.phase, rig_ratio)
    events: list[AttritionEvent] = []

    # Always try to generate at least one event
    # Determine which types are available
    can_injure = tracker.able_crew > 0
    can_supply = tracker.supplies > 0

    # Primary event — crew or supply
    if can_injure:
        events.append(AttritionEvent(
            beat_number=beat,
            attrition_type=AttritionType.CREW_INJURY,
            severity=severity,
            description=_DESCRIPTIONS[AttritionType.CREW_INJURY][severity],
        ))

    if can_supply:
        events.append(AttritionEvent(
            beat_number=beat,
            attrition_type=AttritionType.SUPPLY_LOSS,
            severity=severity,
            description=_DESCRIPTIONS[AttritionType.SUPPLY_LOSS][severity],
        ))

    # Vehicle damage when rig is hurting
    if rig_ratio < 0.5:
        events.append(AttritionEvent(
            beat_number=beat,
            attrition_type=AttritionType.VEHICLE_DAMAGE,
            severity=severity,
            description=_DESCRIPTIONS[AttritionType.VEHICLE_DAMAGE][severity],
        ))

    # Higher beats / climax produce additional events
    if beat >= 7 or state.phase == ChasePhase.CLIMAX:
        if can_injure:
            extra_sev = _SEVERITIES[min(_SEVERITIES.index(severity) + 1, 3)]
            events.append(AttritionEvent(
                beat_number=beat,
                attrition_type=AttritionType.CREW_INJURY,
                severity=extra_sev,
                description=_DESCRIPTIONS[AttritionType.CREW_INJURY][extra_sev],
            ))

    # If nothing was possible (all crew down, no supplies), return empty
    # but vehicle damage from rig may still exist
    return events


# ---------------------------------------------------------------------------
# attrition_decision_point — forced choices from attrition pressure
# ---------------------------------------------------------------------------


def attrition_decision_point(
    tracker: AttritionTracker, state: ChaseState
) -> DecisionPoint | None:
    """Generate a decision point when attrition reaches critical thresholds.

    Triggers when >= 50% crew down (injured + dead) or supplies <= 10.
    No decisions during RESOLUTION.
    """
    if state.phase == ChasePhase.RESOLUTION:
        return None

    crew_threshold = tracker.attrition_ratio >= 0.5
    supply_threshold = tracker.supplies <= 10

    if not crew_threshold and not supply_threshold:
        return None

    # Build prompt referencing losses
    if crew_threshold and supply_threshold:
        prompt = (
            f"Your crew is battered — {tracker.crew_injured} wounded, "
            f"{tracker.crew_dead} lost — and supplies are nearly gone. "
            "What do you do?"
        )
    elif crew_threshold:
        prompt = (
            f"With {tracker.crew_injured} crew injured and {tracker.crew_dead} dead, "
            "your people are hurting. You must make a hard choice."
        )
    else:
        prompt = (
            f"Supplies are critically low at {tracker.supplies}%. "
            "The crew looks to you for a decision."
        )

    options = [
        DecisionOption(
            label="Push through — accept the losses and keep running",
            separation_delta=0,
            risk="More crew may fall; supplies will run out",
        ),
        DecisionOption(
            label="Slow down — tend to the wounded, conserve what's left",
            separation_delta=-1,
            risk="Pursuers close the gap",
        ),
        DecisionOption(
            label="Dump cargo — lighten the load and run faster",
            separation_delta=1,
            risk="Lose remaining supplies entirely",
        ),
    ]

    return DecisionPoint(prompt=prompt, options=options)


# ---------------------------------------------------------------------------
# format_attrition_context — narrator-injectable context block
# ---------------------------------------------------------------------------


def format_attrition_context(tracker: AttritionTracker) -> str:
    """Build narrator context block from attrition state.

    Returns empty string when no losses. Wrapped in
    ``<!-- START/END: attrition -->`` boundary markers.
    """
    has_crew_losses = tracker.crew_injured > 0 or tracker.crew_dead > 0
    has_supply_losses = tracker.supplies < 100
    has_events = len(tracker.events) > 0

    if not has_crew_losses and not has_supply_losses and not has_events:
        return ""

    lines: list[str] = [
        "<!-- START: attrition -->",
        "[ATTRITION STATUS]",
    ]

    # Crew status
    if has_crew_losses:
        lines.append(
            f"Crew: {tracker.able_crew} able / {tracker.crew_injured} wounded / "
            f"{tracker.crew_dead} dead (of {tracker.crew_count})"
        )

    # Supply status
    if has_supply_losses:
        if tracker.supplies <= 10:
            lines.append(f"Supplies: {tracker.supplies}% — CRITICAL, nearly exhausted")
        elif tracker.supplies <= 40:
            lines.append(f"Supplies: {tracker.supplies}% — low and dwindling")
        else:
            lines.append(f"Supplies: {tracker.supplies}% — diminished")

    # Severity tone
    ratio = tracker.attrition_ratio
    if ratio >= 0.5 or tracker.supplies <= 10:
        lines.append(
            "TONE: Desperate. The convoy is falling apart. Every moment costs more. "
            "Narrate the weight of accumulated loss — exhaustion, fear, dwindling hope."
        )
    elif ratio >= 0.25 or tracker.supplies <= 40:
        lines.append(
            "TONE: Strained. The chase is taking its toll. Show the crew struggling, "
            "injuries slowing them down, supplies running low."
        )
    else:
        lines.append(
            "TONE: Tense. Minor losses so far, but the pressure is building."
        )

    # Recent events
    if has_events:
        recent = tracker.events[-3:]  # Last 3 events
        lines.append("Recent losses:")
        for evt in recent:
            lines.append(f"  - [{evt.severity.value}] {evt.description}")

    lines.append("<!-- END: attrition -->")

    return "\n".join(lines)

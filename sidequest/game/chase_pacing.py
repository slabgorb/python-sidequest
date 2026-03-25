"""Chase pacing — chase tempo talks to scene weight system (Story 59-12).

Wires the chase engine into the scene weight gating from Epic 18-6.
Chases are heavy scenes. Chase aftermath is a heavy scene. Quiet follows loud.
The scene scheduler should never schedule another high-intensity scene
immediately after a chase.

Epic: sprint/epic-59.yaml
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel

from sidequest.game.chase import ChaseOutcome, ChasePhase, ChaseState


# ---------------------------------------------------------------------------
# Phase weight mapping — monotonically increases through CLIMAX
# ---------------------------------------------------------------------------

_PHASE_WEIGHTS: dict[ChasePhase, float] = {
    ChasePhase.SETUP: 0.70,
    ChasePhase.OPENING: 0.75,
    ChasePhase.ESCALATION: 0.80,
    ChasePhase.CLIMAX: 0.95,
    ChasePhase.RESOLUTION: 0.70,
}

_PHASE_LABELS: dict[ChasePhase, str] = {
    ChasePhase.SETUP: "heavy — chase beginning",
    ChasePhase.OPENING: "heavy — chase underway",
    ChasePhase.ESCALATION: "heavy — chase escalating",
    ChasePhase.CLIMAX: "heavy — chase climax",
    ChasePhase.RESOLUTION: "heavy — chase winding down",
}

# Outcome severity bonus for aftermath weight
_OUTCOME_BONUS: dict[ChaseOutcome, float] = {
    ChaseOutcome.CRASHED: 0.10,
    ChaseOutcome.CAUGHT: 0.05,
    ChaseOutcome.ESCAPE: 0.00,
    ChaseOutcome.ABANDONED: 0.00,
}


# ---------------------------------------------------------------------------
# ChaseSceneWeight — weight data for the pacing system
# ---------------------------------------------------------------------------


class ChaseSceneWeight(BaseModel):
    """Weight data produced by the chase pacing system."""

    value: float
    label: str
    source: str


# ---------------------------------------------------------------------------
# chase_scene_weight — weight from active chase state
# ---------------------------------------------------------------------------


def chase_scene_weight(state: ChaseState) -> ChaseSceneWeight:
    """Compute scene weight from the current chase state.

    Returns a zero-weight result when not in chase. During an active chase,
    the weight is determined by chase phase and influenced by drama_weight.
    """
    if not state.in_chase:
        return ChaseSceneWeight(value=0.0, label="none", source="chase")

    base = _PHASE_WEIGHTS.get(state.phase, 0.7)
    drama_bonus = (state.drama_weight or 0.0) * 0.1
    value = min(1.0, base + drama_bonus)
    label = _PHASE_LABELS.get(state.phase, "heavy")

    return ChaseSceneWeight(value=value, label=label, source="chase")


# ---------------------------------------------------------------------------
# chase_aftermath_weight — post-chase scene weight
# ---------------------------------------------------------------------------


def chase_aftermath_weight(state: ChaseState) -> ChaseSceneWeight:
    """Compute aftermath weight after a chase resolves.

    Always heavy (>= 0.7). Scales with outcome severity and chase length.
    """
    base = 0.75
    outcome_bonus = _OUTCOME_BONUS.get(state.outcome, 0.0) if state.outcome else 0.0
    beat_bonus = min(0.15, state.beat_number * 0.02)
    value = min(1.0, base + outcome_bonus + beat_bonus)

    return ChaseSceneWeight(
        value=value,
        label="heavy aftermath — recovery needed",
        source="chase_aftermath",
    )


# ---------------------------------------------------------------------------
# ChaseWeightHistory — session-scoped chase weight tracking
# ---------------------------------------------------------------------------


class ChaseWeightHistory(BaseModel):
    """Tracks chase scene weights across the session for cooldown calculation."""

    entries: list[dict[str, Any]] = []


def record_chase_weight(
    history: ChaseWeightHistory,
    beat_number: int,
    weight_value: float,
) -> None:
    """Append a chase weight record to the history."""
    history.entries.append({
        "beat_number": beat_number,
        "weight_value": weight_value,
    })


def beats_since_last_chase(
    history: ChaseWeightHistory,
    current_beat: int,
) -> int | None:
    """Return the number of beats since the last recorded chase, or None."""
    if not history.entries:
        return None
    last = history.entries[-1]
    return current_beat - last["beat_number"]


# ---------------------------------------------------------------------------
# should_suppress_high_intensity — cooldown gating
# ---------------------------------------------------------------------------


def should_suppress_high_intensity(
    history: ChaseWeightHistory,
    current_beat: int,
) -> bool:
    """Check whether high-intensity scenes should be suppressed.

    Cooldown period scales with the weight of the last chase — heavier chases
    need more breathing room.
    """
    if not history.entries:
        return False

    last = history.entries[-1]
    distance = current_beat - last["beat_number"]
    weight = last["weight_value"]
    cooldown = round(weight * 5) + 1

    return distance < cooldown


# ---------------------------------------------------------------------------
# chase_pacing_signal — multi-beat pacing data
# ---------------------------------------------------------------------------


def chase_pacing_signal(state: ChaseState) -> dict[str, Any]:
    """Build a pacing signal dict for the scene scheduler.

    Includes weight, phase, beat number, and whether to suppress other
    high-intensity systems during this chase beat.
    """
    if not state.in_chase:
        return {
            "weight": 0.0,
            "phase": None,
            "beat_number": 0,
            "suppress_other_intensity": False,
        }

    weight = chase_scene_weight(state)
    suppress = state.phase in (ChasePhase.CLIMAX, ChasePhase.ESCALATION)

    return {
        "weight": weight.value,
        "phase": state.phase.value,
        "beat_number": state.beat_number,
        "suppress_other_intensity": suppress,
    }


# ---------------------------------------------------------------------------
# format_pacing_context — narrator-injectable context block
# ---------------------------------------------------------------------------


def format_pacing_context(weight: ChaseSceneWeight) -> str:
    """Build a narrator-injectable pacing context block.

    Returns empty string for zero-weight (nothing to inject).
    """
    if weight.value == 0.0:
        return ""

    lines: list[str] = [
        "<!-- START: chase_pacing -->",
        "[CHASE PACING]",
        f"Weight: {round(weight.value, 2)} ({weight.label})",
        f"Source: {weight.source}",
    ]

    if weight.source == "chase_aftermath":
        lines.append(
            "Aftermath: This is a heavy scene. Allow the characters to breathe, "
            "settle, and recover before the next high-intensity moment."
        )

    lines.append("<!-- END: chase_pacing -->")

    return "\n".join(lines)

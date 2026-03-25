"""Chase cinematography — narrator rendering modes for chase beats (Story 59-2).

Maps ChasePhase + drama_weight to camera angles, pacing instructions, and
prose style for narrator prompt injection. Follows the format_trope_context
and drama_weight_to_pacing_hint patterns.

Epic: sprint/epic-59.yaml
"""

from __future__ import annotations

from dataclasses import dataclass

from sidequest.game.chase import ChasePhase, ChaseState, DecisionPoint
from sidequest.game.chase_rig import format_rig_context


# ---------------------------------------------------------------------------
# Rendering Mode
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ChaseRenderingMode:
    """Camera angle, narrative pace, and prose style for a chase phase."""

    camera: str
    pace: str
    style: str


_PHASE_MODES: dict[ChasePhase, ChaseRenderingMode] = {
    ChasePhase.SETUP: ChaseRenderingMode(
        camera="Wide establishing shot",
        pace="Slow, anticipatory",
        style="Set the scene — describe the environment and the tension before the chase begins.",
    ),
    ChasePhase.OPENING: ChaseRenderingMode(
        camera="Wide tracking shot",
        pace="Brisk, building momentum",
        style="Establish the chase geography. Show both pursuer and quarry in motion.",
    ),
    ChasePhase.ESCALATION: ChaseRenderingMode(
        camera="Tight tracking shot",
        pace="Rapid, breathless",
        style="Rising tension — shorter sentences, sensory overload, obstacles loom.",
    ),
    ChasePhase.CLIMAX: ChaseRenderingMode(
        camera="Close-up, slow-motion beats",
        pace="Peak intensity, every second counts",
        style="Full cinematic treatment — the camera slows, stakes are visceral, details matter.",
    ),
    ChasePhase.RESOLUTION: ChaseRenderingMode(
        camera="Wide pull-back shot",
        pace="Slowing, settling",
        style="Denouement — catch breath, survey aftermath, let the tension drain.",
    ),
}


def rendering_mode_for_phase(phase: ChasePhase) -> ChaseRenderingMode:
    """Look up the rendering mode for a chase phase."""
    return _PHASE_MODES[phase]


# ---------------------------------------------------------------------------
# Pacing Hint
# ---------------------------------------------------------------------------


def chase_pacing_hint(drama_weight: float | None, phase: ChasePhase) -> str:
    """Map drama_weight + chase phase to narrator pacing instructions.

    Extends combat's drama_weight_to_pacing_hint with chase-specific
    camera direction and phase-aware style.
    """
    mode = rendering_mode_for_phase(phase)

    if phase == ChasePhase.RESOLUTION:
        return (
            f"Pacing: 2-3 sentences. Let the aftermath settle — slower pace, "
            f"pull back the camera. Pace: {mode.pace}. Camera: {mode.camera}. {mode.style}"
        )

    if drama_weight is None:
        return (
            f"Pacing: 2-3 sentences. Standard chase narration. "
            f"Pace: {mode.pace}. Camera: {mode.camera}. {mode.style}"
        )

    if drama_weight < 0.30:
        return (
            f"Pacing: 1-2 sentences. Brief, punchy chase narration. "
            f"Pace: {mode.pace}. Camera: {mode.camera}. {mode.style}"
        )

    if drama_weight <= 0.50:
        return (
            f"Pacing: 2-3 sentences. Standard chase flow with rising tension. "
            f"Pace: {mode.pace}. Camera: {mode.camera}. {mode.style}"
        )

    if drama_weight <= 0.70:
        return (
            f"Pacing: 3-4 sentences. Rising tension — track the action closely. "
            f"Pace: {mode.pace}. Camera: {mode.camera}. {mode.style}"
        )

    return (
        f"Pacing: 4-6 sentences. Full cinematic treatment — the camera angle "
        f"shifts to {mode.camera.lower()}, every detail matters. "
        f"Pace: {mode.pace}. {mode.style}"
    )


# ---------------------------------------------------------------------------
# Format Decision Prompt
# ---------------------------------------------------------------------------


def format_decision_prompt(decision: DecisionPoint | None) -> str:
    """Render a decision point as numbered options for player display.

    Returns empty string when decision is None.
    """
    if decision is None:
        return ""

    lines = [decision.prompt, ""]
    for i, opt in enumerate(decision.options, 1):
        label = f"  {i}. {opt.label}"
        if opt.risk:
            label += f" [Risk: {opt.risk}]"
        lines.append(label)

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Format Chase Context
# ---------------------------------------------------------------------------


def format_chase_context(state: ChaseState) -> str:
    """Build a narrator-injectable context block from ChaseState.

    Returns empty string when not in chase. Wrapped in
    ``<!-- START/END: chase -->`` boundary markers.
    """
    if not state.in_chase:
        return ""

    mode = rendering_mode_for_phase(state.phase)
    lines: list[str] = [
        "<!-- START: chase -->",
        "[ACTIVE CHASE]",
        f"Pursuer: {state.pursuer}",
        f"Quarry: {state.quarry}",
        f"Separation: {state.separation}",
        f"Phase: {state.phase.value}",
    ]

    if state.terrain_tags:
        lines.append(f"Terrain: {', '.join(state.terrain_tags)}")

    if state.outcome is not None:
        lines.append(f"Outcome: {state.outcome.value}")

    lines.append("")
    lines.append(f"[Camera: {mode.camera}]")
    lines.append(f"[Pace: {mode.pace}]")
    lines.append(f"[Style: {mode.style}]")

    hint = chase_pacing_hint(state.drama_weight, state.phase)
    if state.drama_weight is not None:
        lines.append(f"Drama weight: {state.drama_weight}")
    lines.append(hint)

    if state.beats:
        latest = state.beats[-1]
        lines.append("")
        lines.append(f"[Latest beat: {latest.event} — {latest.stakes}]")

    if state.active_decision is not None:
        lines.append("")
        lines.append("[Pending decision]")
        lines.append(format_decision_prompt(state.active_decision))

    if state.rig is not None:
        lines.append("")
        lines.append(format_rig_context(state.rig))

    lines.append("<!-- END: chase -->")
    return "\n".join(lines)

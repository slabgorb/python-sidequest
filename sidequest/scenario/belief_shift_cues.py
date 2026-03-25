"""Belief shift narrator cues — observable NPC behavior changes.

Maps belief state deltas to narrator-injectable behavioral descriptions
so players can observe the effects of their manipulation/persuasion.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from sidequest.scenario.belief import BeliefState


class BehavioralDelta(BaseModel):
    """Captures the shape of belief change between two snapshots."""

    npc_id: str
    new_claims_count: int = 0
    new_contradictions_count: int = 0
    suspicion_delta: float = 0.0
    credibility_shift: float = 0.0
    magnitude: float = 0.0


class BeliefShiftCue(BaseModel):
    """A single narrator cue describing observable NPC behavior change."""

    npc_id: str
    description: str
    behavioral_direction: str
    intensity: str


def _max_suspicion(bs: BeliefState) -> float:
    """Return the highest suspicion confidence, or 0.0 if none."""
    if not bs.suspicions:
        return 0.0
    return max(s.confidence for s in bs.suspicions)


def _player_credibility(bs: BeliefState) -> float:
    """Return player credibility, defaulting to 0.5."""
    return bs.credibility.get("player", 0.5)


def compute_behavioral_delta(
    npc_id: str,
    before: BeliefState | None,
    after: BeliefState,
) -> BehavioralDelta:
    """Compute the behavioral delta between two belief state snapshots."""
    if before is None:
        before = BeliefState()

    new_claims = len(after.player_claims) - len(before.player_claims)
    new_contradictions = len(after.contradictions) - len(before.contradictions)
    susp_delta = _max_suspicion(after) - _max_suspicion(before)
    cred_shift = _player_credibility(after) - _player_credibility(before)

    magnitude = (
        abs(new_claims) * 0.15
        + abs(new_contradictions) * 0.2
        + abs(susp_delta)
        + abs(cred_shift)
    )

    return BehavioralDelta(
        npc_id=npc_id,
        new_claims_count=max(new_claims, 0),
        new_contradictions_count=max(new_contradictions, 0),
        suspicion_delta=susp_delta,
        credibility_shift=cred_shift,
        magnitude=magnitude,
    )


def _intensity_from_magnitude(magnitude: float) -> str:
    """Map magnitude to intensity level."""
    if magnitude >= 0.6:
        return "dramatic"
    if magnitude >= 0.3:
        return "moderate"
    return "subtle"


class BeliefShiftCueGenerator:
    """Generates narrator cues from behavioral deltas."""

    def generate(self, delta: BehavioralDelta) -> list[BeliefShiftCue]:
        """Map a BehavioralDelta to a list of BeliefShiftCues."""
        cues: list[BeliefShiftCue] = []
        intensity = _intensity_from_magnitude(delta.magnitude)

        # Trusted claims → cooperative
        if delta.new_claims_count > 0 and delta.new_contradictions_count == 0:
            cues.append(BeliefShiftCue(
                npc_id=delta.npc_id,
                description=(
                    f"{delta.npc_id} seems more willing to engage and share information"
                ),
                behavioral_direction="cooperative",
                intensity=intensity,
            ))

        # Contradictions → suspicious/guarded
        if delta.new_contradictions_count > 0:
            cues.append(BeliefShiftCue(
                npc_id=delta.npc_id,
                description=(
                    f"{delta.npc_id} narrows their eyes and chooses words more carefully"
                ),
                behavioral_direction="suspicious",
                intensity=intensity,
            ))

        # Credibility erosion → dismissive/hostile
        if delta.credibility_shift < -0.15:
            direction = "hostile" if delta.credibility_shift < -0.3 else "dismissive"
            cues.append(BeliefShiftCue(
                npc_id=delta.npc_id,
                description=(
                    f"{delta.npc_id} regards you with open distrust"
                ),
                behavioral_direction=direction,
                intensity=intensity,
            ))

        # New suspicion → watchful/tense
        if delta.suspicion_delta > 0.0:
            cues.append(BeliefShiftCue(
                npc_id=delta.npc_id,
                description=(
                    f"{delta.npc_id} grows watchful, attention sharpening"
                ),
                behavioral_direction="watchful",
                intensity=intensity,
            ))

        return cues


def format_belief_shift_cues_for_narrator(cues: list[BeliefShiftCue]) -> str:
    """Format cues into a narrator-injectable block."""
    if not cues:
        return ""

    lines = ["[BEHAVIOR SHIFT]"]
    lines.append(
        "Describe these behavioral changes naturally in the narration. "
        "Do not reference game mechanics — weave them into the scene."
    )
    lines.append("")

    for cue in cues:
        lines.append(f"NPC: {cue.npc_id}")
        lines.append(f"  Direction: {cue.behavioral_direction} ({cue.intensity})")
        lines.append(f"  {cue.description}")
        lines.append("")

    return "\n".join(lines)

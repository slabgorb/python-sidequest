"""Per-NPC knowledge bubble — what each NPC believes to be true."""

from __future__ import annotations

from pydantic import BaseModel, Field

from sidequest.genre.models import ScenarioNpc


class Claim(BaseModel):
    """A statement made by a player (or another NPC) to this NPC."""

    source: str
    content: str
    scene_number: int
    believed: bool = True


class Suspicion(BaseModel):
    """An NPC's suspicion about another NPC."""

    target_npc_id: str
    confidence: float = Field(ge=0.0, le=1.0)
    basis: str


class Contradiction(BaseModel):
    """A detected conflict between a claim and a known fact or another claim."""

    claim_content: str
    contradicts: str
    detected_at_scene: int


class BeliefState(BaseModel):
    """Per-NPC knowledge bubble — what this NPC believes to be true."""

    facts: list[str] = Field(default_factory=list)
    suspicions: list[Suspicion] = Field(default_factory=list)
    player_claims: list[Claim] = Field(default_factory=list)
    contradictions: list[Contradiction] = Field(default_factory=list)
    credibility: dict[str, float] = Field(default_factory=dict)


def build_initial_beliefs(npc: ScenarioNpc, *, is_guilty: bool) -> BeliefState:
    """Build a BeliefState from NPC YAML initial_beliefs + role overlay.

    Merges the role-agnostic initial_beliefs with role-specific facts:
    - Guilty NPC gets when_guilty.truth
    - Innocent NPC gets when_innocent.actual_activity
    """
    facts: list[str] = []
    suspicions: list[Suspicion] = []

    if npc.initial_beliefs is not None:
        facts.extend(npc.initial_beliefs.facts)
        for susp in npc.initial_beliefs.suspicions:
            suspicions.append(
                Suspicion(
                    target_npc_id=susp.target,
                    confidence=susp.confidence,
                    basis=susp.basis,
                )
            )

    if is_guilty:
        facts.append(npc.when_guilty.truth)
    else:
        facts.append(npc.when_innocent.actual_activity)

    return BeliefState(facts=facts, suspicions=suspicions)

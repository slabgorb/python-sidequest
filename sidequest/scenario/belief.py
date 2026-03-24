"""Per-NPC knowledge bubble — what each NPC believes to be true."""

from __future__ import annotations

from pydantic import BaseModel, Field

from sidequest.genre.models import ScenarioNpc
from sidequest.scenario.format_helpers import escape_xml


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


def _confidence_label(confidence: float) -> str:
    """Map a confidence score to a human-readable label."""
    if confidence > 0.7:
        return "strong suspicion"
    if confidence > 0.4:
        return "moderate suspicion"
    return "vague feeling"


class BeliefState(BaseModel):
    """Per-NPC knowledge bubble — what this NPC believes to be true."""

    facts: list[str] = Field(default_factory=list)
    suspicions: list[Suspicion] = Field(default_factory=list)
    player_claims: list[Claim] = Field(default_factory=list)
    contradictions: list[Contradiction] = Field(default_factory=list)
    credibility: dict[str, float] = Field(default_factory=dict)

    def render_for_prompt(self) -> str:
        """Render this belief state as prompt text for NPC injection."""
        sections: list[str] = []

        if self.facts:
            lines = ["WHAT YOU KNOW FOR CERTAIN:"]
            for fact in self.facts:
                lines.append(f"- {escape_xml(fact)}")
            sections.append("\n".join(lines))

        if self.suspicions:
            lines = ["WHO YOU SUSPECT:"]
            for s in self.suspicions:
                label = _confidence_label(s.confidence)
                lines.append(
                    f"- {escape_xml(s.target_npc_id)} ({label}): "
                    f"{escape_xml(s.basis)}"
                )
            sections.append("\n".join(lines))

        believed = [c for c in self.player_claims if c.believed]
        doubted = [c for c in self.player_claims if not c.believed]

        if believed:
            lines = ["WHAT YOU'VE BEEN TOLD (and believe):"]
            for c in believed:
                lines.append(f"- {escape_xml(c.source)} said: {escape_xml(c.content)}")
            sections.append("\n".join(lines))

        if doubted:
            lines = ["WHAT YOU'VE BEEN TOLD (but doubt):"]
            for c in doubted:
                lines.append(
                    f"- {escape_xml(c.source)} claimed: "
                    f"{escape_xml(c.content)} [you don't buy this]"
                )
            sections.append("\n".join(lines))

        if self.contradictions:
            lines = ["THINGS THAT DON'T ADD UP:"]
            for ct in self.contradictions:
                lines.append(
                    f"- \"{escape_xml(ct.claim_content)}\" contradicts what you know: "
                    f"\"{escape_xml(ct.contradicts)}\""
                )
            sections.append("\n".join(lines))

        low_trust = {
            src: score
            for src, score in self.credibility.items()
            if score < 0.3
        }
        if low_trust:
            lines = ["PEOPLE YOU DON'T TRUST:"]
            for src, score in low_trust.items():
                pct = int(score * 100)
                lines.append(f"- {escape_xml(src)} (trust: {pct}%)")
            sections.append("\n".join(lines))

        return "\n\n".join(sections)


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

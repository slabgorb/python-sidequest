"""Per-NPC knowledge bubble — what each NPC believes to be true."""

from __future__ import annotations

from pydantic import BaseModel, Field, PrivateAttr

from sidequest.genre.models import ScenarioNpc
from sidequest.scenario.format_helpers import escape_xml

# --- Credibility constants ---------------------------------------------------
_DEFAULT_CREDIBILITY = 0.5
_CONTRADICTION_PENALTY = 0.15
_REINFORCEMENT_BONUS = 0.05
_SUSPICION_BOOST = 0.1

_STOP_WORDS = frozenset({
    "the", "was", "were", "are", "his", "her", "its", "our", "you",
    "for", "and", "but", "not", "all", "can", "did", "get", "got",
    "she", "him", "who", "how", "may", "too", "any", "own", "had",
    "has", "have", "been", "saw", "see", "also", "very", "just",
    "than", "them", "then", "that", "this", "from", "with", "into",
    "some", "like", "here", "what", "when", "where", "which", "about",
    "would", "could", "should", "after", "before", "being", "other",
    "there", "their",
})


def _significant_words(text: str) -> set[str]:
    """Extract significant words (len >= 3, not stop words) from text."""
    return {
        w for w in text.lower().split()
        if len(w) >= 3 and w not in _STOP_WORDS
    }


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
    _dirty: bool = PrivateAttr(default=False)

    def _mark_dirty(self) -> None:
        """Flag this belief state as having actionable changes."""
        self._dirty = True

    def has_actionable_change(self) -> bool:
        """True if beliefs changed enough to warrant action evaluation."""
        return self._dirty

    def mark_clean(self) -> None:
        """Reset the dirty flag after action evaluation."""
        self._dirty = False

    def receive_claim(
        self,
        source: str,
        content: str,
        scene_number: int,
    ) -> Claim:
        """Process an incoming claim from a player or NPC."""
        claim = Claim(
            source=source,
            content=content,
            scene_number=scene_number,
            believed=True,
        )

        # Detect contradictions against known facts
        new_contradictions = self._detect_contradictions(claim)
        if new_contradictions:
            claim.believed = False
            self.contradictions.extend(new_contradictions)

        # Check suspicion reinforcement (only if not contradicted)
        reinforced = (
            self._check_suspicion_reinforcement(claim)
            if not new_contradictions
            else False
        )

        # Update credibility
        if source not in self.credibility:
            self.credibility[source] = _DEFAULT_CREDIBILITY
        if new_contradictions:
            self.credibility[source] -= _CONTRADICTION_PENALTY * len(new_contradictions)
        if reinforced:
            self.credibility[source] += _REINFORCEMENT_BONUS
        self.credibility[source] = max(0.0, min(1.0, self.credibility[source]))

        self.player_claims.append(claim)
        self._mark_dirty()
        return claim

    def _detect_contradictions(self, claim: Claim) -> list[Contradiction]:
        """Heuristic contradiction detection via keyword/entity matching."""
        contradictions: list[Contradiction] = []
        claim_sig = _significant_words(claim.content)
        if not claim_sig:
            return contradictions

        for fact in self.facts:
            fact_sig = _significant_words(fact)
            # Require at least 2 shared significant words (entity overlap)
            shared = claim_sig & fact_sig
            if len(shared) < 2:
                continue
            # Both sides must have unique words (saying different things)
            fact_only = fact_sig - claim_sig
            claim_only = claim_sig - fact_sig
            if fact_only and claim_only:
                contradictions.append(
                    Contradiction(
                        claim_content=claim.content,
                        contradicts=fact,
                        detected_at_scene=claim.scene_number,
                    )
                )
        return contradictions

    def _check_suspicion_reinforcement(self, claim: Claim) -> bool:
        """Check if claim mentions a suspected NPC and boost confidence."""
        claim_words = set(claim.content.lower().split())
        reinforced = False
        for suspicion in self.suspicions:
            # Extract name segments from npc_id (e.g. "suspect_lucienne" → ["suspect", "lucienne"])
            segments = suspicion.target_npc_id.lower().split("_")
            if any(seg in claim_words for seg in segments if len(seg) >= 4):
                suspicion.confidence = min(1.0, suspicion.confidence + _SUSPICION_BOOST)
                reinforced = True
        return reinforced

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

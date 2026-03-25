"""NPC gossip propagation — beliefs spread between NPCs at scene boundaries.

NPCs who share a location exchange claims (not private facts), creating
emergent information asymmetry across the cast.  Information degrades
with each retelling (telephone-game effect).
"""

from __future__ import annotations

from collections import defaultdict

from pydantic import BaseModel, Field

from sidequest.scenario.belief import BeliefState, Claim


# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------

class GossipExchange(BaseModel):
    """Record of a single gossip transmission between two NPCs."""

    speaker: str
    listener: str
    claim_content: str


class GossipResult(BaseModel):
    """Summary of a single gossip propagation round."""

    exchanges: list[GossipExchange] = Field(default_factory=list)
    total_exchanges: int = 0
    scene_number: int = 0

    def format_for_narrator(self) -> str:
        """Produce a narrator-injectable summary block."""
        if not self.exchanges:
            return ""

        lines: list[str] = [f"[GOSSIP — Scene {self.scene_number}]"]
        for ex in self.exchanges:
            lines.append(
                f"- {ex.speaker} told {ex.listener}: \"{ex.claim_content}\""
            )
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Information degradation
# ---------------------------------------------------------------------------

def degrade_claim(content: str, generations: int = 1) -> str:
    """Degrade a claim through *generations* of retelling.

    Generation 0 → original unchanged.
    Each subsequent generation strips trailing detail words to simulate
    lost fidelity (telephone-game effect).
    """
    if generations <= 0:
        return content

    words = content.split()
    for _ in range(generations):
        # Each generation loses ~20 % of the words from the end
        trim = max(1, len(words) // 5)
        if len(words) - trim < 3:
            break
        words = words[: len(words) - trim]

    return " ".join(words)


# ---------------------------------------------------------------------------
# Engine
# ---------------------------------------------------------------------------

class GossipEngine:
    """Propagates beliefs between colocated NPCs at scene boundaries."""

    def propagate(
        self,
        beliefs: dict[str, BeliefState],
        locations: dict[str, str],
        scene_number: int,
    ) -> GossipResult:
        """Run one round of gossip among colocated NPCs.

        Returns a :class:`GossipResult` and mutates *beliefs* in place.
        """
        # Group NPCs by location
        groups: dict[str, list[str]] = defaultdict(list)
        for npc_id, loc in locations.items():
            if npc_id in beliefs:
                groups[loc].append(npc_id)

        exchanges: list[GossipExchange] = []

        for _loc, npc_ids in groups.items():
            if len(npc_ids) < 2:
                continue
            for speaker_id in npc_ids:
                speaker_bs = beliefs[speaker_id]
                shareable = self._shareable_claims(speaker_bs)
                if not shareable:
                    continue
                for listener_id in npc_ids:
                    if listener_id == speaker_id:
                        continue
                    listener_bs = beliefs[listener_id]
                    for claim in shareable:
                        if self._already_knows(listener_bs, claim):
                            continue
                        degraded = degrade_claim(claim.content, generations=1)
                        listener_bs.receive_claim(
                            source=speaker_id,
                            content=degraded,
                            scene_number=scene_number,
                        )
                        # Establish credibility for the gossip source
                        if speaker_id not in listener_bs.credibility:
                            listener_bs.credibility[speaker_id] = 0.5
                        exchanges.append(
                            GossipExchange(
                                speaker=speaker_id,
                                listener=listener_id,
                                claim_content=degraded,
                            )
                        )

        result = GossipResult(
            exchanges=exchanges,
            total_exchanges=len(exchanges),
            scene_number=scene_number,
        )
        return result

    # -- helpers -------------------------------------------------------------

    @staticmethod
    def _shareable_claims(bs: BeliefState) -> list[Claim]:
        """Return claims the NPC is willing to share (believed only)."""
        return [c for c in bs.player_claims if c.believed]

    @staticmethod
    def _already_knows(bs: BeliefState, claim: Claim) -> bool:
        """True if the listener already has a claim with the same content."""
        existing = {c.content for c in bs.player_claims}
        # Also check degraded version against existing
        degraded = degrade_claim(claim.content, generations=1)
        return claim.content in existing or degraded in existing

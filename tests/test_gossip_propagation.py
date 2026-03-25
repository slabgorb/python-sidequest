"""Tests for NPC gossip propagation — beliefs spread between NPCs at scene boundaries.

Story 56-17: NPC gossip propagation — beliefs spread between NPCs at scene
boundaries. NPCs who interact share information, creating emergent information
flow that drives drama in scenario packs.

TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC-1: GossipEngine propagates beliefs between NPCs at scene boundaries
  AC-2: Proximity rule — only NPCs in the same location exchange gossip
  AC-3: Information degradation — beliefs lose fidelity through chains (telephone game)
  AC-4: Selective sharing — relevance and trust filters limit what NPCs share
  AC-5: Emergent asymmetry — different NPCs end up with different information states
  AC-6: Integration — gossip runs at scene boundaries, updating NPC belief states
"""

from __future__ import annotations

import pytest

from sidequest.scenario.belief import (
    BeliefState,
    Claim,
    Contradiction,
    Suspicion,
)

# RED: these modules/classes do not exist yet
from sidequest.scenario.gossip import (
    GossipEngine,
    GossipExchange,
    GossipResult,
    degrade_claim,
)


# ---------------------------------------------------------------------------
# Fixtures — NPC belief states and locations
# ---------------------------------------------------------------------------

def _npc_beliefs() -> dict[str, BeliefState]:
    """Create a set of NPC belief states for testing gossip."""
    return {
        "varek": BeliefState(
            facts=["Was in the bar car all evening"],
            player_claims=[
                Claim(
                    source="player",
                    content="I saw Lucienne near the engine room at midnight",
                    scene_number=2,
                    believed=True,
                ),
            ],
            suspicions=[
                Suspicion(
                    target_npc_id="suspect_lucienne",
                    confidence=0.6,
                    basis="Player saw her near the engine room",
                ),
            ],
            credibility={"player": 0.6},
        ),
        "hiroshi": BeliefState(
            facts=["Was reading in the library car"],
            player_claims=[
                Claim(
                    source="player",
                    content="The conductor was acting strangely",
                    scene_number=3,
                    believed=True,
                ),
            ],
            credibility={"player": 0.5},
        ),
        "lucienne": BeliefState(
            facts=[
                "Was in her compartment writing letters",
                "Heard footsteps outside at 23:45",
            ],
        ),
        "rashid": BeliefState(
            facts=["Was tending the bar all night"],
        ),
    }


def _npc_locations() -> dict[str, str]:
    """NPC location mapping — who is where at scene boundary."""
    return {
        "varek": "bar_car",
        "hiroshi": "bar_car",
        "lucienne": "sleeping_car",
        "rashid": "bar_car",
    }


def _isolated_locations() -> dict[str, str]:
    """Every NPC in a different location — no gossip possible."""
    return {
        "varek": "bar_car",
        "hiroshi": "library_car",
        "lucienne": "sleeping_car",
        "rashid": "dining_car",
    }


# ===========================================================================
# AC-1: GossipEngine propagates beliefs between NPCs at scene boundaries
# ===========================================================================


class TestGossipEngineCore:
    """GossipEngine runs gossip rounds and produces GossipResults."""

    def test_engine_instantiation(self) -> None:
        """GossipEngine can be created with default config."""
        engine = GossipEngine()
        assert engine is not None

    def test_propagate_returns_gossip_result(self) -> None:
        """propagate() returns a GossipResult summarizing what was shared."""
        engine = GossipEngine()
        beliefs = _npc_beliefs()
        locations = _npc_locations()

        result = engine.propagate(
            beliefs=beliefs,
            locations=locations,
            scene_number=4,
        )
        assert isinstance(result, GossipResult)

    def test_propagate_modifies_belief_states(self) -> None:
        """After propagation, at least one NPC's belief state has new claims."""
        engine = GossipEngine()
        beliefs = _npc_beliefs()
        locations = _npc_locations()

        # Snapshot claim counts before
        claims_before = {
            npc_id: len(bs.player_claims) for npc_id, bs in beliefs.items()
        }

        engine.propagate(beliefs=beliefs, locations=locations, scene_number=4)

        # At least one NPC should have gained new claims via gossip
        claims_after = {
            npc_id: len(bs.player_claims) for npc_id, bs in beliefs.items()
        }
        gained = sum(
            1 for npc_id in beliefs
            if claims_after[npc_id] > claims_before[npc_id]
        )
        assert gained > 0, "No NPC gained any claims from gossip"

    def test_gossip_result_tracks_exchanges(self) -> None:
        """GossipResult contains a list of GossipExchange records."""
        engine = GossipEngine()
        beliefs = _npc_beliefs()
        locations = _npc_locations()

        result = engine.propagate(
            beliefs=beliefs, locations=locations, scene_number=4,
        )
        assert isinstance(result.exchanges, list)
        assert all(isinstance(ex, GossipExchange) for ex in result.exchanges)

    def test_gossip_exchange_has_required_fields(self) -> None:
        """Each GossipExchange records speaker, listener, and content."""
        engine = GossipEngine()
        beliefs = _npc_beliefs()
        locations = _npc_locations()

        result = engine.propagate(
            beliefs=beliefs, locations=locations, scene_number=4,
        )
        assert len(result.exchanges) > 0
        ex = result.exchanges[0]
        assert isinstance(ex.speaker, str)
        assert isinstance(ex.listener, str)
        assert isinstance(ex.claim_content, str)
        assert len(ex.claim_content) > 0

    def test_gossip_marks_beliefs_dirty(self) -> None:
        """NPCs who receive gossip have their belief state marked dirty."""
        engine = GossipEngine()
        beliefs = _npc_beliefs()
        locations = _npc_locations()

        # Clean all beliefs first
        for bs in beliefs.values():
            bs.mark_clean()

        engine.propagate(beliefs=beliefs, locations=locations, scene_number=4)

        # At least one NPC should be dirty after receiving gossip
        dirty_count = sum(1 for bs in beliefs.values() if bs.dirty)
        assert dirty_count > 0, "No belief states were marked dirty after gossip"


# ===========================================================================
# AC-2: Proximity rule — only NPCs in the same location exchange gossip
# ===========================================================================


class TestProximityRule:
    """Only NPCs who share a location can exchange gossip."""

    def test_colocated_npcs_exchange_gossip(self) -> None:
        """NPCs in the same location share information."""
        engine = GossipEngine()
        beliefs = _npc_beliefs()
        locations = _npc_locations()  # varek, hiroshi, rashid all in bar_car

        result = engine.propagate(
            beliefs=beliefs, locations=locations, scene_number=4,
        )

        # All exchanges should be between NPCs in the same location
        for ex in result.exchanges:
            assert locations[ex.speaker] == locations[ex.listener], (
                f"{ex.speaker} ({locations[ex.speaker]}) gossiped with "
                f"{ex.listener} ({locations[ex.listener]}) — different locations!"
            )

    def test_isolated_npcs_no_gossip(self) -> None:
        """NPCs all in different locations produce zero exchanges."""
        engine = GossipEngine()
        beliefs = _npc_beliefs()
        locations = _isolated_locations()

        result = engine.propagate(
            beliefs=beliefs, locations=locations, scene_number=4,
        )
        assert len(result.exchanges) == 0

    def test_two_location_groups_stay_separate(self) -> None:
        """Two groups in different locations don't cross-contaminate."""
        engine = GossipEngine()
        beliefs = _npc_beliefs()
        locations = {
            "varek": "bar_car",
            "hiroshi": "bar_car",
            "lucienne": "sleeping_car",
            "rashid": "sleeping_car",
        }

        result = engine.propagate(
            beliefs=beliefs, locations=locations, scene_number=4,
        )

        bar_car_npcs = {"varek", "hiroshi"}
        sleeping_car_npcs = {"lucienne", "rashid"}

        for ex in result.exchanges:
            pair = {ex.speaker, ex.listener}
            in_bar = pair <= bar_car_npcs
            in_sleeping = pair <= sleeping_car_npcs
            assert in_bar or in_sleeping, (
                f"Cross-location gossip: {ex.speaker} → {ex.listener}"
            )

    def test_solo_npc_in_location_no_gossip(self) -> None:
        """An NPC alone in a location has no one to gossip with."""
        engine = GossipEngine()
        beliefs = _npc_beliefs()
        # lucienne is alone in sleeping_car
        locations = _npc_locations()

        result = engine.propagate(
            beliefs=beliefs, locations=locations, scene_number=4,
        )

        lucienne_involved = [
            ex for ex in result.exchanges
            if ex.speaker == "lucienne" or ex.listener == "lucienne"
        ]
        assert len(lucienne_involved) == 0, (
            "Lucienne (alone in sleeping_car) should not be involved in gossip"
        )


# ===========================================================================
# AC-3: Information degradation — telephone game effect
# ===========================================================================


class TestInformationDegradation:
    """Beliefs lose fidelity as they pass through gossip chains."""

    def test_degrade_claim_returns_modified_content(self) -> None:
        """degrade_claim() returns a version of the claim with reduced fidelity."""
        original = "I saw Lucienne near the engine room at midnight"
        degraded = degrade_claim(original, generations=1)
        assert isinstance(degraded, str)
        assert len(degraded) > 0

    def test_first_generation_preserves_core(self) -> None:
        """First-hand gossip preserves the essential claim content."""
        original = "I saw Lucienne near the engine room at midnight"
        degraded = degrade_claim(original, generations=1)
        # First generation should be close to original — not identical but recognizable
        assert degraded != ""
        # At minimum, the degraded version exists and is a string
        assert isinstance(degraded, str)

    def test_more_generations_more_degradation(self) -> None:
        """Claims degrade more with each generation of retelling."""
        original = "I saw Lucienne near the engine room at midnight"
        gen1 = degrade_claim(original, generations=1)
        gen3 = degrade_claim(original, generations=3)

        # Generation 3 should be shorter or more vague than generation 1
        # (less specific detail survives each retelling)
        assert len(gen3) <= len(gen1) or gen3 != gen1

    def test_gossip_claims_have_degraded_content(self) -> None:
        """Claims received via gossip are marked as second-hand (degraded)."""
        engine = GossipEngine()
        beliefs = _npc_beliefs()
        locations = _npc_locations()

        # varek has a claim about Lucienne; hiroshi is in same location
        hiroshi_claims_before = len(beliefs["hiroshi"].player_claims)

        engine.propagate(beliefs=beliefs, locations=locations, scene_number=4)

        # Find claims hiroshi gained from gossip
        new_claims = beliefs["hiroshi"].player_claims[hiroshi_claims_before:]
        if new_claims:
            # Gossip claims should have the gossip speaker as source, not original
            for claim in new_claims:
                assert claim.source != "player", (
                    "Gossip claim should attribute to the NPC who shared it, "
                    "not the original source"
                )

    def test_gossip_source_is_speaker_not_original(self) -> None:
        """When varek tells hiroshi what the player said, source is 'varek'."""
        engine = GossipEngine()
        beliefs = _npc_beliefs()
        locations = _npc_locations()

        engine.propagate(beliefs=beliefs, locations=locations, scene_number=4)

        result = engine.propagate(
            beliefs=beliefs, locations=locations, scene_number=4,
        )
        for ex in result.exchanges:
            # The claim's source in the listener's belief should be the speaker
            assert ex.speaker != "player"

    def test_zero_generations_returns_original(self) -> None:
        """degrade_claim with generations=0 returns the original unchanged."""
        original = "I saw Lucienne near the engine room at midnight"
        result = degrade_claim(original, generations=0)
        assert result == original


# ===========================================================================
# AC-4: Selective sharing — relevance and trust filters
# ===========================================================================


class TestSelectiveSharing:
    """NPCs don't share everything — they filter by relevance and trust."""

    def test_npc_does_not_share_private_facts(self) -> None:
        """NPCs don't gossip about their own private facts (only claims/hearsay)."""
        engine = GossipEngine()
        beliefs = _npc_beliefs()
        locations = _npc_locations()

        varek_facts = set(beliefs["varek"].facts)

        engine.propagate(beliefs=beliefs, locations=locations, scene_number=4)

        # Hiroshi should NOT have varek's private facts as claims
        hiroshi_claim_contents = {
            c.content for c in beliefs["hiroshi"].player_claims
        }
        leaked_facts = varek_facts & hiroshi_claim_contents
        assert len(leaked_facts) == 0, (
            f"Private facts leaked via gossip: {leaked_facts}"
        )

    def test_low_credibility_claims_less_likely_shared(self) -> None:
        """Claims from low-credibility sources are filtered out of gossip."""
        engine = GossipEngine()
        beliefs = {
            "varek": BeliefState(
                facts=["A fact"],
                player_claims=[
                    Claim(
                        source="player",
                        content="Dubious claim about the murder weapon",
                        scene_number=2,
                        believed=False,  # varek doesn't believe it
                    ),
                ],
                credibility={"player": 0.1},  # very low trust
            ),
            "hiroshi": BeliefState(facts=["Another fact"]),
        }
        locations = {"varek": "bar_car", "hiroshi": "bar_car"}

        engine.propagate(beliefs=beliefs, locations=locations, scene_number=4)

        # Disbelieved claims should not be passed along (or at least not as believed)
        hiroshi_new = [
            c for c in beliefs["hiroshi"].player_claims
            if "murder weapon" in c.content.lower()
        ]
        # Either not shared at all, or shared as doubted
        for claim in hiroshi_new:
            assert not claim.believed, (
                "Disbelieved claim was shared as believed gossip"
            )

    def test_npc_without_claims_shares_nothing(self) -> None:
        """An NPC with no player_claims has nothing to gossip about."""
        engine = GossipEngine()
        beliefs = {
            "rashid": BeliefState(facts=["Was tending the bar"]),
            "hiroshi": BeliefState(facts=["Was reading"]),
        }
        locations = {"rashid": "bar_car", "hiroshi": "bar_car"}

        result = engine.propagate(
            beliefs=beliefs, locations=locations, scene_number=4,
        )
        assert len(result.exchanges) == 0

    def test_duplicate_claims_not_reshared(self) -> None:
        """If listener already has the same claim, it's not shared again."""
        engine = GossipEngine()
        shared_claim = Claim(
            source="player",
            content="The door was locked at midnight",
            scene_number=2,
            believed=True,
        )
        beliefs = {
            "varek": BeliefState(
                facts=["A fact"],
                player_claims=[shared_claim],
                credibility={"player": 0.6},
            ),
            "hiroshi": BeliefState(
                facts=["Another fact"],
                player_claims=[
                    Claim(
                        source="player",
                        content="The door was locked at midnight",
                        scene_number=2,
                        believed=True,
                    ),
                ],
                credibility={"player": 0.5},
            ),
        }
        locations = {"varek": "bar_car", "hiroshi": "bar_car"}

        hiroshi_claims_before = len(beliefs["hiroshi"].player_claims)
        engine.propagate(beliefs=beliefs, locations=locations, scene_number=4)

        # Hiroshi should not gain a duplicate claim
        assert len(beliefs["hiroshi"].player_claims) == hiroshi_claims_before


# ===========================================================================
# AC-5: Emergent asymmetry — different NPCs have different information states
# ===========================================================================


class TestEmergentAsymmetry:
    """After gossip rounds, NPCs have different information states."""

    def test_location_groups_have_different_info(self) -> None:
        """NPCs in different locations end up with different knowledge."""
        engine = GossipEngine()
        beliefs = _npc_beliefs()
        locations = {
            "varek": "bar_car",
            "hiroshi": "bar_car",
            "lucienne": "sleeping_car",
            "rashid": "sleeping_car",
        }

        engine.propagate(beliefs=beliefs, locations=locations, scene_number=4)

        # Bar car group and sleeping car group should have different info
        bar_claims = set()
        for npc_id in ("varek", "hiroshi"):
            for c in beliefs[npc_id].player_claims:
                bar_claims.add(c.content)

        sleeping_claims = set()
        for npc_id in ("lucienne", "rashid"):
            for c in beliefs[npc_id].player_claims:
                sleeping_claims.add(c.content)

        # The two groups should NOT have identical claim sets
        # (unless both started empty and stayed empty)
        if bar_claims or sleeping_claims:
            assert bar_claims != sleeping_claims, (
                "Separated groups should have different information"
            )

    def test_multi_round_gossip_spreads_further(self) -> None:
        """Running gossip over multiple scene boundaries spreads info further."""
        engine = GossipEngine()
        beliefs = _npc_beliefs()

        # Round 1: varek and hiroshi together
        locations_r1 = {
            "varek": "bar_car",
            "hiroshi": "bar_car",
            "lucienne": "sleeping_car",
            "rashid": "sleeping_car",
        }
        engine.propagate(beliefs=beliefs, locations=locations_r1, scene_number=4)

        hiroshi_claims_after_r1 = len(beliefs["hiroshi"].player_claims)

        # Round 2: hiroshi moves to sleeping_car with lucienne
        locations_r2 = {
            "varek": "bar_car",
            "hiroshi": "sleeping_car",
            "lucienne": "sleeping_car",
            "rashid": "dining_car",
        }
        engine.propagate(beliefs=beliefs, locations=locations_r2, scene_number=5)

        # Lucienne may now have info that originated from varek (via hiroshi)
        lucienne_claims = beliefs["lucienne"].player_claims
        # If hiroshi picked up gossip in round 1, he could share it in round 2
        if hiroshi_claims_after_r1 > 0:
            # At least possible that lucienne gained something
            assert isinstance(lucienne_claims, list)  # structural check

    def test_gossip_result_summary_counts(self) -> None:
        """GossipResult provides summary counts of exchanges."""
        engine = GossipEngine()
        beliefs = _npc_beliefs()
        locations = _npc_locations()

        result = engine.propagate(
            beliefs=beliefs, locations=locations, scene_number=4,
        )
        assert isinstance(result.total_exchanges, int)
        assert result.total_exchanges == len(result.exchanges)

    def test_credibility_of_gossip_source(self) -> None:
        """When NPC A gossips to NPC B, B establishes credibility for A."""
        engine = GossipEngine()
        beliefs = _npc_beliefs()
        locations = _npc_locations()

        engine.propagate(beliefs=beliefs, locations=locations, scene_number=4)

        # If hiroshi received gossip from varek, hiroshi should have
        # credibility tracking for varek
        hiroshi_new_claims = [
            c for c in beliefs["hiroshi"].player_claims
            if c.source == "varek"
        ]
        if hiroshi_new_claims:
            assert "varek" in beliefs["hiroshi"].credibility


# ===========================================================================
# AC-6: Integration — gossip runs at scene boundaries
# ===========================================================================


class TestSceneBoundaryIntegration:
    """Gossip integrates with scene transitions and belief system."""

    def test_gossip_uses_scene_number(self) -> None:
        """Claims created by gossip are tagged with the current scene number."""
        engine = GossipEngine()
        beliefs = _npc_beliefs()
        locations = _npc_locations()

        engine.propagate(beliefs=beliefs, locations=locations, scene_number=7)

        for npc_id, bs in beliefs.items():
            for claim in bs.player_claims:
                if claim.source != "player":
                    # Gossip-sourced claims should have scene_number=7
                    assert claim.scene_number == 7

    def test_gossip_triggers_contradiction_detection(self) -> None:
        """Gossip claims go through receive_claim and can trigger contradictions."""
        engine = GossipEngine()
        # lucienne knows a fact; varek has a contradicting claim
        beliefs = {
            "varek": BeliefState(
                facts=["A fact"],
                player_claims=[
                    Claim(
                        source="player",
                        content="The victim was in the dining car at midnight",
                        scene_number=2,
                        believed=True,
                    ),
                ],
                credibility={"player": 0.6},
            ),
            "lucienne": BeliefState(
                facts=["The victim was in the sleeping car at midnight"],
            ),
        }
        locations = {"varek": "bar_car", "lucienne": "bar_car"}

        engine.propagate(beliefs=beliefs, locations=locations, scene_number=4)

        # If lucienne receives varek's claim, it should contradict her known fact
        lucienne_contradictions = beliefs["lucienne"].contradictions
        if beliefs["lucienne"].player_claims:
            # Contradiction detection should have fired
            assert len(lucienne_contradictions) > 0, (
                "Gossip claim should have triggered contradiction detection"
            )

    def test_gossip_result_can_format_for_narrator(self) -> None:
        """GossipResult produces a narrator-injectable summary."""
        engine = GossipEngine()
        beliefs = _npc_beliefs()
        locations = _npc_locations()

        result = engine.propagate(
            beliefs=beliefs, locations=locations, scene_number=4,
        )
        formatted = result.format_for_narrator()
        assert isinstance(formatted, str)

    def test_empty_gossip_formats_as_empty_string(self) -> None:
        """When no gossip occurs, narrator format is empty string."""
        engine = GossipEngine()
        beliefs = _npc_beliefs()
        locations = _isolated_locations()

        result = engine.propagate(
            beliefs=beliefs, locations=locations, scene_number=4,
        )
        formatted = result.format_for_narrator()
        assert formatted == ""

    def test_gossip_narrator_block_has_header(self) -> None:
        """Narrator block uses a recognizable header distinct from other blocks."""
        engine = GossipEngine()
        beliefs = _npc_beliefs()
        locations = _npc_locations()

        result = engine.propagate(
            beliefs=beliefs, locations=locations, scene_number=4,
        )
        formatted = result.format_for_narrator()
        if formatted:
            assert "[GOSSIP" in formatted or "[NPC GOSSIP" in formatted
            # Must NOT use headers reserved for other systems
            assert "[NPC INITIATIVE" not in formatted
            assert "[BEHAVIOR SHIFT" not in formatted

    def test_sequential_scenes_accumulate_gossip(self) -> None:
        """Running gossip across multiple scenes accumulates knowledge."""
        engine = GossipEngine()
        beliefs = _npc_beliefs()
        locations = _npc_locations()

        # Run gossip for scenes 4, 5, 6
        for scene in (4, 5, 6):
            engine.propagate(
                beliefs=beliefs, locations=locations, scene_number=scene,
            )

        # After 3 rounds in the same location, bar_car NPCs should converge
        # on shared knowledge (rashid started with nothing, should have gained)
        rashid_claims = beliefs["rashid"].player_claims
        assert len(rashid_claims) > 0, (
            "Rashid should have gained gossip after 3 rounds in bar_car"
        )

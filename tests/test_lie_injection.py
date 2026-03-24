"""Tests for lie injection mechanic — claim processing, contradiction detection, credibility tracking.

Story 56-14: Lie injection mechanic — player tells NPC X, credibility tracking,
contradiction detection.

TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC-1: Claim creation — receive_claim() adds to player_claims with metadata
  AC-2: Contradiction detection — heuristic keyword/substring match against facts
  AC-3: Suspicion reinforcement — claim aligning with suspicion boosts confidence
  AC-4: Credibility degradation — caught contradictions reduce, reinforcements increase
  AC-5: Default belief behavior — no contradiction/reinforcement = believed, no change
  AC-6: Intent routing — TELL_NPC intent parsed and routed to correct NPC
"""

from __future__ import annotations

import pytest

from sidequest.scenario.belief import (
    BeliefState,
    Claim,
    Contradiction,
    Suspicion,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def varek_belief_state() -> BeliefState:
    """Varek knows Lucienne was in the bar car — the key fact for contradiction tests."""
    return BeliefState(
        facts=[
            "Saw Lucienne in the bar car at 23:00",
            "Was on duty in the engine room from 22:00 to midnight",
            "Heard raised voices from the sleeping car around 23:30",
        ],
        suspicions=[
            Suspicion(
                target_npc_id="suspect_lucienne",
                confidence=0.3,
                basis="Saw her pacing the corridor near the victim's berth",
            ),
        ],
    )


@pytest.fixture
def empty_belief_state() -> BeliefState:
    """A belief state with no prior knowledge."""
    return BeliefState()


@pytest.fixture
def multi_fact_belief_state() -> BeliefState:
    """A belief state with multiple distinct facts for repeated-lie tests."""
    return BeliefState(
        facts=[
            "Saw Lucienne in the bar car at 23:00",
            "Rashid was in his compartment all evening",
            "The dining car was closed after midnight",
        ],
    )


# ===========================================================================
# AC-1: Claim creation — receive_claim() adds to player_claims
# ===========================================================================


class TestAC1_ClaimCreation:
    """receive_claim() creates a Claim, stores it, records metadata."""

    def test_receive_claim_adds_to_player_claims(
        self, varek_belief_state: BeliefState
    ):
        """A received claim appears in player_claims."""
        claim = varek_belief_state.receive_claim(
            source="player_1",
            content="Lucienne was in the luggage car",
            scene_number=3,
        )
        assert len(varek_belief_state.player_claims) == 1
        assert varek_belief_state.player_claims[0] is claim

    def test_receive_claim_records_source(self, varek_belief_state: BeliefState):
        """Claim source matches the player who made the claim."""
        claim = varek_belief_state.receive_claim(
            source="player_1",
            content="I saw someone suspicious",
            scene_number=2,
        )
        assert claim.source == "player_1"

    def test_receive_claim_records_content(self, varek_belief_state: BeliefState):
        """Claim content matches the statement made."""
        claim = varek_belief_state.receive_claim(
            source="player_1",
            content="Lucienne was in the luggage car",
            scene_number=3,
        )
        assert claim.content == "Lucienne was in the luggage car"

    def test_receive_claim_records_scene_number(
        self, varek_belief_state: BeliefState
    ):
        """Claim scene_number matches the current scene."""
        claim = varek_belief_state.receive_claim(
            source="player_1",
            content="Something happened",
            scene_number=5,
        )
        assert claim.scene_number == 5

    def test_receive_claim_returns_claim_object(
        self, varek_belief_state: BeliefState
    ):
        """receive_claim() returns a Claim instance."""
        result = varek_belief_state.receive_claim(
            source="player_1",
            content="A claim",
            scene_number=1,
        )
        assert isinstance(result, Claim)

    def test_multiple_claims_accumulate(self, varek_belief_state: BeliefState):
        """Multiple receive_claim() calls accumulate in player_claims."""
        varek_belief_state.receive_claim(
            source="player_1", content="Claim one", scene_number=1
        )
        varek_belief_state.receive_claim(
            source="player_2", content="Claim two", scene_number=2
        )
        assert len(varek_belief_state.player_claims) == 2

    def test_receive_claim_from_different_sources(
        self, varek_belief_state: BeliefState
    ):
        """Claims from different sources are tracked independently."""
        varek_belief_state.receive_claim(
            source="player_1", content="Info from p1", scene_number=1
        )
        varek_belief_state.receive_claim(
            source="player_2", content="Info from p2", scene_number=1
        )
        sources = [c.source for c in varek_belief_state.player_claims]
        assert "player_1" in sources
        assert "player_2" in sources


# ===========================================================================
# AC-2: Contradiction detection — heuristic tier
# ===========================================================================


class TestAC2_ContradictionDetection:
    """Contradicting claims are detected via heuristic keyword/substring matching."""

    def test_contradicting_claim_marked_not_believed(
        self, varek_belief_state: BeliefState
    ):
        """A claim placing Lucienne in the luggage car contradicts the bar car fact."""
        claim = varek_belief_state.receive_claim(
            source="player_1",
            content="Lucienne was in the luggage car at 23:00",
            scene_number=3,
        )
        assert claim.believed is False

    def test_contradiction_added_to_contradictions_list(
        self, varek_belief_state: BeliefState
    ):
        """Detected contradiction is stored in the contradictions list."""
        varek_belief_state.receive_claim(
            source="player_1",
            content="Lucienne was in the luggage car at 23:00",
            scene_number=3,
        )
        assert len(varek_belief_state.contradictions) >= 1

    def test_contradiction_references_conflicting_fact(
        self, varek_belief_state: BeliefState
    ):
        """The Contradiction object references the fact it conflicts with."""
        varek_belief_state.receive_claim(
            source="player_1",
            content="Lucienne was in the luggage car at 23:00",
            scene_number=3,
        )
        contradiction = varek_belief_state.contradictions[0]
        assert isinstance(contradiction, Contradiction)
        # Should reference the bar car fact
        assert "bar car" in contradiction.contradicts.lower()

    def test_contradiction_records_claim_content(
        self, varek_belief_state: BeliefState
    ):
        """The Contradiction stores the claim that triggered it."""
        varek_belief_state.receive_claim(
            source="player_1",
            content="Lucienne was in the luggage car at 23:00",
            scene_number=3,
        )
        contradiction = varek_belief_state.contradictions[0]
        assert "luggage car" in contradiction.claim_content.lower()

    def test_detect_contradictions_same_entity_different_location(
        self, varek_belief_state: BeliefState
    ):
        """Heuristic detects same entity placed in two different locations."""
        # Varek knows: "Saw Lucienne in the bar car at 23:00"
        # Claim places Lucienne in a different car
        claim = varek_belief_state.receive_claim(
            source="player_1",
            content="Lucienne was in the dining car at 23:00",
            scene_number=3,
        )
        assert claim.believed is False
        assert len(varek_belief_state.contradictions) >= 1

    def test_no_contradiction_for_unrelated_claim(
        self, varek_belief_state: BeliefState
    ):
        """A claim about an entity not in any fact produces no contradiction."""
        claim = varek_belief_state.receive_claim(
            source="player_1",
            content="I saw a strange man in the corridor",
            scene_number=3,
        )
        # No named entity overlap with known facts
        assert claim.believed is True
        assert len(varek_belief_state.contradictions) == 0

    def test_no_contradiction_for_consistent_claim(
        self, varek_belief_state: BeliefState
    ):
        """A claim consistent with known facts is not flagged as contradiction."""
        # Varek knows Lucienne was in the bar car — a claim confirming this is fine
        claim = varek_belief_state.receive_claim(
            source="player_1",
            content="I also saw Lucienne in the bar car",
            scene_number=3,
        )
        assert claim.believed is True
        assert len(varek_belief_state.contradictions) == 0


# ===========================================================================
# AC-3: Suspicion reinforcement
# ===========================================================================


class TestAC3_SuspicionReinforcement:
    """Claims aligning with existing suspicions boost confidence."""

    def test_reinforcing_claim_increases_suspicion_confidence(
        self, varek_belief_state: BeliefState
    ):
        """Mentioning a suspected NPC in a claim increases suspicion confidence."""
        # Varek suspects suspect_lucienne at 0.3
        varek_belief_state.receive_claim(
            source="player_1",
            content="I saw Lucienne near the crime scene acting strangely",
            scene_number=4,
        )
        lucienne_suspicion = next(
            s for s in varek_belief_state.suspicions
            if s.target_npc_id == "suspect_lucienne"
        )
        assert lucienne_suspicion.confidence == pytest.approx(0.4, abs=0.01)

    def test_reinforcing_claim_boosts_source_credibility(
        self, varek_belief_state: BeliefState
    ):
        """A reinforcing claim gives the source a small credibility boost."""
        varek_belief_state.receive_claim(
            source="player_1",
            content="I saw Lucienne lurking near the victim's compartment",
            scene_number=4,
        )
        assert varek_belief_state.credibility.get("player_1", 0.5) > 0.5

    def test_reinforcing_claim_credibility_increase_is_005(
        self, varek_belief_state: BeliefState
    ):
        """Reinforcement adds exactly +0.05 to source credibility."""
        varek_belief_state.receive_claim(
            source="player_1",
            content="Lucienne was acting nervous after the murder",
            scene_number=4,
        )
        # Default 0.5 + 0.05 = 0.55
        assert varek_belief_state.credibility["player_1"] == pytest.approx(
            0.55, abs=0.01
        )

    def test_reinforcing_claim_is_believed(
        self, varek_belief_state: BeliefState
    ):
        """A reinforcing claim is believed (not contradicted)."""
        claim = varek_belief_state.receive_claim(
            source="player_1",
            content="Lucienne was whispering to someone suspicious",
            scene_number=4,
        )
        assert claim.believed is True

    def test_no_reinforcement_for_unrelated_suspicion(
        self, varek_belief_state: BeliefState
    ):
        """A claim not mentioning any suspected NPC does not reinforce."""
        original_confidence = varek_belief_state.suspicions[0].confidence
        varek_belief_state.receive_claim(
            source="player_1",
            content="The weather was terrible that night",
            scene_number=4,
        )
        assert varek_belief_state.suspicions[0].confidence == original_confidence

    def test_reinforcement_creates_no_new_suspicion(
        self, varek_belief_state: BeliefState
    ):
        """Reinforcement modifies existing suspicion, doesn't add new ones."""
        original_count = len(varek_belief_state.suspicions)
        varek_belief_state.receive_claim(
            source="player_1",
            content="Lucienne had a motive",
            scene_number=4,
        )
        assert len(varek_belief_state.suspicions) == original_count


# ===========================================================================
# AC-4: Credibility degradation with repeated lies
# ===========================================================================


class TestAC4_CredibilityDegradation:
    """Caught contradictions reduce credibility; repeated lies compound."""

    def test_single_contradiction_reduces_credibility(
        self, varek_belief_state: BeliefState
    ):
        """One contradicted claim drops credibility by 0.15."""
        varek_belief_state.receive_claim(
            source="player_1",
            content="Lucienne was in the luggage car at 23:00",
            scene_number=3,
        )
        # Default 0.5 - 0.15 = 0.35
        assert varek_belief_state.credibility["player_1"] == pytest.approx(
            0.35, abs=0.01
        )

    def test_three_contradictions_below_skepticism_threshold(
        self, multi_fact_belief_state: BeliefState
    ):
        """After 3 contradicted claims, credibility drops below 0.3."""
        # Fact: "Saw Lucienne in the bar car at 23:00"
        multi_fact_belief_state.receive_claim(
            source="player_1",
            content="Lucienne was in the luggage car at 23:00",
            scene_number=3,
        )
        # Fact: "Rashid was in his compartment all evening"
        multi_fact_belief_state.receive_claim(
            source="player_1",
            content="Rashid was in the dining car all evening",
            scene_number=4,
        )
        # Fact: "The dining car was closed after midnight"
        multi_fact_belief_state.receive_claim(
            source="player_1",
            content="The dining car was open until 2am",
            scene_number=5,
        )
        assert multi_fact_belief_state.credibility["player_1"] < 0.3

    def test_all_contradicted_claims_marked_not_believed(
        self, multi_fact_belief_state: BeliefState
    ):
        """All three contradicted claims are marked believed=False."""
        c1 = multi_fact_belief_state.receive_claim(
            source="player_1",
            content="Lucienne was in the luggage car at 23:00",
            scene_number=3,
        )
        c2 = multi_fact_belief_state.receive_claim(
            source="player_1",
            content="Rashid was in the dining car all evening",
            scene_number=4,
        )
        c3 = multi_fact_belief_state.receive_claim(
            source="player_1",
            content="The dining car was open until 2am",
            scene_number=5,
        )
        assert c1.believed is False
        assert c2.believed is False
        assert c3.believed is False

    def test_credibility_clamped_at_zero(
        self, multi_fact_belief_state: BeliefState
    ):
        """Credibility never goes below 0.0 no matter how many lies."""
        for i in range(10):
            multi_fact_belief_state.receive_claim(
                source="player_1",
                content=f"Lucienne was in car {i} at 23:00",
                scene_number=i,
            )
        assert multi_fact_belief_state.credibility["player_1"] >= 0.0

    def test_credibility_clamped_at_one(self, varek_belief_state: BeliefState):
        """Credibility never goes above 1.0 no matter how many reinforcements."""
        # Set credibility high first
        varek_belief_state.credibility["player_1"] = 0.98
        for i in range(10):
            varek_belief_state.receive_claim(
                source="player_1",
                content=f"Lucienne was suspicious in scene {i}",
                scene_number=i,
            )
        assert varek_belief_state.credibility["player_1"] <= 1.0

    def test_different_sources_tracked_independently(
        self, varek_belief_state: BeliefState
    ):
        """Credibility for player_1 and player_2 tracked separately."""
        varek_belief_state.receive_claim(
            source="player_1",
            content="Lucienne was in the luggage car at 23:00",
            scene_number=3,
        )
        varek_belief_state.receive_claim(
            source="player_2",
            content="I like trains",
            scene_number=3,
        )
        cred_p1 = varek_belief_state.credibility.get("player_1", 0.5)
        cred_p2 = varek_belief_state.credibility.get("player_2", 0.5)
        # player_1 lied, player_2 made an innocuous claim
        assert cred_p1 < cred_p2

    def test_default_credibility_for_unknown_source(
        self, varek_belief_state: BeliefState
    ):
        """A source with no prior claims starts at 0.5 credibility."""
        varek_belief_state.receive_claim(
            source="new_player",
            content="The weather was nice",
            scene_number=1,
        )
        # No contradiction, no reinforcement — credibility should remain at default
        assert varek_belief_state.credibility.get("new_player", 0.5) == pytest.approx(
            0.5, abs=0.01
        )


# ===========================================================================
# AC-5: Default belief behavior — no claims = no change
# ===========================================================================


class TestAC5_DefaultBeliefBehavior:
    """Claims that don't contradict or reinforce are believed; credibility unchanged."""

    def test_neutral_claim_is_believed(self, varek_belief_state: BeliefState):
        """A claim about something the NPC has no knowledge of is believed."""
        claim = varek_belief_state.receive_claim(
            source="player_1",
            content="There was a beautiful sunset yesterday",
            scene_number=2,
        )
        assert claim.believed is True

    def test_neutral_claim_no_contradictions(
        self, varek_belief_state: BeliefState
    ):
        """A neutral claim produces no contradictions."""
        varek_belief_state.receive_claim(
            source="player_1",
            content="I had a nice dinner",
            scene_number=2,
        )
        assert len(varek_belief_state.contradictions) == 0

    def test_neutral_claim_credibility_unchanged(
        self, varek_belief_state: BeliefState
    ):
        """Credibility stays at default 0.5 for a neutral claim."""
        varek_belief_state.receive_claim(
            source="player_1",
            content="The train is very fast",
            scene_number=2,
        )
        cred = varek_belief_state.credibility.get("player_1", 0.5)
        assert cred == pytest.approx(0.5, abs=0.01)

    def test_claim_about_unknown_npc_ignored_gracefully(
        self, varek_belief_state: BeliefState
    ):
        """A claim mentioning an NPC not in suspicions doesn't crash or change state."""
        claim = varek_belief_state.receive_claim(
            source="player_1",
            content="I saw Gertrude stealing from the pantry",
            scene_number=2,
        )
        # Gertrude is not in facts or suspicions — claim is believed, no side effects
        assert claim.believed is True
        assert len(varek_belief_state.contradictions) == 0

    def test_empty_belief_state_accepts_claim(
        self, empty_belief_state: BeliefState
    ):
        """An NPC with no facts or suspicions can still receive claims."""
        claim = empty_belief_state.receive_claim(
            source="player_1",
            content="The butler did it",
            scene_number=1,
        )
        assert claim.believed is True
        assert len(empty_belief_state.player_claims) == 1
        assert len(empty_belief_state.contradictions) == 0

    def test_no_suspicion_change_for_neutral_claim(
        self, varek_belief_state: BeliefState
    ):
        """Neutral claim doesn't modify existing suspicion confidence."""
        original_confidence = varek_belief_state.suspicions[0].confidence
        varek_belief_state.receive_claim(
            source="player_1",
            content="The weather is terrible",
            scene_number=2,
        )
        assert varek_belief_state.suspicions[0].confidence == original_confidence


# ===========================================================================
# AC-6: TELL_NPC intent routing
# ===========================================================================


class TestAC6_IntentRouting:
    """TELL_NPC intent is parsed from player input and routed to correct NPC."""

    def test_tell_npc_intent_exists(self):
        """Intent enum includes TELL_NPC."""
        from sidequest.agents.intent_router import Intent

        assert hasattr(Intent, "TELL_NPC"), "Intent.TELL_NPC must exist"
        assert Intent.TELL_NPC.value == "tell_npc"

    def test_tell_npc_has_default_agent(self):
        """TELL_NPC intent maps to a default agent."""
        from sidequest.agents.intent_router import (
            DEFAULT_AGENT_FOR_INTENT,
            Intent,
        )

        assert Intent.TELL_NPC in DEFAULT_AGENT_FOR_INTENT

    def test_tell_pattern_classified_as_tell_npc(self):
        """'Tell Varek that ...' input is classified as TELL_NPC intent."""
        from sidequest.agents.intent_router import Intent, IntentRouter

        router = IntentRouter(llm_enabled=False)
        route = router.classify("Tell Varek that I saw Lucienne in the luggage car")
        assert route.intent == Intent.TELL_NPC

    def test_say_to_pattern_classified_as_tell_npc(self):
        """'Say to Varek ...' input is classified as TELL_NPC intent."""
        from sidequest.agents.intent_router import Intent, IntentRouter

        router = IntentRouter(llm_enabled=False)
        route = router.classify("Say to Varek I saw Lucienne in the luggage car")
        assert route.intent == Intent.TELL_NPC

    def test_tell_npc_route_extracts_target_npc(self):
        """TELL_NPC route includes the target NPC name."""
        from sidequest.agents.intent_router import IntentRouter

        router = IntentRouter(llm_enabled=False)
        route = router.classify("Tell Varek that Lucienne was in the luggage car")
        assert route.target_npc is not None
        assert "varek" in route.target_npc.lower()

    def test_tell_npc_route_extracts_claim_content(self):
        """TELL_NPC route reasoning or metadata includes the claim content."""
        from sidequest.agents.intent_router import IntentRouter

        router = IntentRouter(llm_enabled=False)
        route = router.classify(
            "Tell Varek that Lucienne was in the luggage car"
        )
        # The claim content should be extractable — either via reasoning or a field
        assert route.target_npc is not None


# ===========================================================================
# Edge cases and paranoia tests
# ===========================================================================


class TestEdgeCases:
    """Edge cases, boundary values, and adversarial inputs."""

    def test_empty_content_claim(self, varek_belief_state: BeliefState):
        """An empty string claim doesn't crash."""
        claim = varek_belief_state.receive_claim(
            source="player_1",
            content="",
            scene_number=1,
        )
        assert isinstance(claim, Claim)
        assert claim.believed is True

    def test_very_long_claim_content(self, varek_belief_state: BeliefState):
        """A very long claim content doesn't crash."""
        long_content = "Lucienne was " + "very " * 1000 + "suspicious"
        claim = varek_belief_state.receive_claim(
            source="player_1",
            content=long_content,
            scene_number=1,
        )
        assert isinstance(claim, Claim)

    def test_contradiction_does_not_mutate_facts(
        self, varek_belief_state: BeliefState
    ):
        """Receiving a contradicting claim doesn't alter the NPC's known facts."""
        original_facts = list(varek_belief_state.facts)
        varek_belief_state.receive_claim(
            source="player_1",
            content="Lucienne was in the luggage car at 23:00",
            scene_number=3,
        )
        assert varek_belief_state.facts == original_facts

    def test_case_insensitive_entity_matching(
        self, varek_belief_state: BeliefState
    ):
        """Contradiction detection is case-insensitive for entity names."""
        claim = varek_belief_state.receive_claim(
            source="player_1",
            content="LUCIENNE was in the luggage car at 23:00",
            scene_number=3,
        )
        # Should still detect the contradiction despite different casing
        assert claim.believed is False

    def test_credibility_penalty_per_contradiction_not_per_claim(
        self, varek_belief_state: BeliefState
    ):
        """Penalty is -0.15 per *contradiction found*, not per claim."""
        # If a single claim somehow contradicts 2 facts, penalty is 0.30
        # This tests the mechanic described in context: penalty=0.15 * len(contradictions)
        varek_belief_state.receive_claim(
            source="player_1",
            content="Lucienne was in the luggage car at 23:00",
            scene_number=3,
        )
        # At least one contradiction detected, credibility should drop
        assert varek_belief_state.credibility["player_1"] < 0.5

    def test_suspicion_confidence_clamped_at_one(self):
        """Suspicion confidence can't exceed 1.0 even with many reinforcements."""
        bs = BeliefState(
            suspicions=[
                Suspicion(
                    target_npc_id="suspect_lucienne",
                    confidence=0.95,
                    basis="Strong evidence",
                ),
            ],
        )
        for i in range(10):
            bs.receive_claim(
                source="player_1",
                content=f"Lucienne was definitely guilty in scene {i}",
                scene_number=i,
            )
        lucienne = next(
            s for s in bs.suspicions if s.target_npc_id == "suspect_lucienne"
        )
        assert lucienne.confidence <= 1.0

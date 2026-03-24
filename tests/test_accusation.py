"""RED-phase acceptance tests for story 56-7: Accusation mechanic.

Tests the formal accusation interface, evidence evaluation against hidden
assignments, and dramatic consequence propagation.  All imports target
``sidequest.scenario.accusation`` which does NOT exist yet — every test
must fail at import time until the GREEN phase.
"""

from __future__ import annotations

import pytest

# ── existing fixtures ────────────────────────────────────────────────
from sidequest.genre.models import (
    AssignmentMatrix,
    AtmosphereMatrix,
    AtmosphereVariant,
    ClueGraph,
    ClueNode,
    NpcRoleOverlay,
    NpcInnocentOverlay,
    PacingAct,
    PacingClock,
    ScenarioNpc,
    Suspect,
)
from sidequest.scenario.clue_activation import ClueGraphActivator, PlacedEvidence
from sidequest.scenario.engine import AssignmentEngine, ScenarioAssignment
from sidequest.scenario.pacing import PacingClockRuntime

# ── module-under-test (does not exist yet → RED) ─────────────────────
from sidequest.scenario.accusation import (
    Accusation,
    AccusationResolver,
    AccusationResult,
    Verdict,
)


# =====================================================================
# Shared fixtures
# =====================================================================

def _make_suspects() -> list[Suspect]:
    return [
        Suspect(
            id="aldric",
            archetype_ref="innkeeper",
            can_be_guilty=True,
            motives=["jealousy"],
            methods=["poison"],
            opportunities=["midnight_shift"],
        ),
        Suspect(
            id="brenna",
            archetype_ref="merchant",
            can_be_guilty=True,
            motives=["greed"],
            methods=["dagger"],
            opportunities=["market_close"],
        ),
        Suspect(
            id="corwin",
            archetype_ref="guard",
            can_be_guilty=False,
            motives=["duty"],
            methods=["sword"],
            opportunities=["patrol"],
        ),
    ]


def _make_assignment(*, suspect_id: str = "aldric") -> ScenarioAssignment:
    """Deterministic assignment with aldric as the guilty party."""
    return ScenarioAssignment(
        suspect_id=suspect_id,
        motive="jealousy",
        method="poison",
        opportunity="midnight_shift",
        atmosphere_id="stormy",
        weather="rain",
        mood_baseline="tense",
    )


def _make_clue_graph() -> ClueGraph:
    return ClueGraph(
        nodes=[
            ClueNode(
                id="vial",
                type="physical",
                description="Empty poison vial behind the bar",
                discovery_method="search",
                visibility="hidden",
                locations=["tavern_kitchen"],
                implicates=["aldric"],
            ),
            ClueNode(
                id="ledger",
                type="physical",
                description="Tavern ledger with suspicious entries",
                discovery_method="search",
                visibility="obvious",
                locations=["tavern_office"],
                implicates=["aldric"],
            ),
            ClueNode(
                id="witness",
                type="testimonial",
                description="Stable boy saw someone near the well",
                discovery_method="interrogate",
                visibility="obvious",
                locations=["stables"],
                implicates=["aldric", "brenna"],
            ),
            ClueNode(
                id="motive_letter",
                type="behavioral",
                description="Torn letter revealing jealousy",
                discovery_method="search",
                visibility="hidden",
                locations=["aldric_room"],
                implicates=["aldric"],
            ),
        ],
        red_herrings=[
            ClueNode(
                id="red_dagger",
                type="physical",
                description="Ornate dagger with fake blood",
                discovery_method="search",
                visibility="obvious",
                locations=["market"],
                red_herring=True,
            ),
        ],
    )


def _make_pacing(scene_budget: int = 10) -> PacingClock:
    return PacingClock(
        scene_budget=scene_budget,
        acts=[
            PacingAct(
                id="act1",
                name="Setup",
                scenes=4,
                trope_range=(0.0, 0.3),
                narrator_tone="mysterious",
            ),
            PacingAct(
                id="act2",
                name="Investigation",
                scenes=4,
                trope_range=(0.3, 0.7),
                narrator_tone="tense",
            ),
            PacingAct(
                id="act3",
                name="Climax",
                scenes=2,
                trope_range=(0.7, 1.0),
                narrator_tone="urgent",
            ),
        ],
    )


def _make_npcs() -> list[ScenarioNpc]:
    return [
        ScenarioNpc(
            id="aldric",
            archetype_ref="innkeeper",
            name="Aldric the Innkeeper",
            when_guilty=NpcRoleOverlay(
                truth="Poisoned the well out of jealousy",
                cover_story="Was cleaning the tavern all night",
                breaking_evidence=["vial", "motive_letter"],
            ),
            when_innocent=NpcInnocentOverlay(
                actual_activity="Restocking the cellar",
                suspicion="Nervous because of debt",
                secret="Owes money to Brenna",
            ),
        ),
        ScenarioNpc(
            id="brenna",
            archetype_ref="merchant",
            name="Brenna the Merchant",
            when_guilty=NpcRoleOverlay(
                truth="Killed the rival merchant for profit",
                cover_story="Was counting inventory",
                breaking_evidence=["ledger"],
            ),
            when_innocent=NpcInnocentOverlay(
                actual_activity="Haggling at the docks",
                suspicion="Defensive about finances",
                secret="Smuggling minor contraband",
            ),
        ),
    ]


@pytest.fixture
def assignment() -> ScenarioAssignment:
    return _make_assignment()


@pytest.fixture
def clue_graph() -> ClueGraph:
    return _make_clue_graph()


@pytest.fixture
def placed_evidence(clue_graph, assignment) -> list[PlacedEvidence]:
    return ClueGraphActivator(clue_graph, assignment).activate()


@pytest.fixture
def pacing_config() -> PacingClock:
    return _make_pacing()


@pytest.fixture
def pacing(pacing_config) -> PacingClockRuntime:
    return PacingClockRuntime(pacing_config)


@pytest.fixture
def npcs() -> list[ScenarioNpc]:
    return _make_npcs()


@pytest.fixture
def discovered_clues(placed_evidence) -> list[PlacedEvidence]:
    """Simulate player discovering all real clues (not red herrings)."""
    return [e for e in placed_evidence if not e.is_red_herring]


@pytest.fixture
def resolver(assignment, discovered_clues, pacing, npcs):
    return AccusationResolver(
        assignment=assignment,
        discovered_clues=discovered_clues,
        pacing=pacing,
        npcs=npcs,
    )


# =====================================================================
# AC-1: Formal Accusation Interface
# =====================================================================

class TestAccusationModel:
    """Accusation Pydantic model validation."""

    def test_valid_accusation(self):
        acc = Accusation(
            accused_name="aldric",
            reasoning="Found the vial and the letter proves jealousy",
            evidence_cited=["vial", "motive_letter"],
            confidence_level=0.9,
        )
        assert acc.accused_name == "aldric"
        assert acc.confidence_level == 0.9
        assert len(acc.evidence_cited) == 2

    def test_confidence_must_be_between_0_and_1(self):
        with pytest.raises(ValueError):
            Accusation(
                accused_name="aldric",
                reasoning="Sure about it",
                evidence_cited=["vial"],
                confidence_level=1.5,
            )

    def test_confidence_must_not_be_negative(self):
        with pytest.raises(ValueError):
            Accusation(
                accused_name="aldric",
                reasoning="Not sure",
                evidence_cited=["vial"],
                confidence_level=-0.1,
            )

    def test_evidence_cited_must_not_be_empty(self):
        with pytest.raises(ValueError):
            Accusation(
                accused_name="aldric",
                reasoning="Just a hunch",
                evidence_cited=[],
                confidence_level=0.5,
            )

    def test_reasoning_must_not_be_blank(self):
        with pytest.raises(ValueError):
            Accusation(
                accused_name="aldric",
                reasoning="",
                evidence_cited=["vial"],
                confidence_level=0.5,
            )

    def test_accused_name_must_not_be_blank(self):
        with pytest.raises(ValueError):
            Accusation(
                accused_name="",
                reasoning="Something happened",
                evidence_cited=["vial"],
                confidence_level=0.5,
            )


class TestAccusationResultModel:
    """AccusationResult and Verdict types."""

    def test_verdict_enum_has_correct_incorrect_partial(self):
        assert Verdict.CORRECT is not None
        assert Verdict.INCORRECT is not None
        assert Verdict.PARTIAL is not None

    def test_result_has_required_fields(self):
        result = AccusationResult(
            verdict=Verdict.CORRECT,
            consequence_description="The innkeeper confesses.",
            state_updates={},
        )
        assert result.verdict == Verdict.CORRECT
        assert result.consequence_description


# =====================================================================
# AC-1: Evidence Validation
# =====================================================================

class TestEvidenceValidation:
    """Resolver validates cited evidence against discovered clues."""

    def test_all_cited_evidence_discovered(self, resolver):
        """Valid when all cited clues have been found."""
        errors = resolver.validate_evidence(["vial", "motive_letter"])
        assert errors == []

    def test_citing_undiscovered_evidence_rejected(self, resolver):
        """Cannot cite clues that haven't been found."""
        errors = resolver.validate_evidence(["vial", "nonexistent_clue"])
        assert len(errors) == 1
        assert "nonexistent_clue" in errors[0]

    def test_citing_red_herring_is_valid(self, placed_evidence, assignment, pacing, npcs):
        """Red herrings are discoverable — citing them is allowed (just wrong)."""
        all_evidence = placed_evidence  # includes red herrings
        resolver = AccusationResolver(
            assignment=assignment,
            discovered_clues=all_evidence,
            pacing=pacing,
            npcs=npcs,
        )
        errors = resolver.validate_evidence(["red_dagger"])
        assert errors == []

    def test_empty_citation_list_rejected(self, resolver):
        """Must cite at least one piece of evidence."""
        errors = resolver.validate_evidence([])
        assert len(errors) >= 1


# =====================================================================
# AC-1: Clue Gate (progression threshold)
# =====================================================================

class TestClueGate:
    """Minimum progression 0.6 before accusation is allowed."""

    def test_cannot_accuse_below_threshold(self, assignment, discovered_clues, pacing_config, npcs):
        """At progression 0.0, accusation is blocked."""
        pacing = PacingClockRuntime(pacing_config)
        resolver = AccusationResolver(
            assignment=assignment,
            discovered_clues=discovered_clues,
            pacing=pacing,
            npcs=npcs,
        )
        assert pacing.progression < 0.6
        assert resolver.can_accuse() is False

    def test_can_accuse_at_threshold(self, assignment, discovered_clues, pacing_config, npcs):
        """At progression >= 0.6, accusation is allowed."""
        pacing = PacingClockRuntime(pacing_config)
        # Advance to scene 6 of 10 → 0.6
        for _ in range(6):
            pacing.advance_scene()
        assert pacing.progression == pytest.approx(0.6)
        resolver = AccusationResolver(
            assignment=assignment,
            discovered_clues=discovered_clues,
            pacing=pacing,
            npcs=npcs,
        )
        assert resolver.can_accuse() is True

    def test_can_accuse_above_threshold(self, assignment, discovered_clues, pacing_config, npcs):
        """At progression 0.8, accusation is allowed."""
        pacing = PacingClockRuntime(pacing_config)
        for _ in range(8):
            pacing.advance_scene()
        resolver = AccusationResolver(
            assignment=assignment,
            discovered_clues=discovered_clues,
            pacing=pacing,
            npcs=npcs,
        )
        assert resolver.can_accuse() is True

    def test_resolve_raises_when_gate_closed(self, assignment, discovered_clues, pacing_config, npcs):
        """Calling resolve() before threshold raises."""
        pacing = PacingClockRuntime(pacing_config)
        resolver = AccusationResolver(
            assignment=assignment,
            discovered_clues=discovered_clues,
            pacing=pacing,
            npcs=npcs,
        )
        accusation = Accusation(
            accused_name="aldric",
            reasoning="It was him",
            evidence_cited=["vial"],
            confidence_level=0.8,
        )
        with pytest.raises(RuntimeError, match="progression"):
            resolver.resolve(accusation)


# =====================================================================
# AC-2: Evidence Evaluation — Correct Accusation
# =====================================================================

class TestCorrectAccusation:
    """Accusing the right suspect with sufficient evidence."""

    def _advance_past_gate(self, pacing: PacingClockRuntime) -> None:
        for _ in range(7):
            pacing.advance_scene()

    def test_correct_suspect_returns_correct_verdict(self, resolver, pacing):
        self._advance_past_gate(pacing)
        accusation = Accusation(
            accused_name="aldric",
            reasoning="Found poison vial and jealousy letter",
            evidence_cited=["vial", "motive_letter"],
            confidence_level=0.9,
        )
        result = resolver.resolve(accusation)
        assert result.verdict == Verdict.CORRECT

    def test_correct_verdict_has_consequence_description(self, resolver, pacing):
        self._advance_past_gate(pacing)
        accusation = Accusation(
            accused_name="aldric",
            reasoning="All evidence points here",
            evidence_cited=["vial", "motive_letter"],
            confidence_level=0.85,
        )
        result = resolver.resolve(accusation)
        assert len(result.consequence_description) > 0

    def test_correct_verdict_state_updates_include_resolved(self, resolver, pacing):
        self._advance_past_gate(pacing)
        accusation = Accusation(
            accused_name="aldric",
            reasoning="Evidence is clear",
            evidence_cited=["vial", "motive_letter"],
            confidence_level=0.9,
        )
        result = resolver.resolve(accusation)
        assert result.state_updates.get("resolved") is True

    def test_correct_verdict_triggers_epilogue_transition(self, resolver, pacing):
        self._advance_past_gate(pacing)
        accusation = Accusation(
            accused_name="aldric",
            reasoning="Evidence is clear",
            evidence_cited=["vial", "motive_letter"],
            confidence_level=0.9,
        )
        result = resolver.resolve(accusation)
        assert result.state_updates.get("transition") == "epilogue"


# =====================================================================
# AC-2: Evidence Evaluation — Incorrect Accusation
# =====================================================================

class TestIncorrectAccusation:
    """Accusing the wrong suspect."""

    def _advance_past_gate(self, pacing: PacingClockRuntime) -> None:
        for _ in range(7):
            pacing.advance_scene()

    def test_wrong_suspect_returns_incorrect_verdict(self, resolver, pacing):
        self._advance_past_gate(pacing)
        accusation = Accusation(
            accused_name="brenna",
            reasoning="She had financial motive",
            evidence_cited=["ledger"],
            confidence_level=0.7,
        )
        result = resolver.resolve(accusation)
        assert result.verdict == Verdict.INCORRECT

    def test_incorrect_verdict_consequence_has_rebuttal(self, resolver, pacing):
        self._advance_past_gate(pacing)
        accusation = Accusation(
            accused_name="brenna",
            reasoning="She had financial motive",
            evidence_cited=["ledger"],
            confidence_level=0.7,
        )
        result = resolver.resolve(accusation)
        # Consequence should describe the rebuttal
        assert len(result.consequence_description) > 0

    def test_incorrect_verdict_does_not_resolve(self, resolver, pacing):
        self._advance_past_gate(pacing)
        accusation = Accusation(
            accused_name="brenna",
            reasoning="She had financial motive",
            evidence_cited=["ledger"],
            confidence_level=0.7,
        )
        result = resolver.resolve(accusation)
        assert result.state_updates.get("resolved") is not True

    def test_incorrect_verdict_increases_pressure(self, resolver, pacing):
        self._advance_past_gate(pacing)
        accusation = Accusation(
            accused_name="brenna",
            reasoning="She had financial motive",
            evidence_cited=["ledger"],
            confidence_level=0.7,
        )
        result = resolver.resolve(accusation)
        assert result.state_updates.get("pressure_increase", 0) > 0

    def test_incorrect_verdict_drops_cooperation(self, resolver, pacing):
        self._advance_past_gate(pacing)
        accusation = Accusation(
            accused_name="brenna",
            reasoning="She had financial motive",
            evidence_cited=["ledger"],
            confidence_level=0.7,
        )
        result = resolver.resolve(accusation)
        npc_updates = result.state_updates.get("npc_updates", {})
        assert "cooperation_drop" in str(npc_updates)


# =====================================================================
# AC-2: Evidence Evaluation — Partial Credit
# =====================================================================

class TestPartialAccusation:
    """Right suspect but wrong/insufficient evidence details."""

    def _advance_past_gate(self, pacing: PacingClockRuntime) -> None:
        for _ in range(7):
            pacing.advance_scene()

    def test_right_suspect_weak_evidence_returns_partial(self, resolver, pacing):
        """Correct suspect but citing non-implicating evidence → partial."""
        self._advance_past_gate(pacing)
        accusation = Accusation(
            accused_name="aldric",
            reasoning="Saw him near the scene",
            evidence_cited=["witness"],  # witness implicates both aldric and brenna
            confidence_level=0.5,
        )
        result = resolver.resolve(accusation)
        assert result.verdict == Verdict.PARTIAL

    def test_partial_verdict_notes_evidentiary_gaps(self, resolver, pacing):
        self._advance_past_gate(pacing)
        accusation = Accusation(
            accused_name="aldric",
            reasoning="Saw him near the scene",
            evidence_cited=["witness"],
            confidence_level=0.5,
        )
        result = resolver.resolve(accusation)
        assert result.state_updates.get("evidentiary_gaps") is not None

    def test_partial_verdict_reopens_investigation(self, resolver, pacing):
        self._advance_past_gate(pacing)
        accusation = Accusation(
            accused_name="aldric",
            reasoning="Saw him near the scene",
            evidence_cited=["witness"],
            confidence_level=0.5,
        )
        result = resolver.resolve(accusation)
        assert result.state_updates.get("investigation_reopened") is True

    def test_partial_verdict_provides_new_leads(self, resolver, pacing):
        self._advance_past_gate(pacing)
        accusation = Accusation(
            accused_name="aldric",
            reasoning="Saw him near the scene",
            evidence_cited=["witness"],
            confidence_level=0.5,
        )
        result = resolver.resolve(accusation)
        new_leads = result.state_updates.get("new_leads", [])
        assert len(new_leads) > 0


# =====================================================================
# AC-3: Dramatic Consequences — NPC state updates
# =====================================================================

class TestDramaticConsequences:
    """World state and NPC behaviour shift based on outcome."""

    def _advance_past_gate(self, pacing: PacingClockRuntime) -> None:
        for _ in range(7):
            pacing.advance_scene()

    def test_correct_accusation_records_in_history(self, resolver, pacing):
        self._advance_past_gate(pacing)
        accusation = Accusation(
            accused_name="aldric",
            reasoning="All evidence",
            evidence_cited=["vial", "motive_letter"],
            confidence_level=0.9,
        )
        result = resolver.resolve(accusation)
        history_entry = result.state_updates.get("accusation_record")
        assert history_entry is not None
        assert history_entry["accused"] == "aldric"
        assert history_entry["verdict"] == "correct"

    def test_incorrect_accusation_records_in_history(self, resolver, pacing):
        self._advance_past_gate(pacing)
        accusation = Accusation(
            accused_name="brenna",
            reasoning="Financial motive",
            evidence_cited=["ledger"],
            confidence_level=0.7,
        )
        result = resolver.resolve(accusation)
        history_entry = result.state_updates.get("accusation_record")
        assert history_entry is not None
        assert history_entry["accused"] == "brenna"
        assert history_entry["verdict"] == "incorrect"

    def test_incorrect_accusation_real_culprit_relaxes(self, resolver, pacing):
        """When wrong person accused, the real culprit's suspicion drops."""
        self._advance_past_gate(pacing)
        accusation = Accusation(
            accused_name="brenna",
            reasoning="Financial motive",
            evidence_cited=["ledger"],
            confidence_level=0.7,
        )
        result = resolver.resolve(accusation)
        npc_updates = result.state_updates.get("npc_updates", {})
        # Real culprit (aldric) should have relaxed suspicion
        aldric_update = npc_updates.get("aldric", {})
        assert aldric_update.get("suspicion_change", 0) < 0

    def test_multiple_incorrect_accusations_stack_pressure(
        self, assignment, discovered_clues, pacing_config, npcs
    ):
        """Each wrong accusation should increase pressure further."""
        pacing = PacingClockRuntime(pacing_config)
        for _ in range(7):
            pacing.advance_scene()
        resolver = AccusationResolver(
            assignment=assignment,
            discovered_clues=discovered_clues,
            pacing=pacing,
            npcs=npcs,
        )
        acc1 = Accusation(
            accused_name="brenna",
            reasoning="Financial motive",
            evidence_cited=["ledger"],
            confidence_level=0.7,
        )
        result1 = resolver.resolve(acc1)
        p1 = result1.state_updates.get("pressure_increase", 0)

        acc2 = Accusation(
            accused_name="brenna",
            reasoning="Tried again",
            evidence_cited=["witness"],
            confidence_level=0.6,
        )
        result2 = resolver.resolve(acc2)
        p2 = result2.state_updates.get("pressure_increase", 0)

        assert p2 >= p1, "Pressure should not decrease with repeated wrong accusations"


# =====================================================================
# AC-4: Integration — ClueGraph evidence cross-check
# =====================================================================

class TestClueGraphIntegration:
    """Evidence validation ties back to the clue activation system."""

    def test_validate_against_placed_clue_ids(self, placed_evidence, assignment, pacing, npcs):
        """Only placed evidence IDs are valid citations."""
        resolver = AccusationResolver(
            assignment=assignment,
            discovered_clues=placed_evidence,
            pacing=pacing,
            npcs=npcs,
        )
        placed_ids = {e.clue_id for e in placed_evidence}
        for clue_id in placed_ids:
            errors = resolver.validate_evidence([clue_id])
            assert errors == [], f"Placed clue {clue_id} should be valid"

    def test_fabricated_evidence_rejected(self, resolver):
        """Evidence IDs not in the graph are rejected."""
        errors = resolver.validate_evidence(["totally_made_up"])
        assert len(errors) == 1


class TestAccusationHistory:
    """GameState accusation history tracking for session scoring (56-10)."""

    def _advance_past_gate(self, pacing: PacingClockRuntime) -> None:
        for _ in range(7):
            pacing.advance_scene()

    def test_result_contains_accusation_count(self, resolver, pacing):
        self._advance_past_gate(pacing)
        accusation = Accusation(
            accused_name="aldric",
            reasoning="All evidence",
            evidence_cited=["vial", "motive_letter"],
            confidence_level=0.9,
        )
        result = resolver.resolve(accusation)
        assert "accusation_count" in result.state_updates

    def test_first_accusation_count_is_one(self, resolver, pacing):
        self._advance_past_gate(pacing)
        accusation = Accusation(
            accused_name="aldric",
            reasoning="All evidence",
            evidence_cited=["vial", "motive_letter"],
            confidence_level=0.9,
        )
        result = resolver.resolve(accusation)
        assert result.state_updates["accusation_count"] == 1

    def test_second_accusation_count_is_two(self, resolver, pacing):
        self._advance_past_gate(pacing)
        acc1 = Accusation(
            accused_name="brenna",
            reasoning="Wrong guess",
            evidence_cited=["ledger"],
            confidence_level=0.6,
        )
        resolver.resolve(acc1)

        acc2 = Accusation(
            accused_name="aldric",
            reasoning="Second try",
            evidence_cited=["vial"],
            confidence_level=0.8,
        )
        result2 = resolver.resolve(acc2)
        assert result2.state_updates["accusation_count"] == 2

    def test_confidence_recorded_in_history(self, resolver, pacing):
        self._advance_past_gate(pacing)
        accusation = Accusation(
            accused_name="aldric",
            reasoning="All evidence",
            evidence_cited=["vial", "motive_letter"],
            confidence_level=0.85,
        )
        result = resolver.resolve(accusation)
        record = result.state_updates["accusation_record"]
        assert record["confidence"] == pytest.approx(0.85)


# =====================================================================
# AC-4: NPC depth accessible for confession/rebuttal
# =====================================================================

class TestNpcDepthAccess:
    """Resolver uses NPC overlays for confession and rebuttal content."""

    def _advance_past_gate(self, pacing: PacingClockRuntime) -> None:
        for _ in range(7):
            pacing.advance_scene()

    def test_correct_accusation_references_guilty_truth(self, resolver, pacing):
        """Consequence description should incorporate the NPC's guilty truth."""
        self._advance_past_gate(pacing)
        accusation = Accusation(
            accused_name="aldric",
            reasoning="Found poison vial and jealousy letter",
            evidence_cited=["vial", "motive_letter"],
            confidence_level=0.9,
        )
        result = resolver.resolve(accusation)
        # The NPC's guilty truth is "Poisoned the well out of jealousy"
        assert result.state_updates.get("confession_seed") is not None

    def test_incorrect_accusation_uses_innocent_overlay(self, resolver, pacing):
        """Rebuttal should reference the accused's innocent overlay."""
        self._advance_past_gate(pacing)
        accusation = Accusation(
            accused_name="brenna",
            reasoning="She had financial motive",
            evidence_cited=["ledger"],
            confidence_level=0.7,
        )
        result = resolver.resolve(accusation)
        # Brenna's innocent overlay: actual_activity="Haggling at the docks"
        assert result.state_updates.get("rebuttal_seed") is not None

    def test_accusing_unknown_npc_raises(self, resolver, pacing):
        """Accusing an NPC not in the scenario should fail."""
        self._advance_past_gate(pacing)
        accusation = Accusation(
            accused_name="nobody_real",
            reasoning="Wild guess",
            evidence_cited=["vial"],
            confidence_level=0.5,
        )
        with pytest.raises(ValueError, match="unknown"):
            resolver.resolve(accusation)


# =====================================================================
# Edge cases
# =====================================================================

class TestEdgeCases:
    """Boundary conditions and edge cases."""

    def _advance_past_gate(self, pacing: PacingClockRuntime) -> None:
        for _ in range(7):
            pacing.advance_scene()

    def test_accusation_with_only_red_herrings(
        self, placed_evidence, assignment, pacing_config, npcs
    ):
        """Citing only red herrings against correct suspect → partial at best."""
        pacing = PacingClockRuntime(pacing_config)
        self._advance_past_gate(pacing)
        resolver = AccusationResolver(
            assignment=assignment,
            discovered_clues=placed_evidence,
            pacing=pacing,
            npcs=npcs,
        )
        accusation = Accusation(
            accused_name="aldric",
            reasoning="Found a suspicious dagger",
            evidence_cited=["red_dagger"],
            confidence_level=0.4,
        )
        result = resolver.resolve(accusation)
        assert result.verdict in (Verdict.PARTIAL, Verdict.INCORRECT)

    def test_accusation_at_exact_budget_boundary(
        self, assignment, discovered_clues, pacing_config, npcs
    ):
        """Can still accuse when all scenes consumed (finale)."""
        pacing = PacingClockRuntime(pacing_config)
        for _ in range(10):  # exhaust budget
            pacing.advance_scene()
        resolver = AccusationResolver(
            assignment=assignment,
            discovered_clues=discovered_clues,
            pacing=pacing,
            npcs=npcs,
        )
        assert resolver.can_accuse() is True

    def test_minimum_confidence_accusation(self, resolver, pacing):
        """Confidence at boundary (just above 0) is valid."""
        self._advance_past_gate(pacing)
        accusation = Accusation(
            accused_name="aldric",
            reasoning="Not very sure",
            evidence_cited=["vial"],
            confidence_level=0.01,
        )
        result = resolver.resolve(accusation)
        assert result.verdict is not None

    def test_accusing_non_guilty_eligible_suspect(self, resolver, pacing):
        """Accusing corwin (can_be_guilty=False) should still work — resolver
        evaluates against the hidden assignment, not the matrix."""
        self._advance_past_gate(pacing)
        accusation = Accusation(
            accused_name="corwin",
            reasoning="The guard did it",
            evidence_cited=["witness"],
            confidence_level=0.6,
        )
        # corwin is not in npcs fixture, so should raise
        with pytest.raises(ValueError, match="unknown"):
            resolver.resolve(accusation)

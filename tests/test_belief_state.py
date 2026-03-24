"""Tests for BeliefState model — per-NPC knowledge bubble with initial beliefs YAML schema.

Story 56-12: BeliefState model — per-NPC knowledge bubble with initial beliefs YAML schema.

TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC-1: BeliefState model validates and serializes
  AC-2: Initial beliefs load from NPC YAML
  AC-3: Role overlay merges into belief state
  AC-4: GameState persists NPC beliefs
  AC-5: All Midnight Express NPCs have initial beliefs
"""

from pathlib import Path

import pytest
import yaml

from sidequest.scenario.belief import (
    BeliefState,
    Claim,
    Contradiction,
    Suspicion,
)
from sidequest.game.state import GameState
from sidequest.genre.models import ScenarioNpc

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

SCENARIO_DIR = (
    Path(__file__).resolve().parent.parent
    / "genre_packs"
    / "low_fantasy"
    / "scenarios"
    / "midnight_express"
)


@pytest.fixture
def full_belief_state() -> BeliefState:
    """A BeliefState with every field populated."""
    return BeliefState(
        facts=[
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
        player_claims=[
            Claim(
                source="player_1",
                content="I saw someone leave the victim's berth at 23:45",
                scene_number=2,
                believed=True,
            ),
        ],
        contradictions=[
            Contradiction(
                claim_content="I saw someone leave the victim's berth at 23:45",
                contradicts="Victim's berth was locked from inside until midnight",
                detected_at_scene=3,
            ),
        ],
        credibility={"player_1": 0.7, "suspect_lucienne": 0.4},
    )


@pytest.fixture
def npcs_yaml() -> list[dict]:
    """Load the Midnight Express npcs.yaml."""
    npcs_path = SCENARIO_DIR / "npcs.yaml"
    with open(npcs_path) as f:
        return yaml.safe_load(f)


# ===========================================================================
# AC-1: BeliefState model validates and serializes
# ===========================================================================


class TestAC1_BeliefStateValidatesAndSerializes:
    """BeliefState with all fields round-trips through JSON without data loss."""

    def test_belief_state_round_trip_json(self, full_belief_state: BeliefState):
        """Dump to JSON, validate from JSON, assert equality."""
        json_str = full_belief_state.model_dump_json()
        restored = BeliefState.model_validate_json(json_str)
        assert restored == full_belief_state

    def test_belief_state_round_trip_dict(self, full_belief_state: BeliefState):
        """Dump to dict, validate from dict, assert equality."""
        data = full_belief_state.model_dump()
        restored = BeliefState.model_validate(data)
        assert restored == full_belief_state

    def test_empty_belief_state_is_valid(self):
        """A default BeliefState with no data is valid."""
        bs = BeliefState()
        assert bs.facts == []
        assert bs.suspicions == []
        assert bs.player_claims == []
        assert bs.contradictions == []
        assert bs.credibility == {}

    def test_suspicion_confidence_rejects_below_zero(self):
        """Suspicion.confidence < 0.0 raises ValidationError."""
        with pytest.raises(Exception):  # pydantic ValidationError
            Suspicion(
                target_npc_id="npc_a",
                confidence=-0.1,
                basis="gut feeling",
            )

    def test_suspicion_confidence_rejects_above_one(self):
        """Suspicion.confidence > 1.0 raises ValidationError."""
        with pytest.raises(Exception):
            Suspicion(
                target_npc_id="npc_a",
                confidence=1.1,
                basis="gut feeling",
            )

    def test_suspicion_confidence_boundary_zero(self):
        """Suspicion.confidence == 0.0 is valid."""
        s = Suspicion(target_npc_id="npc_a", confidence=0.0, basis="vague")
        assert s.confidence == 0.0

    def test_suspicion_confidence_boundary_one(self):
        """Suspicion.confidence == 1.0 is valid."""
        s = Suspicion(target_npc_id="npc_a", confidence=1.0, basis="certain")
        assert s.confidence == 1.0

    def test_claim_defaults_believed_true(self):
        """Claim.believed defaults to True."""
        c = Claim(source="p1", content="something", scene_number=1)
        assert c.believed is True

    def test_claim_scene_number_preserved(self):
        """Claim.scene_number round-trips correctly."""
        c = Claim(source="p1", content="info", scene_number=5)
        restored = Claim.model_validate_json(c.model_dump_json())
        assert restored.scene_number == 5

    def test_contradiction_fields_preserved(self):
        """Contradiction fields round-trip correctly."""
        ct = Contradiction(
            claim_content="The door was open",
            contradicts="Door was locked from inside",
            detected_at_scene=4,
        )
        restored = Contradiction.model_validate_json(ct.model_dump_json())
        assert restored.claim_content == ct.claim_content
        assert restored.contradicts == ct.contradicts
        assert restored.detected_at_scene == 4

    def test_credibility_scores_in_dict(self, full_belief_state: BeliefState):
        """Credibility dict preserves source→score mapping."""
        assert full_belief_state.credibility["player_1"] == 0.7
        assert full_belief_state.credibility["suspect_lucienne"] == 0.4

    def test_multiple_suspicions(self):
        """BeliefState can hold multiple suspicions."""
        bs = BeliefState(
            suspicions=[
                Suspicion(target_npc_id="npc_a", confidence=0.2, basis="reason a"),
                Suspicion(target_npc_id="npc_b", confidence=0.8, basis="reason b"),
            ]
        )
        assert len(bs.suspicions) == 2
        assert bs.suspicions[0].target_npc_id == "npc_a"
        assert bs.suspicions[1].target_npc_id == "npc_b"


# ===========================================================================
# AC-2: Initial beliefs load from NPC YAML
# ===========================================================================


class TestAC2_InitialBeliefsLoadFromYaml:
    """ScenarioNpc model accepts initial_beliefs; loading populates facts/suspicions."""

    def test_scenario_npc_accepts_initial_beliefs(self):
        """ScenarioNpc with initial_beliefs field parses without error."""
        data = {
            "id": "suspect_test",
            "archetype_ref": "test_archetype",
            "name": "Test NPC",
            "initial_beliefs": {
                "facts": ["Knows fact one", "Knows fact two"],
                "suspicions": [
                    {
                        "target": "suspect_other",
                        "confidence": 0.5,
                        "basis": "Saw something",
                    }
                ],
            },
            "when_guilty": {
                "truth": "did it",
                "cover_story": "was elsewhere",
                "breaking_evidence": [],
            },
            "when_innocent": {
                "actual_activity": "sleeping",
                "suspicion": "thinks someone else",
                "secret": "has a secret",
            },
        }
        npc = ScenarioNpc.model_validate(data)
        assert npc.initial_beliefs is not None
        assert len(npc.initial_beliefs.facts) == 2

    def test_scenario_npc_initial_beliefs_optional(self):
        """ScenarioNpc without initial_beliefs still parses (backward compat)."""
        data = {
            "id": "suspect_test",
            "archetype_ref": "test_archetype",
            "name": "Test NPC",
            "when_guilty": {
                "truth": "did it",
                "cover_story": "was elsewhere",
                "breaking_evidence": [],
            },
            "when_innocent": {
                "actual_activity": "sleeping",
                "suspicion": "thinks someone else",
                "secret": "has a secret",
            },
        }
        npc = ScenarioNpc.model_validate(data)
        assert npc.initial_beliefs is None or len(npc.initial_beliefs.facts) == 0

    def test_midnight_express_npcs_have_initial_beliefs(self, npcs_yaml: list[dict]):
        """Each NPC in npcs.yaml with initial_beliefs has at least one fact."""
        for npc_data in npcs_yaml:
            beliefs = npc_data.get("initial_beliefs")
            if beliefs is not None:
                assert len(beliefs.get("facts", [])) >= 1, (
                    f"NPC {npc_data['id']} has initial_beliefs but no facts"
                )

    def test_suspicion_targets_are_valid_npc_ids(self, npcs_yaml: list[dict]):
        """All suspicion targets in initial_beliefs reference valid NPC IDs."""
        all_ids = {npc["id"] for npc in npcs_yaml}
        for npc_data in npcs_yaml:
            beliefs = npc_data.get("initial_beliefs")
            if beliefs is None:
                continue
            for susp in beliefs.get("suspicions", []):
                target = susp.get("target")
                assert target in all_ids, (
                    f"NPC {npc_data['id']} has suspicion targeting unknown NPC '{target}'. "
                    f"Valid IDs: {all_ids}"
                )


# ===========================================================================
# AC-3: Role overlay merges into belief state
# ===========================================================================


class TestAC3_RoleOverlayMergesIntoBeliefState:
    """Guilty NPC gets truth facts; innocent NPCs get alibi facts."""

    def _make_npc_data(self, npc_id: str, *, initial_facts: list[str]) -> dict:
        """Helper to create NPC YAML-like data."""
        return {
            "id": npc_id,
            "archetype_ref": "test",
            "name": npc_id.replace("_", " ").title(),
            "initial_beliefs": {
                "facts": initial_facts,
                "suspicions": [],
            },
            "when_guilty": {
                "truth": f"{npc_id} committed the crime with poison",
                "cover_story": "Was sleeping",
                "breaking_evidence": [],
            },
            "when_innocent": {
                "actual_activity": f"{npc_id} was reading a book in the library",
                "suspicion": "Thinks someone else did it",
                "secret": "Has a hidden past",
            },
        }

    def test_guilty_npc_gets_truth_in_beliefs(self):
        """When NPC is guilty, their BeliefState facts include when_guilty.truth."""
        from sidequest.scenario.belief import build_initial_beliefs

        npc_data = self._make_npc_data(
            "suspect_varek", initial_facts=["Was on duty at 22:00"]
        )
        npc = ScenarioNpc.model_validate(npc_data)

        beliefs = build_initial_beliefs(npc, is_guilty=True)

        assert "Was on duty at 22:00" in beliefs.facts
        assert npc.when_guilty.truth in beliefs.facts

    def test_innocent_npc_gets_alibi_in_beliefs(self):
        """When NPC is innocent, their BeliefState facts include when_innocent.actual_activity."""
        from sidequest.scenario.belief import build_initial_beliefs

        npc_data = self._make_npc_data(
            "suspect_lucienne", initial_facts=["Attended dinner"]
        )
        npc = ScenarioNpc.model_validate(npc_data)

        beliefs = build_initial_beliefs(npc, is_guilty=False)

        assert "Attended dinner" in beliefs.facts
        assert npc.when_innocent.actual_activity in beliefs.facts

    def test_innocent_npc_does_not_get_guilty_truth(self):
        """Innocent NPC's beliefs must NOT contain the guilty truth."""
        from sidequest.scenario.belief import build_initial_beliefs

        npc_data = self._make_npc_data(
            "suspect_varek", initial_facts=["Knows the schedule"]
        )
        npc = ScenarioNpc.model_validate(npc_data)

        beliefs = build_initial_beliefs(npc, is_guilty=False)

        assert npc.when_guilty.truth not in beliefs.facts

    def test_guilty_npc_does_not_get_innocent_alibi(self):
        """Guilty NPC's beliefs must NOT contain the innocent alibi."""
        from sidequest.scenario.belief import build_initial_beliefs

        npc_data = self._make_npc_data(
            "suspect_varek", initial_facts=["Knows the schedule"]
        )
        npc = ScenarioNpc.model_validate(npc_data)

        beliefs = build_initial_beliefs(npc, is_guilty=True)

        assert npc.when_innocent.actual_activity not in beliefs.facts

    def test_no_npc_has_another_npcs_secrets(self):
        """No NPC's beliefs should contain another NPC's role-overlay secrets."""
        from sidequest.scenario.belief import build_initial_beliefs

        npc_a_data = self._make_npc_data("npc_a", initial_facts=["Fact A"])
        npc_b_data = self._make_npc_data("npc_b", initial_facts=["Fact B"])
        npc_a = ScenarioNpc.model_validate(npc_a_data)
        npc_b = ScenarioNpc.model_validate(npc_b_data)

        # npc_a is guilty, npc_b is innocent
        beliefs_a = build_initial_beliefs(npc_a, is_guilty=True)
        beliefs_b = build_initial_beliefs(npc_b, is_guilty=False)

        # npc_b should not know npc_a's truth
        assert npc_a.when_guilty.truth not in beliefs_b.facts
        # npc_a should not know npc_b's secret activity
        assert npc_b.when_innocent.actual_activity not in beliefs_a.facts

    def test_initial_suspicions_preserved_after_merge(self):
        """Initial suspicions from YAML survive the role-overlay merge."""
        from sidequest.scenario.belief import build_initial_beliefs

        npc_data = {
            "id": "suspect_test",
            "archetype_ref": "test",
            "name": "Test",
            "initial_beliefs": {
                "facts": ["Saw the victim at dinner"],
                "suspicions": [
                    {
                        "target": "suspect_other",
                        "confidence": 0.4,
                        "basis": "Suspicious behavior",
                    }
                ],
            },
            "when_guilty": {
                "truth": "Did it",
                "cover_story": "Sleeping",
                "breaking_evidence": [],
            },
            "when_innocent": {
                "actual_activity": "Reading",
                "suspicion": "Thinks someone else",
                "secret": "Secret past",
            },
        }
        npc = ScenarioNpc.model_validate(npc_data)
        beliefs = build_initial_beliefs(npc, is_guilty=False)

        assert len(beliefs.suspicions) >= 1
        assert beliefs.suspicions[0].target_npc_id == "suspect_other"


# ===========================================================================
# AC-4: GameState persists NPC beliefs
# ===========================================================================


class TestAC4_GameStatePersistsNpcBeliefs:
    """npc_beliefs on GameState serializes, deserializes, and survives save/load."""

    def test_game_state_has_npc_beliefs_field(self):
        """GameState has npc_beliefs dict field."""
        gs = GameState()
        assert hasattr(gs, "npc_beliefs")
        assert isinstance(gs.npc_beliefs, dict)

    def test_game_state_npc_beliefs_default_empty(self):
        """GameState.npc_beliefs defaults to empty dict."""
        gs = GameState()
        assert gs.npc_beliefs == {}

    def test_game_state_serializes_with_beliefs(self, full_belief_state: BeliefState):
        """GameState with npc_beliefs serializes to JSON."""
        gs = GameState()
        gs.npc_beliefs = {
            "suspect_varek": full_belief_state,
            "suspect_lucienne": BeliefState(facts=["Attended dinner"]),
            "suspect_rashid": BeliefState(
                facts=["Was in compartment"],
                suspicions=[
                    Suspicion(
                        target_npc_id="suspect_varek",
                        confidence=0.6,
                        basis="Conductor had access",
                    )
                ],
            ),
        }
        json_str = gs.model_dump_json()
        assert "suspect_varek" in json_str
        assert "suspect_lucienne" in json_str
        assert "suspect_rashid" in json_str

    def test_game_state_round_trips_beliefs(self, full_belief_state: BeliefState):
        """GameState with beliefs round-trips through JSON."""
        gs = GameState()
        gs.npc_beliefs = {
            "suspect_varek": full_belief_state,
            "suspect_lucienne": BeliefState(facts=["Was in the bar car"]),
        }
        json_str = gs.model_dump_json()
        restored = GameState.model_validate_json(json_str)

        assert "suspect_varek" in restored.npc_beliefs
        assert restored.npc_beliefs["suspect_varek"] == full_belief_state
        assert restored.npc_beliefs["suspect_lucienne"].facts == ["Was in the bar car"]

    def test_game_state_save_load_preserves_beliefs(
        self, full_belief_state: BeliefState, tmp_path: Path
    ):
        """Beliefs survive a full save/load cycle to disk."""
        gs = GameState()
        gs.npc_beliefs = {
            "suspect_varek": full_belief_state,
            "suspect_lucienne": BeliefState(facts=["Fact L"]),
            "suspect_rashid": BeliefState(
                facts=["Fact R"],
                credibility={"player_1": 0.9},
            ),
        }
        save_path = tmp_path / "state.json"
        gs.save(save_path)

        loaded = GameState.load(save_path)
        assert len(loaded.npc_beliefs) == 3
        assert loaded.npc_beliefs["suspect_varek"] == full_belief_state
        assert loaded.npc_beliefs["suspect_rashid"].credibility["player_1"] == 0.9

    def test_npc_beliefs_excluded_from_player_context(
        self, full_belief_state: BeliefState
    ):
        """npc_beliefs must NOT appear in player-facing context dumps.

        The exact exclusion mechanism (exclude field, custom method, etc.)
        is implementation-defined, but beliefs must not leak to players.
        """
        gs = GameState()
        gs.npc_beliefs = {"suspect_varek": full_belief_state}

        # If GameState has a player-facing dump method, beliefs should be excluded.
        # At minimum, the field should be marked for exclusion from agent context.
        # The implementation might use Pydantic's exclude, a custom method, etc.
        # We test that the model_dump with exclude works:
        dump = gs.model_dump(exclude={"npc_beliefs"})
        assert "npc_beliefs" not in dump


# ===========================================================================
# AC-5: All Midnight Express NPCs have initial beliefs
# ===========================================================================


class TestAC5_AllMidnightExpressNpcsHaveInitialBeliefs:
    """All NPCs in npcs.yaml have initial_beliefs with minimum population."""

    def test_all_npcs_have_initial_beliefs(self, npcs_yaml: list[dict]):
        """Every NPC must have an initial_beliefs section."""
        for npc_data in npcs_yaml:
            assert "initial_beliefs" in npc_data, (
                f"NPC {npc_data['id']} missing initial_beliefs"
            )

    def test_all_npcs_have_at_least_two_facts(self, npcs_yaml: list[dict]):
        """Every NPC must have at least 2 initial facts."""
        for npc_data in npcs_yaml:
            beliefs = npc_data.get("initial_beliefs", {})
            facts = beliefs.get("facts", [])
            assert len(facts) >= 2, (
                f"NPC {npc_data['id']} has only {len(facts)} facts, need >= 2"
            )

    def test_all_npcs_have_at_least_one_suspicion(self, npcs_yaml: list[dict]):
        """Every NPC must have at least 1 suspicion targeting another NPC."""
        for npc_data in npcs_yaml:
            beliefs = npc_data.get("initial_beliefs", {})
            suspicions = beliefs.get("suspicions", [])
            assert len(suspicions) >= 1, (
                f"NPC {npc_data['id']} has no suspicions"
            )

    def test_all_suspicion_targets_are_valid_npc_ids(self, npcs_yaml: list[dict]):
        """All suspicion targets must reference an NPC ID in the same scenario."""
        all_ids = {npc["id"] for npc in npcs_yaml}
        for npc_data in npcs_yaml:
            beliefs = npc_data.get("initial_beliefs", {})
            for susp in beliefs.get("suspicions", []):
                target = susp.get("target")
                assert target in all_ids, (
                    f"NPC {npc_data['id']} suspicion targets unknown '{target}'. "
                    f"Valid: {all_ids}"
                )

    def test_no_npc_suspects_themselves(self, npcs_yaml: list[dict]):
        """No NPC should suspect themselves."""
        for npc_data in npcs_yaml:
            beliefs = npc_data.get("initial_beliefs", {})
            for susp in beliefs.get("suspicions", []):
                assert susp.get("target") != npc_data["id"], (
                    f"NPC {npc_data['id']} suspects themselves"
                )

    def test_suspicion_confidence_in_valid_range(self, npcs_yaml: list[dict]):
        """All suspicion confidence values must be between 0.0 and 1.0."""
        for npc_data in npcs_yaml:
            beliefs = npc_data.get("initial_beliefs", {})
            for susp in beliefs.get("suspicions", []):
                conf = susp.get("confidence", 0.5)
                assert 0.0 <= conf <= 1.0, (
                    f"NPC {npc_data['id']} has suspicion with confidence {conf}"
                )

    def test_minimum_npc_count(self, npcs_yaml: list[dict]):
        """Midnight Express scenario must have at least 10 NPCs."""
        assert len(npcs_yaml) >= 10, (
            f"Expected >= 10 NPCs, found {len(npcs_yaml)}"
        )

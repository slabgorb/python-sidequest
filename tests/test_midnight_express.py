"""Tests for Midnight Express scenario pack.

Story 56-8: Murder on the Midnight Express — Orient Express locked-room
mystery scenario pack for the low_fantasy genre.

TDD RED — all tests fail until the YAML files exist at
genre_packs/low_fantasy/scenarios/midnight_express/.

Acceptance criteria:
  AC-1: scenario.yaml — roles, 3 acts, scene budget 14-18, pressure events, escalation beats
  AC-2: npcs.yaml — 5-7 suspects, conlang names, when_guilty/when_innocent states
  AC-3: clue_graph.yaml — 8-10 clues, multiple discovery methods, visibility, red herrings, deps
  AC-4: assignment_matrix.yaml — 3+ suspect configs, motive/method/opportunity vocabulary
  AC-5: atmosphere_matrix.yaml — 3+ variants, weather, mood, concurrent events
  AC-6: Integration tests exercising all components together
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

from sidequest.genre.models import (
    AssignmentMatrix,
    AtmosphereMatrix,
    AtmosphereVariant,
    ClueGraph,
    ClueNode,
    NpcInnocentOverlay,
    NpcRoleOverlay,
    PacingAct,
    PacingClock,
    PacingEscalationBeat,
    PlayerRole,
    PressureEvent,
    ScenarioMeta,
    ScenarioNpc,
    ScenarioPack,
    Suspect,
)
from sidequest.scenario.accusation import (
    Accusation,
    AccusationResolver,
    Verdict,
)
from sidequest.scenario.clue_activation import ClueGraphActivator, PlacedEvidence
from sidequest.scenario.engine import AssignmentEngine, ScenarioAssignment
from sidequest.scenario.npc_prompts import NpcPromptBuilder
from sidequest.scenario.pacing import PacingClockRuntime

# ---------------------------------------------------------------------------
# Paths & helpers
# ---------------------------------------------------------------------------

SCENARIO_DIR = (
    Path(__file__).resolve().parent.parent
    / "genre_packs"
    / "low_fantasy"
    / "scenarios"
    / "midnight_express"
)

# Generic English names that must NOT appear in NPC names.
_GENERIC_ENGLISH = re.compile(
    r"\b(the|conductor|passenger|steward|porter|guard|captain|doctor|"
    r"inspector|priest|bartender|merchant|killer|victim)\b",
    re.IGNORECASE,
)

# Conlang-appropriate name: at least two words, no generic English descriptors.
_NAME_LIKE = re.compile(r"^[A-Z][a-z]+([ '-][A-Z]?[a-z]+)+$")


def _load_yaml(path: Path) -> dict | list:
    """Load a YAML file; raises FileNotFoundError when file is missing (RED)."""
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _load_scenario_yaml() -> dict:
    return _load_yaml(SCENARIO_DIR / "scenario.yaml")


def _load_npcs_yaml() -> list[dict]:
    return _load_yaml(SCENARIO_DIR / "npcs.yaml")


def _load_clue_graph_yaml() -> dict:
    return _load_yaml(SCENARIO_DIR / "clue_graph.yaml")


def _load_assignment_matrix_yaml() -> dict:
    return _load_yaml(SCENARIO_DIR / "assignment_matrix.yaml")


def _load_atmosphere_matrix_yaml() -> dict:
    return _load_yaml(SCENARIO_DIR / "atmosphere_matrix.yaml")


# ===================================================================
# AC-1: Scenario YAML structure
# ===================================================================


class TestScenarioYAML:
    """AC-1: scenario.yaml defines roles, acts, pacing, pressure events."""

    def test_scenario_file_exists(self) -> None:
        assert (SCENARIO_DIR / "scenario.yaml").exists(), (
            "scenario.yaml must exist at genre_packs/low_fantasy/scenarios/midnight_express/"
        )

    def test_scenario_meta_loads(self) -> None:
        raw = _load_scenario_yaml()
        meta = ScenarioMeta(
            name=raw["name"],
            version=raw["version"],
            description=raw["description"],
            duration_minutes=raw["duration_minutes"],
            max_players=raw["max_players"],
        )
        assert meta.name
        assert meta.version
        assert meta.duration_minutes > 0

    def test_scenario_has_player_roles(self) -> None:
        raw = _load_scenario_yaml()
        roles = raw.get("player_roles", [])
        assert len(roles) >= 4, "Scenario must define 4-6 player roles"
        assert len(roles) <= 6, "Scenario must define 4-6 player roles"

    def test_player_roles_parse_as_models(self) -> None:
        raw = _load_scenario_yaml()
        for role_raw in raw["player_roles"]:
            role = PlayerRole(**role_raw)
            assert role.id
            assert role.archetype_hint
            assert role.narrative_position

    def test_player_roles_have_hooks(self) -> None:
        """At least one role should have required_hooks for character creation."""
        raw = _load_scenario_yaml()
        roles_with_hooks = [r for r in raw["player_roles"] if r.get("required_hooks")]
        assert len(roles_with_hooks) >= 1, "At least one role must have required_hooks"

    def test_pacing_has_three_acts(self) -> None:
        raw = _load_scenario_yaml()
        pacing = raw["pacing"]
        acts = pacing["acts"]
        assert len(acts) == 3, "Scenario must have exactly 3 acts"

    def test_pacing_acts_parse_as_models(self) -> None:
        raw = _load_scenario_yaml()
        for act_raw in raw["pacing"]["acts"]:
            act = PacingAct(**act_raw)
            assert act.id
            assert act.name
            assert act.scenes > 0
            assert act.narrator_tone

    def test_scene_budget_in_range(self) -> None:
        raw = _load_scenario_yaml()
        budget = raw["pacing"]["scene_budget"]
        assert 14 <= budget <= 18, f"Scene budget must be 14-18, got {budget}"

    def test_act_scenes_sum_to_budget(self) -> None:
        """Sum of act scenes must equal the scene budget."""
        raw = _load_scenario_yaml()
        pacing = raw["pacing"]
        budget = pacing["scene_budget"]
        total = sum(a["scenes"] for a in pacing["acts"])
        assert total == budget, (
            f"Act scenes sum {total} must equal scene budget {budget}"
        )

    def test_pressure_events_exist(self) -> None:
        raw = _load_scenario_yaml()
        events = raw["pacing"].get("pressure_events", [])
        assert len(events) >= 2, "Scenario must have at least 2 pressure events"

    def test_pressure_events_within_budget(self) -> None:
        raw = _load_scenario_yaml()
        pacing = raw["pacing"]
        budget = pacing["scene_budget"]
        for pe in pacing["pressure_events"]:
            parsed = PressureEvent(**pe)
            assert 1 <= parsed.at_scene <= budget, (
                f"Pressure event at scene {parsed.at_scene} is outside budget 1-{budget}"
            )

    def test_escalation_beats_at_required_thresholds(self) -> None:
        """Escalation beats must exist at ~50%, ~75%, and climax."""
        raw = _load_scenario_yaml()
        beats = raw["pacing"].get("escalation_beats", [])
        thresholds = [b["at"] for b in beats]
        assert any(0.45 <= t <= 0.55 for t in thresholds), (
            "Missing escalation beat near 50%"
        )
        assert any(0.70 <= t <= 0.80 for t in thresholds), (
            "Missing escalation beat near 75%"
        )
        assert any(t >= 0.90 for t in thresholds), (
            "Missing climax escalation beat (>= 90%)"
        )

    def test_pacing_clock_model_loads(self) -> None:
        """Full PacingClock model round-trip from scenario.yaml."""
        raw = _load_scenario_yaml()
        clock = PacingClock(
            scene_budget=raw["pacing"]["scene_budget"],
            acts=[PacingAct(**a) for a in raw["pacing"]["acts"]],
            pressure_events=[PressureEvent(**pe) for pe in raw["pacing"].get("pressure_events", [])],
            escalation_beats=[PacingEscalationBeat(**b) for b in raw["pacing"].get("escalation_beats", [])],
        )
        assert clock.scene_budget >= 14
        assert len(clock.acts) == 3

    def test_narrator_tone_per_act(self) -> None:
        """Each act must have distinct narrator_tone guidance."""
        raw = _load_scenario_yaml()
        tones = [a["narrator_tone"] for a in raw["pacing"]["acts"]]
        assert len(set(tones)) == 3, "Each act must have a distinct narrator tone"

    def test_trope_ranges_cover_full_arc(self) -> None:
        """Act trope ranges must start at 0.0 and end at 1.0."""
        raw = _load_scenario_yaml()
        acts = raw["pacing"]["acts"]
        first_range = acts[0]["trope_range"]
        last_range = acts[-1]["trope_range"]
        assert first_range[0] == 0.0, f"First act must start at 0.0, got {first_range[0]}"
        assert last_range[1] == 1.0, f"Last act must end at 1.0, got {last_range[1]}"


# ===================================================================
# AC-2: NPC definitions
# ===================================================================


class TestNpcDefinitions:
    """AC-2: npcs.yaml with 5-7 suspects, conlang names, guilt/innocence states."""

    def test_npcs_file_exists(self) -> None:
        assert (SCENARIO_DIR / "npcs.yaml").exists()

    def test_npc_count_in_range(self) -> None:
        npcs = _load_npcs_yaml()
        assert 5 <= len(npcs) <= 7, f"Must have 5-7 suspects, got {len(npcs)}"

    def test_npcs_parse_as_scenario_npc(self) -> None:
        npcs = _load_npcs_yaml()
        for npc_raw in npcs:
            npc = ScenarioNpc(**npc_raw)
            assert npc.id
            assert npc.archetype_ref
            assert npc.name

    def test_npc_ids_are_unique(self) -> None:
        npcs = _load_npcs_yaml()
        ids = [n["id"] for n in npcs]
        assert len(ids) == len(set(ids)), f"Duplicate NPC ids: {ids}"

    def test_npc_names_are_conlang(self) -> None:
        """No generic English descriptors in NPC names."""
        npcs = _load_npcs_yaml()
        for npc_raw in npcs:
            name = npc_raw["name"]
            assert not _GENERIC_ENGLISH.search(name), (
                f"NPC name '{name}' contains generic English descriptor"
            )

    def test_npc_names_are_not_single_word(self) -> None:
        """Names should be multi-part (first + last or title + name)."""
        npcs = _load_npcs_yaml()
        for npc_raw in npcs:
            name = npc_raw["name"]
            parts = name.strip().split()
            assert len(parts) >= 2, (
                f"NPC name '{name}' should have at least two parts"
            )

    def test_npc_names_are_unique(self) -> None:
        npcs = _load_npcs_yaml()
        names = [n["name"] for n in npcs]
        assert len(names) == len(set(names)), f"Duplicate NPC names: {names}"

    def test_distinct_archetypes(self) -> None:
        """NPCs should have at least 4 distinct archetype_refs."""
        npcs = _load_npcs_yaml()
        archetypes = {n["archetype_ref"] for n in npcs}
        assert len(archetypes) >= 4, (
            f"Need at least 4 distinct archetypes, got {archetypes}"
        )

    def test_when_guilty_has_required_fields(self) -> None:
        npcs = _load_npcs_yaml()
        for npc_raw in npcs:
            wg = npc_raw["when_guilty"]
            overlay = NpcRoleOverlay(**wg)
            assert overlay.truth, f"NPC {npc_raw['id']} when_guilty.truth is empty"
            assert overlay.cover_story, f"NPC {npc_raw['id']} when_guilty.cover_story is empty"
            # breaking_evidence can be empty for never-guilty NPCs

    def test_when_innocent_has_required_fields(self) -> None:
        npcs = _load_npcs_yaml()
        for npc_raw in npcs:
            wi = npc_raw["when_innocent"]
            overlay = NpcInnocentOverlay(**wi)
            assert overlay.actual_activity, (
                f"NPC {npc_raw['id']} when_innocent.actual_activity is empty"
            )
            assert overlay.secret, (
                f"NPC {npc_raw['id']} when_innocent.secret is empty"
            )

    def test_at_least_three_guilty_eligible(self) -> None:
        """At least 3 NPCs should have non-trivial when_guilty (can be the killer)."""
        npcs = _load_npcs_yaml()
        guilty_eligible = [
            n for n in npcs
            if n["when_guilty"].get("breaking_evidence")
        ]
        assert len(guilty_eligible) >= 3, (
            f"Need at least 3 guilty-eligible NPCs, got {len(guilty_eligible)}"
        )

    def test_breaking_evidence_references_clues(self) -> None:
        """Breaking evidence IDs should correspond to clue graph node IDs."""
        npcs = _load_npcs_yaml()
        clue_data = _load_clue_graph_yaml()
        node_ids = {n["id"] for n in clue_data["nodes"]}
        for npc_raw in npcs:
            for clue_id in npc_raw["when_guilty"].get("breaking_evidence", []):
                assert clue_id in node_ids, (
                    f"NPC {npc_raw['id']} breaking_evidence '{clue_id}' "
                    f"not found in clue graph nodes"
                )

    def test_each_npc_has_suspicion(self) -> None:
        """Every innocent NPC should suspect someone."""
        npcs = _load_npcs_yaml()
        for npc_raw in npcs:
            suspicion = npc_raw["when_innocent"].get("suspicion", "")
            assert suspicion, (
                f"NPC {npc_raw['id']} when_innocent.suspicion is empty"
            )


# ===================================================================
# AC-3: Clue graph
# ===================================================================


class TestClueGraph:
    """AC-3: clue_graph.yaml with 8-10 clues, discovery methods, visibility."""

    def test_clue_graph_file_exists(self) -> None:
        assert (SCENARIO_DIR / "clue_graph.yaml").exists()

    def test_clue_node_count(self) -> None:
        raw = _load_clue_graph_yaml()
        nodes = raw["nodes"]
        assert 8 <= len(nodes) <= 10, f"Must have 8-10 clue nodes, got {len(nodes)}"

    def test_clue_graph_parses_as_model(self) -> None:
        raw = _load_clue_graph_yaml()
        graph = ClueGraph(**raw)
        assert len(graph.nodes) >= 8

    def test_clue_ids_are_unique(self) -> None:
        raw = _load_clue_graph_yaml()
        ids = [n["id"] for n in raw["nodes"]]
        assert len(ids) == len(set(ids)), f"Duplicate clue IDs: {ids}"

    def test_multiple_discovery_methods(self) -> None:
        """Graph must use at least 3 of: search, interrogate, observe, forensic."""
        raw = _load_clue_graph_yaml()
        methods = {n["discovery_method"] for n in raw["nodes"]}
        assert len(methods) >= 3, (
            f"Must use at least 3 discovery methods, got {methods}"
        )

    def test_all_discovery_methods_valid(self) -> None:
        valid = {"search", "interrogate", "observe", "forensic"}
        raw = _load_clue_graph_yaml()
        for node in raw["nodes"]:
            assert node["discovery_method"] in valid, (
                f"Clue {node['id']} has invalid discovery_method '{node['discovery_method']}'"
            )

    def test_multiple_visibility_levels(self) -> None:
        """Graph must use at least 2 of: obvious, hidden, requires_skill."""
        raw = _load_clue_graph_yaml()
        levels = {n["visibility"] for n in raw["nodes"]}
        assert len(levels) >= 2, (
            f"Must use at least 2 visibility levels, got {levels}"
        )

    def test_has_red_herrings(self) -> None:
        """Graph must include at least 1 red herring in nodes or red_herrings list."""
        raw = _load_clue_graph_yaml()
        node_herrings = [n for n in raw["nodes"] if n.get("red_herring")]
        list_herrings = raw.get("red_herrings", [])
        total = len(node_herrings) + len(list_herrings)
        assert total >= 1, "Must have at least 1 red herring"

    def test_has_dependency_chains(self) -> None:
        """At least one clue must have requires (dependency chain)."""
        raw = _load_clue_graph_yaml()
        nodes_with_deps = [n for n in raw["nodes"] if n.get("requires")]
        assert len(nodes_with_deps) >= 1, (
            "Must have at least 1 clue with dependency requirements"
        )

    def test_dependency_references_valid(self) -> None:
        """All requires references must point to existing node IDs."""
        raw = _load_clue_graph_yaml()
        node_ids = {n["id"] for n in raw["nodes"]}
        for node in raw["nodes"]:
            for req in node.get("requires", []):
                assert req in node_ids, (
                    f"Clue {node['id']} requires '{req}' which doesn't exist"
                )

    def test_edges_reference_valid_nodes(self) -> None:
        raw = _load_clue_graph_yaml()
        node_ids = {n["id"] for n in raw["nodes"]}
        for edge in raw.get("edges", []):
            assert edge["from_node"] in node_ids, (
                f"Edge from_node '{edge['from_node']}' not in nodes"
            )
            assert edge["to_node"] in node_ids, (
                f"Edge to_node '{edge['to_node']}' not in nodes"
            )

    def test_clue_graph_is_acyclic(self) -> None:
        """ClueGraph model validates DAG — should not raise on valid data."""
        raw = _load_clue_graph_yaml()
        ClueGraph(**raw)  # raises ValueError if cycles exist

    def test_locations_are_train_specific(self) -> None:
        """Clue locations should reference train cars or Orient Express areas."""
        raw = _load_clue_graph_yaml()
        all_locations: set[str] = set()
        for node in raw["nodes"]:
            all_locations.update(node.get("locations", []))
        assert len(all_locations) >= 3, (
            f"Must have at least 3 distinct locations, got {all_locations}"
        )

    def test_implicates_reference_npc_ids(self) -> None:
        """Clues that implicate suspects must reference valid NPC IDs."""
        raw = _load_clue_graph_yaml()
        npcs = _load_npcs_yaml()
        npc_ids = {n["id"] for n in npcs}
        for node in raw["nodes"]:
            for suspect_id in node.get("implicates", []):
                assert suspect_id in npc_ids, (
                    f"Clue {node['id']} implicates '{suspect_id}' "
                    f"which is not a valid NPC ID"
                )

    def test_deduction_type_clues_have_requires(self) -> None:
        """Deduction-type clues must depend on other clues."""
        raw = _load_clue_graph_yaml()
        for node in raw["nodes"]:
            if node["type"] == "deduction":
                assert node.get("requires"), (
                    f"Deduction clue {node['id']} must have requires"
                )


# ===================================================================
# AC-4: Assignment matrix
# ===================================================================


class TestAssignmentMatrix:
    """AC-4: assignment_matrix.yaml with 3+ suspect configs, vocabulary."""

    def test_assignment_matrix_file_exists(self) -> None:
        assert (SCENARIO_DIR / "assignment_matrix.yaml").exists()

    def test_assignment_matrix_parses(self) -> None:
        raw = _load_assignment_matrix_yaml()
        matrix = AssignmentMatrix(**raw)
        assert len(matrix.suspects) >= 3

    def test_at_least_three_suspects(self) -> None:
        raw = _load_assignment_matrix_yaml()
        assert len(raw["suspects"]) >= 3, (
            f"Must have at least 3 suspects, got {len(raw['suspects'])}"
        )

    def test_at_least_two_guilty_eligible(self) -> None:
        raw = _load_assignment_matrix_yaml()
        guilty = [s for s in raw["suspects"] if s.get("can_be_guilty", True)]
        assert len(guilty) >= 2, "Must have at least 2 guilty-eligible suspects"

    def test_suspect_ids_match_npc_ids(self) -> None:
        """Suspect IDs in assignment matrix must correspond to NPC IDs."""
        raw = _load_assignment_matrix_yaml()
        npcs = _load_npcs_yaml()
        npc_ids = {n["id"] for n in npcs}
        for suspect in raw["suspects"]:
            assert suspect["id"] in npc_ids, (
                f"Suspect '{suspect['id']}' not found in npcs.yaml"
            )

    def test_motive_vocabulary(self) -> None:
        """Motives must include scenario-appropriate terms."""
        required = {"betrayal", "revenge", "greed", "jealousy", "ambition"}
        raw = _load_assignment_matrix_yaml()
        motives = set(raw["motives"])
        assert motives >= required, (
            f"Missing required motives: {required - motives}"
        )

    def test_method_vocabulary(self) -> None:
        """Methods must include the AC-specified terms."""
        required = {"poison", "suffocation", "stabbing", "blunt_force", "staged_accident"}
        raw = _load_assignment_matrix_yaml()
        methods = set(raw["methods"])
        assert methods >= required, (
            f"Missing required methods: {required - methods}"
        )

    def test_opportunity_vocabulary(self) -> None:
        """Opportunities must include Orient Express locations."""
        required = {"locked_car", "dining_hall", "sleeping_berth", "corridor", "engineering"}
        raw = _load_assignment_matrix_yaml()
        opportunities = set(raw["opportunities"])
        assert opportunities >= required, (
            f"Missing required opportunities: {required - opportunities}"
        )

    def test_suspects_reference_valid_vocabulary(self) -> None:
        """Each suspect's motives/methods/opportunities must be in the master lists."""
        raw = _load_assignment_matrix_yaml()
        # Model validator enforces this — just confirm it doesn't raise
        AssignmentMatrix(**raw)

    def test_each_guilty_suspect_has_diverse_methods(self) -> None:
        """Each guilty-eligible suspect should have at least 2 methods."""
        raw = _load_assignment_matrix_yaml()
        for suspect in raw["suspects"]:
            if suspect.get("can_be_guilty", True):
                assert len(suspect["methods"]) >= 2, (
                    f"Suspect '{suspect['id']}' needs at least 2 methods"
                )


# ===================================================================
# AC-5: Atmosphere matrix
# ===================================================================


class TestAtmosphereMatrix:
    """AC-5: atmosphere_matrix.yaml with 3+ variants, mood, weather, events."""

    def test_atmosphere_file_exists(self) -> None:
        assert (SCENARIO_DIR / "atmosphere_matrix.yaml").exists()

    def test_at_least_three_variants(self) -> None:
        raw = _load_atmosphere_matrix_yaml()
        variants = raw["variants"]
        assert len(variants) >= 3, f"Must have 3+ atmosphere variants, got {len(variants)}"

    def test_atmosphere_parses_as_model(self) -> None:
        raw = _load_atmosphere_matrix_yaml()
        atm = AtmosphereMatrix(**raw)
        assert len(atm.variants) >= 3

    def test_variant_ids_are_unique(self) -> None:
        raw = _load_atmosphere_matrix_yaml()
        ids = [v["id"] for v in raw["variants"]]
        assert len(ids) == len(set(ids)), f"Duplicate variant IDs: {ids}"

    def test_each_variant_has_weather(self) -> None:
        raw = _load_atmosphere_matrix_yaml()
        for v in raw["variants"]:
            variant = AtmosphereVariant(**v)
            assert variant.weather, f"Variant '{v['id']}' missing weather"

    def test_each_variant_has_mood_baseline(self) -> None:
        raw = _load_atmosphere_matrix_yaml()
        for v in raw["variants"]:
            variant = AtmosphereVariant(**v)
            assert variant.mood_baseline, f"Variant '{v['id']}' missing mood_baseline"

    def test_mood_baselines_are_orient_express_appropriate(self) -> None:
        """Mood baselines should evoke claustrophobic/paranoid/tense atmosphere."""
        raw = _load_atmosphere_matrix_yaml()
        moods = [v["mood_baseline"].lower() for v in raw["variants"]]
        mood_text = " ".join(moods)
        # At least one mood should contain tension-related words
        tension_words = {"claustrophobic", "paranoid", "tense", "dread", "suspicion", "unease"}
        found = {w for w in tension_words if w in mood_text}
        assert found, (
            f"Mood baselines should evoke tension. None of {tension_words} found in: {moods}"
        )

    def test_at_least_one_concurrent_event(self) -> None:
        """At least one variant should have a concurrent event."""
        raw = _load_atmosphere_matrix_yaml()
        with_events = [v for v in raw["variants"] if v.get("concurrent_event")]
        assert len(with_events) >= 1, "At least one variant needs a concurrent_event"

    def test_at_least_one_variant_has_npc_mood_overrides(self) -> None:
        raw = _load_atmosphere_matrix_yaml()
        with_overrides = [v for v in raw["variants"] if v.get("npc_mood_overrides")]
        assert len(with_overrides) >= 1, (
            "At least one variant should have npc_mood_overrides"
        )

    def test_npc_mood_override_ids_match_npcs(self) -> None:
        """NPC mood override keys must reference valid NPC IDs."""
        raw = _load_atmosphere_matrix_yaml()
        npcs = _load_npcs_yaml()
        npc_ids = {n["id"] for n in npcs}
        for v in raw["variants"]:
            for npc_id in v.get("npc_mood_overrides", {}):
                assert npc_id in npc_ids, (
                    f"Atmosphere variant '{v['id']}' mood override references "
                    f"unknown NPC '{npc_id}'"
                )


# ===================================================================
# AC-6: Integration tests — all components wired together
# ===================================================================


class TestIntegrationAssignment:
    """Integration: AssignmentEngine produces valid assignments from Midnight Express data."""

    def test_engine_produces_assignment(self) -> None:
        matrix = AssignmentMatrix(**_load_assignment_matrix_yaml())
        atm = AtmosphereMatrix(**_load_atmosphere_matrix_yaml())
        engine = AssignmentEngine(matrix, atm)
        assignment = engine.assign(seed=42)
        assert isinstance(assignment, ScenarioAssignment)
        assert assignment.suspect_id
        assert assignment.motive
        assert assignment.method
        assert assignment.opportunity
        assert assignment.atmosphere_id

    def test_deterministic_seed(self) -> None:
        """Same seed produces same assignment."""
        matrix = AssignmentMatrix(**_load_assignment_matrix_yaml())
        atm = AtmosphereMatrix(**_load_atmosphere_matrix_yaml())
        engine = AssignmentEngine(matrix, atm)
        a1 = engine.assign(seed=99)
        a2 = engine.assign(seed=99)
        assert a1 == a2

    def test_different_seeds_can_produce_different_suspects(self) -> None:
        """With enough seeds, different guilty suspects should appear."""
        matrix = AssignmentMatrix(**_load_assignment_matrix_yaml())
        atm = AtmosphereMatrix(**_load_atmosphere_matrix_yaml())
        engine = AssignmentEngine(matrix, atm)
        suspects = {engine.assign(seed=i).suspect_id for i in range(100)}
        assert len(suspects) >= 2, "Different seeds should produce at least 2 distinct suspects"


class TestIntegrationNpcPrompts:
    """Integration: NpcPromptBuilder generates prompts from Midnight Express data."""

    def _make_assignment(self) -> ScenarioAssignment:
        matrix = AssignmentMatrix(**_load_assignment_matrix_yaml())
        atm = AtmosphereMatrix(**_load_atmosphere_matrix_yaml())
        return AssignmentEngine(matrix, atm).assign(seed=42)

    def test_guilty_prompt_generation(self) -> None:
        assignment = self._make_assignment()
        builder = NpcPromptBuilder(assignment)
        npcs = _load_npcs_yaml()
        guilty_npc = next(n for n in npcs if n["id"] == assignment.suspect_id)
        npc_dict = {
            "npc_id": guilty_npc["id"],
            "name": guilty_npc["name"],
            "archetype_ref": guilty_npc["archetype_ref"],
            "personality": "",
            "backstory": "",
        }
        guilt_context = {
            "truth": guilty_npc["when_guilty"]["truth"],
            "cover_story": guilty_npc["when_guilty"]["cover_story"],
            "breaking_point": ", ".join(guilty_npc["when_guilty"]["breaking_evidence"]),
        }
        prompt = builder.build_guilty(npc=npc_dict, guilt_context=guilt_context)
        assert "GUILTY" in prompt
        assert guilty_npc["name"] in prompt
        assert assignment.motive.upper() in prompt.upper() or assignment.motive in prompt

    def test_innocent_prompt_generation(self) -> None:
        assignment = self._make_assignment()
        builder = NpcPromptBuilder(assignment)
        npcs = _load_npcs_yaml()
        innocent_npc = next(n for n in npcs if n["id"] != assignment.suspect_id)
        npc_dict = {
            "npc_id": innocent_npc["id"],
            "name": innocent_npc["name"],
            "archetype_ref": innocent_npc["archetype_ref"],
            "personality": "",
            "backstory": "",
        }
        innocence_context = {
            "alibi": innocent_npc["when_innocent"]["actual_activity"],
            "suspicion_list": [
                {"suspect": innocent_npc["when_innocent"]["suspicion"], "reason": "observed behavior"}
            ],
            "evasion_secret": innocent_npc["when_innocent"]["secret"],
        }
        prompt = builder.build_innocent(npc=npc_dict, innocence_context=innocence_context)
        assert "INNOCENT" in prompt
        assert innocent_npc["name"] in prompt


class TestIntegrationClueActivation:
    """Integration: ClueGraphActivator places evidence from Midnight Express data."""

    def test_activate_places_all_clues(self) -> None:
        graph = ClueGraph(**_load_clue_graph_yaml())
        matrix = AssignmentMatrix(**_load_assignment_matrix_yaml())
        atm = AtmosphereMatrix(**_load_atmosphere_matrix_yaml())
        assignment = AssignmentEngine(matrix, atm).assign(seed=42)

        activator = ClueGraphActivator(graph, assignment)
        evidence = activator.activate()
        assert len(evidence) >= 8, "Must place at least 8 pieces of evidence"
        assert all(isinstance(e, PlacedEvidence) for e in evidence)

    def test_red_herrings_are_tagged(self) -> None:
        graph = ClueGraph(**_load_clue_graph_yaml())
        matrix = AssignmentMatrix(**_load_assignment_matrix_yaml())
        atm = AtmosphereMatrix(**_load_atmosphere_matrix_yaml())
        assignment = AssignmentEngine(matrix, atm).assign(seed=42)

        activator = ClueGraphActivator(graph, assignment)
        evidence = activator.activate()
        herrings = [e for e in evidence if e.is_red_herring]
        assert len(herrings) >= 1, "Must have at least 1 red herring in placed evidence"

    def test_discovery_methods_varied(self) -> None:
        graph = ClueGraph(**_load_clue_graph_yaml())
        matrix = AssignmentMatrix(**_load_assignment_matrix_yaml())
        atm = AtmosphereMatrix(**_load_atmosphere_matrix_yaml())
        assignment = AssignmentEngine(matrix, atm).assign(seed=42)

        activator = ClueGraphActivator(graph, assignment)
        evidence = activator.activate()
        methods = {e.discovery_method for e in evidence}
        assert len(methods) >= 3, f"Evidence should have 3+ discovery methods, got {methods}"


class TestIntegrationPacing:
    """Integration: PacingClockRuntime drives the Midnight Express scenario."""

    def _make_clock(self) -> PacingClockRuntime:
        raw = _load_scenario_yaml()
        clock = PacingClock(
            scene_budget=raw["pacing"]["scene_budget"],
            acts=[PacingAct(**a) for a in raw["pacing"]["acts"]],
            pressure_events=[PressureEvent(**pe) for pe in raw["pacing"].get("pressure_events", [])],
            escalation_beats=[PacingEscalationBeat(**b) for b in raw["pacing"].get("escalation_beats", [])],
        )
        return PacingClockRuntime(clock)

    def test_initial_state(self) -> None:
        runtime = self._make_clock()
        assert runtime.scenes_consumed == 0
        assert runtime.scenes_remaining >= 14
        assert runtime.progression == 0.0

    def test_advance_through_all_scenes(self) -> None:
        runtime = self._make_clock()
        budget = runtime.scenes_remaining
        all_events: list = []
        for _ in range(budget):
            events = runtime.advance_scene()
            all_events.extend(events)
        assert runtime.scenes_remaining == 0
        assert runtime.progression == 1.0
        assert len(all_events) >= 2, "Should trigger at least 2 pressure events"

    def test_finale_detection(self) -> None:
        runtime = self._make_clock()
        budget = runtime.scenes_remaining
        for _ in range(budget - 1):
            runtime.advance_scene()
        assert runtime.is_finale(), "Should be in finale on last scene"

    def test_escalation_beats_fire(self) -> None:
        runtime = self._make_clock()
        budget = runtime.scenes_remaining
        half = budget // 2
        for _ in range(half):
            runtime.advance_scene()
        beats = runtime.active_escalation_beats()
        assert len(beats) >= 1, "Should have at least 1 escalation beat at ~50%"

    def test_budget_exhaustion_raises(self) -> None:
        runtime = self._make_clock()
        budget = runtime.scenes_remaining
        for _ in range(budget):
            runtime.advance_scene()
        with pytest.raises(RuntimeError, match="budget exhausted"):
            runtime.advance_scene()


class TestIntegrationAccusation:
    """Integration: AccusationResolver end-to-end with Midnight Express data."""

    def _setup(self, seed: int = 42) -> tuple[
        ScenarioAssignment,
        list[PlacedEvidence],
        PacingClockRuntime,
        list[ScenarioNpc],
    ]:
        matrix = AssignmentMatrix(**_load_assignment_matrix_yaml())
        atm = AtmosphereMatrix(**_load_atmosphere_matrix_yaml())
        assignment = AssignmentEngine(matrix, atm).assign(seed=seed)

        graph = ClueGraph(**_load_clue_graph_yaml())
        activator = ClueGraphActivator(graph, assignment)
        evidence = activator.activate()

        raw = _load_scenario_yaml()
        clock = PacingClock(
            scene_budget=raw["pacing"]["scene_budget"],
            acts=[PacingAct(**a) for a in raw["pacing"]["acts"]],
            pressure_events=[PressureEvent(**pe) for pe in raw["pacing"].get("pressure_events", [])],
            escalation_beats=[PacingEscalationBeat(**b) for b in raw["pacing"].get("escalation_beats", [])],
        )
        runtime = PacingClockRuntime(clock)

        npcs = [ScenarioNpc(**n) for n in _load_npcs_yaml()]

        return assignment, evidence, runtime, npcs

    def _advance_past_threshold(self, runtime: PacingClockRuntime) -> None:
        """Advance past the 60% accusation threshold."""
        budget = runtime.scenes_remaining + runtime.scenes_consumed
        target = int(budget * 0.65) + 1
        for _ in range(min(target, runtime.scenes_remaining)):
            runtime.advance_scene()

    def test_cannot_accuse_too_early(self) -> None:
        assignment, evidence, runtime, npcs = self._setup()
        resolver = AccusationResolver(assignment, evidence, runtime, npcs)
        assert not resolver.can_accuse(), (
            "Should not be able to accuse at 0% progression"
        )

    def test_can_accuse_after_threshold(self) -> None:
        assignment, evidence, runtime, npcs = self._setup()
        self._advance_past_threshold(runtime)
        resolver = AccusationResolver(assignment, evidence, runtime, npcs)
        assert resolver.can_accuse()

    def test_correct_accusation_with_strong_evidence(self) -> None:
        assignment, evidence, runtime, npcs = self._setup()
        self._advance_past_threshold(runtime)
        resolver = AccusationResolver(assignment, evidence, runtime, npcs)

        # Find breaking evidence for the guilty suspect
        guilty_npc = next(n for n in npcs if n.id == assignment.suspect_id)
        breaking = guilty_npc.when_guilty.breaking_evidence
        evidence_to_cite = breaking if breaking else [evidence[0].clue_id]

        accusation = Accusation(
            accused_name=assignment.suspect_id,
            reasoning="The evidence points clearly to this suspect.",
            evidence_cited=evidence_to_cite,
            confidence_level=0.9,
        )
        result = resolver.resolve(accusation)
        assert result.verdict == Verdict.CORRECT
        assert result.state_updates["resolved"] is True

    def test_incorrect_accusation(self) -> None:
        assignment, evidence, runtime, npcs = self._setup()
        self._advance_past_threshold(runtime)
        resolver = AccusationResolver(assignment, evidence, runtime, npcs)

        innocent_id = next(n.id for n in npcs if n.id != assignment.suspect_id)
        non_herring = next(
            (e for e in evidence if not e.is_red_herring),
            evidence[0],
        )
        accusation = Accusation(
            accused_name=innocent_id,
            reasoning="I think this person did it.",
            evidence_cited=[non_herring.clue_id],
            confidence_level=0.5,
        )
        result = resolver.resolve(accusation)
        assert result.verdict == Verdict.INCORRECT
        assert result.state_updates["resolved"] is False

    def test_partial_accusation_right_suspect_weak_evidence(self) -> None:
        assignment, evidence, runtime, npcs = self._setup()
        self._advance_past_threshold(runtime)
        resolver = AccusationResolver(assignment, evidence, runtime, npcs)

        # Cite only non-breaking evidence against the right suspect
        guilty_npc = next(n for n in npcs if n.id == assignment.suspect_id)
        breaking = set(guilty_npc.when_guilty.breaking_evidence)
        non_breaking = [
            e.clue_id for e in evidence
            if e.clue_id not in breaking and not e.is_red_herring
        ]
        if not non_breaking:
            pytest.skip("No non-breaking evidence available for partial test")

        accusation = Accusation(
            accused_name=assignment.suspect_id,
            reasoning="Suspicious behavior observed.",
            evidence_cited=[non_breaking[0]],
            confidence_level=0.6,
        )
        result = resolver.resolve(accusation)
        assert result.verdict == Verdict.PARTIAL
        assert result.state_updates.get("investigation_reopened") is True


class TestIntegrationFullScenarioPack:
    """Integration: ScenarioPack assembles all Midnight Express components."""

    def test_scenario_pack_assembles(self) -> None:
        """All YAML files assemble into a valid ScenarioPack."""
        scenario_raw = _load_scenario_yaml()
        meta = ScenarioMeta(
            name=scenario_raw["name"],
            version=scenario_raw["version"],
            description=scenario_raw["description"],
            duration_minutes=scenario_raw["duration_minutes"],
            max_players=scenario_raw["max_players"],
        )
        pack = ScenarioPack(
            meta=meta,
            assignment_matrix=AssignmentMatrix(**_load_assignment_matrix_yaml()),
            clue_graph=ClueGraph(**_load_clue_graph_yaml()),
            atmosphere=AtmosphereMatrix(**_load_atmosphere_matrix_yaml()),
            pacing=PacingClock(
                scene_budget=scenario_raw["pacing"]["scene_budget"],
                acts=[PacingAct(**a) for a in scenario_raw["pacing"]["acts"]],
                pressure_events=[PressureEvent(**pe) for pe in scenario_raw["pacing"].get("pressure_events", [])],
                escalation_beats=[PacingEscalationBeat(**b) for b in scenario_raw["pacing"].get("escalation_beats", [])],
            ),
            npcs=[ScenarioNpc(**n) for n in _load_npcs_yaml()],
            player_roles=[PlayerRole(**r) for r in scenario_raw.get("player_roles", [])],
        )
        assert pack.meta.name
        assert len(pack.npcs) >= 5
        assert len(pack.clue_graph.nodes) >= 8
        assert len(pack.assignment_matrix.suspects) >= 3
        assert len(pack.atmosphere.variants) >= 3
        assert pack.pacing.scene_budget >= 14

    def test_scenario_pack_round_trip(self) -> None:
        """ScenarioPack survives model_dump → model_validate."""
        scenario_raw = _load_scenario_yaml()
        meta = ScenarioMeta(
            name=scenario_raw["name"],
            version=scenario_raw["version"],
            description=scenario_raw["description"],
            duration_minutes=scenario_raw["duration_minutes"],
            max_players=scenario_raw["max_players"],
        )
        pack = ScenarioPack(
            meta=meta,
            assignment_matrix=AssignmentMatrix(**_load_assignment_matrix_yaml()),
            clue_graph=ClueGraph(**_load_clue_graph_yaml()),
            atmosphere=AtmosphereMatrix(**_load_atmosphere_matrix_yaml()),
            pacing=PacingClock(
                scene_budget=scenario_raw["pacing"]["scene_budget"],
                acts=[PacingAct(**a) for a in scenario_raw["pacing"]["acts"]],
                pressure_events=[PressureEvent(**pe) for pe in scenario_raw["pacing"].get("pressure_events", [])],
                escalation_beats=[PacingEscalationBeat(**b) for b in scenario_raw["pacing"].get("escalation_beats", [])],
            ),
            npcs=[ScenarioNpc(**n) for n in _load_npcs_yaml()],
            player_roles=[PlayerRole(**r) for r in scenario_raw.get("player_roles", [])],
        )
        dumped = pack.model_dump()
        restored = ScenarioPack.model_validate(dumped)
        assert restored.meta.name == pack.meta.name
        assert len(restored.npcs) == len(pack.npcs)
        assert len(restored.clue_graph.nodes) == len(pack.clue_graph.nodes)

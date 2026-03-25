"""Tests for The Warehouse scenario pack.

Story 56-9: The Warehouse — Reservoir Dogs rat-hunt variant for pulp_noir.

TDD RED — all tests fail until the YAML files exist at
genre_packs/pulp_noir/scenarios/the_warehouse/.

Acceptance criteria:
  AC-1: Scenario loads with behavioral clue graph (contradictions, knowledge patterns)
  AC-2: Same engine serves different tension type — identical model classes, no code changes
  AC-3: Rat overlays express sympathetic motive (leverage, family, coercion)
  AC-4: Tighter pacing — scene budget 10, 3 acts (2+6+2), pressure events in final 3 scenes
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
    / "pulp_noir"
    / "scenarios"
    / "the_warehouse"
)

# Generic English names that must NOT appear in NPC names.
_GENERIC_ENGLISH = re.compile(
    r"\b(the|driver|thief|robber|guard|boss|leader|muscle|rat|"
    r"informant|cop|police|criminal|gangster|crook)\b",
    re.IGNORECASE,
)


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
# AC-1: Scenario loads with behavioral clue graph
# ===================================================================


class TestScenarioYAML:
    """AC-1: scenario.yaml — metadata, player roles, pacing, pressure events."""

    def test_scenario_file_exists(self) -> None:
        assert (SCENARIO_DIR / "scenario.yaml").exists(), (
            "scenario.yaml must exist at genre_packs/pulp_noir/scenarios/the_warehouse/"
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

    def test_scenario_name_is_warehouse(self) -> None:
        raw = _load_scenario_yaml()
        assert "warehouse" in raw["name"].lower(), (
            f"Scenario name should reference the warehouse, got '{raw['name']}'"
        )

    def test_scenario_description_mentions_heist(self) -> None:
        """Description should establish the post-heist setting."""
        raw = _load_scenario_yaml()
        desc = raw["description"].lower()
        assert "heist" in desc or "robbery" in desc or "job" in desc, (
            "Description should reference the heist/robbery/job"
        )

    def test_scenario_has_player_roles(self) -> None:
        raw = _load_scenario_yaml()
        roles = raw.get("player_roles", [])
        assert len(roles) >= 2, "Scenario must define at least 2 player roles"
        assert len(roles) <= 5, "Scenario must define at most 5 player roles"

    def test_player_roles_parse_as_models(self) -> None:
        raw = _load_scenario_yaml()
        for role_raw in raw["player_roles"]:
            role = PlayerRole(**role_raw)
            assert role.id
            assert role.archetype_hint
            assert role.narrative_position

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


class TestTighterPacing:
    """AC-4: Tighter pacing — scene budget 10, acts 2+6+2, pressure in final 3."""

    def test_scene_budget_is_ten(self) -> None:
        """Warehouse uses a tighter scene budget of 10 (vs Midnight Express 16)."""
        raw = _load_scenario_yaml()
        budget = raw["pacing"]["scene_budget"]
        assert budget == 10, f"Scene budget must be exactly 10, got {budget}"

    def test_act_structure_2_6_2(self) -> None:
        """Acts must be structured as 2+6+2 scenes."""
        raw = _load_scenario_yaml()
        acts = raw["pacing"]["acts"]
        scene_counts = [a["scenes"] for a in acts]
        assert scene_counts == [2, 6, 2], (
            f"Act structure must be [2, 6, 2], got {scene_counts}"
        )

    def test_act_scenes_sum_to_budget(self) -> None:
        raw = _load_scenario_yaml()
        pacing = raw["pacing"]
        budget = pacing["scene_budget"]
        total = sum(a["scenes"] for a in pacing["acts"])
        assert total == budget, (
            f"Act scenes sum {total} must equal scene budget {budget}"
        )

    def test_pressure_events_in_final_three_scenes(self) -> None:
        """Pressure events must fire in the final 3 scenes (scenes 8, 9, 10)."""
        raw = _load_scenario_yaml()
        pacing = raw["pacing"]
        budget = pacing["scene_budget"]
        events = pacing.get("pressure_events", [])
        final_three = {budget - 2, budget - 1, budget}  # scenes 8, 9, 10
        event_scenes = {pe["at_scene"] for pe in events}
        in_final = event_scenes & final_three
        assert len(in_final) >= 1, (
            f"At least 1 pressure event must be in final 3 scenes {final_three}, "
            f"got events at scenes {event_scenes}"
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

    def test_escalation_beats_exist(self) -> None:
        raw = _load_scenario_yaml()
        beats = raw["pacing"].get("escalation_beats", [])
        assert len(beats) >= 2, "Must have at least 2 escalation beats"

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

    def test_pacing_clock_model_loads(self) -> None:
        """Full PacingClock model round-trip from scenario.yaml."""
        raw = _load_scenario_yaml()
        clock = PacingClock(
            scene_budget=raw["pacing"]["scene_budget"],
            acts=[PacingAct(**a) for a in raw["pacing"]["acts"]],
            pressure_events=[PressureEvent(**pe) for pe in raw["pacing"].get("pressure_events", [])],
            escalation_beats=[PacingEscalationBeat(**b) for b in raw["pacing"].get("escalation_beats", [])],
        )
        assert clock.scene_budget == 10
        assert len(clock.acts) == 3


# ===================================================================
# AC-1 (cont): Behavioral clue graph
# ===================================================================


class TestBehavioralClueGraph:
    """AC-1: Clue graph uses behavioral/testimonial evidence, not physical."""

    def test_clue_graph_file_exists(self) -> None:
        assert (SCENARIO_DIR / "clue_graph.yaml").exists()

    def test_clue_graph_parses_as_model(self) -> None:
        raw = _load_clue_graph_yaml()
        graph = ClueGraph(**raw)
        assert len(graph.nodes) >= 6

    def test_clue_node_count(self) -> None:
        """Warehouse should have 6-10 behavioral clue nodes."""
        raw = _load_clue_graph_yaml()
        nodes = raw["nodes"]
        assert 6 <= len(nodes) <= 10, f"Must have 6-10 clue nodes, got {len(nodes)}"

    def test_clue_ids_are_unique(self) -> None:
        raw = _load_clue_graph_yaml()
        ids = [n["id"] for n in raw["nodes"]]
        assert len(ids) == len(set(ids)), f"Duplicate clue IDs: {ids}"

    def test_predominantly_behavioral_or_testimonial(self) -> None:
        """Majority of clues must be behavioral or testimonial (not physical)."""
        raw = _load_clue_graph_yaml()
        nodes = raw["nodes"]
        behavioral = [n for n in nodes if n["type"] in ("behavioral", "testimonial")]
        ratio = len(behavioral) / len(nodes)
        assert ratio >= 0.5, (
            f"At least 50% of clues must be behavioral/testimonial, "
            f"got {len(behavioral)}/{len(nodes)} ({ratio:.0%})"
        )

    def test_interrogate_is_primary_discovery_method(self) -> None:
        """Interrogation should be the most common discovery method."""
        raw = _load_clue_graph_yaml()
        nodes = raw["nodes"]
        interrogate_count = sum(1 for n in nodes if n["discovery_method"] == "interrogate")
        assert interrogate_count >= 3, (
            f"Interrogation should be primary discovery method (3+), got {interrogate_count}"
        )

    def test_multiple_discovery_methods(self) -> None:
        """Graph must use at least 2 of: search, interrogate, observe, forensic."""
        raw = _load_clue_graph_yaml()
        methods = {n["discovery_method"] for n in raw["nodes"]}
        assert len(methods) >= 2, (
            f"Must use at least 2 discovery methods, got {methods}"
        )

    def test_multiple_visibility_levels(self) -> None:
        raw = _load_clue_graph_yaml()
        levels = {n["visibility"] for n in raw["nodes"]}
        assert len(levels) >= 2, (
            f"Must use at least 2 visibility levels, got {levels}"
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

    def test_implicates_reference_npc_ids(self) -> None:
        """Clues that implicate crew must reference valid NPC IDs."""
        raw = _load_clue_graph_yaml()
        npcs = _load_npcs_yaml()
        npc_ids = {n["id"] for n in npcs}
        for node in raw["nodes"]:
            for suspect_id in node.get("implicates", []):
                assert suspect_id in npc_ids, (
                    f"Clue {node['id']} implicates '{suspect_id}' "
                    f"which is not a valid NPC ID"
                )

    def test_has_dependency_chains(self) -> None:
        """At least one clue must have requires (dependency chain)."""
        raw = _load_clue_graph_yaml()
        nodes_with_deps = [n for n in raw["nodes"] if n.get("requires")]
        assert len(nodes_with_deps) >= 1, (
            "Must have at least 1 clue with dependency requirements"
        )

    def test_dependency_references_valid(self) -> None:
        raw = _load_clue_graph_yaml()
        node_ids = {n["id"] for n in raw["nodes"]}
        for node in raw["nodes"]:
            for req in node.get("requires", []):
                assert req in node_ids, (
                    f"Clue {node['id']} requires '{req}' which doesn't exist"
                )


# ===================================================================
# AC-2: Same engine, different tension type — no code changes
# ===================================================================


class TestEngineGenerality:
    """AC-2: Warehouse uses identical model classes as Midnight Express."""

    def test_assignment_matrix_uses_same_model(self) -> None:
        """AssignmentMatrix model loads warehouse data without modifications."""
        raw = _load_assignment_matrix_yaml()
        matrix = AssignmentMatrix(**raw)
        assert len(matrix.suspects) >= 3

    def test_clue_graph_uses_same_model(self) -> None:
        """ClueGraph model loads behavioral clues without modifications."""
        raw = _load_clue_graph_yaml()
        graph = ClueGraph(**raw)
        assert len(graph.nodes) >= 6

    def test_atmosphere_matrix_uses_same_model(self) -> None:
        """AtmosphereMatrix model loads warehouse atmosphere without modifications."""
        raw = _load_atmosphere_matrix_yaml()
        atm = AtmosphereMatrix(**raw)
        assert len(atm.variants) >= 3

    def test_assignment_engine_works_with_warehouse(self) -> None:
        """AssignmentEngine produces valid assignments from warehouse data."""
        matrix = AssignmentMatrix(**_load_assignment_matrix_yaml())
        atm = AtmosphereMatrix(**_load_atmosphere_matrix_yaml())
        engine = AssignmentEngine(matrix, atm)
        assignment = engine.assign(seed=42)
        assert isinstance(assignment, ScenarioAssignment)
        assert assignment.suspect_id
        assert assignment.motive
        assert assignment.method
        assert assignment.atmosphere_id

    def test_pacing_clock_works_with_warehouse(self) -> None:
        """PacingClockRuntime works with tighter 10-scene budget."""
        raw = _load_scenario_yaml()
        clock = PacingClock(
            scene_budget=raw["pacing"]["scene_budget"],
            acts=[PacingAct(**a) for a in raw["pacing"]["acts"]],
            pressure_events=[PressureEvent(**pe) for pe in raw["pacing"].get("pressure_events", [])],
            escalation_beats=[PacingEscalationBeat(**b) for b in raw["pacing"].get("escalation_beats", [])],
        )
        runtime = PacingClockRuntime(clock)
        assert runtime.scenes_remaining == 10


# ===================================================================
# AC-3: Rat overlays express sympathetic motive
# ===================================================================


class TestRatSympatheticMotive:
    """AC-3: The rat (informant) has sympathetic motives — family, coercion, impossible choice."""

    def test_npcs_file_exists(self) -> None:
        assert (SCENARIO_DIR / "npcs.yaml").exists()

    def test_npc_count_is_six(self) -> None:
        """Warehouse has a tighter cast: exactly 6 crew members."""
        npcs = _load_npcs_yaml()
        assert len(npcs) == 6, f"Must have exactly 6 crew NPCs, got {len(npcs)}"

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

    def test_npc_names_no_generic_english(self) -> None:
        """No generic English descriptors in NPC names."""
        npcs = _load_npcs_yaml()
        for npc_raw in npcs:
            name = npc_raw["name"]
            assert not _GENERIC_ENGLISH.search(name), (
                f"NPC name '{name}' contains generic English descriptor"
            )

    def test_npc_names_are_multipart(self) -> None:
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

    def test_when_guilty_has_required_fields(self) -> None:
        npcs = _load_npcs_yaml()
        for npc_raw in npcs:
            wg = npc_raw["when_guilty"]
            overlay = NpcRoleOverlay(**wg)
            assert overlay.truth, f"NPC {npc_raw['id']} when_guilty.truth is empty"
            assert overlay.cover_story, f"NPC {npc_raw['id']} when_guilty.cover_story is empty"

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

    def test_rat_guilt_truths_are_sympathetic(self) -> None:
        """Every when_guilty.truth must contain a sympathetic element.

        The rat is trapped, not evil. Look for keywords indicating
        family, leverage, coercion, impossible choice, protection.
        """
        sympathetic_keywords = {
            "family", "sister", "brother", "mother", "father", "daughter",
            "son", "wife", "husband", "child", "children", "kid",
            "custody", "leverage", "coercion", "coerced", "blackmail",
            "threatened", "threat", "protect", "protection", "deal",
            "trapped", "no choice", "impossible", "forced", "desperate",
            "plea", "bargain", "federal", "prison", "sentence",
            "debt", "owe", "sick", "medical", "dying", "cancer",
        }
        npcs = _load_npcs_yaml()
        guilty_eligible = [
            n for n in npcs
            if n["when_guilty"].get("breaking_evidence")
        ]
        assert len(guilty_eligible) >= 3, (
            "Need at least 3 guilty-eligible NPCs for the rat role"
        )
        for npc in guilty_eligible:
            truth = npc["when_guilty"]["truth"].lower()
            found = {kw for kw in sympathetic_keywords if kw in truth}
            assert found, (
                f"NPC {npc['id']} when_guilty.truth lacks sympathetic element. "
                f"Expected keywords like family/leverage/coercion in: '{npc['when_guilty']['truth']}'"
            )

    def test_rat_cover_stories_deflect_externally(self) -> None:
        """Cover stories should blame external factors (bad luck, followed, sloppy planning)."""
        npcs = _load_npcs_yaml()
        guilty_eligible = [
            n for n in npcs
            if n["when_guilty"].get("breaking_evidence")
        ]
        for npc in guilty_eligible:
            cover = npc["when_guilty"]["cover_story"]
            assert len(cover) > 20, (
                f"NPC {npc['id']} cover_story too short: '{cover}'"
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
        """Every NPC when_innocent should suspect someone."""
        npcs = _load_npcs_yaml()
        for npc_raw in npcs:
            suspicion = npc_raw["when_innocent"].get("suspicion", "")
            assert suspicion, (
                f"NPC {npc_raw['id']} when_innocent.suspicion is empty"
            )

    def test_hidden_role_is_rat_not_killer(self) -> None:
        """NPC guilty truths should describe informing/ratting, not murder."""
        npcs = _load_npcs_yaml()
        guilty_eligible = [
            n for n in npcs
            if n["when_guilty"].get("breaking_evidence")
        ]
        for npc in guilty_eligible:
            truth = npc["when_guilty"]["truth"].lower()
            # Should contain informant/rat language
            rat_words = {"inform", "police", "cop", "fbi", "fed", "agent", "tipped", "tip-off", "rat", "snitch"}
            found = {w for w in rat_words if w in truth}
            assert found, (
                f"NPC {npc['id']} when_guilty.truth should describe informing/ratting, "
                f"not murder. Got: '{npc['when_guilty']['truth']}'"
            )


# ===================================================================
# AC-4 (cont): Assignment matrix — rat motives, leak methods
# ===================================================================


class TestAssignmentMatrix:
    """Assignment matrix: 6 crew × rat motives × leak methods × info vectors."""

    def test_assignment_matrix_file_exists(self) -> None:
        assert (SCENARIO_DIR / "assignment_matrix.yaml").exists()

    def test_assignment_matrix_parses(self) -> None:
        raw = _load_assignment_matrix_yaml()
        matrix = AssignmentMatrix(**raw)
        assert len(matrix.suspects) >= 3

    def test_six_suspects(self) -> None:
        """Must have exactly 6 suspects matching the 6 crew NPCs."""
        raw = _load_assignment_matrix_yaml()
        assert len(raw["suspects"]) == 6, (
            f"Must have exactly 6 suspects, got {len(raw['suspects'])}"
        )

    def test_at_least_three_guilty_eligible(self) -> None:
        raw = _load_assignment_matrix_yaml()
        guilty = [s for s in raw["suspects"] if s.get("can_be_guilty", True)]
        assert len(guilty) >= 3, "Must have at least 3 guilty-eligible suspects"

    def test_suspect_ids_match_npc_ids(self) -> None:
        raw = _load_assignment_matrix_yaml()
        npcs = _load_npcs_yaml()
        npc_ids = {n["id"] for n in npcs}
        for suspect in raw["suspects"]:
            assert suspect["id"] in npc_ids, (
                f"Suspect '{suspect['id']}' not found in npcs.yaml"
            )

    def test_motive_vocabulary_is_rat_appropriate(self) -> None:
        """Motives should reflect rat-hunt themes (leverage, protection, desperation)."""
        raw = _load_assignment_matrix_yaml()
        motives = set(raw["motives"])
        # At least some of these rat-specific motives should appear
        rat_motives = {"leverage", "family_protection", "coercion", "debt", "desperation", "plea_deal", "blackmail"}
        overlap = motives & rat_motives
        assert len(overlap) >= 2, (
            f"Motives should include rat-specific themes. "
            f"Expected 2+ of {rat_motives}, got {overlap} from {motives}"
        )

    def test_method_vocabulary_is_leak_methods(self) -> None:
        """Methods should describe how info was leaked, not how someone was killed."""
        raw = _load_assignment_matrix_yaml()
        methods = set(raw["methods"])
        # Should NOT be murder methods
        murder_methods = {"poison", "suffocation", "stabbing", "blunt_force", "staged_accident"}
        overlap = methods & murder_methods
        assert len(overlap) == 0, (
            f"Methods should be leak methods (not murder methods). "
            f"Found murder methods: {overlap}"
        )
        assert len(methods) >= 3, f"Must have at least 3 leak methods, got {methods}"

    def test_opportunity_vocabulary_is_warehouse_specific(self) -> None:
        """Opportunities should reference warehouse locations/moments."""
        raw = _load_assignment_matrix_yaml()
        opportunities = set(raw["opportunities"])
        assert len(opportunities) >= 3, (
            f"Must have at least 3 opportunities, got {opportunities}"
        )

    def test_each_guilty_suspect_has_diverse_methods(self) -> None:
        raw = _load_assignment_matrix_yaml()
        for suspect in raw["suspects"]:
            if suspect.get("can_be_guilty", True):
                assert len(suspect["methods"]) >= 2, (
                    f"Suspect '{suspect['id']}' needs at least 2 methods"
                )


# ===================================================================
# AC-4 (cont): Atmosphere matrix — wounded, sirens, paranoia
# ===================================================================


class TestAtmosphereMatrix:
    """Atmosphere matrix: wounded status, police proximity, paranoia baseline."""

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

    def test_wounded_status_in_variants(self) -> None:
        """At least one variant must address wounded crew member status."""
        raw = _load_atmosphere_matrix_yaml()
        all_text = " ".join(
            str(v.get("weather", "")) + str(v.get("mood_baseline", ""))
            + str(v.get("concurrent_event", "")) + str(v.get("setting_status", ""))
            for v in raw["variants"]
        ).lower()
        assert "wound" in all_text or "bleed" in all_text or "shot" in all_text or "hurt" in all_text, (
            "At least one variant must reference wounded crew member"
        )

    def test_police_proximity_in_variants(self) -> None:
        """At least one variant must address police/sirens proximity."""
        raw = _load_atmosphere_matrix_yaml()
        all_text = " ".join(
            str(v.get("weather", "")) + str(v.get("mood_baseline", ""))
            + str(v.get("concurrent_event", "")) + str(v.get("setting_status", ""))
            for v in raw["variants"]
        ).lower()
        assert "police" in all_text or "siren" in all_text or "cop" in all_text, (
            "At least one variant must reference police/sirens proximity"
        )

    def test_paranoia_in_mood_baselines(self) -> None:
        """Mood baselines should evoke paranoia/suspicion/tension."""
        raw = _load_atmosphere_matrix_yaml()
        moods = [v["mood_baseline"].lower() for v in raw["variants"]]
        mood_text = " ".join(moods)
        tension_words = {"paranoi", "suspicion", "tension", "distrust", "accusat", "hostil", "volatile"}
        found = {w for w in tension_words if w in mood_text}
        assert found, (
            f"Mood baselines should evoke paranoia/tension. "
            f"None of {tension_words} found in: {moods}"
        )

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

    def test_at_least_one_concurrent_event(self) -> None:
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
# Integration: Engine generality end-to-end
# ===================================================================


class TestIntegrationAssignment:
    """Integration: AssignmentEngine produces valid assignments from warehouse data."""

    def test_engine_produces_assignment(self) -> None:
        matrix = AssignmentMatrix(**_load_assignment_matrix_yaml())
        atm = AtmosphereMatrix(**_load_atmosphere_matrix_yaml())
        engine = AssignmentEngine(matrix, atm)
        assignment = engine.assign(seed=42)
        assert isinstance(assignment, ScenarioAssignment)
        assert assignment.suspect_id
        assert assignment.motive
        assert assignment.method
        assert assignment.atmosphere_id

    def test_deterministic_seed(self) -> None:
        matrix = AssignmentMatrix(**_load_assignment_matrix_yaml())
        atm = AtmosphereMatrix(**_load_atmosphere_matrix_yaml())
        engine = AssignmentEngine(matrix, atm)
        a1 = engine.assign(seed=99)
        a2 = engine.assign(seed=99)
        assert a1 == a2

    def test_different_seeds_produce_variety(self) -> None:
        matrix = AssignmentMatrix(**_load_assignment_matrix_yaml())
        atm = AtmosphereMatrix(**_load_atmosphere_matrix_yaml())
        engine = AssignmentEngine(matrix, atm)
        suspects = {engine.assign(seed=i).suspect_id for i in range(100)}
        assert len(suspects) >= 2, "Different seeds should produce at least 2 distinct suspects"


class TestIntegrationNpcPrompts:
    """Integration: NpcPromptBuilder generates prompts from warehouse data."""

    def _make_assignment(self) -> ScenarioAssignment:
        matrix = AssignmentMatrix(**_load_assignment_matrix_yaml())
        atm = AtmosphereMatrix(**_load_atmosphere_matrix_yaml())
        return AssignmentEngine(matrix, atm).assign(seed=42)

    def test_guilty_prompt_mentions_rat(self) -> None:
        """Guilty prompt should reference informant/rat role, not murder."""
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
    """Integration: ClueGraphActivator places evidence from warehouse data."""

    def test_activate_places_clues(self) -> None:
        graph = ClueGraph(**_load_clue_graph_yaml())
        matrix = AssignmentMatrix(**_load_assignment_matrix_yaml())
        atm = AtmosphereMatrix(**_load_atmosphere_matrix_yaml())
        assignment = AssignmentEngine(matrix, atm).assign(seed=42)

        activator = ClueGraphActivator(graph, assignment)
        evidence = activator.activate()
        assert len(evidence) >= 6, "Must place at least 6 pieces of evidence"
        assert all(isinstance(e, PlacedEvidence) for e in evidence)

    def test_discovery_methods_varied(self) -> None:
        graph = ClueGraph(**_load_clue_graph_yaml())
        matrix = AssignmentMatrix(**_load_assignment_matrix_yaml())
        atm = AtmosphereMatrix(**_load_atmosphere_matrix_yaml())
        assignment = AssignmentEngine(matrix, atm).assign(seed=42)

        activator = ClueGraphActivator(graph, assignment)
        evidence = activator.activate()
        methods = {e.discovery_method for e in evidence}
        assert len(methods) >= 2, f"Evidence should have 2+ discovery methods, got {methods}"


class TestIntegrationPacing:
    """Integration: PacingClockRuntime drives the warehouse scenario."""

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
        assert runtime.scenes_remaining == 10
        assert runtime.progression == 0.0

    def test_advance_through_all_scenes(self) -> None:
        runtime = self._make_clock()
        all_events: list = []
        for _ in range(10):
            events = runtime.advance_scene()
            all_events.extend(events)
        assert runtime.scenes_remaining == 0
        assert runtime.progression == 1.0
        assert len(all_events) >= 2, "Should trigger at least 2 pressure events"

    def test_finale_detection(self) -> None:
        runtime = self._make_clock()
        for _ in range(9):
            runtime.advance_scene()
        assert runtime.is_finale(), "Should be in finale on last scene"

    def test_budget_exhaustion_raises(self) -> None:
        runtime = self._make_clock()
        for _ in range(10):
            runtime.advance_scene()
        with pytest.raises(RuntimeError, match="budget exhausted"):
            runtime.advance_scene()

"""Tests for clue graph activation and evidence placement.

Story 56-4: Clue graph activation — reads ClueGraph + ScenarioAssignment,
produces placed evidence in the world.

TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC-1: ClueGraphActivator reads ClueGraph + ScenarioAssignment → placed evidence
  AC-2: Physical clues go to world locations, visibility rules determine discoverability
  AC-3: Clue nodes keyed by (id, type) for consistent lookup
  AC-4: Red herrings marked in placement output
  AC-5: Clues planted by guilty suspect tagged with planted_by=suspect_id
  AC-6: Parametrized coverage across visibility, location, red herring flag
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from sidequest.genre.models import ClueGraph, ClueNode
from sidequest.scenario.engine import ScenarioAssignment

# RED: this module does not exist yet
from sidequest.scenario.clue_activation import ClueGraphActivator, PlacedEvidence

FIXTURES_DIR = Path(__file__).parent / "fixtures" / "genre_packs"
SCENARIO_DIR = FIXTURES_DIR / "test_pack" / "scenarios" / "test_scenario"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _load_yaml(path: Path) -> dict | list:
    """Load a YAML file from the fixtures directory."""
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _load_fixture_clue_graph() -> ClueGraph:
    """Load clue graph from test fixtures."""
    raw = _load_yaml(SCENARIO_DIR / "clue_graph.yaml")
    return ClueGraph.model_validate(raw)


def _default_assignment(suspect_id: str = "suspect_a") -> ScenarioAssignment:
    """Build a standard assignment for testing."""
    return ScenarioAssignment(
        suspect_id=suspect_id,
        motive="revenge for a stolen heirloom",
        method="poison in the evening wine",
        opportunity="alone in the cellar at midnight",
        atmosphere_id="stormy_night",
        weather="Thunderstorm",
        mood_baseline="Tense and foreboding",
    )


# ---------------------------------------------------------------------------
# AC-1: ClueGraphActivator reads ClueGraph + ScenarioAssignment → placed evidence
# ---------------------------------------------------------------------------


class TestActivatorInterface:
    """ClueGraphActivator accepts a ClueGraph and ScenarioAssignment."""

    def test_instantiation(self):
        """Activator can be created with clue_graph and assignment."""
        graph = _load_fixture_clue_graph()
        assignment = _default_assignment()
        activator = ClueGraphActivator(clue_graph=graph, assignment=assignment)
        assert activator is not None

    def test_activate_returns_list(self):
        """activate() returns a list."""
        graph = _load_fixture_clue_graph()
        assignment = _default_assignment()
        activator = ClueGraphActivator(clue_graph=graph, assignment=assignment)
        result = activator.activate()
        assert isinstance(result, list)

    def test_activate_returns_placed_evidence(self):
        """Each item in activate() output is a PlacedEvidence."""
        graph = _load_fixture_clue_graph()
        assignment = _default_assignment()
        activator = ClueGraphActivator(clue_graph=graph, assignment=assignment)
        result = activator.activate()
        assert len(result) > 0
        for item in result:
            assert isinstance(item, PlacedEvidence)

    def test_all_graph_nodes_produce_evidence(self):
        """Every node in the graph (including red_herrings list) produces placed evidence."""
        graph = _load_fixture_clue_graph()
        assignment = _default_assignment()
        activator = ClueGraphActivator(clue_graph=graph, assignment=assignment)
        result = activator.activate()
        total_nodes = len(graph.nodes) + len(graph.red_herrings)
        assert len(result) == total_nodes

    def test_activate_with_different_suspect(self):
        """Changing the guilty suspect changes planted_by tags."""
        graph = _load_fixture_clue_graph()
        result_a = ClueGraphActivator(
            clue_graph=graph, assignment=_default_assignment("suspect_a")
        ).activate()
        result_b = ClueGraphActivator(
            clue_graph=graph, assignment=_default_assignment("suspect_b")
        ).activate()
        planted_a = {e.clue_id for e in result_a if e.planted_by is not None}
        planted_b = {e.clue_id for e in result_b if e.planted_by is not None}
        # The same clues exist but planted_by values differ
        tagged_a = [e for e in result_a if e.planted_by == "suspect_a"]
        tagged_b = [e for e in result_b if e.planted_by == "suspect_b"]
        assert len(tagged_a) > 0
        assert len(tagged_b) > 0


# ---------------------------------------------------------------------------
# AC-2: Physical clues placed at world locations with visibility rules
# ---------------------------------------------------------------------------


class TestPhysicalPlacement:
    """Physical clues are placed at world locations with visibility."""

    def test_physical_clue_has_location(self):
        """Physical clues in the graph with locations get placed at those locations."""
        graph = _load_fixture_clue_graph()
        assignment = _default_assignment()
        activator = ClueGraphActivator(clue_graph=graph, assignment=assignment)
        result = activator.activate()
        # clue_fingerprint is physical with locations [crime_scene, kitchen]
        fingerprint = next(e for e in result if e.clue_id == "clue_fingerprint")
        assert fingerprint.location in ["crime_scene", "kitchen"]

    def test_non_physical_clue_has_no_location(self):
        """Testimonial/behavioral/deduction clues with empty locations get None location."""
        graph = _load_fixture_clue_graph()
        assignment = _default_assignment()
        activator = ClueGraphActivator(clue_graph=graph, assignment=assignment)
        result = activator.activate()
        # clue_witness is testimonial with locations: []
        witness = next(e for e in result if e.clue_id == "clue_witness")
        assert witness.location is None

    def test_deduction_clue_has_no_location(self):
        """Deduction clues are not placed at physical locations."""
        graph = _load_fixture_clue_graph()
        assignment = _default_assignment()
        activator = ClueGraphActivator(clue_graph=graph, assignment=assignment)
        result = activator.activate()
        deduction = next(e for e in result if e.clue_id == "clue_deduction")
        assert deduction.location is None

    @pytest.mark.parametrize(
        "visibility",
        ["obvious", "hidden", "requires_skill"],
    )
    def test_visibility_preserved_in_placement(self, visibility: str):
        """Visibility from the clue node is carried through to PlacedEvidence."""
        node = ClueNode(
            id=f"test_{visibility}",
            type="physical",
            description=f"A {visibility} clue",
            discovery_method="search",
            visibility=visibility,
            locations=["test_room"],
        )
        graph = ClueGraph(nodes=[node])
        assignment = _default_assignment()
        activator = ClueGraphActivator(clue_graph=graph, assignment=assignment)
        result = activator.activate()
        assert len(result) == 1
        assert result[0].visibility == visibility

    def test_discovery_method_preserved(self):
        """Discovery method from clue node is on PlacedEvidence."""
        graph = _load_fixture_clue_graph()
        assignment = _default_assignment()
        activator = ClueGraphActivator(clue_graph=graph, assignment=assignment)
        result = activator.activate()
        fingerprint = next(e for e in result if e.clue_id == "clue_fingerprint")
        assert fingerprint.discovery_method == "forensic"

    def test_description_preserved(self):
        """Description from clue node is on PlacedEvidence."""
        graph = _load_fixture_clue_graph()
        assignment = _default_assignment()
        activator = ClueGraphActivator(clue_graph=graph, assignment=assignment)
        result = activator.activate()
        fingerprint = next(e for e in result if e.clue_id == "clue_fingerprint")
        assert fingerprint.description == "Fingerprints on the murder weapon"


# ---------------------------------------------------------------------------
# AC-3: Clue nodes keyed by (id, type) for consistent lookup
# ---------------------------------------------------------------------------


class TestClueNodeKeying:
    """Clue nodes are keyed by (id, type) tuple."""

    def test_placed_evidence_has_clue_id_and_type(self):
        """Each PlacedEvidence has both clue_id and clue_type fields."""
        graph = _load_fixture_clue_graph()
        assignment = _default_assignment()
        activator = ClueGraphActivator(clue_graph=graph, assignment=assignment)
        result = activator.activate()
        for evidence in result:
            assert evidence.clue_id is not None
            assert evidence.clue_type is not None

    def test_clue_type_matches_source_node(self):
        """PlacedEvidence.clue_type matches the source ClueNode.type."""
        graph = _load_fixture_clue_graph()
        assignment = _default_assignment()
        activator = ClueGraphActivator(clue_graph=graph, assignment=assignment)
        result = activator.activate()
        fingerprint = next(e for e in result if e.clue_id == "clue_fingerprint")
        assert fingerprint.clue_type == "physical"
        witness = next(e for e in result if e.clue_id == "clue_witness")
        assert witness.clue_type == "testimonial"
        deduction = next(e for e in result if e.clue_id == "clue_deduction")
        assert deduction.clue_type == "deduction"

    def test_unique_id_type_pairs(self):
        """No two PlacedEvidence items share the same (clue_id, clue_type) pair."""
        graph = _load_fixture_clue_graph()
        assignment = _default_assignment()
        activator = ClueGraphActivator(clue_graph=graph, assignment=assignment)
        result = activator.activate()
        keys = [(e.clue_id, e.clue_type) for e in result]
        assert len(keys) == len(set(keys)), "Duplicate (clue_id, clue_type) pairs found"

    def test_lookup_by_id_type_pair(self):
        """Can find a specific PlacedEvidence by (id, type) pair."""
        graph = _load_fixture_clue_graph()
        assignment = _default_assignment()
        activator = ClueGraphActivator(clue_graph=graph, assignment=assignment)
        result = activator.activate()
        lookup = {(e.clue_id, e.clue_type): e for e in result}
        assert ("clue_fingerprint", "physical") in lookup
        assert ("clue_witness", "testimonial") in lookup
        assert ("clue_deduction", "deduction") in lookup


# ---------------------------------------------------------------------------
# AC-4: Red herrings marked in placement output
# ---------------------------------------------------------------------------


class TestRedHerringMarking:
    """Red herrings are clearly marked in PlacedEvidence output."""

    def test_red_herring_node_flagged(self):
        """A clue with red_herring=true in the graph is flagged in output."""
        graph = _load_fixture_clue_graph()
        assignment = _default_assignment()
        activator = ClueGraphActivator(clue_graph=graph, assignment=assignment)
        result = activator.activate()
        red_herring = next(e for e in result if e.clue_id == "clue_red_herring")
        assert red_herring.is_red_herring is True

    def test_non_red_herring_not_flagged(self):
        """Normal clues are not marked as red herrings."""
        graph = _load_fixture_clue_graph()
        assignment = _default_assignment()
        activator = ClueGraphActivator(clue_graph=graph, assignment=assignment)
        result = activator.activate()
        fingerprint = next(e for e in result if e.clue_id == "clue_fingerprint")
        assert fingerprint.is_red_herring is False

    def test_red_herrings_list_items_flagged(self):
        """Clues from the ClueGraph.red_herrings list are also flagged."""
        graph = _load_fixture_clue_graph()
        assignment = _default_assignment()
        activator = ClueGraphActivator(clue_graph=graph, assignment=assignment)
        result = activator.activate()
        extra = next(e for e in result if e.clue_id == "extra_herring")
        assert extra.is_red_herring is True

    @pytest.mark.parametrize(
        "red_herring,expected",
        [
            (True, True),
            (False, False),
        ],
        ids=["red_herring_true", "red_herring_false"],
    )
    def test_red_herring_flag_parametrized(self, red_herring: bool, expected: bool):
        """Red herring flag is faithfully carried from node to placement."""
        node = ClueNode(
            id="test_rh",
            type="physical",
            description="Test clue",
            discovery_method="search",
            visibility="obvious",
            locations=["room_a"],
            red_herring=red_herring,
        )
        graph = ClueGraph(nodes=[node])
        assignment = _default_assignment()
        activator = ClueGraphActivator(clue_graph=graph, assignment=assignment)
        result = activator.activate()
        assert result[0].is_red_herring is expected


# ---------------------------------------------------------------------------
# AC-5: Clues planted by guilty suspect tagged with planted_by=suspect_id
# ---------------------------------------------------------------------------


class TestPlantedByTagging:
    """Clues that implicate others, planted by the guilty suspect, carry planted_by."""

    def test_guilty_suspect_clues_tagged(self):
        """Clues implicating the guilty suspect carry planted_by=None (real evidence)."""
        graph = _load_fixture_clue_graph()
        assignment = _default_assignment("suspect_a")
        activator = ClueGraphActivator(clue_graph=graph, assignment=assignment)
        result = activator.activate()
        # clue_fingerprint implicates suspect_a, who IS guilty — real evidence, not planted
        fingerprint = next(e for e in result if e.clue_id == "clue_fingerprint")
        assert fingerprint.planted_by is None

    def test_clue_implicating_non_guilty_gets_planted_by(self):
        """Clues implicating an innocent suspect, if the guilty planted them, carry planted_by.

        When suspect_a is guilty and clue_witness implicates suspect_b,
        this clue was not planted by the guilty — planted_by should be None.
        But clues explicitly marked as planted (red_herring with planted_by in source)
        carry through the planted_by field.
        """
        graph = _load_fixture_clue_graph()
        assignment = _default_assignment("suspect_a")
        activator = ClueGraphActivator(clue_graph=graph, assignment=assignment)
        result = activator.activate()
        witness = next(e for e in result if e.clue_id == "clue_witness")
        # Not planted by guilty — organic clue
        assert witness.planted_by is None

    def test_source_planted_by_preserved(self):
        """If the source ClueNode has planted_by, it is preserved in PlacedEvidence."""
        graph = _load_fixture_clue_graph()
        assignment = _default_assignment("suspect_a")
        activator = ClueGraphActivator(clue_graph=graph, assignment=assignment)
        result = activator.activate()
        red_herring = next(e for e in result if e.clue_id == "clue_red_herring")
        assert red_herring.planted_by == "the victim's cat"

    def test_guilty_plants_misleading_evidence(self):
        """When guilty suspect has clues that implicate others, those are tagged.

        Build a graph where the guilty suspect explicitly plants misleading evidence.
        """
        planted_node = ClueNode(
            id="planted_evidence",
            type="physical",
            description="A knife with suspect_b's initials",
            discovery_method="search",
            visibility="obvious",
            locations=["garden"],
            implicates=["suspect_b"],
            red_herring=False,
            planted_by="suspect_a",
        )
        graph = ClueGraph(nodes=[planted_node])
        assignment = _default_assignment("suspect_a")
        activator = ClueGraphActivator(clue_graph=graph, assignment=assignment)
        result = activator.activate()
        assert result[0].planted_by == "suspect_a"

    def test_planted_by_is_optional(self):
        """PlacedEvidence.planted_by is None when no one planted the clue."""
        node = ClueNode(
            id="organic_clue",
            type="behavioral",
            description="Suspect was nervous",
            discovery_method="observe",
            visibility="obvious",
        )
        graph = ClueGraph(nodes=[node])
        assignment = _default_assignment()
        activator = ClueGraphActivator(clue_graph=graph, assignment=assignment)
        result = activator.activate()
        assert result[0].planted_by is None


# ---------------------------------------------------------------------------
# AC-6: Parametrized test coverage
# ---------------------------------------------------------------------------


class TestParametrizedCoverage:
    """Parametrized tests across visibility, location, and red herring combinations."""

    @pytest.mark.parametrize(
        "visibility,locations,red_herring",
        [
            ("obvious", ["room_a"], False),
            ("hidden", ["room_a", "room_b"], False),
            ("requires_skill", [], False),
            ("obvious", [], True),
            ("hidden", ["vault"], True),
            ("requires_skill", ["lab"], True),
        ],
        ids=[
            "obvious-located-normal",
            "hidden-multi_location-normal",
            "requires_skill-no_location-normal",
            "obvious-no_location-red_herring",
            "hidden-located-red_herring",
            "requires_skill-located-red_herring",
        ],
    )
    def test_visibility_location_red_herring_matrix(
        self,
        visibility: str,
        locations: list[str],
        red_herring: bool,
    ):
        """Each combination of visibility, location presence, and red_herring is handled."""
        node = ClueNode(
            id="matrix_clue",
            type="physical",
            description="Matrix test clue",
            discovery_method="search",
            visibility=visibility,
            locations=locations,
            red_herring=red_herring,
        )
        graph = ClueGraph(nodes=[node])
        assignment = _default_assignment()
        activator = ClueGraphActivator(clue_graph=graph, assignment=assignment)
        result = activator.activate()
        assert len(result) == 1

        evidence = result[0]
        assert evidence.visibility == visibility
        assert evidence.is_red_herring is red_herring
        if locations:
            assert evidence.location in locations
        else:
            assert evidence.location is None

    @pytest.mark.parametrize(
        "clue_type",
        ["physical", "behavioral", "testimonial", "deduction"],
    )
    def test_all_clue_types_activate(self, clue_type: str):
        """Every valid clue type produces PlacedEvidence."""
        node = ClueNode(
            id=f"type_{clue_type}",
            type=clue_type,
            description=f"A {clue_type} clue",
            discovery_method="search",
            visibility="obvious",
        )
        graph = ClueGraph(nodes=[node])
        assignment = _default_assignment()
        activator = ClueGraphActivator(clue_graph=graph, assignment=assignment)
        result = activator.activate()
        assert len(result) == 1
        assert result[0].clue_type == clue_type

    @pytest.mark.parametrize(
        "discovery_method",
        ["search", "interrogate", "observe", "forensic"],
    )
    def test_all_discovery_methods_preserved(self, discovery_method: str):
        """Every valid discovery method is carried through."""
        node = ClueNode(
            id=f"dm_{discovery_method}",
            type="physical",
            description="Test",
            discovery_method=discovery_method,
            visibility="obvious",
        )
        graph = ClueGraph(nodes=[node])
        assignment = _default_assignment()
        activator = ClueGraphActivator(clue_graph=graph, assignment=assignment)
        result = activator.activate()
        assert result[0].discovery_method == discovery_method


# ---------------------------------------------------------------------------
# PlacedEvidence model shape
# ---------------------------------------------------------------------------


class TestPlacedEvidenceModel:
    """PlacedEvidence Pydantic model has all required fields."""

    def test_placed_evidence_fields(self):
        """PlacedEvidence has all required fields from the spec."""
        evidence = PlacedEvidence(
            clue_id="test",
            clue_type="physical",
            location="room_a",
            visibility="obvious",
            is_red_herring=False,
            planted_by=None,
            discovery_method="search",
            description="Test clue",
        )
        assert evidence.clue_id == "test"
        assert evidence.clue_type == "physical"
        assert evidence.location == "room_a"
        assert evidence.visibility == "obvious"
        assert evidence.is_red_herring is False
        assert evidence.planted_by is None
        assert evidence.discovery_method == "search"
        assert evidence.description == "Test clue"

    def test_placed_evidence_serializable(self):
        """PlacedEvidence can be serialized to dict."""
        evidence = PlacedEvidence(
            clue_id="test",
            clue_type="physical",
            location="room_a",
            visibility="obvious",
            is_red_herring=False,
            planted_by=None,
            discovery_method="search",
            description="Test clue",
        )
        d = evidence.model_dump()
        assert d["clue_id"] == "test"
        assert d["planted_by"] is None

    def test_placed_evidence_location_nullable(self):
        """PlacedEvidence.location can be None for non-physical clues."""
        evidence = PlacedEvidence(
            clue_id="test",
            clue_type="testimonial",
            location=None,
            visibility="obvious",
            is_red_herring=False,
            planted_by=None,
            discovery_method="interrogate",
            description="Testimony",
        )
        assert evidence.location is None

    def test_planted_by_nullable(self):
        """PlacedEvidence.planted_by can be None."""
        evidence = PlacedEvidence(
            clue_id="test",
            clue_type="physical",
            location="room",
            visibility="hidden",
            is_red_herring=False,
            planted_by=None,
            discovery_method="search",
            description="Test",
        )
        assert evidence.planted_by is None

    def test_planted_by_string(self):
        """PlacedEvidence.planted_by can be a suspect ID string."""
        evidence = PlacedEvidence(
            clue_id="test",
            clue_type="physical",
            location="room",
            visibility="hidden",
            is_red_herring=True,
            planted_by="suspect_a",
            discovery_method="search",
            description="Test",
        )
        assert evidence.planted_by == "suspect_a"


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


class TestEdgeCases:
    """Edge cases and structural validation."""

    def test_empty_graph_produces_empty_result(self):
        """An empty ClueGraph produces no placed evidence."""
        graph = ClueGraph(nodes=[])
        assignment = _default_assignment()
        activator = ClueGraphActivator(clue_graph=graph, assignment=assignment)
        result = activator.activate()
        assert result == []

    def test_single_node_graph(self):
        """A graph with one node produces exactly one PlacedEvidence."""
        node = ClueNode(
            id="solo",
            type="physical",
            description="Only clue",
            discovery_method="search",
            visibility="obvious",
            locations=["room"],
        )
        graph = ClueGraph(nodes=[node])
        assignment = _default_assignment()
        activator = ClueGraphActivator(clue_graph=graph, assignment=assignment)
        result = activator.activate()
        assert len(result) == 1
        assert result[0].clue_id == "solo"

    def test_multiple_locations_picks_one(self):
        """When a clue has multiple locations, placement picks one."""
        node = ClueNode(
            id="multi_loc",
            type="physical",
            description="Multi-location clue",
            discovery_method="search",
            visibility="hidden",
            locations=["room_a", "room_b", "room_c"],
        )
        graph = ClueGraph(nodes=[node])
        assignment = _default_assignment()
        activator = ClueGraphActivator(clue_graph=graph, assignment=assignment)
        result = activator.activate()
        assert result[0].location in ["room_a", "room_b", "room_c"]

    def test_activate_is_idempotent(self):
        """Calling activate() twice on the same activator gives consistent results."""
        graph = _load_fixture_clue_graph()
        assignment = _default_assignment()
        activator = ClueGraphActivator(clue_graph=graph, assignment=assignment)
        result1 = activator.activate()
        result2 = activator.activate()
        assert len(result1) == len(result2)
        for e1, e2 in zip(result1, result2):
            assert e1.clue_id == e2.clue_id
            assert e1.clue_type == e2.clue_type
            assert e1.is_red_herring == e2.is_red_herring

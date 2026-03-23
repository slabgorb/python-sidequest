"""Tests for Scenario Pack Schema and Loader.

Story 56-1: ScenarioPack schema — assignment matrix, clue graph,
atmosphere matrix, pacing clock models.

TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC-1: ScenarioPack model loads from YAML fixtures
  AC-2: ClueGraph validates as DAG (reject cycles, catch dangling refs)
  AC-3: AssignmentMatrix validates combinatorial integrity
  AC-4: NpcDepthLayer on NpcArchetype (backward compat)
  AC-5: GenrePackLoader.load_scenario() discovers scenarios
  AC-6: PlayerRole model loads with hooks, constraints, flavors
"""

from pathlib import Path

import pytest
import yaml

from sidequest.genre import GenrePackLoader
from sidequest.genre.models import (
    # Existing models
    NpcArchetype,
    # New scenario pack models (don't exist yet — RED)
    AssignmentMatrix,
    AtmosphereMatrix,
    AtmosphereVariant,
    ClueEdge,
    ClueGraph,
    ClueNode,
    NpcDepthLayer,
    NpcInnocentOverlay,
    NpcRoleOverlay,
    PacingAct,
    PacingClock,
    PlayerRole,
    PlayerRoleHook,
    PressureEvent,
    ScenarioMeta,
    ScenarioNpc,
    ScenarioPack,
    Suspect,
)

FIXTURES_DIR = Path(__file__).parent / "fixtures" / "genre_packs"
SCENARIO_DIR = FIXTURES_DIR / "test_pack" / "scenarios" / "test_scenario"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _load_yaml(path: Path) -> dict | list:
    """Load a YAML file from the fixtures directory."""
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _build_minimal_clue_graph(**overrides) -> ClueGraph:
    """Build a minimal valid ClueGraph for reuse in tests."""
    defaults = dict(
        nodes=[
            ClueNode(
                id="clue_a",
                type="physical",
                description="A clue",
                discovery_method="search",
                visibility="obvious",
            ),
            ClueNode(
                id="clue_b",
                type="testimonial",
                description="A witness",
                discovery_method="interrogate",
                visibility="obvious",
            ),
        ],
        edges=[
            ClueEdge(
                from_node="clue_a",
                to_node="clue_b",
                relationship="suggests",
            ),
        ],
    )
    defaults.update(overrides)
    return ClueGraph(**defaults)


def _build_minimal_assignment_matrix(**overrides) -> AssignmentMatrix:
    """Build a minimal valid AssignmentMatrix for reuse."""
    defaults = dict(
        suspects=[
            Suspect(
                id="s1",
                archetype_ref="bartender",
                can_be_guilty=True,
                motives=["revenge"],
                methods=["poison"],
                opportunities=["late_night"],
            ),
        ],
        motives=["revenge"],
        methods=["poison"],
        opportunities=["late_night"],
    )
    defaults.update(overrides)
    return AssignmentMatrix(**defaults)


# ---------------------------------------------------------------------------
# AC-1: ScenarioPack model loads from YAML fixtures
# ---------------------------------------------------------------------------


class TestScenarioMeta:
    """ScenarioMeta validates name, version, description, duration, max_players."""

    def test_valid_meta(self):
        meta = ScenarioMeta(
            name="Test Scenario",
            version="1.0.0",
            description="A test scenario",
            duration_minutes=120,
            max_players=4,
        )
        assert meta.name == "Test Scenario"
        assert meta.duration_minutes == 120
        assert meta.max_players == 4

    def test_missing_name_raises(self):
        with pytest.raises(Exception):
            ScenarioMeta(
                version="1.0.0",
                description="No name",
                duration_minutes=120,
                max_players=4,
            )

    def test_missing_version_raises(self):
        with pytest.raises(Exception):
            ScenarioMeta(
                name="Test",
                description="No version",
                duration_minutes=120,
                max_players=4,
            )


class TestScenarioPackFromYAML:
    """AC-1: ScenarioPack loads from a set of YAML fixture files."""

    def test_load_scenario_yaml(self):
        """scenario.yaml loads into ScenarioMeta fields."""
        raw = _load_yaml(SCENARIO_DIR / "scenario.yaml")
        # ScenarioPack should accept the top-level scenario.yaml structure
        # Meta fields are at the top level of scenario.yaml
        meta = ScenarioMeta(
            name=raw["name"],
            version=raw["version"],
            description=raw["description"],
            duration_minutes=raw["duration_minutes"],
            max_players=raw["max_players"],
        )
        assert meta.name == "Test Scenario"
        assert meta.version == "1.0.0"
        assert meta.duration_minutes == 120

    def test_load_assignment_matrix_yaml(self):
        """assignment_matrix.yaml loads into AssignmentMatrix."""
        raw = _load_yaml(SCENARIO_DIR / "assignment_matrix.yaml")
        matrix = AssignmentMatrix.model_validate(raw)
        assert len(matrix.suspects) == 3
        assert matrix.suspects[0].id == "suspect_a"
        assert "revenge" in matrix.motives

    def test_load_clue_graph_yaml(self):
        """clue_graph.yaml loads into ClueGraph."""
        raw = _load_yaml(SCENARIO_DIR / "clue_graph.yaml")
        graph = ClueGraph.model_validate(raw)
        assert len(graph.nodes) == 5
        assert len(graph.edges) == 4
        assert len(graph.red_herrings) == 1

    def test_load_atmosphere_matrix_yaml(self):
        """atmosphere_matrix.yaml loads into AtmosphereMatrix."""
        raw = _load_yaml(SCENARIO_DIR / "atmosphere_matrix.yaml")
        atm = AtmosphereMatrix.model_validate(raw)
        assert len(atm.variants) == 2
        assert atm.variants[0].id == "stormy_night"
        assert atm.variants[0].weather == "Heavy rain, thunder"

    def test_load_npcs_yaml(self):
        """npcs.yaml loads into list of ScenarioNpc."""
        raw = _load_yaml(SCENARIO_DIR / "npcs.yaml")
        npcs = [ScenarioNpc.model_validate(npc) for npc in raw]
        assert len(npcs) == 3
        assert npcs[0].id == "suspect_a"
        assert npcs[0].name == "Varek Thornsen"

    def test_scenario_npc_guilty_overlay(self):
        """ScenarioNpc.when_guilty has truth, cover_story, breaking_evidence."""
        raw = _load_yaml(SCENARIO_DIR / "npcs.yaml")
        npc = ScenarioNpc.model_validate(raw[0])
        assert "Poisoned" in npc.when_guilty.truth
        assert len(npc.when_guilty.breaking_evidence) == 2

    def test_scenario_npc_innocent_overlay(self):
        """ScenarioNpc.when_innocent has actual_activity, suspicion, secret."""
        raw = _load_yaml(SCENARIO_DIR / "npcs.yaml")
        npc = ScenarioNpc.model_validate(raw[0])
        assert npc.when_innocent.actual_activity != ""
        assert npc.when_innocent.secret != ""

    def test_full_scenario_pack_construction(self):
        """ScenarioPack can be assembled from all YAML files."""
        scenario_raw = _load_yaml(SCENARIO_DIR / "scenario.yaml")
        matrix_raw = _load_yaml(SCENARIO_DIR / "assignment_matrix.yaml")
        clue_raw = _load_yaml(SCENARIO_DIR / "clue_graph.yaml")
        atm_raw = _load_yaml(SCENARIO_DIR / "atmosphere_matrix.yaml")
        npcs_raw = _load_yaml(SCENARIO_DIR / "npcs.yaml")

        pack = ScenarioPack(
            meta=ScenarioMeta(
                name=scenario_raw["name"],
                version=scenario_raw["version"],
                description=scenario_raw["description"],
                duration_minutes=scenario_raw["duration_minutes"],
                max_players=scenario_raw["max_players"],
            ),
            assignment_matrix=AssignmentMatrix.model_validate(matrix_raw),
            clue_graph=ClueGraph.model_validate(clue_raw),
            atmosphere=AtmosphereMatrix.model_validate(atm_raw),
            pacing=PacingClock.model_validate(scenario_raw["pacing"]),
            npcs=[ScenarioNpc.model_validate(n) for n in npcs_raw],
            player_roles=[
                PlayerRole.model_validate(r)
                for r in scenario_raw.get("player_roles", [])
            ],
        )
        assert pack.meta.name == "Test Scenario"
        assert len(pack.npcs) == 3
        assert len(pack.player_roles) == 1
        assert pack.pacing.scene_budget == 14

    def test_scenario_pack_round_trip(self):
        """ScenarioPack survives model_dump → model_validate round trip."""
        scenario_raw = _load_yaml(SCENARIO_DIR / "scenario.yaml")
        matrix_raw = _load_yaml(SCENARIO_DIR / "assignment_matrix.yaml")
        clue_raw = _load_yaml(SCENARIO_DIR / "clue_graph.yaml")
        atm_raw = _load_yaml(SCENARIO_DIR / "atmosphere_matrix.yaml")
        npcs_raw = _load_yaml(SCENARIO_DIR / "npcs.yaml")

        pack = ScenarioPack(
            meta=ScenarioMeta(
                name=scenario_raw["name"],
                version=scenario_raw["version"],
                description=scenario_raw["description"],
                duration_minutes=scenario_raw["duration_minutes"],
                max_players=scenario_raw["max_players"],
            ),
            assignment_matrix=AssignmentMatrix.model_validate(matrix_raw),
            clue_graph=ClueGraph.model_validate(clue_raw),
            atmosphere=AtmosphereMatrix.model_validate(atm_raw),
            pacing=PacingClock.model_validate(scenario_raw["pacing"]),
            npcs=[ScenarioNpc.model_validate(n) for n in npcs_raw],
            player_roles=[
                PlayerRole.model_validate(r)
                for r in scenario_raw.get("player_roles", [])
            ],
        )
        dumped = pack.model_dump()
        restored = ScenarioPack.model_validate(dumped)
        assert restored.meta.name == pack.meta.name
        assert len(restored.npcs) == len(pack.npcs)
        assert len(restored.clue_graph.nodes) == len(pack.clue_graph.nodes)


# ---------------------------------------------------------------------------
# AC-2: ClueGraph validates as DAG (reject cycles, catch dangling refs)
# ---------------------------------------------------------------------------


class TestClueNode:
    """ClueNode field validation."""

    def test_valid_physical_clue(self):
        node = ClueNode(
            id="clue_1",
            type="physical",
            description="A bloody knife",
            discovery_method="search",
            visibility="hidden",
            locations=["kitchen"],
        )
        assert node.id == "clue_1"
        assert node.type == "physical"
        assert node.red_herring is False

    def test_valid_deduction_clue(self):
        node = ClueNode(
            id="ded_1",
            type="deduction",
            description="Combining evidence",
            discovery_method="forensic",
            visibility="requires_skill",
            requires=["clue_1", "clue_2"],
        )
        assert node.requires == ["clue_1", "clue_2"]

    def test_invalid_type_raises(self):
        with pytest.raises(Exception):
            ClueNode(
                id="bad",
                type="magical",  # not in Literal
                description="Invalid type",
                discovery_method="search",
                visibility="obvious",
            )

    def test_invalid_discovery_method_raises(self):
        with pytest.raises(Exception):
            ClueNode(
                id="bad",
                type="physical",
                description="Bad method",
                discovery_method="telepathy",  # not in Literal
                visibility="obvious",
            )

    def test_invalid_visibility_raises(self):
        with pytest.raises(Exception):
            ClueNode(
                id="bad",
                type="physical",
                description="Bad vis",
                discovery_method="search",
                visibility="invisible",  # not in Literal
            )

    def test_red_herring_with_planted_by(self):
        node = ClueNode(
            id="rh_1",
            type="physical",
            description="A misleading note",
            discovery_method="search",
            visibility="obvious",
            red_herring=True,
            planted_by="the cat",
        )
        assert node.red_herring is True
        assert node.planted_by == "the cat"


class TestClueEdge:
    """ClueEdge field validation."""

    def test_valid_edge(self):
        edge = ClueEdge(
            from_node="clue_a",
            to_node="clue_b",
            relationship="proves",
        )
        assert edge.relationship == "proves"

    def test_invalid_relationship_raises(self):
        with pytest.raises(Exception):
            ClueEdge(
                from_node="a",
                to_node="b",
                relationship="causes",  # not in Literal
            )


class TestClueGraphDAG:
    """AC-2: ClueGraph validates as DAG — rejects cycles, catches dangling refs."""

    def test_valid_dag_passes(self):
        """A simple linear graph is a valid DAG."""
        graph = _build_minimal_clue_graph()
        assert len(graph.nodes) == 2

    def test_cycle_raises_validation_error(self):
        """A cycle in requires chains must be rejected."""
        with pytest.raises(Exception, match="cycle|cycl|DAG|dag"):
            ClueGraph(
                nodes=[
                    ClueNode(
                        id="a",
                        type="deduction",
                        description="Needs b",
                        discovery_method="forensic",
                        visibility="requires_skill",
                        requires=["b"],
                    ),
                    ClueNode(
                        id="b",
                        type="deduction",
                        description="Needs a",
                        discovery_method="forensic",
                        visibility="requires_skill",
                        requires=["a"],
                    ),
                ],
                edges=[],
            )

    def test_self_referencing_requires_raises(self):
        """A node that requires itself is a trivial cycle."""
        with pytest.raises(Exception, match="cycle|cycl|DAG|dag|self"):
            ClueGraph(
                nodes=[
                    ClueNode(
                        id="loop",
                        type="deduction",
                        description="Requires itself",
                        discovery_method="forensic",
                        visibility="requires_skill",
                        requires=["loop"],
                    ),
                ],
                edges=[],
            )

    def test_three_node_cycle_raises(self):
        """A → B → C → A cycle must be caught."""
        with pytest.raises(Exception, match="cycle|cycl|DAG|dag"):
            ClueGraph(
                nodes=[
                    ClueNode(
                        id="a",
                        type="deduction",
                        description="A",
                        discovery_method="forensic",
                        visibility="requires_skill",
                        requires=["c"],
                    ),
                    ClueNode(
                        id="b",
                        type="deduction",
                        description="B",
                        discovery_method="forensic",
                        visibility="requires_skill",
                        requires=["a"],
                    ),
                    ClueNode(
                        id="c",
                        type="deduction",
                        description="C",
                        discovery_method="forensic",
                        visibility="requires_skill",
                        requires=["b"],
                    ),
                ],
                edges=[],
            )

    def test_dangling_requires_ref_raises(self):
        """requires referencing a non-existent node ID must be caught."""
        with pytest.raises(Exception, match="dangling|missing|not found|unknown|reference"):
            ClueGraph(
                nodes=[
                    ClueNode(
                        id="a",
                        type="deduction",
                        description="Needs ghost",
                        discovery_method="forensic",
                        visibility="requires_skill",
                        requires=["nonexistent_node"],
                    ),
                ],
                edges=[],
            )

    def test_dangling_edge_from_node_raises(self):
        """Edge referencing non-existent from_node must be caught."""
        with pytest.raises(Exception, match="dangling|missing|not found|unknown|reference"):
            ClueGraph(
                nodes=[
                    ClueNode(
                        id="a",
                        type="physical",
                        description="Exists",
                        discovery_method="search",
                        visibility="obvious",
                    ),
                ],
                edges=[
                    ClueEdge(
                        from_node="ghost",
                        to_node="a",
                        relationship="proves",
                    ),
                ],
            )

    def test_dangling_edge_to_node_raises(self):
        """Edge referencing non-existent to_node must be caught."""
        with pytest.raises(Exception, match="dangling|missing|not found|unknown|reference"):
            ClueGraph(
                nodes=[
                    ClueNode(
                        id="a",
                        type="physical",
                        description="Exists",
                        discovery_method="search",
                        visibility="obvious",
                    ),
                ],
                edges=[
                    ClueEdge(
                        from_node="a",
                        to_node="ghost",
                        relationship="proves",
                    ),
                ],
            )

    def test_fixture_clue_graph_is_valid(self):
        """The test fixture clue_graph.yaml is a valid DAG."""
        raw = _load_yaml(SCENARIO_DIR / "clue_graph.yaml")
        graph = ClueGraph.model_validate(raw)
        assert len(graph.nodes) >= 4


# ---------------------------------------------------------------------------
# AC-3: AssignmentMatrix validates combinatorial integrity
# ---------------------------------------------------------------------------


class TestSuspect:
    """Suspect model field validation."""

    def test_valid_suspect(self):
        s = Suspect(
            id="s1",
            archetype_ref="bartender",
            can_be_guilty=True,
            motives=["revenge"],
            methods=["poison"],
            opportunities=["late_night"],
        )
        assert s.id == "s1"
        assert s.can_be_guilty is True

    def test_default_can_be_guilty(self):
        """can_be_guilty defaults to True."""
        s = Suspect(
            id="s1",
            archetype_ref="bartender",
            motives=["revenge"],
            methods=["poison"],
            opportunities=["late_night"],
        )
        assert s.can_be_guilty is True


class TestAssignmentMatrix:
    """AC-3: AssignmentMatrix validates combinatorial integrity."""

    def test_valid_matrix(self):
        matrix = _build_minimal_assignment_matrix()
        assert len(matrix.suspects) == 1

    def test_fixture_matrix_loads(self):
        """assignment_matrix.yaml fixture loads and validates."""
        raw = _load_yaml(SCENARIO_DIR / "assignment_matrix.yaml")
        matrix = AssignmentMatrix.model_validate(raw)
        assert len(matrix.suspects) == 3
        assert len(matrix.motives) == 3

    def test_unknown_motive_ref_raises(self):
        """Suspect referencing a motive not in master list must be rejected."""
        with pytest.raises(Exception, match="motive|invalid|unknown|reference"):
            AssignmentMatrix(
                suspects=[
                    Suspect(
                        id="s1",
                        archetype_ref="bartender",
                        can_be_guilty=True,
                        motives=["nonexistent_motive"],
                        methods=["poison"],
                        opportunities=["late_night"],
                    ),
                ],
                motives=["revenge"],
                methods=["poison"],
                opportunities=["late_night"],
            )

    def test_unknown_method_ref_raises(self):
        """Suspect referencing a method not in master list must be rejected."""
        with pytest.raises(Exception, match="method|invalid|unknown|reference"):
            AssignmentMatrix(
                suspects=[
                    Suspect(
                        id="s1",
                        archetype_ref="bartender",
                        can_be_guilty=True,
                        motives=["revenge"],
                        methods=["telekinesis"],
                        opportunities=["late_night"],
                    ),
                ],
                motives=["revenge"],
                methods=["poison"],
                opportunities=["late_night"],
            )

    def test_unknown_opportunity_ref_raises(self):
        """Suspect referencing an opportunity not in master list must be rejected."""
        with pytest.raises(Exception, match="opportunity|invalid|unknown|reference"):
            AssignmentMatrix(
                suspects=[
                    Suspect(
                        id="s1",
                        archetype_ref="bartender",
                        can_be_guilty=True,
                        motives=["revenge"],
                        methods=["poison"],
                        opportunities=["never_happened"],
                    ),
                ],
                motives=["revenge"],
                methods=["poison"],
                opportunities=["late_night"],
            )

    def test_no_guilty_eligible_suspect_raises(self):
        """At least one suspect must have can_be_guilty=True."""
        with pytest.raises(Exception, match="guilty|eligible|must have"):
            AssignmentMatrix(
                suspects=[
                    Suspect(
                        id="s1",
                        archetype_ref="bartender",
                        can_be_guilty=False,
                        motives=["revenge"],
                        methods=["poison"],
                        opportunities=["late_night"],
                    ),
                    Suspect(
                        id="s2",
                        archetype_ref="merchant",
                        can_be_guilty=False,
                        motives=["revenge"],
                        methods=["poison"],
                        opportunities=["late_night"],
                    ),
                ],
                motives=["revenge"],
                methods=["poison"],
                opportunities=["late_night"],
            )

    def test_empty_suspects_list_raises(self):
        """AssignmentMatrix with no suspects is invalid."""
        with pytest.raises(Exception):
            AssignmentMatrix(
                suspects=[],
                motives=["revenge"],
                methods=["poison"],
                opportunities=["late_night"],
            )

    def test_fixture_has_at_least_one_guilty_eligible(self):
        """Fixture assignment matrix has at least one can_be_guilty suspect."""
        raw = _load_yaml(SCENARIO_DIR / "assignment_matrix.yaml")
        matrix = AssignmentMatrix.model_validate(raw)
        guilty_count = sum(1 for s in matrix.suspects if s.can_be_guilty)
        assert guilty_count >= 1


# ---------------------------------------------------------------------------
# AC-4: NpcDepthLayer on NpcArchetype (backward compat)
# ---------------------------------------------------------------------------


class TestNpcDepthLayer:
    """NpcDepthLayer model validation."""

    def test_valid_depth_layer(self):
        layer = NpcDepthLayer(
            depth=0,
            facts=["Always visible fact"],
            dialogue_style="gruff",
        )
        assert layer.depth == 0
        assert len(layer.facts) == 1

    def test_dialogue_style_defaults_empty(self):
        layer = NpcDepthLayer(depth=1, facts=["Hidden fact"])
        assert layer.dialogue_style == ""

    def test_missing_facts_raises(self):
        with pytest.raises(Exception):
            NpcDepthLayer(depth=0)


class TestNpcArchetypeWithLayers:
    """AC-4: NpcArchetype gains optional layers field, backward compatible."""

    def test_existing_archetype_loads_without_layers(self):
        """Existing genre packs without layers field continue to load."""
        arch = NpcArchetype(name="Veteran", description="Old soldier")
        assert arch.layers == []

    def test_archetype_with_layers(self):
        """Archetype with layers field loads correctly."""
        arch = NpcArchetype(
            name="Veteran",
            description="Old soldier",
            layers=[
                NpcDepthLayer(
                    depth=0,
                    facts=["Fought in the war", "Has a limp"],
                    dialogue_style="terse",
                ),
                NpcDepthLayer(
                    depth=1,
                    facts=["Secretly regrets a decision"],
                    dialogue_style="haunted",
                ),
            ],
        )
        assert len(arch.layers) == 2
        assert arch.layers[0].depth == 0
        assert "Fought in the war" in arch.layers[0].facts

    def test_depth_zero_layer_facts_accessible(self):
        """Depth 0 layer facts are always available."""
        arch = NpcArchetype(
            name="Barkeep",
            description="The local barkeep",
            layers=[
                NpcDepthLayer(depth=0, facts=["Knows everyone"]),
                NpcDepthLayer(depth=2, facts=["Is a spy"]),
            ],
        )
        depth_0 = [l for l in arch.layers if l.depth == 0]
        assert len(depth_0) == 1
        assert "Knows everyone" in depth_0[0].facts

    def test_fixture_archetype_loads_backward_compat(self):
        """Existing test_pack archetypes.yaml loads without error."""
        loader = GenrePackLoader(genre_packs_dir=FIXTURES_DIR)
        pack = loader.load("test_pack")
        assert len(pack.archetypes) >= 1
        # layers defaults to empty list
        assert pack.archetypes[0].layers == []

    def test_layers_round_trip(self):
        """layers survives model_dump → model_validate round trip."""
        arch = NpcArchetype(
            name="Test",
            description="Test",
            layers=[
                NpcDepthLayer(depth=0, facts=["Fact 1"]),
            ],
        )
        dumped = arch.model_dump()
        restored = NpcArchetype.model_validate(dumped)
        assert len(restored.layers) == 1
        assert restored.layers[0].facts == ["Fact 1"]


# ---------------------------------------------------------------------------
# AC-5: GenrePackLoader discovers scenarios
# ---------------------------------------------------------------------------


class TestGenrePackLoaderScenarios:
    """AC-5: GenrePackLoader.load_scenario() and list_scenarios()."""

    def test_list_scenarios(self):
        """list_scenarios() returns scenario directory names."""
        loader = GenrePackLoader(genre_packs_dir=FIXTURES_DIR)
        scenarios = loader.list_scenarios("test_pack")
        assert "test_scenario" in scenarios

    def test_list_scenarios_empty(self, tmp_path):
        """Pack with no scenarios/ dir returns empty list."""
        pack_dir = tmp_path / "empty_pack"
        pack_dir.mkdir()
        (pack_dir / "pack.yaml").write_text(
            "name: Empty\nversion: '1.0.0'\ndescription: D\n"
        )
        loader = GenrePackLoader(genre_packs_dir=tmp_path)
        scenarios = loader.list_scenarios("empty_pack")
        assert scenarios == []

    def test_load_scenario_returns_scenario_pack(self):
        """load_scenario() returns a ScenarioPack instance."""
        loader = GenrePackLoader(genre_packs_dir=FIXTURES_DIR)
        pack = loader.load_scenario("test_pack", "test_scenario")
        assert isinstance(pack, ScenarioPack)
        assert pack.meta.name == "Test Scenario"

    def test_load_scenario_populates_all_fields(self):
        """Loaded ScenarioPack has all expected sub-models."""
        loader = GenrePackLoader(genre_packs_dir=FIXTURES_DIR)
        pack = loader.load_scenario("test_pack", "test_scenario")
        assert isinstance(pack.assignment_matrix, AssignmentMatrix)
        assert isinstance(pack.clue_graph, ClueGraph)
        assert isinstance(pack.atmosphere, AtmosphereMatrix)
        assert isinstance(pack.pacing, PacingClock)
        assert len(pack.npcs) == 3
        assert len(pack.player_roles) >= 1

    def test_load_missing_scenario_raises(self):
        """Loading a non-existent scenario raises FileNotFoundError."""
        loader = GenrePackLoader(genre_packs_dir=FIXTURES_DIR)
        with pytest.raises(FileNotFoundError):
            loader.load_scenario("test_pack", "nonexistent_scenario")

    def test_load_scenario_invalid_pack_raises(self):
        """Loading a scenario from a non-existent pack raises FileNotFoundError."""
        loader = GenrePackLoader(genre_packs_dir=FIXTURES_DIR)
        with pytest.raises(FileNotFoundError):
            loader.load_scenario("nonexistent_pack", "test_scenario")

    def test_load_scenario_validates_clue_dag(self):
        """load_scenario() validates the clue graph is a DAG."""
        loader = GenrePackLoader(genre_packs_dir=FIXTURES_DIR)
        pack = loader.load_scenario("test_pack", "test_scenario")
        # If we get here, the DAG validation passed
        assert len(pack.clue_graph.nodes) >= 4


# ---------------------------------------------------------------------------
# AC-6: PlayerRole model loads with hooks, constraints, flavors
# ---------------------------------------------------------------------------


class TestPlayerRoleHook:
    """PlayerRoleHook model validation."""

    def test_valid_hook(self):
        hook = PlayerRoleHook(
            type="MOTIVATION",
            prompt="Why do you care about solving this?",
        )
        assert hook.type == "MOTIVATION"
        assert "solving" in hook.prompt

    def test_missing_type_raises(self):
        with pytest.raises(Exception):
            PlayerRoleHook(prompt="No type field")

    def test_missing_prompt_raises(self):
        with pytest.raises(Exception):
            PlayerRoleHook(type="MOTIVATION")


class TestPlayerRole:
    """AC-6: PlayerRole model defines scenario player archetypes."""

    def test_valid_player_role(self):
        role = PlayerRole(
            id="detective",
            archetype_hint="A detective or investigator",
            narrative_position="You were asked to investigate.",
            required_hooks=[
                PlayerRoleHook(type="MOTIVATION", prompt="Why?"),
            ],
            constraints=["Must have a reason to investigate"],
            suggested_flavors=["Hardboiled PI", "Retired cop"],
        )
        assert role.id == "detective"
        assert len(role.required_hooks) == 1
        assert len(role.suggested_flavors) == 2

    def test_player_role_from_fixture(self):
        """PlayerRole loads from scenario.yaml fixture."""
        raw = _load_yaml(SCENARIO_DIR / "scenario.yaml")
        roles = [PlayerRole.model_validate(r) for r in raw["player_roles"]]
        assert len(roles) == 1
        role = roles[0]
        assert role.id == "lead_investigator"
        assert "detective" in role.archetype_hint.lower()
        assert len(role.required_hooks) == 1
        assert role.required_hooks[0].type == "MOTIVATION"
        assert len(role.constraints) == 2
        assert len(role.suggested_flavors) == 3

    def test_empty_hooks_defaults(self):
        """required_hooks defaults to empty list."""
        role = PlayerRole(
            id="bystander",
            archetype_hint="Just a bystander",
            narrative_position="Wrong place, wrong time.",
        )
        assert role.required_hooks == []

    def test_empty_constraints_defaults(self):
        """constraints defaults to empty list."""
        role = PlayerRole(
            id="bystander",
            archetype_hint="Just a bystander",
            narrative_position="Wrong place, wrong time.",
        )
        assert role.constraints == []

    def test_empty_flavors_defaults(self):
        """suggested_flavors defaults to empty list."""
        role = PlayerRole(
            id="bystander",
            archetype_hint="Just a bystander",
            narrative_position="Wrong place, wrong time.",
        )
        assert role.suggested_flavors == []

    def test_scenario_pack_without_player_roles_loads(self):
        """ScenarioPack with no player_roles still loads (empty list default)."""
        pack = ScenarioPack(
            meta=ScenarioMeta(
                name="No Roles",
                version="1.0.0",
                description="Test",
                duration_minutes=60,
                max_players=2,
            ),
            assignment_matrix=_build_minimal_assignment_matrix(),
            clue_graph=_build_minimal_clue_graph(),
            atmosphere=AtmosphereMatrix(variants=[]),
            pacing=PacingClock(
                scene_budget=10,
                acts=[
                    PacingAct(
                        id="act_1",
                        name="Act 1",
                        scenes=10,
                        trope_range=(0.0, 1.0),
                        narrator_tone="neutral",
                    ),
                ],
            ),
            npcs=[],
        )
        assert pack.player_roles == []

    def test_player_role_constraints_are_strings(self):
        """Constraints are plain strings."""
        role = PlayerRole(
            id="test",
            archetype_hint="Test",
            narrative_position="Test",
            constraints=["Must do X", "Cannot do Y"],
        )
        assert all(isinstance(c, str) for c in role.constraints)


# ---------------------------------------------------------------------------
# Pacing models
# ---------------------------------------------------------------------------


class TestPacingModels:
    """PacingAct, PressureEvent, PacingClock model validation."""

    def test_valid_pacing_act(self):
        act = PacingAct(
            id="act_1",
            name="Discovery",
            scenes=5,
            trope_range=(0.0, 0.3),
            narrator_tone="Atmospheric",
        )
        assert act.scenes == 5
        assert act.trope_range == (0.0, 0.3)

    def test_valid_pressure_event(self):
        event = PressureEvent(at_scene=4, event="A second body is discovered.")
        assert event.at_scene == 4

    def test_valid_pacing_clock(self):
        clock = PacingClock(
            scene_budget=14,
            acts=[
                PacingAct(
                    id="act_1",
                    name="Act 1",
                    scenes=5,
                    trope_range=(0.0, 0.3),
                    narrator_tone="tense",
                ),
            ],
            pressure_events=[
                PressureEvent(at_scene=4, event="Boom"),
            ],
        )
        assert clock.scene_budget == 14
        assert len(clock.acts) == 1
        assert len(clock.pressure_events) == 1

    def test_pacing_clock_defaults(self):
        """scene_budget defaults to 14, pressure/escalation default empty."""
        clock = PacingClock(
            acts=[
                PacingAct(
                    id="a1",
                    name="A",
                    scenes=14,
                    trope_range=(0.0, 1.0),
                    narrator_tone="flat",
                ),
            ],
        )
        assert clock.scene_budget == 14
        assert clock.pressure_events == []
        assert clock.escalation_beats == []

    def test_pacing_from_fixture(self):
        """Pacing section of scenario.yaml fixture loads."""
        raw = _load_yaml(SCENARIO_DIR / "scenario.yaml")
        clock = PacingClock.model_validate(raw["pacing"])
        assert clock.scene_budget == 14
        assert len(clock.acts) == 3
        assert len(clock.pressure_events) == 2
        assert len(clock.escalation_beats) == 2
        assert clock.escalation_beats[0].at == 0.5
        assert "Halfway" in clock.escalation_beats[0].inject


# ---------------------------------------------------------------------------
# Atmosphere models
# ---------------------------------------------------------------------------


class TestAtmosphereModels:
    """AtmosphereVariant and AtmosphereMatrix validation."""

    def test_valid_atmosphere_variant(self):
        v = AtmosphereVariant(
            id="stormy",
            weather="Rain",
            setting_status="dark",
            mood_baseline="Tense",
        )
        assert v.concurrent_event is None
        assert v.npc_mood_overrides == {}

    def test_atmosphere_with_overrides(self):
        v = AtmosphereVariant(
            id="stormy",
            weather="Rain",
            setting_status="dark",
            mood_baseline="Tense",
            npc_mood_overrides={"npc_a": "nervous"},
        )
        assert v.npc_mood_overrides["npc_a"] == "nervous"

    def test_atmosphere_matrix_from_fixture(self):
        raw = _load_yaml(SCENARIO_DIR / "atmosphere_matrix.yaml")
        matrix = AtmosphereMatrix.model_validate(raw)
        assert len(matrix.variants) == 2
        stormy = matrix.variants[0]
        assert stormy.npc_mood_overrides["suspect_a"] == "nervous"


# ---------------------------------------------------------------------------
# ScenarioNpc overlay models
# ---------------------------------------------------------------------------


class TestScenarioNpcOverlays:
    """NpcRoleOverlay and NpcInnocentOverlay validation."""

    def test_valid_guilty_overlay(self):
        overlay = NpcRoleOverlay(
            truth="Did it",
            cover_story="Was sleeping",
            breaking_evidence=["clue_1"],
        )
        assert overlay.truth == "Did it"

    def test_valid_innocent_overlay(self):
        overlay = NpcInnocentOverlay(
            actual_activity="Was reading",
            suspicion="Thinks the butler did it",
            secret="Has a gambling problem",
        )
        assert overlay.secret == "Has a gambling problem"

    def test_scenario_npc_full(self):
        npc = ScenarioNpc(
            id="npc_1",
            archetype_ref="bartender",
            name="Varek",
            when_guilty=NpcRoleOverlay(
                truth="Poisoned the drink",
                cover_story="Was cleaning",
                breaking_evidence=["clue_fingerprint"],
            ),
            when_innocent=NpcInnocentOverlay(
                actual_activity="Meeting a smuggler",
                suspicion="Blames the merchant",
                secret="Runs a distillery",
            ),
        )
        assert npc.id == "npc_1"
        assert npc.archetype_ref == "bartender"
        assert npc.name == "Varek"

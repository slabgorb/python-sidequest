"""Tests for Assignment Engine.

Story 56-2: Assignment engine — randomize hidden role, motive, method,
and atmosphere at session start.

TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC-1: Engine reads AssignmentMatrix, picks guilty suspect + motive + method
  AC-2: Engine validates matrix; raises on no valid combinations
  AC-3: Atmosphere seed selected from AtmosphereMatrix
  AC-4: Assignment stored in GameState under scenario_assignment
  AC-5: Deterministic seeding — same seed = same assignment
  AC-6: All paths exercised (single, multiple, invalid, round-trip)
"""

from pathlib import Path

import pytest
import yaml

from sidequest.genre.models import (
    AssignmentMatrix,
    AtmosphereMatrix,
    AtmosphereVariant,
    ScenarioMeta,
    ScenarioPack,
    Suspect,
)

# RED: this module does not exist yet
from sidequest.scenario.engine import AssignmentEngine, ScenarioAssignment

FIXTURES_DIR = Path(__file__).parent / "fixtures" / "genre_packs"
SCENARIO_DIR = FIXTURES_DIR / "test_pack" / "scenarios" / "test_scenario"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _load_yaml(path: Path) -> dict | list:
    """Load a YAML file from the fixtures directory."""
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _load_fixture_matrix() -> AssignmentMatrix:
    """Load assignment matrix from test fixtures."""
    raw = _load_yaml(SCENARIO_DIR / "assignment_matrix.yaml")
    return AssignmentMatrix.model_validate(raw)


def _load_fixture_atmosphere() -> AtmosphereMatrix:
    """Load atmosphere matrix from test fixtures."""
    raw = _load_yaml(SCENARIO_DIR / "atmosphere_matrix.yaml")
    return AtmosphereMatrix.model_validate(raw)


def _build_single_suspect_matrix() -> AssignmentMatrix:
    """Build a matrix with exactly one guilty-eligible suspect."""
    return AssignmentMatrix(
        suspects=[
            Suspect(
                id="solo_suspect",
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


def _build_no_guilty_matrix() -> AssignmentMatrix:
    """Build a matrix where no suspect can_be_guilty — should be invalid.

    Note: AssignmentMatrix validator already rejects this, so we need to
    bypass validation to test the engine's own validation.
    """
    return AssignmentMatrix.model_construct(
        suspects=[
            Suspect(
                id="innocent_only",
                archetype_ref="bartender",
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


def _build_single_atmosphere() -> AtmosphereMatrix:
    """Build an atmosphere matrix with a single variant."""
    return AtmosphereMatrix(
        variants=[
            AtmosphereVariant(
                id="only_option",
                weather="Fog",
                setting_status="normal",
                mood_baseline="Eerie stillness",
            ),
        ]
    )


# ---------------------------------------------------------------------------
# AC-1: Assignment selection — engine reads matrix, picks suspect/motive/method
# ---------------------------------------------------------------------------


class TestAssignmentSelection:
    """Engine reads AssignmentMatrix and performs combinatorial selection."""

    def test_assign_returns_scenario_assignment(self):
        """Engine.assign() returns a ScenarioAssignment dataclass/model."""
        matrix = _load_fixture_matrix()
        atmosphere = _load_fixture_atmosphere()
        engine = AssignmentEngine(matrix=matrix, atmosphere=atmosphere)
        assignment = engine.assign()
        assert isinstance(assignment, ScenarioAssignment)

    def test_assignment_has_guilty_suspect(self):
        """Assignment contains a suspect_id from the matrix."""
        matrix = _load_fixture_matrix()
        atmosphere = _load_fixture_atmosphere()
        engine = AssignmentEngine(matrix=matrix, atmosphere=atmosphere)
        assignment = engine.assign()
        suspect_ids = {s.id for s in matrix.suspects if s.can_be_guilty}
        assert assignment.suspect_id in suspect_ids

    def test_assignment_has_valid_motive(self):
        """Assigned motive is from the guilty suspect's valid motives."""
        matrix = _load_fixture_matrix()
        atmosphere = _load_fixture_atmosphere()
        engine = AssignmentEngine(matrix=matrix, atmosphere=atmosphere)
        assignment = engine.assign()
        suspect = next(s for s in matrix.suspects if s.id == assignment.suspect_id)
        assert assignment.motive in suspect.motives

    def test_assignment_has_valid_method(self):
        """Assigned method is from the guilty suspect's valid methods."""
        matrix = _load_fixture_matrix()
        atmosphere = _load_fixture_atmosphere()
        engine = AssignmentEngine(matrix=matrix, atmosphere=atmosphere)
        assignment = engine.assign()
        suspect = next(s for s in matrix.suspects if s.id == assignment.suspect_id)
        assert assignment.method in suspect.methods

    def test_assignment_has_valid_opportunity(self):
        """Assigned opportunity is from the guilty suspect's valid opportunities."""
        matrix = _load_fixture_matrix()
        atmosphere = _load_fixture_atmosphere()
        engine = AssignmentEngine(matrix=matrix, atmosphere=atmosphere)
        assignment = engine.assign()
        suspect = next(s for s in matrix.suspects if s.id == assignment.suspect_id)
        assert assignment.opportunity in suspect.opportunities

    def test_single_suspect_always_selected(self):
        """With one guilty-eligible suspect, that suspect is always chosen."""
        matrix = _build_single_suspect_matrix()
        atmosphere = _build_single_atmosphere()
        engine = AssignmentEngine(matrix=matrix, atmosphere=atmosphere)
        for _ in range(10):
            assignment = engine.assign()
            assert assignment.suspect_id == "solo_suspect"
            assert assignment.motive == "revenge"
            assert assignment.method == "poison"
            assert assignment.opportunity == "late_night"

    def test_multiple_suspects_all_reachable(self):
        """With multiple guilty suspects, engine can reach each one over many runs.

        Fixture has suspect_a and suspect_b as guilty-eligible.
        Over 100 runs, both should appear at least once.
        """
        matrix = _load_fixture_matrix()
        atmosphere = _load_fixture_atmosphere()
        engine = AssignmentEngine(matrix=matrix, atmosphere=atmosphere)
        seen_suspects = set()
        for seed in range(100):
            assignment = engine.assign(seed=seed)
            seen_suspects.add(assignment.suspect_id)
        assert "suspect_a" in seen_suspects
        assert "suspect_b" in seen_suspects

    def test_non_guilty_suspect_never_selected(self):
        """suspect_c has can_be_guilty=False and must never be assigned."""
        matrix = _load_fixture_matrix()
        atmosphere = _load_fixture_atmosphere()
        engine = AssignmentEngine(matrix=matrix, atmosphere=atmosphere)
        for seed in range(100):
            assignment = engine.assign(seed=seed)
            assert assignment.suspect_id != "suspect_c"


# ---------------------------------------------------------------------------
# AC-2: Matrix validation — invalid scenarios raise errors
# ---------------------------------------------------------------------------


class TestMatrixValidation:
    """Engine validates matrix integrity and raises on bad input."""

    def test_no_guilty_suspects_raises(self):
        """Matrix with no guilty-eligible suspects raises ValueError."""
        matrix = _build_no_guilty_matrix()
        atmosphere = _build_single_atmosphere()
        engine = AssignmentEngine(matrix=matrix, atmosphere=atmosphere)
        with pytest.raises(ValueError, match="no valid"):
            engine.assign()

    def test_empty_suspects_raises(self):
        """Matrix with zero suspects raises ValueError."""
        matrix = AssignmentMatrix.model_construct(
            suspects=[],
            motives=["revenge"],
            methods=["poison"],
            opportunities=["late_night"],
        )
        atmosphere = _build_single_atmosphere()
        engine = AssignmentEngine(matrix=matrix, atmosphere=atmosphere)
        with pytest.raises(ValueError, match="no valid"):
            engine.assign()

    def test_empty_atmosphere_raises(self):
        """Atmosphere matrix with no variants raises ValueError."""
        matrix = _build_single_suspect_matrix()
        atmosphere = AtmosphereMatrix.model_construct(variants=[])
        engine = AssignmentEngine(matrix=matrix, atmosphere=atmosphere)
        with pytest.raises(ValueError, match="[Aa]tmosphere"):
            engine.assign()


# ---------------------------------------------------------------------------
# AC-3: Atmosphere composition — atmosphere seed from AtmosphereMatrix
# ---------------------------------------------------------------------------


class TestAtmosphereSelection:
    """Atmosphere seed selected from AtmosphereMatrix variants."""

    def test_assignment_has_atmosphere(self):
        """Assignment includes atmosphere variant fields."""
        matrix = _load_fixture_matrix()
        atmosphere = _load_fixture_atmosphere()
        engine = AssignmentEngine(matrix=matrix, atmosphere=atmosphere)
        assignment = engine.assign()
        assert assignment.atmosphere_id is not None
        variant_ids = {v.id for v in atmosphere.variants}
        assert assignment.atmosphere_id in variant_ids

    def test_atmosphere_weather_populated(self):
        """Assignment carries weather string from the chosen variant."""
        matrix = _load_fixture_matrix()
        atmosphere = _load_fixture_atmosphere()
        engine = AssignmentEngine(matrix=matrix, atmosphere=atmosphere)
        assignment = engine.assign()
        assert isinstance(assignment.weather, str)
        assert len(assignment.weather) > 0

    def test_atmosphere_mood_baseline_populated(self):
        """Assignment carries mood_baseline from the chosen variant."""
        matrix = _load_fixture_matrix()
        atmosphere = _load_fixture_atmosphere()
        engine = AssignmentEngine(matrix=matrix, atmosphere=atmosphere)
        assignment = engine.assign()
        assert isinstance(assignment.mood_baseline, str)
        assert len(assignment.mood_baseline) > 0

    def test_atmosphere_concurrent_event_nullable(self):
        """concurrent_event may be None (calm_evening fixture has null)."""
        matrix = _load_fixture_matrix()
        atmosphere = _load_fixture_atmosphere()
        engine = AssignmentEngine(matrix=matrix, atmosphere=atmosphere)
        # calm_evening has concurrent_event: null
        seen_none = False
        seen_some = False
        for seed in range(100):
            assignment = engine.assign(seed=seed)
            if assignment.concurrent_event is None:
                seen_none = True
            else:
                seen_some = True
        # Both variants should be reachable
        assert seen_none, "Expected at least one assignment with no concurrent_event"
        assert seen_some, "Expected at least one assignment with a concurrent_event"

    def test_single_atmosphere_always_selected(self):
        """With one variant, that variant is always chosen."""
        matrix = _build_single_suspect_matrix()
        atmosphere = _build_single_atmosphere()
        engine = AssignmentEngine(matrix=matrix, atmosphere=atmosphere)
        assignment = engine.assign()
        assert assignment.atmosphere_id == "only_option"
        assert assignment.weather == "Fog"

    def test_npc_mood_overrides_carried(self):
        """NPC mood overrides from atmosphere variant are on the assignment."""
        matrix = _load_fixture_matrix()
        atmosphere = _load_fixture_atmosphere()
        engine = AssignmentEngine(matrix=matrix, atmosphere=atmosphere)
        # Force stormy_night which has mood overrides
        for seed in range(100):
            assignment = engine.assign(seed=seed)
            if assignment.atmosphere_id == "stormy_night":
                assert assignment.npc_mood_overrides == {
                    "suspect_a": "nervous",
                    "suspect_b": "aggressive",
                }
                return
        pytest.fail("Never selected stormy_night variant in 100 seeds")


# ---------------------------------------------------------------------------
# AC-4: GameState storage — assignment stored under scenario_assignment
# ---------------------------------------------------------------------------


class TestGameStateStorage:
    """Assignment is stored in GameState under scenario_assignment."""

    def test_game_state_accepts_scenario_assignment(self):
        """GameState has a scenario_assignment field that accepts ScenarioAssignment."""
        from sidequest.game.state import GameState

        matrix = _load_fixture_matrix()
        atmosphere = _load_fixture_atmosphere()
        engine = AssignmentEngine(matrix=matrix, atmosphere=atmosphere)
        assignment = engine.assign(seed=42)

        state = GameState()
        state.scenario_assignment = assignment
        assert state.scenario_assignment is not None
        assert state.scenario_assignment.suspect_id == assignment.suspect_id

    def test_scenario_assignment_default_none(self):
        """GameState.scenario_assignment defaults to None."""
        from sidequest.game.state import GameState

        state = GameState()
        assert state.scenario_assignment is None

    def test_game_state_serialization_round_trip(self):
        """ScenarioAssignment survives GameState JSON round-trip."""
        from sidequest.game.state import GameState

        matrix = _load_fixture_matrix()
        atmosphere = _load_fixture_atmosphere()
        engine = AssignmentEngine(matrix=matrix, atmosphere=atmosphere)
        assignment = engine.assign(seed=42)

        state = GameState()
        state.scenario_assignment = assignment

        # Round-trip through JSON
        json_data = state.model_dump_json()
        restored = GameState.model_validate_json(json_data)
        assert restored.scenario_assignment is not None
        assert restored.scenario_assignment.suspect_id == assignment.suspect_id
        assert restored.scenario_assignment.motive == assignment.motive
        assert restored.scenario_assignment.method == assignment.method
        assert restored.scenario_assignment.opportunity == assignment.opportunity
        assert restored.scenario_assignment.atmosphere_id == assignment.atmosphere_id

    def test_assignment_not_visible_in_player_view(self):
        """scenario_assignment should be excluded from player-facing state.

        If GameState has a player_view() or similar method, the assignment
        must not appear there. Placeholder test for integration.
        """
        from sidequest.game.state import GameState

        matrix = _load_fixture_matrix()
        atmosphere = _load_fixture_atmosphere()
        engine = AssignmentEngine(matrix=matrix, atmosphere=atmosphere)
        assignment = engine.assign(seed=42)

        state = GameState()
        state.scenario_assignment = assignment

        # If there's a player-facing serialization, assignment must be hidden
        if hasattr(state, "player_view"):
            view = state.player_view()
            assert "scenario_assignment" not in view
        elif hasattr(state, "model_dump"):
            # At minimum, verify the field exists but can be excluded
            dump = state.model_dump(exclude={"scenario_assignment"})
            assert "scenario_assignment" not in dump


# ---------------------------------------------------------------------------
# AC-5: Deterministic seeding — same seed = same assignment
# ---------------------------------------------------------------------------


class TestDeterministicSeeding:
    """Session can be replayed by passing explicit seed."""

    def test_same_seed_same_assignment(self):
        """Identical seed produces identical assignment."""
        matrix = _load_fixture_matrix()
        atmosphere = _load_fixture_atmosphere()
        engine = AssignmentEngine(matrix=matrix, atmosphere=atmosphere)

        a1 = engine.assign(seed=12345)
        a2 = engine.assign(seed=12345)

        assert a1.suspect_id == a2.suspect_id
        assert a1.motive == a2.motive
        assert a1.method == a2.method
        assert a1.opportunity == a2.opportunity
        assert a1.atmosphere_id == a2.atmosphere_id

    def test_different_seed_can_differ(self):
        """Different seeds can produce different assignments.

        Over many seeds, not all results should be identical.
        """
        matrix = _load_fixture_matrix()
        atmosphere = _load_fixture_atmosphere()
        engine = AssignmentEngine(matrix=matrix, atmosphere=atmosphere)

        results = set()
        for seed in range(50):
            a = engine.assign(seed=seed)
            results.add((a.suspect_id, a.motive, a.method, a.atmosphere_id))
        assert len(results) > 1, "50 different seeds all produced the same assignment"

    def test_no_seed_is_nondeterministic(self):
        """Without a seed, assignments can vary between calls.

        Run enough times that identical results would be astronomically unlikely.
        """
        matrix = _load_fixture_matrix()
        atmosphere = _load_fixture_atmosphere()
        engine = AssignmentEngine(matrix=matrix, atmosphere=atmosphere)

        results = set()
        for _ in range(50):
            a = engine.assign()
            results.add((a.suspect_id, a.motive, a.method, a.atmosphere_id))
        # With 2 suspects × 2+ motives × 2+ methods × 2 atmospheres,
        # 50 random draws should produce more than 1 unique result
        assert len(results) > 1, "50 unseeded calls all produced the same assignment"

    def test_seed_zero_is_valid(self):
        """Seed=0 is a valid deterministic seed, not treated as 'no seed'."""
        matrix = _load_fixture_matrix()
        atmosphere = _load_fixture_atmosphere()
        engine = AssignmentEngine(matrix=matrix, atmosphere=atmosphere)

        a1 = engine.assign(seed=0)
        a2 = engine.assign(seed=0)
        assert a1.suspect_id == a2.suspect_id
        assert a1.motive == a2.motive

    def test_large_seed_works(self):
        """Large seed values don't overflow or error."""
        matrix = _load_fixture_matrix()
        atmosphere = _load_fixture_atmosphere()
        engine = AssignmentEngine(matrix=matrix, atmosphere=atmosphere)
        assignment = engine.assign(seed=2**32 - 1)
        assert assignment.suspect_id is not None


# ---------------------------------------------------------------------------
# AC-6: ScenarioAssignment model shape
# ---------------------------------------------------------------------------


class TestScenarioAssignmentModel:
    """ScenarioAssignment has all required fields with correct types."""

    def test_assignment_fields_present(self):
        """ScenarioAssignment has suspect_id, motive, method, opportunity, atmosphere fields."""
        matrix = _build_single_suspect_matrix()
        atmosphere = _build_single_atmosphere()
        engine = AssignmentEngine(matrix=matrix, atmosphere=atmosphere)
        assignment = engine.assign(seed=1)

        assert hasattr(assignment, "suspect_id")
        assert hasattr(assignment, "motive")
        assert hasattr(assignment, "method")
        assert hasattr(assignment, "opportunity")
        assert hasattr(assignment, "atmosphere_id")
        assert hasattr(assignment, "weather")
        assert hasattr(assignment, "mood_baseline")
        assert hasattr(assignment, "concurrent_event")
        assert hasattr(assignment, "npc_mood_overrides")

    def test_assignment_serializable(self):
        """ScenarioAssignment can be serialized to dict/JSON."""
        matrix = _build_single_suspect_matrix()
        atmosphere = _build_single_atmosphere()
        engine = AssignmentEngine(matrix=matrix, atmosphere=atmosphere)
        assignment = engine.assign(seed=1)

        # Should be a Pydantic model or dataclass with dict serialization
        if hasattr(assignment, "model_dump"):
            d = assignment.model_dump()
        elif hasattr(assignment, "__dict__"):
            d = assignment.__dict__
        else:
            pytest.fail("ScenarioAssignment is not serializable")

        assert d["suspect_id"] == "solo_suspect"
        assert d["motive"] == "revenge"
        assert d["method"] == "poison"

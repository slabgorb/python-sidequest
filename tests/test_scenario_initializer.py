"""Tests for Story 58-6: Extract ScenarioInitializer.

ScenarioInitializer extracts _init_scenario() from Orchestrator into a
standalone service that lazily loads scenario packs, assigns roles, activates
clue graphs, starts pacing clocks, and initializes NPC belief states.

RED phase — all tests FAIL until implementation lands.

Acceptance criteria covered:
  AC1: ScenarioInitializer class exists with async init() method
  AC2: Loads scenario pack via GenrePackLoader
  AC3: Assigns roles via AssignmentEngine (suspect, motive, method)
  AC4: Activates clue graph and places evidence (with red herrings)
  AC5: Starts pacing clock runtime
  AC6: Initializes NPC belief states from scenario NPCs
  AC7: Loads/creates depth tracker for cumulative memory
  AC8: Builds NPC prompt builder and action evaluator
  AC9: Graceful no-op when scenario_name is None or genre_pack is None
  AC10: Orchestrator delegates _init_scenario() to initializer
  AC11: Stores assignment on game state for save/load
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import MagicMock, patch

import pytest

from sidequest.genre.models import (
    AssignmentMatrix,
    AtmosphereMatrix,
    AtmosphereVariant,
    ClueGraph,
    ClueNode,
    NpcInitialBeliefs,
    NpcInitialSuspicion,
    NpcInnocentOverlay,
    NpcRoleOverlay,
    PacingAct,
    PacingClock,
    ScenarioMeta,
    ScenarioNpc,
    ScenarioPack,
    Suspect,
)

if TYPE_CHECKING:
    from sidequest.game.state import GameState


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_scenario_pack() -> ScenarioPack:
    """Build a minimal ScenarioPack with two NPCs and a clue graph."""
    return ScenarioPack(
        meta=ScenarioMeta(
            name="murder_mansion",
            version="1.0.0",
            description="Test scenario",
            duration_minutes=120,
            max_players=4,
        ),
        assignment_matrix=AssignmentMatrix(
            suspects=[
                Suspect(
                    id="npc_butler",
                    archetype_ref="servant",
                    can_be_guilty=True,
                    motives=["greed", "revenge"],
                    methods=["poison", "dagger"],
                    opportunities=["during_dinner"],
                ),
                Suspect(
                    id="npc_chef",
                    archetype_ref="artisan",
                    can_be_guilty=True,
                    motives=["greed", "revenge"],
                    methods=["poison", "dagger"],
                    opportunities=["during_dinner"],
                ),
            ],
            motives=["greed", "revenge"],
            methods=["poison", "dagger"],
            opportunities=["during_dinner"],
        ),
        clue_graph=ClueGraph(
            nodes=[
                ClueNode(
                    id="clue_1",
                    type="physical",
                    locations=["kitchen"],
                    visibility="hidden",
                    discovery_method="search",
                    description="A bloody knife.",
                ),
                ClueNode(
                    id="clue_2",
                    type="testimonial",
                    locations=["parlor"],
                    visibility="obvious",
                    discovery_method="interrogate",
                    description="The chef looked nervous.",
                ),
            ],
            red_herrings=[
                ClueNode(
                    id="herring_1",
                    type="physical",
                    locations=["garden"],
                    visibility="obvious",
                    discovery_method="search",
                    description="Muddy footprints (unrelated).",
                ),
            ],
        ),
        atmosphere=AtmosphereMatrix(
            variants=[
                AtmosphereVariant(
                    id="stormy",
                    weather="thunderstorm",
                    setting_status="dangerous",
                    mood_baseline="tense",
                ),
            ],
        ),
        pacing=PacingClock(
            scene_budget=14,
            acts=[
                PacingAct(
                    id="act_1",
                    name="Introduction",
                    scenes=4,
                    trope_range=(0.0, 0.3),
                    narrator_tone="mysterious",
                ),
                PacingAct(
                    id="act_2",
                    name="Investigation",
                    scenes=6,
                    trope_range=(0.3, 0.7),
                    narrator_tone="analytical",
                ),
                PacingAct(
                    id="act_3",
                    name="Confrontation",
                    scenes=4,
                    trope_range=(0.7, 1.0),
                    narrator_tone="dramatic",
                ),
            ],
        ),
        npcs=[
            ScenarioNpc(
                id="npc_butler",
                archetype_ref="servant",
                name="Aldric",
                when_guilty=NpcRoleOverlay(
                    truth="Poisoned the lord's wine.",
                    cover_story="Was polishing silverware.",
                    breaking_evidence=["clue_1"],
                ),
                when_innocent=NpcInnocentOverlay(
                    actual_activity="Was polishing silverware.",
                    suspicion="Thinks the chef did it.",
                    secret="Steals wine from the cellar.",
                ),
                initial_beliefs=NpcInitialBeliefs(
                    facts=["The lord was found dead at dinner."],
                    suspicions=[
                        NpcInitialSuspicion(
                            target="npc_chef",
                            confidence=0.4,
                            basis="The chef served the final course.",
                        ),
                    ],
                ),
            ),
            ScenarioNpc(
                id="npc_chef",
                archetype_ref="artisan",
                name="Brenna",
                when_guilty=NpcRoleOverlay(
                    truth="Laced the soup with hemlock.",
                    cover_story="The ingredients were fresh.",
                    breaking_evidence=["clue_2"],
                ),
                when_innocent=NpcInnocentOverlay(
                    actual_activity="Was preparing dessert.",
                    suspicion="Thinks the butler did it.",
                    secret="Has been watering down the stock.",
                ),
            ),
        ],
    )


def _make_game_state() -> MagicMock:
    """Build a mock GameState with scenario_assignment attribute."""
    state = MagicMock(spec=["scenario_assignment", "genre_slug"])
    state.scenario_assignment = None
    state.genre_slug = "low_fantasy"
    return state


def _make_genre_pack() -> MagicMock:
    """Build a mock GenrePack with a name attribute."""
    gp = MagicMock()
    gp.name = "low_fantasy"
    return gp


# ---------------------------------------------------------------------------
# AC1: Class existence and interface
# ---------------------------------------------------------------------------


class TestScenarioInitializerExists:
    """ScenarioInitializer module and class must exist at sidequest/scenario/initializer.py."""

    def test_module_importable(self):
        from sidequest.scenario import initializer  # noqa: F401

    def test_class_exists(self):
        from sidequest.scenario.initializer import ScenarioInitializer  # noqa: F401

    def test_has_async_init_method(self):
        """init() must be an async method."""
        import asyncio
        import inspect

        from sidequest.scenario.initializer import ScenarioInitializer

        init = ScenarioInitializer(
            genre_pack=_make_genre_pack(),
            state=_make_game_state(),
            scenario_name="murder_mansion",
        )
        assert hasattr(init, "init")
        assert inspect.iscoroutinefunction(init.init)

    def test_constructor_accepts_di_params(self):
        """Constructor accepts genre_pack, state, scenario_name, save_dir."""
        from sidequest.scenario.initializer import ScenarioInitializer

        init = ScenarioInitializer(
            genre_pack=_make_genre_pack(),
            state=_make_game_state(),
            scenario_name="murder_mansion",
            save_dir=Path("/tmp/test-save"),
        )
        assert init is not None

    def test_has_lazy_accessors(self):
        """All lazy property accessors must exist."""
        from sidequest.scenario.initializer import ScenarioInitializer

        init = ScenarioInitializer()
        for attr in (
            "scenario_pack",
            "scenario_assignment",
            "placed_evidence",
            "pacing_runtime",
            "depth_tracker",
            "npc_prompt_builder",
            "npc_action_evaluator",
            "npc_beliefs",
        ):
            assert hasattr(init, attr), f"Missing accessor: {attr}"


# ---------------------------------------------------------------------------
# AC2: Loads scenario pack via GenrePackLoader
# ---------------------------------------------------------------------------


class TestLoadsScenarioPack:
    """init() must load scenario YAML via GenrePackLoader.load_scenario()."""

    @pytest.mark.asyncio
    async def test_loads_scenario_pack(self):
        from sidequest.scenario.initializer import ScenarioInitializer

        pack = _make_scenario_pack()
        with patch(
            "sidequest.scenario.initializer.GenrePackLoader"
        ) as MockLoader:
            MockLoader.return_value.load_scenario.return_value = pack

            init = ScenarioInitializer(
                genre_pack=_make_genre_pack(),
                state=_make_game_state(),
                scenario_name="murder_mansion",
            )
            await init.init()

            MockLoader.return_value.load_scenario.assert_called_once_with(
                "low_fantasy", "murder_mansion"
            )
            assert init.scenario_pack is pack

    @pytest.mark.asyncio
    async def test_uses_genre_pack_name(self):
        """Pack name comes from genre_pack.name, not hardcoded."""
        from sidequest.scenario.initializer import ScenarioInitializer

        pack = _make_scenario_pack()
        gp = _make_genre_pack()
        gp.name = "mutant_wasteland"

        with patch(
            "sidequest.scenario.initializer.GenrePackLoader"
        ) as MockLoader:
            MockLoader.return_value.load_scenario.return_value = pack

            init = ScenarioInitializer(
                genre_pack=gp,
                state=_make_game_state(),
                scenario_name="bunker_betrayal",
            )
            await init.init()

            MockLoader.return_value.load_scenario.assert_called_once_with(
                "mutant_wasteland", "bunker_betrayal"
            )


# ---------------------------------------------------------------------------
# AC3: Assigns roles via AssignmentEngine
# ---------------------------------------------------------------------------


class TestAssignsRoles:
    """init() must use AssignmentEngine to assign suspect, motive, method."""

    @pytest.mark.asyncio
    async def test_assignment_produced(self):
        from sidequest.scenario.initializer import ScenarioInitializer

        pack = _make_scenario_pack()
        with patch(
            "sidequest.scenario.initializer.GenrePackLoader"
        ) as MockLoader, patch(
            "sidequest.scenario.initializer.AssignmentEngine"
        ) as MockEngine:
            MockLoader.return_value.load_scenario.return_value = pack
            mock_assignment = MagicMock()
            mock_assignment.suspect_id = "npc_butler"
            mock_assignment.motive = "greed"
            mock_assignment.method = "poison"
            mock_assignment.model_dump.return_value = {
                "suspect_id": "npc_butler",
                "motive": "greed",
                "method": "poison",
            }
            MockEngine.return_value.assign.return_value = mock_assignment

            init = ScenarioInitializer(
                genre_pack=_make_genre_pack(),
                state=_make_game_state(),
                scenario_name="murder_mansion",
            )
            await init.init()

            MockEngine.assert_called_once_with(
                pack.assignment_matrix,
                pack.atmosphere,
            )
            MockEngine.return_value.assign.assert_called_once()
            assert init.scenario_assignment is mock_assignment

    @pytest.mark.asyncio
    async def test_assignment_has_required_fields(self):
        """Assignment must have suspect_id, motive, method."""
        from sidequest.scenario.initializer import ScenarioInitializer

        pack = _make_scenario_pack()
        with patch(
            "sidequest.scenario.initializer.GenrePackLoader"
        ) as MockLoader, patch(
            "sidequest.scenario.initializer.AssignmentEngine"
        ) as MockEngine:
            MockLoader.return_value.load_scenario.return_value = pack
            mock_assignment = MagicMock()
            mock_assignment.suspect_id = "npc_butler"
            mock_assignment.motive = "greed"
            mock_assignment.method = "poison"
            mock_assignment.model_dump.return_value = {}
            MockEngine.return_value.assign.return_value = mock_assignment

            init = ScenarioInitializer(
                genre_pack=_make_genre_pack(),
                state=_make_game_state(),
                scenario_name="murder_mansion",
            )
            await init.init()

            assignment = init.scenario_assignment
            assert assignment.suspect_id == "npc_butler"
            assert assignment.motive == "greed"
            assert assignment.method == "poison"


# ---------------------------------------------------------------------------
# AC4: Activates clue graph and places evidence
# ---------------------------------------------------------------------------


class TestClueGraphActivation:
    """init() must activate the clue graph and place evidence including red herrings."""

    @pytest.mark.asyncio
    async def test_evidence_placed(self):
        from sidequest.scenario.initializer import ScenarioInitializer

        pack = _make_scenario_pack()
        mock_evidence = [MagicMock(is_red_herring=False), MagicMock(is_red_herring=True)]

        with patch(
            "sidequest.scenario.initializer.GenrePackLoader"
        ) as MockLoader, patch(
            "sidequest.scenario.initializer.AssignmentEngine"
        ) as MockEngine, patch(
            "sidequest.scenario.initializer.ClueGraphActivator"
        ) as MockActivator:
            MockLoader.return_value.load_scenario.return_value = pack
            mock_assignment = MagicMock()
            mock_assignment.model_dump.return_value = {}
            MockEngine.return_value.assign.return_value = mock_assignment
            MockActivator.return_value.activate.return_value = mock_evidence

            init = ScenarioInitializer(
                genre_pack=_make_genre_pack(),
                state=_make_game_state(),
                scenario_name="murder_mansion",
            )
            await init.init()

            MockActivator.assert_called_once_with(pack.clue_graph, mock_assignment)
            MockActivator.return_value.activate.assert_called_once()
            assert init.placed_evidence == mock_evidence

    @pytest.mark.asyncio
    async def test_red_herrings_included(self):
        """placed_evidence must include red herring entries."""
        from sidequest.scenario.initializer import ScenarioInitializer

        pack = _make_scenario_pack()
        mock_evidence = [
            MagicMock(is_red_herring=False),
            MagicMock(is_red_herring=True),
            MagicMock(is_red_herring=True),
        ]

        with patch(
            "sidequest.scenario.initializer.GenrePackLoader"
        ) as MockLoader, patch(
            "sidequest.scenario.initializer.AssignmentEngine"
        ) as MockEngine, patch(
            "sidequest.scenario.initializer.ClueGraphActivator"
        ) as MockActivator:
            MockLoader.return_value.load_scenario.return_value = pack
            mock_assignment = MagicMock()
            mock_assignment.model_dump.return_value = {}
            MockEngine.return_value.assign.return_value = mock_assignment
            MockActivator.return_value.activate.return_value = mock_evidence

            init = ScenarioInitializer(
                genre_pack=_make_genre_pack(),
                state=_make_game_state(),
                scenario_name="murder_mansion",
            )
            await init.init()

            red_herrings = [e for e in init.placed_evidence if e.is_red_herring]
            assert len(red_herrings) == 2


# ---------------------------------------------------------------------------
# AC5: Starts pacing clock runtime
# ---------------------------------------------------------------------------


class TestPacingClockStarted:
    """init() must create PacingClockRuntime from scenario pacing config."""

    @pytest.mark.asyncio
    async def test_pacing_runtime_created(self):
        from sidequest.scenario.initializer import ScenarioInitializer

        pack = _make_scenario_pack()
        mock_pacing = MagicMock()

        with patch(
            "sidequest.scenario.initializer.GenrePackLoader"
        ) as MockLoader, patch(
            "sidequest.scenario.initializer.AssignmentEngine"
        ) as MockEngine, patch(
            "sidequest.scenario.initializer.ClueGraphActivator"
        ) as MockActivator, patch(
            "sidequest.scenario.initializer.PacingClockRuntime"
        ) as MockPacing:
            MockLoader.return_value.load_scenario.return_value = pack
            mock_assignment = MagicMock()
            mock_assignment.model_dump.return_value = {}
            MockEngine.return_value.assign.return_value = mock_assignment
            MockActivator.return_value.activate.return_value = []
            MockPacing.return_value = mock_pacing

            init = ScenarioInitializer(
                genre_pack=_make_genre_pack(),
                state=_make_game_state(),
                scenario_name="murder_mansion",
            )
            await init.init()

            MockPacing.assert_called_once_with(pack.pacing)
            assert init.pacing_runtime is mock_pacing


# ---------------------------------------------------------------------------
# AC6: Initializes NPC belief states
# ---------------------------------------------------------------------------


class TestNpcBeliefStates:
    """init() must initialize BeliefState for each scenario NPC."""

    @pytest.mark.asyncio
    async def test_beliefs_initialized_for_all_npcs(self):
        from sidequest.scenario.initializer import ScenarioInitializer

        pack = _make_scenario_pack()

        with patch(
            "sidequest.scenario.initializer.GenrePackLoader"
        ) as MockLoader, patch(
            "sidequest.scenario.initializer.AssignmentEngine"
        ) as MockEngine, patch(
            "sidequest.scenario.initializer.ClueGraphActivator"
        ) as MockActivator, patch(
            "sidequest.scenario.initializer.PacingClockRuntime"
        ):
            MockLoader.return_value.load_scenario.return_value = pack
            mock_assignment = MagicMock()
            mock_assignment.model_dump.return_value = {}
            MockEngine.return_value.assign.return_value = mock_assignment
            MockActivator.return_value.activate.return_value = []

            init = ScenarioInitializer(
                genre_pack=_make_genre_pack(),
                state=_make_game_state(),
                scenario_name="murder_mansion",
            )
            await init.init()

            beliefs = init.npc_beliefs
            assert "npc_butler" in beliefs
            assert "npc_chef" in beliefs

    @pytest.mark.asyncio
    async def test_beliefs_with_initial_suspicions(self):
        """NPC with initial_beliefs should have facts and suspicions populated."""
        from sidequest.scenario.initializer import ScenarioInitializer

        pack = _make_scenario_pack()

        with patch(
            "sidequest.scenario.initializer.GenrePackLoader"
        ) as MockLoader, patch(
            "sidequest.scenario.initializer.AssignmentEngine"
        ) as MockEngine, patch(
            "sidequest.scenario.initializer.ClueGraphActivator"
        ) as MockActivator, patch(
            "sidequest.scenario.initializer.PacingClockRuntime"
        ):
            MockLoader.return_value.load_scenario.return_value = pack
            mock_assignment = MagicMock()
            mock_assignment.model_dump.return_value = {}
            MockEngine.return_value.assign.return_value = mock_assignment
            MockActivator.return_value.activate.return_value = []

            init = ScenarioInitializer(
                genre_pack=_make_genre_pack(),
                state=_make_game_state(),
                scenario_name="murder_mansion",
            )
            await init.init()

            butler_beliefs = init.npc_beliefs["npc_butler"]
            assert "The lord was found dead at dinner." in butler_beliefs.facts
            assert len(butler_beliefs.suspicions) == 1
            assert butler_beliefs.suspicions[0].target_npc_id == "npc_chef"
            assert butler_beliefs.suspicions[0].confidence == 0.4

    @pytest.mark.asyncio
    async def test_beliefs_empty_when_no_initial_beliefs(self):
        """NPC without initial_beliefs should get an empty BeliefState."""
        from sidequest.scenario.initializer import ScenarioInitializer

        pack = _make_scenario_pack()

        with patch(
            "sidequest.scenario.initializer.GenrePackLoader"
        ) as MockLoader, patch(
            "sidequest.scenario.initializer.AssignmentEngine"
        ) as MockEngine, patch(
            "sidequest.scenario.initializer.ClueGraphActivator"
        ) as MockActivator, patch(
            "sidequest.scenario.initializer.PacingClockRuntime"
        ):
            MockLoader.return_value.load_scenario.return_value = pack
            mock_assignment = MagicMock()
            mock_assignment.model_dump.return_value = {}
            MockEngine.return_value.assign.return_value = mock_assignment
            MockActivator.return_value.activate.return_value = []

            init = ScenarioInitializer(
                genre_pack=_make_genre_pack(),
                state=_make_game_state(),
                scenario_name="murder_mansion",
            )
            await init.init()

            chef_beliefs = init.npc_beliefs["npc_chef"]
            assert chef_beliefs.facts == []
            assert chef_beliefs.suspicions == []


# ---------------------------------------------------------------------------
# AC7: Loads/creates depth tracker for cumulative memory
# ---------------------------------------------------------------------------


class TestDepthTracker:
    """init() must load or create a DepthTracker for cross-session NPC memory."""

    @pytest.mark.asyncio
    async def test_creates_fresh_depth_tracker_when_no_save(self):
        from sidequest.scenario.initializer import ScenarioInitializer

        pack = _make_scenario_pack()

        with patch(
            "sidequest.scenario.initializer.GenrePackLoader"
        ) as MockLoader, patch(
            "sidequest.scenario.initializer.AssignmentEngine"
        ) as MockEngine, patch(
            "sidequest.scenario.initializer.ClueGraphActivator"
        ) as MockActivator, patch(
            "sidequest.scenario.initializer.PacingClockRuntime"
        ), patch(
            "sidequest.scenario.initializer.DepthTracker"
        ) as MockDepth:
            MockLoader.return_value.load_scenario.return_value = pack
            mock_assignment = MagicMock()
            mock_assignment.model_dump.return_value = {}
            MockEngine.return_value.assign.return_value = mock_assignment
            MockActivator.return_value.activate.return_value = []
            fresh_tracker = MagicMock()
            MockDepth.return_value = fresh_tracker

            init = ScenarioInitializer(
                genre_pack=_make_genre_pack(),
                state=_make_game_state(),
                scenario_name="murder_mansion",
                save_dir=None,
            )
            await init.init()

            # With no save_dir, should create a fresh tracker
            assert init.depth_tracker is fresh_tracker

    @pytest.mark.asyncio
    async def test_loads_existing_depth_tracker(self, tmp_path: Path):
        from sidequest.scenario.initializer import ScenarioInitializer

        pack = _make_scenario_pack()
        cumulative_dir = tmp_path / "cumulative"
        cumulative_dir.mkdir()
        depth_file = cumulative_dir / "depth_unlocks.yaml"
        depth_file.write_text("npc_butler: 2\n")

        with patch(
            "sidequest.scenario.initializer.GenrePackLoader"
        ) as MockLoader, patch(
            "sidequest.scenario.initializer.AssignmentEngine"
        ) as MockEngine, patch(
            "sidequest.scenario.initializer.ClueGraphActivator"
        ) as MockActivator, patch(
            "sidequest.scenario.initializer.PacingClockRuntime"
        ), patch(
            "sidequest.scenario.initializer.DepthTracker"
        ) as MockDepth:
            MockLoader.return_value.load_scenario.return_value = pack
            mock_assignment = MagicMock()
            mock_assignment.model_dump.return_value = {}
            MockEngine.return_value.assign.return_value = mock_assignment
            MockActivator.return_value.activate.return_value = []
            loaded_tracker = MagicMock()
            MockDepth.load.return_value = loaded_tracker

            init = ScenarioInitializer(
                genre_pack=_make_genre_pack(),
                state=_make_game_state(),
                scenario_name="murder_mansion",
                save_dir=tmp_path,
            )
            await init.init()

            MockDepth.load.assert_called_once_with(depth_file)
            assert init.depth_tracker is loaded_tracker


# ---------------------------------------------------------------------------
# AC8: Builds NPC prompt builder and action evaluator
# ---------------------------------------------------------------------------


class TestNpcPromptBuilderAndEvaluator:
    """init() must construct NpcPromptBuilder and NpcActionEvaluator."""

    @pytest.mark.asyncio
    async def test_npc_prompt_builder_created(self):
        from sidequest.scenario.initializer import ScenarioInitializer

        pack = _make_scenario_pack()

        with patch(
            "sidequest.scenario.initializer.GenrePackLoader"
        ) as MockLoader, patch(
            "sidequest.scenario.initializer.AssignmentEngine"
        ) as MockEngine, patch(
            "sidequest.scenario.initializer.ClueGraphActivator"
        ) as MockActivator, patch(
            "sidequest.scenario.initializer.PacingClockRuntime"
        ), patch(
            "sidequest.scenario.initializer.NpcPromptBuilder"
        ) as MockBuilder:
            MockLoader.return_value.load_scenario.return_value = pack
            mock_assignment = MagicMock()
            mock_assignment.model_dump.return_value = {}
            MockEngine.return_value.assign.return_value = mock_assignment
            MockActivator.return_value.activate.return_value = []
            mock_builder = MagicMock()
            MockBuilder.return_value = mock_builder

            init = ScenarioInitializer(
                genre_pack=_make_genre_pack(),
                state=_make_game_state(),
                scenario_name="murder_mansion",
            )
            await init.init()

            MockBuilder.assert_called_once_with(mock_assignment)
            assert init.npc_prompt_builder is mock_builder

    @pytest.mark.asyncio
    async def test_npc_action_evaluator_created(self):
        from sidequest.scenario.initializer import ScenarioInitializer

        pack = _make_scenario_pack()

        with patch(
            "sidequest.scenario.initializer.GenrePackLoader"
        ) as MockLoader, patch(
            "sidequest.scenario.initializer.AssignmentEngine"
        ) as MockEngine, patch(
            "sidequest.scenario.initializer.ClueGraphActivator"
        ) as MockActivator, patch(
            "sidequest.scenario.initializer.PacingClockRuntime"
        ), patch(
            "sidequest.scenario.initializer.NpcActionEvaluator"
        ) as MockEvaluator:
            MockLoader.return_value.load_scenario.return_value = pack
            mock_assignment = MagicMock()
            mock_assignment.model_dump.return_value = {}
            MockEngine.return_value.assign.return_value = mock_assignment
            MockActivator.return_value.activate.return_value = []
            mock_evaluator = MagicMock()
            MockEvaluator.return_value = mock_evaluator

            init = ScenarioInitializer(
                genre_pack=_make_genre_pack(),
                state=_make_game_state(),
                scenario_name="murder_mansion",
            )
            await init.init()

            MockEvaluator.assert_called_once()
            assert init.npc_action_evaluator is mock_evaluator


# ---------------------------------------------------------------------------
# AC9: Graceful no-op when scenario_name or genre_pack is None
# ---------------------------------------------------------------------------


class TestGracefulNoOp:
    """init() must be a no-op when scenario_name or genre_pack is None."""

    @pytest.mark.asyncio
    async def test_no_op_when_scenario_name_none(self):
        from sidequest.scenario.initializer import ScenarioInitializer

        init = ScenarioInitializer(
            genre_pack=_make_genre_pack(),
            state=_make_game_state(),
            scenario_name=None,
        )
        await init.init()

        assert init.scenario_pack is None
        assert init.scenario_assignment is None
        assert init.placed_evidence == []
        assert init.pacing_runtime is None
        assert init.npc_prompt_builder is None
        assert init.npc_action_evaluator is None
        assert init.npc_beliefs == {}

    @pytest.mark.asyncio
    async def test_no_op_when_genre_pack_none(self):
        from sidequest.scenario.initializer import ScenarioInitializer

        init = ScenarioInitializer(
            genre_pack=None,
            state=_make_game_state(),
            scenario_name="murder_mansion",
        )
        await init.init()

        assert init.scenario_pack is None
        assert init.scenario_assignment is None

    @pytest.mark.asyncio
    async def test_no_op_when_both_none(self):
        from sidequest.scenario.initializer import ScenarioInitializer

        init = ScenarioInitializer()
        await init.init()

        assert init.scenario_pack is None
        assert init.scenario_assignment is None
        assert init.placed_evidence == []

    @pytest.mark.asyncio
    async def test_no_crash_default_construction(self):
        """Default constructor with no args must not crash on init()."""
        from sidequest.scenario.initializer import ScenarioInitializer

        init = ScenarioInitializer()
        await init.init()  # Must not raise


# ---------------------------------------------------------------------------
# AC10: Orchestrator delegates _init_scenario() to initializer
# ---------------------------------------------------------------------------


class TestOrchestratorDelegation:
    """Orchestrator must delegate _init_scenario() to ScenarioInitializer."""

    def test_orchestrator_uses_scenario_initializer(self):
        """bind_genre() or _init_scenario() should reference ScenarioInitializer."""
        import inspect

        from sidequest.orchestrator import Orchestrator

        source = inspect.getsource(Orchestrator)
        assert "ScenarioInitializer" in source or "scenario_initializer" in source

    def test_orchestrator_stores_initializer(self):
        """Orchestrator should store a ScenarioInitializer instance."""
        import inspect

        from sidequest.orchestrator import Orchestrator

        source = inspect.getsource(Orchestrator)
        assert "_scenario_initializer" in source or "scenario_initializer" in source

    def test_no_orchestrator_import_in_initializer(self):
        """Initializer module must not import Orchestrator (standalone via DI)."""
        import importlib
        import inspect

        mod = importlib.import_module("sidequest.scenario.initializer")
        source = inspect.getsource(mod)
        assert "from sidequest.orchestrator" not in source
        assert "import orchestrator" not in source


# ---------------------------------------------------------------------------
# AC11: Stores assignment on game state for save/load
# ---------------------------------------------------------------------------


class TestStoresAssignmentOnGameState:
    """init() must store the scenario assignment on GameState for save/load."""

    @pytest.mark.asyncio
    async def test_assignment_stored_on_state(self):
        from sidequest.scenario.initializer import ScenarioInitializer

        pack = _make_scenario_pack()
        state = _make_game_state()
        dump_dict = {"suspect_id": "npc_butler", "motive": "greed", "method": "poison"}

        with patch(
            "sidequest.scenario.initializer.GenrePackLoader"
        ) as MockLoader, patch(
            "sidequest.scenario.initializer.AssignmentEngine"
        ) as MockEngine, patch(
            "sidequest.scenario.initializer.ClueGraphActivator"
        ) as MockActivator, patch(
            "sidequest.scenario.initializer.PacingClockRuntime"
        ):
            MockLoader.return_value.load_scenario.return_value = pack
            mock_assignment = MagicMock()
            mock_assignment.model_dump.return_value = dump_dict
            MockEngine.return_value.assign.return_value = mock_assignment
            MockActivator.return_value.activate.return_value = []

            init = ScenarioInitializer(
                genre_pack=_make_genre_pack(),
                state=state,
                scenario_name="murder_mansion",
            )
            await init.init()

            assert state.scenario_assignment == dump_dict

    @pytest.mark.asyncio
    async def test_assignment_not_stored_on_no_op(self):
        """When scenario_name is None, state.scenario_assignment stays None."""
        from sidequest.scenario.initializer import ScenarioInitializer

        state = _make_game_state()
        init = ScenarioInitializer(
            genre_pack=_make_genre_pack(),
            state=state,
            scenario_name=None,
        )
        await init.init()

        assert state.scenario_assignment is None


# ---------------------------------------------------------------------------
# Error handling
# ---------------------------------------------------------------------------


class TestErrorHandling:
    """Initialization failure must not leave half-initialized state."""

    @pytest.mark.asyncio
    async def test_loader_failure_clears_state(self):
        """If GenrePackLoader raises, scenario_pack and assignment are None."""
        from sidequest.scenario.initializer import ScenarioInitializer

        with patch(
            "sidequest.scenario.initializer.GenrePackLoader"
        ) as MockLoader:
            MockLoader.return_value.load_scenario.side_effect = FileNotFoundError(
                "no such scenario"
            )

            init = ScenarioInitializer(
                genre_pack=_make_genre_pack(),
                state=_make_game_state(),
                scenario_name="nonexistent",
            )
            # Should not propagate — matches orchestrator's try/except pattern
            await init.init()

            assert init.scenario_pack is None
            assert init.scenario_assignment is None

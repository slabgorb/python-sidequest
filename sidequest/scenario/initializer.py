"""ScenarioInitializer — standalone scenario setup service.

Extracted from Orchestrator._init_scenario() (Story 58-6).
Loads scenario YAML, assigns roles, activates clue graph,
starts pacing clock, and initializes NPC belief states.

Operates via dependency injection — no Orchestrator reference.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING, Any

from sidequest.game.depth_tracker import DepthTracker
from sidequest.genre.loader import GenrePackLoader
from sidequest.scenario.belief import BeliefState, Suspicion
from sidequest.scenario.clue_activation import ClueGraphActivator
from sidequest.scenario.engine import AssignmentEngine
from sidequest.scenario.npc_actions import NpcActionEvaluator
from sidequest.scenario.npc_prompts import NpcPromptBuilder
from sidequest.scenario.pacing import PacingClockRuntime

if TYPE_CHECKING:
    from sidequest.genre.models import ScenarioPack

log = logging.getLogger(__name__)


class ScenarioInitializer:
    """Standalone scenario initialization service.

    Lazily loads a scenario pack, assigns suspect/motive/method,
    activates clue graphs, starts pacing clocks, and initializes
    NPC belief states — all without referencing Orchestrator.
    """

    def __init__(
        self,
        genre_pack: Any | None = None,  # Any: accepts GenrePack or mock for DI
        state: Any | None = None,  # Any: accepts GameState or mock for DI
        scenario_name: str | None = None,
        save_dir: Path | None = None,
    ) -> None:
        self._genre_pack = genre_pack
        self._state = state
        self._scenario_name = scenario_name
        self._save_dir = save_dir

        # Scenario state — populated by init()
        self._scenario_pack: ScenarioPack | None = None
        self._scenario_assignment: Any | None = None  # Any: ScenarioAssignment from engine
        self._placed_evidence: list = []
        self._pacing_runtime: PacingClockRuntime | None = None
        self._depth_tracker: DepthTracker | None = None
        self._npc_prompt_builder: NpcPromptBuilder | None = None
        self._npc_action_evaluator: NpcActionEvaluator | None = None
        self._npc_beliefs: dict[str, BeliefState] = {}

    async def init(self) -> None:
        """Initialize scenario pack: load YAML, assign roles, activate clues, start pacing."""
        if self._scenario_name is None or self._genre_pack is None:
            return

        pack_name = getattr(self._genre_pack, "name", None) or (
            getattr(self._state, "genre_slug", None) if self._state else None
        )
        if not pack_name:
            log.warning("SCENARIO: cannot load — no genre pack name")
            return

        try:
            loader = GenrePackLoader()
            self._scenario_pack = loader.load_scenario(pack_name, self._scenario_name)
            log.info("SCENARIO: loaded '%s' from genre '%s'", self._scenario_name, pack_name)

            # Assign roles (killer, motive, method, atmosphere)
            engine = AssignmentEngine(
                self._scenario_pack.assignment_matrix,
                self._scenario_pack.atmosphere,
            )
            self._scenario_assignment = engine.assign()
            log.info(
                "SCENARIO: assignment — suspect=%s motive=%s method=%s",
                self._scenario_assignment.suspect_id,
                self._scenario_assignment.motive,
                self._scenario_assignment.method,
            )

            # Store assignment on game state for save/load
            if self._state is not None:
                self._state.scenario_assignment = self._scenario_assignment.model_dump()

            # Activate clue graph — scatter evidence based on assignment
            activator = ClueGraphActivator(
                self._scenario_pack.clue_graph, self._scenario_assignment
            )
            self._placed_evidence = activator.activate()
            log.info(
                "SCENARIO: %d evidence nodes placed (%d red herrings)",
                len(self._placed_evidence),
                sum(1 for e in self._placed_evidence if e.is_red_herring),
            )

            # Start pacing clock
            self._pacing_runtime = PacingClockRuntime(self._scenario_pack.pacing)
            log.info(
                "SCENARIO: pacing clock started — %d scene budget, %d acts",
                self._scenario_pack.pacing.scene_budget,
                len(self._scenario_pack.pacing.acts),
            )

            # Load or create depth tracker for cumulative NPC memory
            cumulative_dir = self._save_dir / "cumulative" if self._save_dir else None
            if cumulative_dir and (cumulative_dir / "depth_unlocks.yaml").exists():
                self._depth_tracker = DepthTracker.load(
                    cumulative_dir / "depth_unlocks.yaml"
                )
                log.info(
                    "SCENARIO: loaded depth tracker with %d NPCs tracked",
                    len(self._depth_tracker.all_depths()),
                )
            else:
                self._depth_tracker = DepthTracker()

            # Build NPC prompt helper
            self._npc_prompt_builder = NpcPromptBuilder(self._scenario_assignment)

            # NPC autonomous action evaluator
            self._npc_action_evaluator = NpcActionEvaluator()

            # Initialize NPC belief states from scenario
            for snpc in self._scenario_pack.npcs:
                if snpc.initial_beliefs:
                    suspicions = [
                        Suspicion(
                            target_npc_id=s.target,
                            confidence=s.confidence,
                            basis=s.basis,
                        )
                        for s in snpc.initial_beliefs.suspicions
                    ]
                    self._npc_beliefs[snpc.id] = BeliefState(
                        facts=list(snpc.initial_beliefs.facts),
                        suspicions=suspicions,
                    )
                else:
                    self._npc_beliefs[snpc.id] = BeliefState()

            log.info(
                "SCENARIO: ready — %s is the guilty party, %d NPCs with beliefs",
                self._scenario_assignment.suspect_id,
                len(self._npc_beliefs),
            )

        except Exception as exc:
            log.error("SCENARIO: initialization failed: %s", exc, exc_info=True)
            self._scenario_pack = None
            self._scenario_assignment = None

    # --- Lazy accessors ---

    @property
    def scenario_pack(self) -> ScenarioPack | None:
        return self._scenario_pack

    @property
    def scenario_assignment(self) -> Any | None:
        return self._scenario_assignment

    @property
    def placed_evidence(self) -> list:
        return self._placed_evidence

    @property
    def pacing_runtime(self) -> PacingClockRuntime | None:
        return self._pacing_runtime

    @property
    def depth_tracker(self) -> DepthTracker | None:
        return self._depth_tracker

    @property
    def npc_prompt_builder(self) -> NpcPromptBuilder | None:
        return self._npc_prompt_builder

    @property
    def npc_action_evaluator(self) -> NpcActionEvaluator | None:
        return self._npc_action_evaluator

    @property
    def npc_beliefs(self) -> dict[str, BeliefState]:
        return self._npc_beliefs

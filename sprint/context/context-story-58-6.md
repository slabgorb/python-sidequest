---
parent: context-epic-58.md
workflow: tdd
---
# Story 58-6: Extract ScenarioInitializer — _init_scenario as standalone service, lazy on first scenario session

## Business Context

The Orchestrator's `_init_scenario()` (lines ~927-1016) initializes bottle episode scenarios by loading YAML packs, assigning suspect/motive/method, activating clue graphs, starting pacing clocks, and initializing NPC belief states. This is expensive (scenario YAML load + graph activation) and only needed when the genre pack includes scenario support.

Extracting to a ScenarioInitializer enables: (1) lazy initialization on first scenario session, (2) clean teardown on genre swap (58-7), (3) testable scenario setup without full Orchestrator, (4) isolated NPC belief state management.

## Technical Guardrails

### Key Files to Create/Modify

| File | Change |
|------|--------|
| `sidequest/scenario/initializer.py` | **CREATE** — ScenarioInitializer with `init()` and lazy accessors for scenario state |
| `sidequest/orchestrator.py` | **MODIFY** — Delegate `_init_scenario()` to initializer, move scenario attributes |
| Tests | New tests in `tests/test_scenario_initializer.py` |

### What Moves

From `orchestrator.py`:
- `_init_scenario()` (lines ~927-1016) — GenrePackLoader, AssignmentEngine, ClueGraphActivator, PacingClockRuntime, DepthTracker, NpcPromptBuilder, NpcActionEvaluator, BeliefState initialization
- Orchestrator's scenario-related attributes:
  - `self._scenario_pack` → `initializer.scenario_pack`
  - `self._scenario_assignment` → `initializer.scenario_assignment`
  - `self._placed_evidence` → `initializer.placed_evidence`
  - `self._pacing_runtime` → `initializer.pacing_runtime`
  - `self._depth_tracker` → `initializer.depth_tracker`
  - `self._npc_prompt_builder` → `initializer.npc_prompt_builder`
  - `self._npc_action_evaluator` → `initializer.npc_action_evaluator`
  - `self._npc_beliefs` → `initializer.npc_beliefs`

### ScenarioInitializer Design

```python
class ScenarioInitializer:
    def __init__(
        self,
        genre_pack: GenrePack | None = None,
        state: GameState | None = None,
        scenario_name: str | None = None,
        save_dir: Path | None = None,
    ):
        """Initialize scenario service.

        Args:
            genre_pack: Optional genre pack for loading scenario definitions
            state: GameState to store assignment and other scenario metadata
            scenario_name: Name of scenario to load (e.g., "murder_mansion")
            save_dir: Path to save directory for depth tracker persistence
        """
        ...

    async def init(self) -> None:
        """Initialize scenario pack: load YAML, assign roles, activate clues, start pacing."""
        # Move entire _init_scenario() logic here

    # Lazy accessors
    @property
    def scenario_pack(self) -> ScenarioPack | None: ...

    @property
    def scenario_assignment(self) -> ScenarioAssignment | None: ...

    @property
    def placed_evidence(self) -> list[Evidence]: ...

    @property
    def pacing_runtime(self) -> PacingClockRuntime | None: ...

    @property
    def depth_tracker(self) -> DepthTracker: ...

    @property
    def npc_prompt_builder(self) -> NpcPromptBuilder | None: ...

    @property
    def npc_action_evaluator(self) -> NpcActionEvaluator | None: ...

    @property
    def npc_beliefs(self) -> dict[str, BeliefState]: ...
```

### Critical Constraints

- `_init_scenario()` is async but only awaits nothing directly — mark as async for consistency with other init methods
- NPC belief state initialization must preserve exact assignment-based role distribution
- DepthTracker loading from `save_dir / "cumulative" / "depth_unlocks.yaml"` must work on genre swap (58-7)
- GenrePackLoader used internally — not injected from outside
- Backward compat: Orchestrator's scenario attributes (e.g., `self._npc_beliefs`) must still work via delegation
- Scenario initialization is optional — if no scenario name, must not crash

## Scope Boundaries

**In scope:**
- Extract entire `_init_scenario()` to ScenarioInitializer class
- Move all scenario-related attributes (belief states, pacing, evidence, etc.)
- Wire initializer into Orchestrator's `bind_genre()`
- Backward-compat property accessors on Orchestrator
- Tests for initializer in isolation and with different scenario packs

**Out of scope:**
- MediaPipelineFactory (58-5)
- Session manager (58-7)
- Changing scenario loading or assignment logic
- Changing NPC belief state format

## AC Context

1. `ScenarioInitializer` class exists at `sidequest/scenario/initializer.py`
2. `init()` loads scenario YAML, assigns suspect/motive/method, activates clue graph, starts pacing, initializes NPC beliefs
3. Initializer works standalone via DI (no Orchestrator reference)
4. Lazy accessors for `scenario_pack`, `scenario_assignment`, `placed_evidence`, `pacing_runtime`, `depth_tracker`, `npc_prompt_builder`, `npc_action_evaluator`, `npc_beliefs`
5. Orchestrator delegates scenario init to initializer in `bind_genre()`
6. All existing tests pass, new unit tests verify initializer in isolation

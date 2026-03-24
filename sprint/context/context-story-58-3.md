---
parent: context-epic-58.md
workflow: tdd
---
# Story 58-3: Extract PromptBuilder — move _build_agent_context and scenario injection to dedicated class

## Business Context

The Orchestrator's `_build_agent_context()` method (lines 1067-1322) is 255+ lines handling agent-specific context assembly for narrator, combat, NPC, and world_state agents. Scenario injection context is handled separately in `_inject_scenario_context()` (lines 1670-1712). Together, these methods handle the complex logic of turning game state + player input + scenario state into formatted context blocks suitable for each agent.

Extracting this into a dedicated `PromptBuilder` class:
1. Makes context assembly testable in isolation (no need to mock full Orchestrator)
2. Allows scenario packs to use PromptBuilder independently
3. Reduces Orchestrator to a thin dispatch layer
4. Unblocks 58-4 (StateUpdateProcessor) and 58-5 (MediaPipelineFactory)

## Technical Guardrails

### Key Files to Create/Modify

| File | Change |
|------|--------|
| `sidequest/prompt_builder.py` | NEW — PromptBuilder class with methods: `build_context(agent_name, player_input, player_id)` and `inject_scenario_context(agent_name, context)` |
| `sidequest/orchestrator.py` | Add `self.prompt_builder = PromptBuilder(...)` in `__init__()` or `bind_genre()`. Replace calls to `self._build_agent_context()` with `self.prompt_builder.build_context()`. Replace calls to `self._inject_scenario_context()` with `self.prompt_builder.inject_scenario_context()`. Keep the old methods as thin shims for backward compat during transition (will be removed in cleanup). |
| Tests | New tests for PromptBuilder in `tests/test_prompt_builder.py`. Existing orchestrator tests continue to work. |

### PromptBuilder Constructor Signature

```python
class PromptBuilder:
    def __init__(
        self,
        genre_pack: GenrePack | None = None,
        state: GameState | None = None,
        wish_engine: WishEngine | None = None,
        lore_retriever: LoreRetriever | None = None,
        npc_prompt_builder: NPCPromptBuilder | None = None,
    ):
        """Initialize the prompt builder with optional genre and state context."""
        self.genre_pack = genre_pack
        self.state = state
        self.wish_engine = wish_engine
        self.lore_retriever = lore_retriever
        self.npc_prompt_builder = npc_prompt_builder
        # Scenario runtime state (set by orchestrator on each turn)
        self.scenario_pack: ScenarioPack | None = None
        self.scenario_assignment: ScenarioAssignment | None = None
        self.pacing_runtime: PacingRuntime | None = None
        self.placed_evidence: list[PlacedEvidence] = []
        self.pending_escalation_beats: list[tuple[TraceSpec, EscalationBeat]] = []
        self.continuity_corrections: str = ""
```

### Core Methods

```python
def build_context(
    self,
    agent_name: str,
    player_input: str,
    player_id: str | None = None,
) -> str:
    """Build role-specific context for the given agent.

    Encapsulates all logic from orchestrator._build_agent_context().
    """
    # Narrative zone assembly, character formatting, world state blocks,
    # lore retrieval, tone context, pacing hints, escalation beats.

def inject_scenario_context(
    self,
    agent_name: str,
    context: str,
) -> str:
    """Inject scenario-specific context into agent prompts.

    Encapsulates all logic from orchestrator._inject_scenario_context().
    """
    # Scenario pacing, placed evidence, NPC guilt context.
```

### Critical Implementation Details

1. **State access pattern:** PromptBuilder receives `state` as a constructor arg, not pulled from Orchestrator. This allows it to be instantiated for tests without Orchestrator.

2. **Runtime scenario state:** Scenario pack, assignment, pacing, evidence, escalation beats are set by Orchestrator before each turn via properties or setter methods, not passed through `build_context()` args. This keeps the public interface clean while allowing per-turn scenario updates.

3. **Helper imports:** All format_* functions (`format_character_context`, `format_combat_context`, etc.) are imported from their original modules (likely `sidequest/game/formatting.py` or similar). These do not move.

4. **Lazy genre binding:** If `genre_pack` is None, PromptBuilder should degrade gracefully (skip genre-dependent context blocks like tropes, axes, rules).

5. **Continuity corrections:** The orchestrator's `self._continuity_corrections` string is now `self.prompt_builder.continuity_corrections` (settable by orchestrator after each turn).

### Backward Compatibility

Orchestrator's old `_build_agent_context()` and `_inject_scenario_context()` methods become thin shims:

```python
def _build_agent_context(self, agent_name: str, player_input: str, player_id: str | None = None) -> str:
    return self.prompt_builder.build_context(agent_name, player_input, player_id)

def _inject_scenario_context(self, agent_name: str, context: str) -> str:
    return self.prompt_builder.inject_scenario_context(agent_name, context)
```

This allows any external code or tests that call these methods to continue working.

## Scope Boundaries

**In scope:**
- Extract `_build_agent_context()` to `PromptBuilder.build_context()`
- Extract `_inject_scenario_context()` to `PromptBuilder.inject_scenario_context()`
- Move all supporting methods (wish engine, lore retrieval, character formatting) as needed
- Create `tests/test_prompt_builder.py` with unit tests for context assembly
- Wire PromptBuilder into Orchestrator with backward-compat shims
- Update Orchestrator tests to verify delegation works

**Out of scope:**
- Extracting StateUpdateProcessor (58-4)
- Extracting MediaPipelineFactory (58-5)
- Extracting ScenarioInitializer (58-6)
- Anything in the TDD workflow beyond red/green/spec-check

## AC Context

1. `PromptBuilder` class exists at `sidequest/prompt_builder.py` with `build_context()` and `inject_scenario_context()` methods
2. All test cases from orchestrator's context-building logic are ported to `tests/test_prompt_builder.py` and pass
3. Orchestrator creates a `self.prompt_builder` instance in `__init__()` or `bind_genre()` and delegates to it
4. Existing tests that call `_build_agent_context()` or `_inject_scenario_context()` continue to pass (via shims)
5. New unit tests verify PromptBuilder works without a full Orchestrator instance (dependency injection pattern)
6. No behavioral changes — same context blocks, same order, same tone computation

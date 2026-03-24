---
parent: context-epic-58.md
workflow: tdd
---
# Story 58-4: Extract StateUpdateProcessor — _bg_state_update becomes its own service with game logic

## Business Context

The Orchestrator's `_bg_state_update()` method (lines ~1737-1920) is a 180+ line async method that runs after each player turn to: refresh world_state agent prompt, call the world_state agent, apply state patches, tick tropes, advance scenario pacing, evaluate NPC actions, record session stats, check achievements, handle progression events, sync state, and auto-save. This is the heaviest single method in the Orchestrator.

Extracting it into a `StateUpdateProcessor` makes background state processing testable in isolation and reduces Orchestrator to dispatch-only.

## Technical Guardrails

### Key Files to Create/Modify

| File | Change |
|------|--------|
| `sidequest/state_processor.py` | **CREATE** — StateUpdateProcessor class with `process_turn(player_input, response)` method |
| `sidequest/orchestrator.py` | **MODIFY** — Create `self.state_processor` in `bind_genre()`, delegate `_bg_state_update()` to it |
| Tests | New tests in `tests/test_state_processor.py` |

### What Moves

From `orchestrator.py` (lines ~1737-1920):
- World state agent prompt refresh and call
- `_apply_state_update()` — validate and apply JSON patch
- `_apply_combat_update()` — validate and apply combat patch
- Passive trope tick and event-driven trope activation
- Scenario pacing advancement and pressure events
- NPC autonomous action evaluation
- Session stats recording
- Achievement checking and progression events
- `_sync_state()` and `_auto_save()` calls

### StateUpdateProcessor Design

```python
class StateUpdateProcessor:
    def __init__(
        self,
        state: GameState,
        genre_pack: GenrePack | None = None,
        composer: GamePromptComposer | None = None,
        sessions: dict[str, ClaudeAgent] | None = None,
        save_dir: Path | None = None,
    ):
        ...

    async def process_turn(self, player_input: str, response: str) -> None:
        """Run all background state updates for a completed turn."""
        ...
```

### Critical Constraints

- This method calls `claude -p` via the world_state agent session — the ClaudeAgent dependency must be injected
- Trope evaluation, achievement checking, and pacing are pure computation — no LLM calls
- `_auto_save()` and `_sync_state()` have side effects (disk writes) — must be preserved exactly
- Backward compat: `Orchestrator._bg_state_update()` becomes a thin shim delegating to `self.state_processor.process_turn()`

## Scope Boundaries

**In scope:**
- Extract `_bg_state_update()` to StateUpdateProcessor.process_turn()
- Extract `_apply_state_update()` and `_apply_combat_update()` as processor methods
- Extract `_auto_save()` and `_sync_state()` as processor methods
- Wire into Orchestrator with backward-compat shim
- Tests for processor in isolation

**Out of scope:**
- MediaPipelineFactory (58-5)
- ScenarioInitializer (58-6)
- Changing any game logic

## AC Context

1. `StateUpdateProcessor` class exists at `sidequest/state_processor.py` with `process_turn()` method
2. All background state processing (world_state call, patches, tropes, pacing, achievements, save) handled by processor
3. Orchestrator delegates `_bg_state_update()` to `self.state_processor.process_turn()`
4. Processor works with dependency injection (no Orchestrator reference needed)
5. All existing tests pass, new unit tests verify processor in isolation
6. No behavioral changes — same state updates, same order, same side effects

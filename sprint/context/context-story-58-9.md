# Story 58-9: Slim Orchestrator Dispatch — Wiring Verification

## Story Summary

This is the integration verification story for Epic 58. After 58-1 through 58-8 extract services from the god-object Orchestrator, story 58-9 verifies that all integration points work end-to-end:

1. Orchestrator starts genre-agnostic (lazy genre binding from 58-2)
2. Session manager loads/saves games and swaps genre packs (58-7)
3. All extracted services (PromptBuilder, StateUpdateProcessor, MediaFactory, ScenarioInitializer) initialize correctly
4. Orchestrator dispatches through services without logic duplication
5. All test suites pass with extracted architecture

## Acceptance Criteria

- [ ] Orchestrator constructor is genre-agnostic (no genre pack required at startup)
- [ ] All extracted services initialize lazily where applicable
- [ ] Session manager successfully loads a saved game and restores state
- [ ] Genre pack swap works (unload old, load new, reinitialize services)
- [ ] PromptBuilder builds agent context without duplicating logic from original orchestrator
- [ ] StateUpdateProcessor handles background state updates
- [ ] MediaPipelineFactory lazy-initializes audio/voice pipelines
- [ ] ScenarioInitializer lazy-initializes scenario packs
- [ ] All existing tests pass (no regressions)
- [ ] New integration tests verify orchestrator → service dispatch chain

## Key Files to Touch

| File | Purpose |
|------|---------|
| `sidequest/orchestrator.py` | Slim the orchestrator — remove extracted logic, add service references |
| `sidequest/agents/claude_agent.py` | Already extracted (58-1) |
| `sidequest/prompt_builder.py` | Already extracted (58-3) |
| `sidequest/state_processor.py` | Already extracted (58-4) |
| `sidequest/media/pipeline_factory.py` | Already extracted (58-5) |
| `sidequest/game/session_manager.py` | Already extracted (58-7) |
| `sidequest/scenario/initializer.py` | Already extracted (58-6) |
| `tests/` | Integration tests for orchestrator dispatch |

## Story Dependencies

**All stories 58-1 through 58-8 must be complete and approved before this story can pass code review.**

- 58-1: ClaudeAgent extracted
- 58-2: Lazy genre binding enabled
- 58-3: PromptBuilder extracted
- 58-4: StateUpdateProcessor extracted
- 58-5: MediaPipelineFactory extracted
- 58-6: ScenarioInitializer extracted
- 58-7: SessionManager extracted and working
- 58-8: Game lobby implemented (optional for wiring test)

## Test Strategy

The wiring test is an integration test that:

1. Creates an orchestrator instance WITHOUT a genre pack
2. Calls `bind_genre(genre_slug)` to set the genre
3. Verifies all services are initialized
4. Loads a saved game via SessionManager
5. Verifies prompt building, state processing, and scenario init work correctly
6. Swaps genre packs via SessionManager
7. Verifies services reinitialize with the new genre pack

**Example test structure:**
```python
def test_orchestrator_genre_agnostic_startup():
    """Orchestrator starts without genre, lazy-binds on session start."""
    orch = Orchestrator()  # No genre parameter
    assert orch.genre_pack is None

    orch.bind_genre("low_fantasy")
    assert orch.genre_pack is not None
    assert orch.prompt_builder is not None
    assert orch.state_processor is not None

def test_session_manager_loads_saved_game():
    """Session manager restores game state and genre from save."""
    orch = Orchestrator()
    orch.bind_genre("low_fantasy")

    saved_state = orch.session_manager.load_save("test-save")
    orch.session_manager.restore(saved_state)

    assert orch.game_state is not None
    assert orch.genre_pack.slug == "low_fantasy"

def test_orchestrator_dispatch_to_services():
    """Orchestrator dispatches correctly to extracted services."""
    orch = Orchestrator()
    orch.bind_genre("low_fantasy")

    # Prompt building delegates to PromptBuilder
    context = orch.prompt_builder.build_agent_context(...)
    assert context is not None

    # State updates delegate to StateUpdateProcessor
    orch.state_processor.process_update(...)
    assert orch.game_state is consistent
```

## Blocking Issues from Prior Reviews

**Story 58-6 (ScenarioInitializer) was approved with findings:**
- Dropped genre_slug fallback — scenario init silently no-ops in production
- Fix: Ensure scenario init checks genre_pack.slug before loading scenario

**Story 58-7 (SessionManager) was approved with findings:**
- prompt_builder.state stale after genre swap — fix in 58-9
- _narrative_log_hwm not reset on session load — fix in 58-9
- _sync_state not called after restore — fix in 58-9
- genre fallback passes string to bind_genre instead of None — fix in 58-9
- list_saves silently swallows errors — add error logging in 58-9

## Related Files

- `sprint/context/context-epic-58.md` — Epic overview and architecture
- `docs/adr-agent-session-management.md` — ADR for agent session patterns
- `sprint/epic-58.yaml` — Story breakdown with status and branches

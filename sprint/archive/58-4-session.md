---
story_id: "58-4"
jira_key: ""
epic: "58"
workflow: "tdd"
---

# Story 58-4: Extract StateUpdateProcessor

## Story Details

- **ID:** 58-4
- **Epic:** 58 (Orchestrator Decomposition)
- **Title:** Extract StateUpdateProcessor — _bg_state_update becomes its own service with game logic
- **Points:** 5
- **Workflow:** tdd
- **Status:** backlog
- **Repository:** sidequest

## Workflow Tracking

**Workflow:** tdd
**Phase:** spec-check
**Phase Started:** 2026-03-24T14:56:35Z

### Phase History

| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-24T14:35:13Z | - | - |

## Story Context

This story continues Epic 58's decomposition of the Orchestrator god object. Previous stories extracted:
- ClaudeAgent (58-1): Standalone subprocess wrapper for Claude calls
- Lazy genre binding (58-2): Genre-agnostic server, resolved at session start
- PromptBuilder (58-3): Context assembly as dedicated service

This story extracts `_bg_state_update()` from orchestrator.py into a standalone StateUpdateProcessor service. The processor handles:
- Game state mutations from agent actions
- State persistence
- Event dispatch for state changes
- Validation and consistency checks

### Acceptance Criteria

1. StateUpdateProcessor class created in sidequest/agents/state_update_processor.py
2. Processor accepts game state, action payload, and produces updated state
3. Unit tests cover state mutation paths (inventory, position, character changes)
4. Orchestrator._bg_state_update delegates to StateUpdateProcessor
5. No regression in game state persistence or multiplayer sync

## Delivery Findings

<!-- delivery-findings-marker -->
### Dev (implementation)
- **Improvement** (non-blocking): Achievement check for newly activated tropes was silently skipped in original `_bg_state_update()`. The `old_statuses.get(id, ts.status)` fallback meant newly activated tropes (not in snapshot) compared equal, so achievements never fired on first activation. Fixed in processor to use `None` default. Affects `sidequest/orchestrator.py` (lines ~1857-1862, now dead code in shim). *Found by Dev during implementation.*

## Design Deviations

### Dev (implementation)
- **File path: `sidequest/state_processor.py` instead of `sidequest/agents/state_update_processor.py`**
  - Spec source: 58-4-session.md, AC-1
  - Spec text: "StateUpdateProcessor class created in sidequest/agents/state_update_processor.py"
  - Implementation: Created at `sidequest/state_processor.py` (top-level package)
  - Rationale: Story context (higher authority) specifies `sidequest/state_processor.py`. TEA's tests import from `sidequest.state_processor`. The `agents/` directory is for game AI agents (narrator, combat, npc, world_state), not extracted services.
  - Severity: minor
  - Forward impact: none — all imports reference the correct path

- **Achievement check fix for newly activated tropes**
  - Spec source: context-story-58-4.md, constraint "No behavioral changes"
  - Spec text: "No behavioral changes — same state updates, same order, same side effects"
  - Implementation: Changed `old_statuses.get(id, ts.status)` to `old_statuses.get(id)` with `None` check, enabling achievements to fire on first trope activation
  - Rationale: Original code had a latent bug — achievements never fired on trope activation. TEA's test (test_achievement_earned_on_trope_activation) expects this to work. The fix is minimal and aligns with intended behavior.
  - Severity: minor
  - Forward impact: none — achievements now correctly fire on trope activation as designed

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/state_processor.py` — **CREATED** — StateUpdateProcessor class with `process_turn()`, `_apply_state_update()`, `_apply_combat_update()`, `_sync_state()`, `_auto_save()`
- `sidequest/orchestrator.py` — Removed ~180 lines from `_bg_state_update()`, replaced with 6-line shim delegating to `self.state_processor.process_turn()`. Added processor creation in `__init__()` and `bind_genre()`.
- `tests/test_state_processor.py` — Fixed test fixture (added missing `category` field to `_make_trope_definition`)
- `tests/test_background_pipeline.py` — Updated to mock `state_processor.process_turn()` instead of removed internal methods
- `tests/test_bg_state_update_context.py` — Updated to set both `orch.sessions` and `orch.state_processor.sessions` when mocking
- `tests/test_world_state_patch_race.py` — Updated processor session reference

**Tests:** 29/29 new tests passing, 8026/8026 total (GREEN)
**Branch:** feat/58-4-extract-state-update-processor (pushed)

**Handoff:** To review phase
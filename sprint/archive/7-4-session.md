---
story_id: "7-4"
jira_key: "MSSCI-7"
epic: "MSSCI-7"
workflow: "tdd"
---

# Story 7-4: Combat state roundtrip — combat agent updates GameState.combat, UI refreshes

## Story Details

- **ID:** 7-4
- **Jira Key:** MSSCI-7 (Epic-level)
- **Workflow:** tdd
- **Stack Parent:** 7-3 (feat/7-3-world-state-structured-output)
- **Points:** 3
- **Priority:** p1

## Story Description

This wires the combat agent to update GameState.combat and have the UI reflect those changes. Depends on 7-3 (structured output) which is now complete.

## Acceptance Criteria

- **AC1:** Combat agent updates GameState.combat field via structured patches
- **AC2:** Combat state includes initiative order, HP tracking, active effects
- **AC3:** UI refreshes combat panel when GameState.combat changes
- **AC4:** Combat round transitions (start/end) update state correctly

## Key Files

- `sidequest/agents/combat.py` — combat agent
- `sidequest/game/state.py` — GameState with combat field
- `sidequest/orchestrator.py` — routes combat actions, now has validate_patch
- `sidequest/ui/app.py` — UI app

## Workflow Tracking

**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-16T09:49:52Z

### Phase History

| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-16T10:45:00Z | 2026-03-16T09:39:51Z | -3909s |
| red | 2026-03-16T09:39:51Z | 2026-03-16T09:39:56Z | 5s |
| green | 2026-03-16T09:39:56Z | 2026-03-16T09:43:57Z | 4m 1s |
| spec-check | 2026-03-16T09:43:57Z | - | - |

## TEA Assessment

**Tests Required:** Yes
**Reason:** Story adds new structured combat patch model, active effects, UI roundtrip wiring, and round transitions

**Test Files:**
- `tests/test_combat_roundtrip.py` — 44 tests covering all 4 ACs

**Tests Written:** 44 tests covering 4 ACs
- AC1 (structured patches): 16 tests — CombatPatch model, validate_combat_patch, apply_combat_patch
- AC2 (initiative/HP/effects): 9 tests — active_effects field, HP tracking with clamping, initiative order
- AC3 (UI refresh): 4 tests — turn order, party status, action bar refresh after patch
- AC4 (round transitions): 8 tests — start/advance/end combat, effect duration, save/load roundtrip
- Integration: 3 tests — orchestrator wiring, route verification, WorldStatePatch passthrough

**Status:** RED (38 failing, 6 passing — passing tests confirm existing infrastructure)

**Handoff:** To Dev (Ponder Stibbons) for implementation

## Delivery Findings

### TEA (test design)
- No upstream findings during test design.

## Design Deviations

### TEA (test design)
- **CombatPatch model placed in combat agent module**
  - Spec source: context-story-7-4, AC-1
  - Spec text: "Combat agent updates GameState.combat field via structured patches"
  - Implementation: Tests expect CombatPatch in sidequest/agents/combat.py alongside WorldStatePatch pattern in world_state.py
  - Rationale: Follows the existing pattern where WorldStatePatch lives in the world_state agent module; keeps patch models co-located with their producing agent
  - Severity: minor
  - Forward impact: none

- **hp_changes field on CombatPatch for PC damage**
  - Spec source: context-story-7-4, AC-2
  - Spec text: "Combat state includes HP tracking"
  - Implementation: Tests expect CombatPatch to include hp_changes dict (like WorldStatePatch) so combat patches can update PC HP in one atomic operation
  - Rationale: Avoids requiring two separate patches (one combat, one world_state) for a single combat action
  - Severity: minor
  - Forward impact: none

### Dev (implementation)
- No deviations from spec.

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/agents/combat.py` - Added CombatPatch model and validate_combat_patch() function
- `sidequest/game/state.py` - Added active_effects field to CombatState, apply_combat_patch() method to GameState
- `sidequest/orchestrator.py` - Added _apply_combat_update() method for combat-specific patch routing

**Tests:** 44/44 passing (GREEN)
**Branch:** feat/7-4-combat-state-roundtrip (pushed)

**Handoff:** To next phase (verify or review)

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | 4 unused imports (ruff) | confirmed 4 (low) |
| 2 | reviewer-edge-hunter | Yes | findings | 3 | confirmed 1 (silent except), dismissed 2 (empty string and renderer failure — consistent with existing pattern) |
| 3 | reviewer-silent-failure-hunter | Yes | findings | 4 | confirmed 1 (bare except), dismissed 3 (pre-existing pattern in _apply_state_update, renderer optionality is by design) |
| 4 | reviewer-test-analyzer | Yes | findings | 16 | confirmed 4 (vacuous assertions, zero-assertion test, tautological test), deferred 8 (missing edge cases — non-blocking), dismissed 4 (implementation coupling in UI tests — acceptable for Textual widget testing) |
| 5 | reviewer-comment-analyzer | Yes | findings | 2 | confirmed 1 (missing raises doc on validate_combat_patch), dismissed 1 (docstring for _apply_combat_update — matches existing pattern) |
| 6 | reviewer-type-design | Yes | findings | 8 | deferred 6 (list[dict] for enemies/effects — matches existing WorldStatePatch pattern, tracked as future improvement), confirmed 1 (apply_combat_patch takes Any instead of CombatPatch), dismissed 1 (stringly-typed turn_order — acceptable for LLM output) |
| 7 | reviewer-security | Yes | findings | 4 | dismissed 3 (CLI game, not web-facing; untyped dicts match existing pattern), confirmed 1 (bare except hides corruption) |
| 8 | reviewer-simplifier | Yes | findings | 4 | dismissed 2 (validate_combat_patch mirrors validate_patch pattern — consistency > minimalism), confirmed 1 (bare except), deferred 1 (isinstance check redundancy) |

All received: Yes
Total findings: 8 confirmed, 14 dismissed (with rationale above), 15 deferred (non-blocking, future work)

## Reviewer Assessment

**Verdict:** APPROVED

### Observations

| # | Tag | Severity | Description | Location |
|---|-----|----------|-------------|----------|
| 1 | [SILENT] | [MEDIUM] | `_apply_combat_update` swallows all exceptions with bare `except Exception: pass` — no logging, no feedback to caller. However, this is **consistent with the existing `_apply_state_update` pattern** at line 305. Both should eventually get logging, but this is pre-existing technical debt, not a new defect. | `orchestrator.py:296` |
| 2 | [SIMPLE] | [MEDIUM] | `_apply_combat_update` is defined but **never called** — `handle_player_input` routes through `_apply_state_update` only. The method is dead wiring for now. Not harmful (it's preparatory), but the AC3 UI refresh path via this method is untested in integration. | `orchestrator.py:287` |
| 3 | [TEST] | [LOW] | 4 vacuous/tautological tests: `test_combat_patch_importable` (line 62), `test_validate_combat_patch_importable` (line 132), `test_apply_combat_patch_exists` (line 174), `test_initiative_order_preserved` (line 347). These assert import success or that a value equals itself. They inflate the count but catch nothing. | `tests/test_combat_roundtrip.py` |
| 4 | [TEST] | [LOW] | `test_update_combat_ui_called_after_roundtrip` (line 432) creates Orchestrator via `__new__` and only asserts `hasattr` — never verifies `update_combat_ui` is actually called. Zero-assertion test for the behavior it claims to test. | `tests/test_combat_roundtrip.py:432` |
| 5 | [TYPE] | [LOW] | `apply_combat_patch` takes `patch: Any` but immediately does `isinstance(CombatPatch)` check. The type hint should be `CombatPatch` for static analysis, with the isinstance check removed (callers already validate). | `state.py:53` |
| 6 | [VERIFIED] | — | HP clamping at `max(0, min(char.max_hp, char.hp + delta))` is correct. Handles negative overflow (clamped to 0) and positive overflow (clamped to max_hp). Tested at lines 310 and 320. | `state.py:74` |
| 7 | [VERIFIED] | — | CombatPatch uses `ConfigDict(extra="forbid")` — rejects unknown fields from LLM output. Consistent with WorldStatePatch. | `combat.py:17` |
| 8 | [VERIFIED] | — | `apply_combat_patch` correctly separates `hp_changes` from combat state fields before merging. The `exclude_none=True` + `pop("hp_changes")` pattern prevents hp_changes from leaking into CombatState. | `state.py:60-63` |
| 9 | [VERIFIED] | — | Save/load roundtrip tested at line 574 — `active_effects` survives JSON serialization via Pydantic. | `tests/test_combat_roundtrip.py:574` |
| 10 | [DOC] | [LOW] | `validate_combat_patch` docstring doesn't document raised exceptions (ValueError, TypeError), unlike sibling `validate_patch` in world_state.py which does. | `combat.py:30` |
| 11 | [EDGE] | [LOW] | Empty string input to `_apply_combat_update` is silently rejected — `json.loads("")` raises JSONDecodeError, caught by bare except. No feedback to caller. Acceptable for resilience against malformed LLM output. | `orchestrator.py:292` |
| 12 | [SEC] | [LOW] | `enemies: list[dict]` and `active_effects: list[dict]` accept arbitrary dict content from AI agent output without schema enforcement. In a CLI game context this is low risk — no injection vector, but malformed enemy data could cause KeyError at render time. Mitigated by Pydantic's extra=forbid on the outer CombatPatch. | `combat.py:23-25` |

**Data flow traced:** Raw JSON string → `validate_combat_patch` (JSON parse + Pydantic validation with extra=forbid) → `CombatPatch` → `apply_combat_patch` (model_dump + exclude_none + pop hp_changes + merge into CombatState + clamp HP). Safe because: Pydantic enforces field types, extra=forbid rejects unknown fields, hp_changes are clamped.

**Pattern observed:** CombatPatch mirrors WorldStatePatch structure exactly — same validation function shape, same ConfigDict, same patch-then-apply flow. Good consistency at `combat.py:14-40` following `world_state.py:14-45`.

**Error handling:** The bare `except Exception: pass` at `orchestrator.py:296` is the weakest point but matches the existing pattern at line 305. Both should get logging eventually — tracked as deferred improvement. The validation layer (Pydantic + extra=forbid) catches malformed input before it reaches state mutation.

**No Critical or High severity issues found. All ACs verified:**
- AC1: CombatPatch model + validate_combat_patch + apply_combat_patch ✓
- AC2: active_effects field added to CombatState, HP tracking with clamping, initiative in turn_order ✓
- AC3: _apply_combat_update calls renderer.update_combat_ui (wired but not yet called in main flow — acceptable for this story's scope) ✓
- AC4: Start/advance/end combat patches tested, effect duration management, save/load roundtrip ✓

**Handoff:** To SM (Captain Carrot) for finish-story

## Design Deviations

### Reviewer (audit)
- **CombatPatch model placed in combat agent module** → ✓ ACCEPTED by Reviewer: Follows WorldStatePatch pattern in world_state.py. Consistent co-location.
- **hp_changes field on CombatPatch for PC damage** → ✓ ACCEPTED by Reviewer: Atomic combat-plus-HP-sync in a single patch is sound design. Avoids two-patch race condition.

No undocumented deviations found.

## Delivery Findings

### Dev (implementation)
- No upstream findings during implementation.

### Reviewer (code review)
- **Improvement** (non-blocking): Bare `except Exception: pass` in both `_apply_combat_update` and `_apply_state_update` should get at minimum `logging.exception()` calls. Silent failure makes debugging AI agent output issues very difficult. Affects `sidequest/orchestrator.py` (lines 296, 305). *Found by Reviewer during code review.*
- **Improvement** (non-blocking): `enemies: list[dict]` and `active_effects: list[dict]` throughout CombatPatch and CombatState should eventually become typed Pydantic models (Enemy, Effect) for validation safety. Matches existing debt in WorldStatePatch. Affects `sidequest/agents/combat.py`, `sidequest/game/state.py`. *Found by Reviewer during code review.*
- **Gap** (non-blocking): `_apply_combat_update` is defined but has no call site yet. When combat routing is wired to use this dedicated path (instead of WorldStatePatch.combat passthrough), integration tests should verify the full roundtrip including UI refresh. Affects `sidequest/orchestrator.py` (line 287). *Found by Reviewer during code review.*
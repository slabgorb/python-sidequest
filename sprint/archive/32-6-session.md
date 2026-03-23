---
story_id: "32-6"
jira_key: null
epic: "32"
workflow: "tdd"
---
# Story 32-6: Type combat and narrative collections — replace list[dict] with Pydantic models

## Story Details
- **ID:** 32-6
- **Title:** Type combat and narrative collections — replace list[dict] with Pydantic models
- **Jira Key:** None (personal project)
- **Workflow:** tdd
- **Epic:** 32 (Sprint 2611 Retro Follow-ups)
- **Points:** 3
- **Priority:** p2
- **Type:** refactor
- **Stack Parent:** none

## Story Context

This is a refactoring task to improve type safety in the combat system. Currently, combat actions and narrative descriptions are stored as untyped lists of dictionaries (`list[dict]`), making the codebase harder to navigate and more error-prone.

**Scope:**
- Replace `list[dict]` with proper Pydantic models for:
  - Combat enemies (name, hp, max_hp) → `Enemy` model
  - Active effects (name, duration, source) → `ActiveEffect` model
  - Narrative log entries (description, encounter_tags) → `NarrativeEntry` model
- Update CombatState, GameState, CombatPatch to use typed lists
- Ensure backward compatibility with session save/load (raw dicts coerce to models)
- Pure backend — no TUI or Discord wiring

**New modules:**
- `sidequest/game/combat_models.py` — Enemy, ActiveEffect
- `sidequest/game/narrative_models.py` — NarrativeEntry
- `sidequest/game/persistence.py` — TypedNarrativeLog (extends existing NarrativeLog)

**Modified modules:**
- `sidequest/game/state.py` — CombatState.enemies, .active_effects, GameState.narrative_log
- `sidequest/agents/combat.py` — CombatPatch.enemies, .active_effects
- `sidequest/testing/factories.py` — make_combat_state()

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-23T06:07:28Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-23T05:46:40Z | 2026-03-23T05:48:12Z | 1m 32s |
| red | 2026-03-23T05:48:12Z | 2026-03-23T05:51:48Z | 3m 36s |
| green | 2026-03-23T05:51:48Z | 2026-03-23T05:55:55Z | 4m 7s |
| spec-check | 2026-03-23T05:55:55Z | 2026-03-23T05:56:44Z | 49s |
| verify | 2026-03-23T05:56:44Z | 2026-03-23T06:04:26Z | 7m 42s |
| review | 2026-03-23T06:04:26Z | 2026-03-23T06:06:36Z | 2m 10s |
| spec-reconcile | 2026-03-23T06:06:36Z | 2026-03-23T06:07:28Z | 52s |
| finish | 2026-03-23T06:07:28Z | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

- No upstream findings during test design.

### Dev (implementation)
- **Improvement** (non-blocking): Several other modules still use `list[dict]` for narrative entries (`encounter_tag.py`, `world_builder.py`, `session.py`). These can be migrated incrementally. Affects `sidequest/game/encounter_tag.py` (function signatures still accept `list[dict]`). *Found by Dev during implementation.*

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### TEA (test design)
- No deviations from spec.

### Dev (implementation)
- No deviations from spec.

### Architect (reconcile)
- No additional deviations found. TEA and Dev deviation logs are accurate. Reviewer's two LOW findings (silent field drop, encounter_tag.py still untyped) are correctly categorized as non-blocking incremental migration items, not spec deviations. The `timestamp` field added during verify was a backward-compat bugfix, not a deviation.

## Sm Assessment

**Setup Complete:** Yes
**Session file:** .session/32-6-session.md
**Branch:** feat/32-6-type-combat-narrative-collections
**Workflow:** tdd (phased)

**Notes:** Pure backend refactor — no TUI or Discord wiring. These are typed Pydantic models for combat/narrative collections only. Also cancelled 32-19 (embed vs content) as Discord has been ripped out.

**Handoff:** To Igor (TEA) for RED phase.

## Tea Assessment

**RED State Confirmed:** Yes
**Tests:** 37 total, 0 passing, 37 failing (all ModuleNotFoundError — expected)
**Test File:** `tests/test_typed_combat_narrative.py`
**Branch:** feat/32-6-type-combat-narrative-collections (pushed)

**Test Coverage by AC:**
- AC1: Enemy model — 7 tests (validation, serialization, backward compat)
- AC2: ActiveEffect model — 5 tests (validation, optional fields, backward compat)
- AC3: NarrativeEntry model — 8 tests (validation, encounter_tags, speaker, serialization)
- AC4: CombatState typed lists — 5 tests (Enemy/ActiveEffect coercion, serialization)
- AC5: GameState.narrative_log typed — 4 tests (coercion, serialization, patch append)
- AC6: NarrativeLog persistence — 2 tests (JSONL write, typed load)
- AC7: Backward compatibility — 3 tests (raw dict loading from saved games)
- AC8: CombatPatch typed — 3 tests (enemy/effect coercion via validate_combat_patch)

**Rule Coverage:** Pydantic validation (empty strings, negative values, hp > max_hp), serialization round-trip, backward compat with raw dicts.

**Handoff:** To Ponder Stibbons (Dev) for GREEN phase.

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/game/combat_models.py` — NEW: Enemy, ActiveEffect Pydantic models with validation
- `sidequest/game/narrative_models.py` — NEW: NarrativeEntry Pydantic model
- `sidequest/game/persistence.py` — Added TypedNarrativeLog subclass
- `sidequest/game/state.py` — CombatState and GameState use typed lists, apply_patch coerces entries
- `sidequest/agents/combat.py` — CombatPatch uses typed Enemy/ActiveEffect lists
- `sidequest/testing/factories.py` — make_combat_state uses Enemy objects

**Tests:** 37/37 passing (GREEN) in 0.04s
**Branch:** feat/32-6-type-combat-narrative-collections (pushed)

**Handoff:** To Granny Weatherwax (Reviewer) for review phase.

## Architect Assessment (spec-check)

**Spec Alignment:** Aligned
**Mismatches Found:** None

All 3 scope items implemented as specified. 6 files changed match the story context's module lists exactly. Backward compatibility verified via AC7 tests. No TUI/Discord wiring (confirmed). Deviation logs clean for both TEA and Dev.

Dev's delivery finding about remaining `list[dict]` in encounter_tag.py, world_builder.py, and session.py is accurate and non-blocking — those modules accept untyped dicts as function parameters but the core state models are now typed, which is this story's scope.

**Decision:** Proceed to review.

## Tea Assessment (verify)

**Verify Complete:** Yes

### Simplify Report

**Files Analyzed:** 7 (6 source + 1 test)

| Check | Status | Notes |
|-------|--------|-------|
| Lint | CLEAN | 9 pre-existing ruff errors in state.py (TropeDefinition forward refs), none introduced |
| Tests | FIXED | 6 downstream tests used dict subscript on NarrativeEntry — updated to attribute access |
| Source | FIXED | `world_state.py` used `.get()` on narrative entries — updated to attribute access |
| Model | FIXED | Added missing `timestamp` field to NarrativeEntry (existing data includes it) |

**Applied:** 4 fixes (3 test files, 1 source file, 1 model field addition)
**Regressions:** None — 139 related tests passing
**Pre-existing failures:** 1 (`test_empty_response_raises` — error message mismatch, unrelated)

**Overall:** simplify: applied 4 fixes

**Handoff:** To Granny Weatherwax (Reviewer) for review phase.

## Reviewer Assessment

**Verdict:** APPROVED

| Severity | Issue | Location | Note |
|----------|-------|----------|------|
| [LOW] | `NarrativeEntry` silently drops unknown fields on round-trip | `narrative_models.py` | Pydantic default behavior. Could add `model_config = ConfigDict(extra="allow")` if forward-compat needed. Not blocking — known fields cover current usage. |
| [LOW] | `encounter_tag.py` utility functions still typed as `list[dict]` | `encounter_tag.py:50-90` | Functions not called from production code. Dev noted this in Delivery Findings. Incremental migration. |

**Data flow traced:** Raw dicts from JSONL/JSON → Pydantic `model_validate()` coercion → typed `NarrativeEntry`/`Enemy`/`ActiveEffect` → `model_dump()` for serialization. Coercion is automatic via Pydantic field types. Round-trip preserves known fields. Unknown fields dropped (standard Pydantic behavior).

**Pattern observed:** Clean type narrowing — models added alongside existing infrastructure, no breaking changes to persistence layer. `NarrativeLog` (untyped) and `TypedNarrativeLog` (typed) coexist. `session_handler.py` and `session.py` still use untyped `NarrativeLog` — correct, since they operate on raw JSONL data.

**AC Verification:**
- AC1 (Enemy model): PASS — validated name, hp, max_hp, optional ac/level
- AC2 (ActiveEffect model): PASS — validated name, duration, source, optional target
- AC3 (NarrativeEntry model): PASS — description, encounter_tags, speaker, entry_type, timestamp
- AC4 (CombatState typed): PASS — coerces raw dicts to Enemy/ActiveEffect
- AC5 (GameState.narrative_log typed): PASS — coerces raw dicts to NarrativeEntry
- AC6 (Persistence round-trip): PASS — JSONL write/read with TypedNarrativeLog
- AC7 (Backward compat): PASS — raw dict loading from saved games verified
- AC8 (CombatPatch typed): PASS — coerces enemy/effect dicts in patches

**Tests:** 37 story tests + 102 related tests passing (139 total, 0.11s)

**Handoff:** To Captain Carrot (SM) for finish.
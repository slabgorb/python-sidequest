---
story_id: "7-7"
jira_key: "MSSCI-7-7"
epic: "MSSCI-7"
workflow: "tdd"
---
# Story 7-7: Narrative character evolution — agents update relationships, emotional state, goals

## Story Details
- **ID:** 7-7
- **Jira Key:** MSSCI-7-7
- **Workflow:** tdd
- **Stack Parent:** 7-5 (NPC registry wiring)

## Workflow Tracking
**Workflow:** tdd
**Phase:** spec-check
**Phase Started:** 2026-03-16T11:45:48Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-16 | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### TEA (test design)
- **Improvement** (non-blocking): `GameState.apply_patch()` has no validation for the `character_updates` key structure. Dev should consider validating patch shape (e.g., reject unknown sub-keys like `relationships_typo`) to prevent silent failures. Affects `sidequest/game/state.py` (add patch schema validation). *Found by TEA during test design.*

### Dev (implementation)
- No upstream findings during implementation.

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### TEA (test design)
- No deviations from spec.

### Dev (implementation)
- No deviations from spec.

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/game/state.py` - Extended `apply_patch()` with `character_updates` handling for relationships (add/update/remove), emotional_state, situation, and goals (add/remove/replace)

**Tests:** 24/24 passing (GREEN), 2308/2308 full suite (no regressions)
**Branch:** feat/7-7-character-evolution (pushed)

**Handoff:** To next phase (verify or review)

## TEA Assessment

**Tests Required:** Yes
**Reason:** All 4 ACs require new patch logic in GameState.apply_patch()

**Test Files:**
- `tests/test_character_evolution.py` - 24 tests across 5 test classes

**Tests Written:** 24 tests covering 4 ACs
- AC1 (relationships): 6 tests — add, add multiple, update, remove, nonexistent character, nonexistent relationship
- AC2 (emotional state): 4 tests — set, change, clear, situation + emotion combo
- AC3 (goals): 5 tests — add, remove, replace, nonexistent goal, duplicate prevention
- AC4 (persistence): 5 tests — relationships, emotions, goals, full round-trip, patched-then-saved
- Edge cases: 4 tests — multi-character patches, combined operations, empty updates, backward compat

**Status:** RED (14 failing, 10 passing — ready for Dev)

**Implementation notes for Dev:**
- All tests use `GameState.apply_patch()` with a new `character_updates` key
- Patch structure: `{"character_updates": {"CharName": {operations...}}}`
- Operations: `relationships_add`, `relationships_update`, `relationships_remove`, `emotional_state`, `situation`, `goals_add`, `goals_remove`, `goals_replace`
- Dev needs to extend `apply_patch()` in `sidequest/game/state.py` to handle `character_updates`

**Handoff:** To Dev (Ponder Stibbons) for implementation
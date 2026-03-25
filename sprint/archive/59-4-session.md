---
story_id: "59-4"
jira_key: null
epic: "59"
workflow: "tdd"
---
# Story 59-4: Chase modes — foot/mounted/vehicular

## Story Details
- **ID:** 59-4
- **Epic:** 59 (Cinematic Chase Engine)
- **Title:** Chase modes — foot/mounted/vehicular
- **Points:** 3
- **Workflow:** tdd
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** tdd
**Phase:** review
**Phase Started:** 2026-03-25T01:49:08Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-25T01:34:36Z | 2026-03-25T01:35:16Z | 40s |
| red | 2026-03-25T01:35:16Z | 2026-03-25T01:39:59Z | 4m 43s |
| green | 2026-03-25T01:39:59Z | - | - |

## Story Context

### Background
This story implements the chase modes system that allows narrative and mechanical differentiation between foot chases, mounted (creature) chases, and vehicular chases. This is a foundational system for the Cinematic Chase Engine (Epic 59).

Prior work:
- Story 59-1: Chase beat engine (narrative sequence with decision points) — DONE
- Story 59-2: Chase cinematography (narrator rendering modes) — DONE
- Story 59-3: Multi-actor beats (crew actions within narrative flow) — DONE

### Acceptance Criteria
1. Chase mode types are defined (foot, mounted, vehicular) with distinct mechanical properties
2. Chase beats respond to the current mode with appropriate narrative and mechanical adjustments
3. Mode transitions are supported (dismount to foot, mount creature, board vehicle, etc.)
4. Narrator cinematography adapts based on chase mode
5. All tests green, no debug code, correct branch

### Dependencies
- Story 59-1 (Chase beat engine): already complete
- Story 59-2 (Chase cinematography): already complete
- Story 59-3 (Multi-actor beats): already complete

## Delivery Findings

No upstream findings at setup.

## Sm Assessment

**Setup Complete:** Yes
**Session File:** .session/59-4-session.md
**Branch:** feat/59-4-chase-modes
**Workflow:** tdd (phased)
**Handoff:** To TEA (Igor) for RED phase

## TEA Assessment

**Tests Required:** Yes
**Reason:** Core gameplay mechanic with distinct mode configurations, transitions, and narrator cues

**Test Files:**
- `tests/game/test_chase_modes.py` - 45 tests across 9 classes

**Tests Written:** 45 tests covering 4 ACs
- AC-1 (Mode types + mechanical properties): TestChaseMode (2), TestModeConfig (12)
- AC-2 (Chase beats respond to mode): TestChaseStateModeField (4)
- AC-3 (Mode transitions): TestModeTransitions (12)
- AC-4 (Narrator cinematography adapts): TestModeNarratorCue (6), TestModeInChaseContext (3)
- Integration: TestModeAwareChaseIntegration (4)
- Edge cases: TestEdgeCases (4)

**Status:** RED (failing — ModuleNotFoundError, implementation module does not exist)
**Commit:** 1414d23

**Handoff:** To Dev for implementation

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/game/chase.py` - Added ChaseMode enum, mode field on ChaseState and ChasePatch
- `sidequest/game/chase_modes.py` - New module: ModeConfig, ModeTransition, mode_config_for(), valid_transitions(), apply_mode_transition(), mode_narrator_cue()
- `sidequest/game/chase_cinematography.py` - Wired mode name and narrator cue into format_chase_context()

**Tests:** 48/48 passing (GREEN) — 45 specified + 3 TestModeInChaseContext
**Regression:** 566/566 game tests passing
**Branch:** feat/59-4-chase-modes (pushed)

**Handoff:** To next phase

## Reviewer Assessment

**Verdict:** REJECTED
**Tests:** 48/48 GREEN
**Lint:** 1 issue (F401 unused import — non-blocking)

| Severity | Issue | Location | Fix Required |
|----------|-------|----------|--------------|
| [HIGH] | `apply_mode_transition` silently accepts unlisted transitions — when `transition` is None (to_mode not in valid_transitions), falls through to `cost = 1` instead of raising ValueError. The `_TRANSITIONS` table is advisory, not enforced. | `chase_modes.py:128-130` | Add `if transition is None: raise ValueError(f"No valid transition from {state.mode.value} to {to_mode.value}")` before the cost assignment. Add test for rejected unlisted transition. |
| [MEDIUM] | `valid_transitions` returns actual mutable list from `_TRANSITIONS` dict — caller `.append()` corrupts global state | `chase_modes.py:114` | Return `list(_TRANSITIONS.get(mode, []))` |
| [LOW] | F401 unused `ChaseMode` import in chase_cinematography.py | `chase_cinematography.py:14` | Remove unused import |
| [LOW] | Redundant narrator data: `ModeConfig.narrator_flavor` and `_MODE_CUES` dict say the same thing | `chase_modes.py:47,139` | Non-blocking — consolidate later |
| [LOW] | Gold-plated signature-inspection tests | `test_chase_modes.py:433-448` | Harmless, no action required |

**Data flow traced:** LLM JSON → validate_chase_patch() → ChasePatch(mode=ChaseMode.VEHICULAR) — Pydantic validates enum membership ✓. At apply time, orchestrator calls apply_mode_transition() which SHOULD enforce valid_transitions but DOESN'T — the `else 1` fallback silently accepts any transition.

**Pattern observed:** ModeConfig frozen dataclass follows ChaseRenderingMode pattern (`chase_cinematography.py:22`). Separate module follows chase_crew.py pattern. __all__ defined. All consistent with prior stories.

**Error handling:** Same-mode transition → ValueError ✓ (`chase_modes.py:124`). Unlisted transition → SILENT FALLBACK ✗ (`chase_modes.py:130`). This is the blocking issue — the function intends to validate (it queries valid_transitions) but doesn't enforce the result.

**Subagent results:**

| Subagent | Status | Findings | Confirmed |
|----------|--------|----------|-----------|
| Preflight | GREEN | 48/48 pass, 1 lint issue | 1/1 |
| Edge Hunter | 7 findings | silent fallback, mutable list, separation overflow | 3/7 (4 dismissed: orchestrator responsibility or maintenance hazard) |
| Silent Failure | 4 findings | silent fallback, mutable list, opaque KeyError | 2/4 (2 dismissed: loud errors, not silent) |
| Simplifier | 5 findings | redundant narrator data, gold-plated tests | 2/5 (3 dismissed: valid patterns) |

**Design deviation audit:**
- TEA: Separate chase_modes.py module — **ACCEPTED.** Follows chase_crew.py pattern.
- TEA: ModeConfig as frozen dataclass — **ACCEPTED.** Follows ChaseRenderingMode pattern.
- TEA: ChaseState.mode field — **ACCEPTED.** Fundamental state, not derived.
- TEA: ChasePatch.mode field — **ACCEPTED.** Standard patch mechanism.
- TEA: Narrator cue in format_chase_context — **ACCEPTED.** Right integration point.

**Lang-review checklist:** 12/13 pass. Check #11 (input validation at boundaries) FAILS — apply_mode_transition accepts unlisted transitions silently.

**Devil's advocate:** "All 6 transitions are currently listed, so the else branch is unreachable." True today, but the code structure is a trap. The function queries valid_transitions, stores the result, then ignores a None match. The intent is clearly to validate — the same-mode guard proves this. The else-1 fallback contradicts that intent and will become a real bug the moment a 4th mode is added or a transition is removed. Fix is 2 lines.

**Handoff:** Back to Dev — fix the HIGH (silent fallback) and MEDIUM (mutable list return), then return for re-review.

### Re-review R1 (rework)

**Verdict:** APPROVED
**Tests:** 49/49 GREEN (48 original + 1 new test for unlisted transition rejection)
**Lint:** Clean (0 issues)

**Fixes verified:**
1. [HIGH] Silent fallback → ValueError: `chase_modes.py:131-134` — `if transition is None: raise ValueError(...)`. ✓ FIXED
2. [MEDIUM] Mutable list → defensive copy: `chase_modes.py:119` — `return list(...)`. ✓ FIXED
3. [LOW] F401 unused import: `chase_cinematography.py:14` — `ChaseMode` removed. ✓ FIXED
4. New test `test_unlisted_transition_raises` added and passing. ✓

**Lang-review check #13 (fix-introduced regressions):** PASS. Fixes are surgical — no new code paths, no broadened catches, no type changes. The ValueError follows the same pattern as the same-mode guard on line 124.

**Remaining non-blocking items (not required for merge):**
- Redundant narrator data (ModeConfig.narrator_flavor vs _MODE_CUES) — consolidate in future story
- Gold-plated signature-inspection tests — harmless

**Handoff:** To SM for finish-story

## Design Deviations

### TEA (test design)
- **Separate `chase_modes.py` module:** Tests import from `sidequest.game.chase_modes`, not from `chase.py`. Chase modes are an overlay system with their own config objects and transition logic — keeping them in a separate module follows the same pattern as `chase_crew.py` (59-3). Reason: avoids bloating chase.py with mode-specific config dicts and transition tables.
- **ModeConfig as frozen dataclass:** Tests assert `@dataclass(frozen=True)` immutability for ModeConfig, following the ChaseRenderingMode pattern from chase_cinematography.py. Reason: mode configs are static reference data, not mutable state.
- **ChaseState.mode field added:** Tests expect ChaseState to gain a `mode: ChaseMode` field defaulting to `ChaseMode.FOOT`. This is a cross-module change to chase.py. Reason: the mode is fundamental chase state, not derived data.
- **ChasePatch.mode field added:** Tests expect ChasePatch to accept `mode: ChaseMode | None = None`. Reason: agent needs to signal mode transitions via the existing patch mechanism.
- **Narrator cue integration via format_chase_context:** Tests expect `format_chase_context()` in chase_cinematography.py to include mode-specific narrator cues. This is a cross-module integration point. Reason: cinematography already renders chase context blocks — mode flavor belongs there.
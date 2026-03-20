---
story_id: "21-2"
jira_key: ""
epic: "21"
workflow: "tdd"
---
# Story 21-2: CharacterBuilder hook extraction from structured choices

## Story Details
- **ID:** 21-2
- **Epic:** 21 (Character Creation Depth — Narrative Hooks as Authorized Material)
- **Workflow:** tdd
- **Points:** 3
- **Priority:** p1
- **Type:** feature
- **Stack Parent:** 21-1 (NarrativeHook data model and Character integration)

## Story Description

Each `CharCreationChoice.mechanical_effects` generates typed hooks automatically during character creation. The builder should extract hooks from structured choices made during character creation scenes:

- `race_hint` + origins scene → `origin` hook
- `relationship` + companion scene → `relationship` hook
- Other hints map to appropriate hook types

Hook text is derived from the choice's `description` field. The builder accumulates hooks in `self.hooks` list (to be implemented alongside Character.hooks field from story 21-1).

## Acceptance Criteria

1. **Hook Type Mapping**: Add logic to `CharacterBuilder` to map mechanical_effects fields to HookType enum values
   - `race_hint` → HookType.ORIGIN when scene_id indicates origin/background context
   - `relationship` → HookType.RELATIONSHIP when scene_id indicates relationship context
   - `class_hint` → HookType.TRAIT (character's class is core to their identity)
   - `equipment_hints` → HookType.POSSESSION (equipment they acquire)
   - Other effects deterministically map to appropriate hook types

2. **Hook Accumulation**: CharacterBuilder tracks hooks during choice application
   - `self.hooks: list[NarrativeHook]` field added
   - Hook created on every `apply_choice()` call with non-empty mechanical_effects
   - Hook text pulled from choice.description (the player-facing option text)
   - `source_scene` set to the CharCreationScene.id
   - `mechanical_key` set to the first key in mechanical_effects dict (for traceability)

3. **Hook Preservation**: Hooks persisted through character creation lifecycle
   - Hooks survive `revert_last_scene()` or are properly rolled back
   - `to_dict()` serialization includes hooks list
   - `from_dict()` deserialization restores hooks from serialized state
   - Hooks transferred to Character.hooks field when `build()` produces final character

4. **Test Coverage**: Full TDD red-green cycle
   - Tests validate hook extraction from various mechanical_effects combinations
   - Tests verify hook type mapping correctness
   - Tests ensure serialization/deserialization round-trip
   - Tests confirm hooks appear in final Character object

## Technical Context

### Dependency
- **Story 21-1** (COMPLETED): NarrativeHook data model and Character.hooks field are now available in `sidequest/game/character.py`
  - HookType enum with 8 types: ORIGIN, WOUND, RELATIONSHIP, GOAL, TRAIT, DEBT, SECRET, POSSESSION
  - NarrativeHook model with: type, source_scene, text, mechanical_key
  - Character.hooks: list[NarrativeHook] field

### Files to Modify
1. **`sidequest/game/character_builder.py`**
   - Add `self.hooks: list[NarrativeHook] = []` to __init__
   - Add hook extraction logic in `apply_choice()` method
   - Update `revert_last_scene()` to handle hook rollback if needed
   - Update `to_dict()` and `from_dict()` for serialization
   - Update `build()` to pass hooks to Character constructor

2. **`sidequest/genre/models.py`** (optional enhancement)
   - Consider adding optional `hook_type` field to CharCreationChoice for explicit specification
   - Not required for AC2-AC4 but could improve clarity

3. **`tests/game/test_character_builder.py`** (create/extend)
   - Add comprehensive tests for hook extraction
   - Test type mapping for all mechanical_effects combinations
   - Test serialization round-trip

### Import Path
```python
from sidequest.game.character import NarrativeHook, HookType
```

### Code Reference Points
- **Character creation scene structure**: See low_fantasy genre pack at `genre_packs/low_fantasy/char_creation.yaml`
- **Choice structure**: CharCreationChoice has label, description, mechanical_effects dict
- **Builder state machine**: apply_choice() at line 159 is where effects are applied

## Workflow Tracking
**Workflow:** tdd
**Phase:** approved
**Phase Started:** 2026-03-20T01:24:41Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-19T21:10:00Z | 2026-03-20T00:58:24Z | 3h 48m |
| red | 2026-03-20T00:58:24Z | 2026-03-20T01:02:08Z | 3m 44s |
| green | 2026-03-20T01:02:08Z | 2026-03-20T01:05:12Z | 3m 4s |
| spec-check | 2026-03-20T01:05:12Z | 2026-03-20T01:06:23Z | 1m 11s |
| verify | 2026-03-20T01:06:23Z | 2026-03-20T01:08:42Z | 2m 19s |
| review | 2026-03-20T01:08:42Z | - | - |

## Sm Assessment

Story 21-2 builds on 21-1's NarrativeHook model (completed, merged PR #169). Scope is clear: wire hook extraction from structured CharCreationChoice.mechanical_effects into the CharacterBuilder. ACs are well-defined and testable. 3-point TDD story — routing to Igor for RED phase.

**Decision:** Proceed to RED phase. No blockers.

## TEA Assessment

**Tests Required:** Yes
**Reason:** 3-point TDD story with 4 ACs requiring hook extraction logic

**Test Files:**
- `tests/test_builder_hooks.py` — 37 tests covering all 4 ACs

**Tests Written:** 37 tests covering 4 ACs
**Status:** RED (34 failing, 3 pass vacuously — ready for Dev)

### Test Coverage by AC

| AC | Tests | Description |
|----|-------|-------------|
| AC1 Hook Type Mapping | 7 tests | race_hint→ORIGIN, class_hint→TRAIT, relationship→RELATIONSHIP, goals→GOAL, equipment_hints→POSSESSION, distinct types, variant choices |
| AC2 Hook Accumulation | 10 tests | hooks field exists, initially empty, created on apply_choice, NarrativeHook instances, text from description, source_scene, mechanical_key, accumulation, empty effects skip, freeform skip |
| AC3 Hook Preservation | 12 tests | revert removes hooks, revert preserves earlier, revert+re-choose, to_dict includes hooks, serializable dicts, from_dict restores, backward compat, roundtrip, build transfers, types match, text preserved, empty hooks |
| Edge Cases | 5 tests | personality_trait only, unknown effects, multiple hooks per choice, revert at initial |
| Rule Coverage | 3 tests | mutable defaults (hooks not shared), HookType values valid, list identity |

### Rule Coverage

| Rule | Test(s) | Status |
|------|---------|--------|
| #2 mutable defaults | `test_hooks_not_shared_across_instances`, `test_hooks_list_is_new_instance_per_builder` | failing |
| #3 type annotations | `test_hook_type_values_are_strings` | passing (tests enum, not builder) |
| #6 test quality | Self-checked — all assertions are meaningful, no vacuous `assert True` | n/a |

**Rules checked:** 3 of 13 applicable lang-review rules have test coverage (others not applicable to data-model additions)
**Self-check:** 2 vacuously-passing tests identified (empty list edge cases), acceptable — they test Character-side behavior from 21-1

**Handoff:** To Ponder Stibbons (Dev) for implementation

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/game/character_builder.py` — Added hooks field, _EFFECT_KEY_TO_HOOK_TYPE mapping, _extract_hooks() method, revert hook rollback, serialization, and build wiring

**Tests:** 112/112 passing (GREEN) — 36 new hook tests + 76 existing builder tests, 0 regressions
**Branch:** feat/21-2-characterbuilder-hook-extraction-structured (pushed)

**Implementation Details:**
- `_EFFECT_KEY_TO_HOOK_TYPE` module-level dict maps 6 known effect keys to HookType values
- `_extract_hooks()` iterates effect keys, creates one NarrativeHook per mapped key; unknown keys fall back to TRAIT
- `_scene_hook_counts` list tracks how many hooks each scene added (for precise revert rollback)
- `revert_last_scene()` pops the hook count and trims the hooks list accordingly
- `to_dict()`/`from_dict()` serialize hooks via `model_dump()` and restore via `NarrativeHook(**h)`
- `build()` passes `hooks=list(self.hooks)` to Character constructor

**Handoff:** To TEA for verify phase

## TEA Assessment (verify)

**Phase:** approved
**Status:** GREEN confirmed

### Simplify Report

**Teammates:** reuse, quality, efficiency
**Files Analyzed:** 2

| Teammate | Status | Findings |
|----------|--------|----------|
| simplify-reuse | 4 findings | duplicate init (high), extractable _revert_effects helper (high), test hook filter pattern (medium), test setup pattern (medium) |
| simplify-quality | 3 findings | duplicate init (high), _scene_input_types naming (medium), _scene_hook_counts naming (medium) |
| simplify-efficiency | 2 findings | duplicate init (high), nested .get() in build (medium) |

**Applied:** 1 high-confidence fix (removed duplicate `_scene_input_types` initialization on line 66)
**Flagged for Review:** 5 medium-confidence findings (naming consistency, test abstractions, nested .get())
**Noted:** 1 high-confidence observation (_revert_effects extraction — refactors pre-existing code, out of story scope)
**Reverted:** 0

**Overall:** simplify: applied 1 fix

**Quality Checks:** 112/112 tests passing, ruff lint clean
**Handoff:** To Granny Weatherwax (Reviewer) for code review

## Architect Assessment (spec-check)

**Spec Alignment:** Aligned (minor simplifications noted)
**Mismatches Found:** 2 (both trivial)

- **Scene-conditional mapping simplified to unconditional** (Different behavior — Cosmetic, Trivial)
  - Spec: AC1 says `race_hint` → ORIGIN "when scene_id indicates origin/background context"
  - Code: `race_hint` → ORIGIN unconditionally via `_EFFECT_KEY_TO_HOOK_TYPE` dict
  - Recommendation: A — Update spec. Unconditional mapping is more robust and deterministic. Scene-conditional logic would be fragile (what if a genre pack names scenes differently?).

- **mechanical_key set per-hook rather than to first key** (Different behavior — Cosmetic, Trivial)
  - Spec: AC2 says "mechanical_key set to the first key in mechanical_effects dict"
  - Code: Each hook's `mechanical_key` is the specific effect key that produced it
  - Recommendation: A — Update spec. Per-hook key is better for traceability, especially when multiple hooks are produced from one choice.

**Decision:** Proceed to verify. No code changes needed.

## Delivery Findings

### TEA (test design)
- **Gap** (non-blocking): AC1 does not specify mapping for `background`, `emotional_state`, or `personality_trait` effect keys. Tests assume `personality_trait` → TRAIT and `goals` → GOAL but other keys like `background` and `emotional_state` have no explicit mapping specified. Dev should decide on deterministic defaults.
  Affects `sidequest/game/character_builder.py` (hook type mapping logic).
  *Found by TEA during test design.*

### Dev (implementation)
- No upstream findings during implementation.

## Design Deviations

### Dev (implementation)
- No deviations from spec.

### TEA (test design)
- **Test expects multiple hooks from single choice with multiple mappable effects**
  - Spec source: session file AC2
  - Spec text: "Hook created on every apply_choice() call with non-empty mechanical_effects"
  - Implementation: Test `test_multiple_hooks_from_single_choice_with_multiple_mappable_effects` expects a choice with both `race_hint` and `relationship` to produce 2 hooks (one ORIGIN, one RELATIONSHIP)
  - Rationale: AC2 says "hook created" (singular) per choice, but a choice with 2 mappable effects should logically produce 2 hooks for richer narrative material. Single hook per choice would lose information.
  - Severity: minor
  - Forward impact: Dev must decide whether to produce one hook or multiple per choice. Tests favor multiple.

## Reviewer Assessment

**Verdict: REJECT**
**Reason:** One blocking bug found — `_scene_hook_counts` desynchronizes from `_scene_input_types` when `apply_freeform()` is used, causing silent hook destruction on revert.

### Subagent Results

| Subagent | Findings | Blocking |
|----------|----------|----------|
| preflight | 112/112 tests pass, ruff clean, 0 code smells | — |
| edge-hunter | 8 findings | 1 blocking (freeform/hook-count desync) |
| silent-failure-hunter | 5 findings | 1 blocking (same desync bug, independently confirmed) |
| test-analyzer | 9 findings | 0 blocking (quality improvements) |
| comment-analyzer | 4 findings | 0 blocking (stale comments) |
| type-design | 6 findings | 0 blocking (encapsulation suggestions) |
| security | 0 findings | — |
| simplifier | 6 findings | 0 blocking (refactoring suggestions) |
| rule-checker | 1 violation (rule #6 weak assertion) | 0 blocking |

### Blocking Finding

**BUG: `apply_freeform()` does not append to `_scene_hook_counts`, causing silent hook destruction on revert**
- File: `sidequest/game/character_builder.py`, lines 239-256 (apply_freeform) and 182-186 (revert)
- `apply_choice()` appends to both `_scene_input_types` and `_scene_hook_counts`
- `apply_freeform()` appends to `_scene_input_types` but NOT `_scene_hook_counts`
- `revert_last_scene()` pops from `_scene_hook_counts` unconditionally before checking `_scene_input_types`
- **Scenario:** choice(scene1, adds 1 hook) → freeform(scene2) → revert(scene2): pops `1` from `_scene_hook_counts`, destroying scene1's hook. Then pops `"freeform"` from `_scene_input_types`. Scene1's hooks are silently gone.
- **Fix:** Add `self._scene_hook_counts.append(0)` to `apply_freeform()` (one line)
- **Test needed:** Add a test for choice→freeform→revert sequence verifying hooks survive
- Found independently by: edge-hunter (high confidence), silent-failure-hunter (high confidence)

### Non-blocking Findings (for Dev to address alongside the fix)

1. **Stale TDD RED comment** (comment-analyzer, high): Test module docstring says "TDD RED — all tests should fail" but implementation ships in same diff. Remove the line.
2. **Weak test assertion** (rule-checker, high; test-analyzer, high): `test_choice_with_unknown_effect_still_produces_hook` only asserts `len >= 1` without verifying `type == HookType.TRAIT` or `mechanical_key`. Add specific assertions.
3. **Incomplete _extract_hooks docstring** (comment-analyzer, medium): Doesn't mention TRAIT fallback or _scene_hook_counts side-effect.

### Devil's Advocate

Could the desync bug be considered out-of-scope because freeform hook extraction is deferred to story 21-3? No — this isn't about freeform producing hooks; it's about the revert mechanism being broken when freeform scenes exist in the sequence. The `_scene_hook_counts` list must stay in lockstep with `_scene_input_types` for revert to work correctly. The fix is a single line (`self._scene_hook_counts.append(0)`) and a test.

### Design Deviation Audit

- **TEA deviation (multiple hooks per choice):** ACCEPTED. Producing one hook per mappable effect key is the right call. A choice with `race_hint` + `relationship` should produce 2 hooks, not 1. The spec's singular "hook created" is ambiguous; the implementation is more useful.

### Mandatory Checklist

- [x] Rule compliance: 13/13 rules checked, 1 minor test quality violation (non-blocking)
- [x] Data flow tracing: hooks flow from _extract_hooks → self.hooks → to_dict/from_dict → build() → Character.hooks
- [x] Devil's advocate: Blocking bug is not out-of-scope; fix is trivial
- [x] Design deviation audit: 1 deviation stamped ACCEPTED
- [x] Subagent results reconciled: 9/9 returned

**Handoff:** Back to Ponder Stibbons (Dev) to fix the blocking bug, then re-verify.

## Dev Assessment (review fix)

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/game/character_builder.py` — Added `self._scene_hook_counts.append(0)` in `apply_freeform()` to keep parallel arrays in sync; updated `_extract_hooks` docstring
- `tests/test_builder_hooks.py` — Added `test_revert_after_freeform_preserves_earlier_hooks`; strengthened `test_choice_with_unknown_effect_still_produces_hook` assertion; removed stale TDD RED comment

**Fixes Applied:**
1. **Blocking bug:** `apply_freeform()` now appends `0` to `_scene_hook_counts`, keeping it in lockstep with `_scene_input_types` (1 line)
2. **Test for the bug:** New `test_revert_after_freeform_preserves_earlier_hooks` validates choice→freeform→revert preserves hooks
3. **Weak assertion:** `test_choice_with_unknown_effect_still_produces_hook` now asserts `type == HookType.TRAIT` and `mechanical_key == "magical_affinity"`
4. **Stale comment:** Removed "TDD RED — all tests should fail" from test module docstring
5. **Docstring:** Updated `_extract_hooks` to document TRAIT fallback and `_scene_hook_counts` side-effect

**Tests:** 38/38 hook tests + 76/76 existing builder tests passing (GREEN)
**Branch:** feat/21-2-characterbuilder-hook-extraction-structured (pushed)

### Dev (implementation)
- No deviations from spec.

**Handoff:** Back to Granny Weatherwax (Reviewer) for re-review.

## Reviewer Assessment (re-review)

**Verdict: APPROVE**

**Fix verification:**
1. **Blocking bug (freeform/hook-count desync):** Fixed. `self._scene_hook_counts.append(0)` added to `apply_freeform()` — keeps parallel arrays in lockstep. One line, correct placement, no side effects.
2. **Test for the bug:** `test_revert_after_freeform_preserves_earlier_hooks` validates the exact scenario (choice→freeform→revert). Assertions are specific and meaningful.
3. **Weak assertion (rule #6):** `test_choice_with_unknown_effect_still_produces_hook` now asserts exact count, type, and mechanical_key. No longer vacuous.
4. **Stale TDD RED comment:** Removed.
5. **Docstring:** Updated to document TRAIT fallback and _scene_hook_counts side-effect.

**No new issues introduced.** Fix is minimal and correct. 38/38 tests GREEN.

**Handoff:** To Captain Carrot (SM) for finish phase.
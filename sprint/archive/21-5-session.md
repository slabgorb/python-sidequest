---
story_id: "21-5"
jira_key: "none"
epic: "none"
workflow: "tdd"
---
# Story 21-5: Genre pack scene schema — hook_type and hook_prompt fields

## Story Details
- **ID:** 21-5
- **Jira Key:** none
- **Workflow:** tdd
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-20T04:06:18Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-20T03:54:04Z | 2026-03-20T03:56:46Z | 2m 42s |
| red | 2026-03-20T03:56:46Z | 2026-03-20T04:00:22Z | 3m 36s |
| green | 2026-03-20T04:00:22Z | 2026-03-20T04:02:15Z | 1m 53s |

## Test Results (GREEN)

**Status:** GREEN - All 32 tests passing
**Command:** `python3 -m pytest tests/test_scene_hook_schema.py -v --tb=short`
**Duration:** 0.06s
**Passed:** 32
**Failed:** 0
**Skipped:** 0

### Test Summary by Category

**TestHookTypeField (13 tests)** - All PASSED
- Default None value
- All HookType enum values (origin, wound, relationship, goal, trait, debt, secret, possession)
- Specific valid values (origin, relationship, goal)

**TestHookTypeValidation (5 tests)** - All PASSED
- Invalid hook_type rejected
- Empty string rejected
- Numeric values rejected
- Misspellings rejected (case-sensitive)
- Uppercase variants rejected

**TestHookPromptField (5 tests)** - All PASSED
- Default None value
- String values accepted
- Works without hook_type
- Empty strings allowed
- Multiline text allowed

**TestExistingYAMLBackwardCompat (3 tests)** - All PASSED
- Fixture pack loads without hook fields
- Scene without hook fields is valid
- low_fantasy pack validates

**TestHookFieldsCombined (4 tests)** - All PASSED
- Full scene with both hook fields
- model_dump includes hook fields
- model_dump shows None when absent
- Round-trip preserves hook fields

**TestRuleEnforcement (2 tests)** - All PASSED
- hook_type enum values match NarrativeHook
- CharCreationScene has type annotations
- No mutable default on hook_prompt

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### Dev (implementation)
- No upstream findings during implementation.

### Reviewer (code review)
- No upstream findings during code review.

## Sm Assessment

Story 21-5 extends the genre pack scene schema with `hook_type` and `hook_prompt` fields so that character creation scenes can declare what kind of narrative hook they produce. Stories 21-1 through 21-4 established the NarrativeHook data model, extraction from structured/freeform choices, and narrator prompt injection. This story adds the genre-pack-side schema so scene authors can specify hook intent.

**Acceptance Criteria:**
- GenrePack scene model includes `hook_type` field (enum or string matching NarrativeHook categories)
- GenrePack scene model includes `hook_prompt` field (optional string for hook extraction guidance)
- Existing genre pack YAML validates with new optional fields
- Pydantic validation rejects invalid hook_type values

**Routing:** TEA (Igor) for RED phase — write failing tests first.

## TEA Assessment

**Tests Required:** Yes
**Reason:** New schema fields with validation logic

**Test Files:**
- `tests/test_scene_hook_schema.py` - hook_type validation + hook_prompt field tests

**Tests Written:** 32 tests covering 4 ACs
**Status:** RED (11 failing — ready for Dev)

### Failure Summary

| AC | Failing Tests | Root Cause |
|----|--------------|------------|
| AC4 (validation) | 5 | `hook_type` is `str \| None`, no enum validation |
| AC2 (hook_prompt) | 4 | `hook_prompt` field missing from `CharCreationScene` |
| AC3 (backward compat) | 2 | Can't assert `hook_prompt is None` when field absent |

### Rule Coverage

| Rule | Test(s) | Status |
|------|---------|--------|
| #2 mutable defaults | `test_no_mutable_default_on_hook_prompt` | failing |
| #3 type annotations | `test_char_creation_scene_has_type_annotations` | failing |
| #6 test quality | Self-check: all tests have meaningful assertions | passing |

**Rules checked:** 3 of 13 applicable (others not relevant to this schema-only change)
**Self-check:** 0 vacuous tests found

**Handoff:** To Dev for implementation

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/genre/models.py` - Added `hook_prompt: str | None = None` field and `_validate_hook_type` model_validator to `CharCreationScene`

**Tests:** 32/32 passing (GREEN)
**Branch:** feat/21-5-genre-pack-hook-type-schema (pushed)

**Handoff:** To review phase

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### TEA (test design)
- No deviations from spec.

### DEV (implementation)
- No deviations from spec.

### Reviewer (audit)
- No undocumented deviations found. TEA and Dev both reported no deviations — confirmed accurate.

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | none | N/A |
| 2 | reviewer-edge-hunter | Yes | disabled | none | N/A — disabled in config |
| 3 | reviewer-silent-failure-hunter | Yes | disabled | none | N/A — disabled in config |
| 4 | reviewer-test-analyzer | Yes | disabled | none | N/A — disabled in config |
| 5 | reviewer-comment-analyzer | Yes | disabled | none | N/A — disabled in config |
| 6 | reviewer-type-design | Yes | disabled | none | N/A — disabled in config |
| 7 | reviewer-security | Yes | disabled | none | N/A — disabled in config |
| 8 | reviewer-simplifier | Yes | disabled | none | N/A — disabled in config |
| 9 | reviewer-rule-checker | Yes | disabled | none | N/A — disabled in config |

**All received:** Yes (1 returned clean, 8 disabled in config)
**Total findings:** 0 confirmed, 0 dismissed, 0 deferred

## Rule Compliance

Python lang-review checklist (13 checks) applied to changed files:

| # | Rule | Scope | Verdict |
|---|------|-------|---------|
| 1 | Silent exception swallowing | `_validate_hook_type` raises ValueError, no swallowing | PASS |
| 2 | Mutable default arguments | `hook_prompt: str \| None = None` — immutable. `hook_type: str \| None = None` — immutable | PASS |
| 3 | Type annotations at boundaries | `hook_type: str \| None`, `hook_prompt: str \| None`, `_validate_hook_type(self) -> CharCreationScene` — all annotated | PASS |
| 4 | Logging coverage | No error paths requiring logging; Pydantic propagates ValidationError naturally | PASS |
| 5 | Path handling | No path operations in diff | N/A |
| 6 | Test quality | 32 tests, all with specific value assertions, no vacuous `assert True`. Parametrized tests cover distinct enum values | PASS |
| 7 | Resource leaks | No resources opened | N/A |
| 8 | Unsafe deserialization | No deserialization of untrusted input | N/A |
| 9 | Async/await | No async code | N/A |
| 10 | Import hygiene | Lazy import at models.py:209 avoids circular dep (models→character would cycle via character_builder→models). Good pattern | PASS |
| 11 | Input validation at boundaries | Genre pack YAML is developer-authored, not user input. Validator protects against typos | PASS |
| 12 | Dependency hygiene | No new dependencies | N/A |
| 13 | Fix-introduced regressions | No fix commits | N/A |

### Devil's Advocate

What if this code is broken? Let me try to break it.

**Circular import bomb:** The lazy import at `models.py:209` does `from sidequest.game.character import HookType` inside the validator method. What if someone restructures imports and this creates a circular import at runtime? The lazy import pattern specifically defends against this — it only fires when `hook_type is not None`, meaning backward-compatible scenes with no hook_type never trigger the import. And by the time a scene has a hook_type, the character module must be functional for the app to work at all. The test suite proves this works: `test_hook_type_accepts_all_valid_enum_values` exercises the import path 8 times.

**Enum drift:** What if `HookType` gains a new value but someone's YAML still uses old values? The validator dynamically reads `{ht.value for ht in HookType}` on every call — it auto-picks up new values. No hardcoded set to drift. And existing values don't get removed (breaking enum contract). The `test_hook_type_enum_values_match_narrative_hook` test would catch any removal.

**hook_prompt without hook_type — orphaned guidance:** A scene could set `hook_prompt="Extract the trauma"` but `hook_type=None`. The `character_builder.py:260` only creates a `NarrativeHook` when `scene.hook_type is not None`, so this `hook_prompt` would be ignored. Is that a bug? No — `test_hook_prompt_without_hook_type` explicitly validates this as "guidance-only" mode. Future wiring stories may consume it. But I note this as a potential confusion point for genre pack authors — low severity, not blocking.

**Massive hook_prompt string:** Genre pack YAML is developer-authored, not user-facing. No length validation needed. If a developer writes a 10KB prompt, that's their problem and Pydantic won't stop them — but neither should it. This is schema, not a boundary.

**extra="allow" bypass:** Could `ConfigDict(extra="allow")` let someone define a field called `hook_type` via extra that bypasses the validator? No. Pydantic resolves declared fields first — `hook_type` is declared, so it goes through the model_validator. Extra fields are stored separately.

**Empty string validation gap:** Empty string `""` for hook_type is rejected by the validator (not in HookType values). Empty string for hook_prompt is explicitly allowed per test. Consistent behavior — hook_type is constrained, hook_prompt is free-form.

I found nothing my review missed. The devil's advocate uncovers no new findings.

## Reviewer Assessment

**Verdict:** APPROVED

**Data flow traced:** Genre pack YAML → `GenrePackLoader.load()` → Pydantic `CharCreationScene` construction → `_validate_hook_type` fires if `hook_type is not None` → validated string stored → `character_builder.py:263` safely calls `HookType(scene.hook_type)` knowing the value is valid. Safe because the validator gates invalid values at schema load time, before any game logic runs.

**Pattern observed:** [VERIFIED] Lazy import to avoid circular dependency — `models.py:209` imports `HookType` inside method body rather than at module level. This is correct because `character_builder.py` imports from `genre.models`, creating a potential cycle. The `from __future__ import annotations` at models.py:1 handles type annotation forward refs.

**Error handling:** [VERIFIED] `_validate_hook_type` raises `ValueError` with descriptive message including the invalid value and sorted valid set — models.py:213-214. Pydantic catches this and wraps it in `ValidationError`, which propagates to the caller. No silent failures.

**Observations:**

1. [VERIFIED] Both fields annotated with `str | None = None` — models.py:203-204. Immutable defaults, compliant with rules #2 and #3. Checked: `hook_type` field (line 203), `hook_prompt` field (line 204). Both are `str | None`, both default to `None`.

2. [VERIFIED] Backward compatibility — existing genre packs validate because both fields default to `None`. Tests confirm: `test_fixture_pack_loads_without_hook_fields`, `test_scene_without_hook_fields_valid`, `test_low_fantasy_pack_validates` all pass.

3. [VERIFIED] Validator return type `-> CharCreationScene` correct for `model_validator(mode="after")` — models.py:207. Returns `self` at line 215.

4. [VERIFIED] 32 tests cover all 4 ACs with specific assertions. No vacuous tests found. Parametrized tests (`@pytest.mark.parametrize("hook_value", [ht.value for ht in HookType])`) cover all 8 enum values distinctly. Rule enforcement tests check sync between model and enum.

5. [LOW] `hook_prompt` without `hook_type` is silently accepted but currently unused by `character_builder.py:260` (which gates on `hook_type is not None`). Intentional per test design — not a defect, but genre pack authors should be aware. [EDGE] [DOC]

6. [VERIFIED] `model_dump()` round-trip preserves both fields — confirmed by `test_scene_round_trip_preserves_hook_fields`. [TEST]

7. [VERIFIED] No security concerns — this is internal schema validation of developer-authored YAML, not a user input boundary. No injection vectors. [SEC]

8. [VERIFIED] No unnecessary complexity — 12 lines of implementation for a focused schema change. [SIMPLE] [TYPE] [SILENT] [RULE]

**Handoff:** To Captain Carrot for finish-story
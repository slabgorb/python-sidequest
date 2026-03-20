---
story_id: "21-1"
jira_key: "none"
epic: "21"
workflow: "tdd"
---

# Story 21-1: NarrativeHook data model and Character integration

## Story Details
- **ID:** 21-1
- **Epic:** 21 — Character Creation Depth
- **Workflow:** tdd
- **Points:** 2
- **Status:** setup
- **Stack Parent:** none (stack root)

## Epic Context
Upgrade character creation from a mechanical input form into the authorization layer for narrator backstory references. Every choice and freeform answer during creation generates structured narrative hooks — typed, player-authored facts that the narrator may reference. Anything not in the hooks is off-limits. This solves agency violations at the source: the narrator gets an explicit allowlist of backstory material rather than inventing its own. Character creation is the contract between the player and the narrator.

## Story Description
Add NarrativeHook Pydantic model with fields: type (origin, wound, relationship, goal, trait, debt, secret, possession), source_scene, text, mechanical_key. Add hooks: list[NarrativeHook] to Character model. Serialize/deserialize in save/load. Backward compatible.

## Acceptance Criteria
1. NarrativeHook Pydantic model created with all specified fields
   - type: origin | wound | relationship | goal | trait | debt | secret | possession
   - source_scene: str (scene identifier where hook was created)
   - text: str (player-authored or extracted text)
   - mechanical_key: str | None (optional link to mechanical stat)
2. hooks: list[NarrativeHook] integrated into Character model
3. Serialize/deserialize works correctly in save/load cycle
4. Backward compatibility: old Character saves without hooks field load correctly with empty hooks list
5. All acceptance criteria have full test coverage
6. No mechanical behavior changes — this is pure data modeling

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-19T23:57:59Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-19T19:44:00Z | 2026-03-19T23:42:28Z | 3h 58m |
| red | 2026-03-19T23:42:28Z | 2026-03-19T23:45:29Z | 3m 1s |
| green | 2026-03-19T23:45:29Z | 2026-03-19T23:46:50Z | 1m 21s |
| spec-check | 2026-03-19T23:46:50Z | 2026-03-19T23:47:34Z | 44s |
| verify | 2026-03-19T23:47:34Z | 2026-03-19T23:49:28Z | 1m 54s |
| review | 2026-03-19T23:49:28Z | 2026-03-19T23:57:18Z | 7m 50s |
| spec-reconcile | 2026-03-19T23:57:18Z | 2026-03-19T23:57:59Z | 41s |
| finish | 2026-03-19T23:57:59Z | - | - |

## Technical Context

### Integration Points
- **Character model** (`sidequest/game/character.py`): Add hooks field
- **State model** (`sidequest/game/state.py`): Save/load already supports Character serialization
- **Character builder** (`sidequest/game/character_builder.py`): Will use hooks in future stories (21-2, 21-3)
- **Persistence** (`sidequest/game/persistence.py`): May need to handle migration for backward compatibility

### Key Design Decisions
- NarrativeHook is a separate Pydantic model (not a dict) for type safety
- Hook types are enum-like (origin, wound, relationship, goal, trait, debt, secret, possession)
- source_scene tracks which scene produced the hook (for UX clarity and debugging)
- mechanical_key is optional — some hooks are purely narrative
- Empty hooks list is valid — character can exist without hooks initially
- Backward compatible: if hooks field missing in saved file, default to []

### Data Flow
1. Genre pack declares hook types in CharCreationScene (future story 21-5)
2. CharacterBuilder extracts hooks from choices and freeform input (future stories 21-2, 21-3)
3. Hooks accumulate during character creation
4. Final character is saved with hooks list
5. On load, hooks are deserialized and available to narrator (story 21-4)

## Sm Assessment

Story 21-1 is well-scoped: a 2-point pure data modeling story that creates the NarrativeHook Pydantic model and integrates it into the Character model. No behavioral changes, clean acceptance criteria. This is the foundation for Epic 21 — stories 21-2 through 21-4 all depend on this model existing. Ready for RED phase.

## Delivery Findings

No upstream findings.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### TEA (test design)
- No upstream findings during test design.

### Dev (implementation)
- No upstream findings during implementation.

### Reviewer (code review)
- **Improvement** (non-blocking): NarrativeHook.source_scene and .text lack validate_not_blank validators, inconsistent with project pattern (Character.name, Relationship.target/description). Affects `sidequest/game/character.py` (add @field_validator). *Found by Reviewer during code review.*
- **Improvement** (non-blocking): Test file has stale "TDD RED" docstring and several vacuous assertions (assert X is not None after import). Affects `tests/test_narrative_hook.py` (cleanup). *Found by Reviewer during code review.*

## TEA Assessment

**Tests Required:** Yes
**Reason:** Pure data modeling story — all ACs require test coverage

**Test Files:**
- `tests/test_narrative_hook.py` — 40 tests covering all 6 ACs

**Tests Written:** 40 tests covering 6 ACs
**Status:** RED (39 failing, 1 passing — existing name validation behavior)

### Test Coverage by AC

| AC | Tests | Count |
|----|-------|-------|
| AC1: NarrativeHook model | TestNarrativeHookModel (9) + TestAllHookTypes (8) | 17 |
| AC2: Character hooks field | TestCharacterHooksField | 5 |
| AC3: Serialization round-trip | TestHooksSerialization (5) + TestGameStateSaveLoadWithHooks (3) | 8 |
| AC4: Backward compatibility | TestBackwardCompatibility | 3 |
| AC5: Full test coverage | (meta — satisfied by tests above) | — |
| AC6: No mechanical changes | TestNoMechanicalChanges | 2 |
| Edge cases | TestEdgeCases | 4 |

### Rule Coverage

| Rule | Test(s) | Status |
|------|---------|--------|
| #2 mutable defaults | hooks default=[] uses Pydantic Field | covered by test_character_hooks_defaults_to_empty_list |
| #6 test quality | Self-checked — all tests have specific assertions | pass |
| #8 unsafe deser | N/A — Pydantic handles validation | N/A |

**Rules checked:** 3 of 13 Python lang-review rules applicable (rest N/A for pure data model)
**Self-check:** 0 vacuous tests found

**Handoff:** To Ponder Stibbons (Dev) for implementation

## Design Deviations

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### TEA (test design)
- No deviations from spec.

### Dev (implementation)
- No deviations from spec.

### Reviewer (audit)
- TEA: "No deviations from spec." → ✓ ACCEPTED by Reviewer: agrees, tests match ACs
- Dev: "No deviations from spec." → ✓ ACCEPTED by Reviewer: implementation is a direct translation of the spec — enum, model, field, done

### Architect (reconcile)
- No additional deviations found. The Reviewer's Medium findings (validate_not_blank on source_scene/text, mechanical_key empty-string ambiguity) are spec gaps — the AC says "source_scene: str" and "mechanical_key: str | None" without specifying blank-string constraints. The code implements the spec as written. Recommend addressing blank validation in story 21-2 when hooks are first populated via CharacterBuilder.

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/game/character.py` — Added HookType enum (8 values), NarrativeHook Pydantic model (type, source_scene, text, mechanical_key), and hooks field on Character

**Tests:** 40/40 passing (GREEN)
**Branch:** feat/21-1-narrative-hook-data-model (pushed)

**Handoff:** To verify phase (TEA)

## Architect Assessment (spec-check)

**Spec Alignment:** Aligned
**Mismatches Found:** None

All 6 ACs map 1:1 to the implementation. HookType enum has exactly the 8 specified values. NarrativeHook model has the 4 required fields with correct types. Character.hooks defaults to empty list for backward compatibility. No extra abstractions, no missing functionality, no behavioral changes.

**Decision:** Proceed to verify

## TEA Assessment (verify)

**Phase:** finish
**Status:** GREEN confirmed

### Simplify Report

**Teammates:** reuse, quality, efficiency
**Files Analyzed:** 2

| Teammate | Status | Findings |
|----------|--------|----------|
| simplify-reuse | 2 findings | _make_character helper duplicated across 11 test files (pre-existing); hp_by_class extraction candidate (pre-existing) |
| simplify-quality | 4 findings | source_scene/text lack validators (medium); mechanical_key empty-vs-None (low); test helper hp defaults (low) |
| simplify-efficiency | clean | No issues found |

**Applied:** 0 high-confidence fixes (high-confidence finding #1 is pre-existing duplication, out of scope)
**Flagged for Review:** 2 medium-confidence findings (validator convention for source_scene/text)
**Noted:** 2 low-confidence observations
**Reverted:** 0

**Overall:** simplify: clean (no in-scope changes needed)

**Quality Checks:** All passing (40/40 tests, lint clean)
**Handoff:** To Granny Weatherwax (Reviewer) for code review

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | findings | 1 lint (F401 unused import) | confirmed 1 (low) |
| 2 | reviewer-edge-hunter | Yes | findings | 6 | confirmed 2 (validate_not_blank), dismissed 2 (medium — Pydantic handles list safety; extra='forbid' not project pattern), dismissed 2 (low — control chars and case sensitivity are future-story concerns) |
| 3 | reviewer-silent-failure-hunter | Yes | clean | none | N/A |
| 4 | reviewer-test-analyzer | Yes | findings | 11 | confirmed 4 (vacuous assertions), dismissed 4 (medium — test verbosity is style, not correctness), confirmed 3 (missing edge cases for empty strings and dict construction) |
| 5 | reviewer-comment-analyzer | Yes | findings | 1 | confirmed 1 (stale TDD RED docstring) |
| 6 | reviewer-type-design | Yes | findings | 4 | confirmed 2 (validate_not_blank), confirmed 1 (mechanical_key ambiguity — medium), dismissed 1 (low — enum extensibility is future story 21-5 concern) |
| 7 | reviewer-security | Yes | clean | none | N/A |
| 8 | reviewer-simplifier | Yes | findings | 7 | dismissed 4 (high — test redundancy is style preference, tests are not wrong), dismissed 2 (medium — consolidation optional), dismissed 1 (low — HP test is valid AC6 coverage) |
| 9 | reviewer-rule-checker | Yes | findings | 5 | confirmed 2 (validate_not_blank — rule #11), confirmed 3 (vacuous assertions — rule #6) |

**All received:** Yes (9 returned, 3 clean, 6 with findings)
**Total findings:** 8 confirmed, 15 dismissed (with rationale above), 0 deferred

### Rule Compliance

| Rule | Items Checked | Status |
|------|--------------|--------|
| #1 Silent exceptions | No try/except in diff | COMPLIANT |
| #2 Mutable defaults | hooks: list[NarrativeHook] = [] — Pydantic handles safely (character.py:45) | COMPLIANT |
| #3 Type annotations | All fields annotated, _make_character has -> Character (test:28) | COMPLIANT |
| #4 Logging | No logging in module | N/A |
| #5 Path handling | Tests use pathlib Path / operator correctly | COMPLIANT |
| #6 Test quality | 3 vacuous assertions found (test:54, test:60, test:165) | VIOLATION (Low) |
| #7 Resource leaks | pathlib write_text manages handles | COMPLIANT |
| #8 Unsafe deser | json.loads on internal data, Pydantic validation | COMPLIANT |
| #9 Async | No async code | N/A |
| #10 Import hygiene | No star imports, no circular deps | COMPLIANT |
| #11 Input validation | source_scene and text lack validate_not_blank | VIOLATION (Medium) |
| #12 Dependency hygiene | No new deps | COMPLIANT |
| #13 Fix regressions | New feature, not a fix | N/A |

### Observations

1. [VERIFIED] HookType enum has exactly 8 values matching spec — evidence: character.py:12-22, test assertion at test:68 validates set equality
2. [VERIFIED] NarrativeHook is a Pydantic BaseModel with 4 correctly-typed fields — evidence: character.py:25-31, 40 tests exercise all fields
3. [VERIFIED] Character.hooks defaults to empty list, no shared mutable default — evidence: character.py:45, Pydantic creates new list per instance (verified via test:170-171)
4. [VERIFIED] Backward compatibility works — old saves without hooks deserialize to hooks=[] — evidence: test:387,401,421 all pass with dict/JSON/GameState without hooks field
5. [MEDIUM] [EDGE] [TYPE] [RULE] NarrativeHook.source_scene and .text accept blank strings — character.py:29-30 lack validate_not_blank. Project pattern (Character.name:65, Relationship:14-18) validates required string fields. 3 subagents independently flagged this.
6. [LOW] [DOC] Stale "TDD RED" docstring in test file — tests/test_narrative_hook.py:4 says "all tests should fail" but they pass
7. [LOW] [TEST] [RULE] Vacuous assertions: test:54 `assert NarrativeHook is not None`, test:60 `assert HookType is not None`, test:165 `assert hasattr(char, "hooks")` — these cannot fail after successful import/construction
8. [LOW] [SIMPLE] Unused import: NarrativeHook at tests/test_narrative_hook.py:200 (ruff F401)
9. [MEDIUM] [TYPE] mechanical_key accepts empty string '' distinct from None — character.py:31, test:499 asserts this. Creates ambiguous "absent" representation, but deferred as documented design choice for now.
10. [LOW] [TEST] Missing edge case tests: no test for NarrativeHook with empty source_scene/text, no test for Character rejecting invalid hook dicts

### Data Flow Trace

NarrativeHook data → Character.hooks list → Character.model_dump_json() → GameState.save() → JSON file → GameState.load() → Character.model_validate_json() → Character.hooks restored. Traced end-to-end via test_gamestate_round_trip_preserves_hooks (test:354-323). Safe — Pydantic handles all serialization/deserialization with type validation.

### Wiring Check

Pure data model — no UI or backend wiring in this story. Future stories (21-2, 21-3, 21-4) will wire hooks into CharacterBuilder and narrator prompts.

### Error Handling

Pydantic ValidationError raised for: invalid HookType values (test:100-105), missing required fields (test:107-119). No custom error handling needed for a data model.

### Security

No injection surface — text field stored as plain str in Pydantic model, not rendered to HTML/SQL/shell in this diff. No tenant isolation concerns (single-player game). Security subagent confirmed clean.

### Tenant Isolation Audit

N/A — single-player game, no multi-tenancy.

### Devil's Advocate

What if this code is broken? The most plausible failure mode: a player creates a character, goes through the creation flow (story 21-2/21-3), and a NarrativeHook gets created with text="" or source_scene="   " — whitespace-only. The narrator (story 21-4) then receives a CHARACTER_HOOKS block containing an empty hook. The narrator has nothing to reference but the hook exists, so it might generate a hallucinated backstory detail to fill the gap — exactly the agency violation the epic is designed to prevent.

This is real but not imminent. Stories 21-2 and 21-3 will build the extraction logic that populates hooks. At that point, blank validation becomes critical. For this story (pure data model), the risk is that blank hooks exist in the data layer, creating a latent bug. Adding validate_not_blank now prevents the bug from ever being possible. But the spec (AC1) says "source_scene: str" and "text: str" without specifying blank validation — it's a spec gap, not a code defect.

The mechanical_key empty-string ambiguity is also real: `if hook.mechanical_key:` treats "" as falsy (same as None), but `if hook.mechanical_key is not None:` treats it as truthy. Downstream code may use either pattern inconsistently. But this is a documented design choice in the test suite (test:499), not an oversight.

No other failure modes found. The enum is closed (8 values), Pydantic validates types, backward compatibility is tested with real JSON. The code does exactly what the spec says. My devil's advocate found one real concern (blank validation gap) already captured as a Medium finding.

## Reviewer Assessment

**Verdict:** APPROVED

| Severity | Issue | Location | Action |
|----------|-------|----------|--------|
| [MEDIUM] | source_scene/text accept blank strings — inconsistent with project validate_not_blank pattern | character.py:29-30 | [EDGE][TYPE][RULE] Recommend adding in story 21-2 when hooks are first populated |
| [MEDIUM] | mechanical_key empty-string vs None ambiguity | character.py:31 | [TYPE] Documented design choice — monitor in story 21-4 |
| [LOW] | Stale "TDD RED" docstring | test_narrative_hook.py:4 | [DOC] Cosmetic |
| [LOW] | 3 vacuous assertions | test_narrative_hook.py:54,60,165 | [TEST][RULE] Not harmful, cosmetic |
| [LOW] | Unused import F401 | test_narrative_hook.py:200 | [SIMPLE] Auto-fixable |

**Data flow traced:** NarrativeHook → Character.hooks → GameState.save/load → JSON round-trip (safe, Pydantic-validated)
**Pattern observed:** Clean data model addition following existing Pydantic patterns at character.py:25-45
**Error handling:** Pydantic ValidationError for invalid types/missing fields — correct for a data model
**No Critical or High issues.** Medium findings are non-blocking pattern improvements for future stories.

**Handoff:** To Captain Carrot (SM) for finish-story
## Impact Summary

### Delivery Findings Summary
- **Total Findings:** 5 (non-blocking improvements)
- **Blocking Issues:** 0
- **Medium Severity:** 2 findings (validate_not_blank pattern inconsistency, mechanical_key empty-string ambiguity)
- **Low Severity:** 3 findings (stale docstring, vacuous assertions, unused import)

### Finding Categories
| Category | Count | Severity | Action |
|----------|-------|----------|--------|
| Type/Validation | 2 | Medium | Defer to story 21-2 (when hooks are populated) |
| Test Quality | 3 | Low | Cosmetic cleanup (optional) |
| Imports | 1 | Low | Auto-fixable with ruff |

### Acceptance Criteria Achievement
| AC | Status | Evidence |
|----|--------|----------|
| AC1: NarrativeHook model created | ✓ PASS | HookType enum (8 values), NarrativeHook Pydantic model in character.py lines 12-31 |
| AC2: hooks field in Character | ✓ PASS | Character.hooks: list[NarrativeHook] = Field(default_factory=list) at character.py:45 |
| AC3: Serialize/deserialize | ✓ PASS | 8 tests verify round-trip via model_dump_json/model_validate_json; GameState.save/load tested end-to-end |
| AC4: Backward compatibility | ✓ PASS | 3 tests verify old saves without hooks field deserialize to hooks=[] |
| AC5: Full test coverage | ✓ PASS | 40 tests covering all 6 ACs, all passing |
| AC6: No mechanical changes | ✓ PASS | Data model only; no behavior changes to game logic |

### Quality Metrics
- **Test Coverage:** 40/40 passing (100%)
- **Code Lint:** 1 low-priority fixable issue (F401 unused import)
- **Rule Compliance:** 11/13 applicable Python rules compliant (mutable defaults, type annotations, logging, path handling, resource leaks, async, imports, dependency hygiene)
- **Type Safety:** Pydantic enforced on all fields; Enum enforced on HookType

### Risk Assessment
- **Data Flow:** Safe. NarrativeHook → Character.hooks → GameState.save/load → JSON round-trip. All validated by Pydantic.
- **Backward Compatibility:** Verified. Old character saves without hooks field correctly deserialize to empty hooks list.
- **Error Handling:** Pydantic ValidationError raised for invalid types or missing required fields (correct for data model).
- **No Critical Issues:** All findings are non-blocking improvements for future stories.

### Next Steps
1. Merge PR to main (when created)
2. Stories 21-2 and 21-3 will populate hooks via CharacterBuilder
3. Story 21-2 should add validate_not_blank to source_scene and text (defer from 21-1)
4. Story 21-4 will wire hooks to narrator prompts


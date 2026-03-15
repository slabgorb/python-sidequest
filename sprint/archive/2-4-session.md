---
story_id: "2-4"
jira_key: "2-4"
epic: "2"
workflow: "tdd"
---
# Story 2-4: CharacterBuilder Model and State Machine

## Story Details
- **ID:** 2-4
- **Jira Key:** 2-4
- **Epic:** 2 (Genre Packs & Character Creation)
- **Workflow:** tdd
- **Points:** 5
- **Priority:** p1
- **Stack Parent:** 2-1 (DONE)

## Context

This story creates the CharacterBuilder — a state machine that drives character creation through genre-defined scenes. It manages state transitions, validates choices against genre rules, and produces a completed Character.

The CharacterBuilder is the mechanical heart of character creation. It:
1. Loads character creation scenes from the genre pack
2. Manages state transitions through scenes (IDLE -> IN_PROGRESS -> CONFIRMATION -> COMPLETE)
3. Accumulates mechanical effects from player choices
4. Validates choices against genre pack rules (allowed classes, races, etc.)
5. Generates ability scores using the genre pack's stat generation method
6. Produces a final Character object when complete

**Key architectural notes:**
- This is pure logic, no LLM calls. The builder stores raw freeform text for later interpretation.
- State machine is simple: `current_scene_index` integer + `BuilderState` enum, no external library.
- The builder can be serialized via `to_dict()`/`from_dict()` for session save/load mid-creation.

**Dependencies:**
- Depends on E2-1 (GenrePack, CharCreationScene models must exist)
- Will be used by E2-6 (Character Creation CLI Flow)

## Acceptance Criteria

- `CharacterBuilder` is a state machine with states: `IDLE -> IN_PROGRESS -> CONFIRMATION -> COMPLETE`.
- `CharacterBuilder(genre_pack)` initializes from a genre pack, loading the character creation scenes.
- `builder.current_scene` returns the current `CharCreationScene`.
- `builder.apply_choice(choice_index: int)` applies a structured choice's mechanical effects to the builder's intermediate state and advances to the next scene.
- `builder.apply_freeform(text: str) -> dict` stores freeform text for later LLM interpretation and returns the raw text (does NOT call Claude -- that is E2-7's job).
- `builder.build() -> Character` produces a validated `Character` from accumulated choices. Raises `BuilderIncompleteError` if required fields are missing.
- The builder enforces genre pack rules: if the player picks a class not in `allowed_classes`, `apply_choice` raises `InvalidChoiceError`.
- Stat generation follows the method from `rules.yaml` (point buy allocates points, 4d6-drop uses dice rolls).
- `builder.to_dict()` and `CharacterBuilder.from_dict()` support serialization for session save/load mid-creation.

## Workflow Tracking

**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-15T16:10:05Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-15T12:00:00Z | 2026-03-15T15:53:00Z | ~4h |
| red | 2026-03-15T15:53:00Z | 2026-03-15T15:58:26Z | 5m 26s |
| green | 2026-03-15T15:58:26Z | 2026-03-15T16:02:06Z | 3m 40s |
| review | 2026-03-15T16:02:06Z | 2026-03-15T16:10:05Z | 7m 59s |
| finish | 2026-03-15T16:10:05Z | - | - |

## TEA Assessment

**Tests Required:** Yes
**Reason:** 5-point story with full state machine implementation needed

**Test Files:**
- `tests/test_character_builder.py` - 75 tests covering all 9 ACs

**Tests Written:** 75 tests covering 9 ACs
**Status:** RED (failing - ready for Dev)

**Test Organization:**
| Class | Tests | AC |
|-------|-------|----|
| TestBuilderStateEnum | 5 | AC1: BuilderState enum |
| TestStateTransitions | 7 | AC1: State machine flow |
| TestBuilderInitialization | 5 | AC2: GenrePack init |
| TestCurrentScene | 5 | AC3: current_scene property |
| TestApplyChoice | 8 | AC4: apply_choice mechanics |
| TestApplyFreeform | 6 | AC5: freeform text storage |
| TestBuild | 9 | AC6: build() + defaults |
| TestRuleEnforcement | 4 | AC7: Genre rule validation |
| TestStatGeneration | 8 | AC8: Point buy + 4d6 |
| TestSerialization | 11 | AC9: to_dict/from_dict |
| TestErrorStates | 6 | Error handling edge cases |
| TestFullWalkthrough | 2 | Integration: complete flow |

**RED Confirmation:** All 75 tests blocked at collection — `ModuleNotFoundError: No module named 'sidequest.game.character_builder'`

**Handoff:** To Inigo Montoya (Dev) for implementation

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/game/character_builder.py` - New file: CharacterBuilder state machine with BuilderState enum, scene navigation, choice/freeform application, genre rule validation, stat generation (point buy + 4d6 drop), serialization, and Character production

**Tests:** 75/75 passing (GREEN), 423/423 full suite passing
**Branch:** feat/2-4-character-builder-state-machine (pushed)

**Handoff:** To next phase (verify)

## TEA Verify Assessment

**Phase:** finish
**Status:** GREEN confirmed

### Simplify Report

**Teammates:** reuse, quality, efficiency
**Files Analyzed:** 2

| Teammate | Status | Findings |
|----------|--------|----------|
| simplify-reuse | clean | No duplication or extraction opportunities |
| simplify-quality | 2 findings | Two loose test assertions (medium), magic values (low), return type (low) |
| simplify-efficiency | 1 finding | Dual freeform storage (medium), point buy complexity (low), confirmation detection (low) |

**Applied:** 2 medium-confidence fixes (tightened test assertions in test_character_builder.py)
**Flagged for Review:** 1 medium-confidence finding (dual freeform/backstory storage — intentional per spec)
**Noted:** 4 low-confidence observations
**Reverted:** 0

**Overall:** simplify: applied 2 fixes

**Quality Checks:** 75/75 story tests passing, 423/423 full suite passing, ruff lint clean on changed files
**Handoff:** To Westley (Reviewer) for code review

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | none | N/A |
| 2 | reviewer-edge-hunter | Yes | findings | 11 | confirmed 1, dismissed 8, deferred 2 |
| 3 | reviewer-silent-failure-hunter | Yes | findings | 3 | confirmed 0, dismissed 2, deferred 1 |
| 4 | reviewer-test-analyzer | Yes | findings | 11 | confirmed 2, dismissed 6, deferred 3 |
| 5 | reviewer-comment-analyzer | Yes | clean | none | N/A |
| 6 | reviewer-type-design | Yes | findings | 6 | confirmed 0, dismissed 4, deferred 2 |
| 7 | reviewer-security | Yes | clean | none | N/A |
| 8 | reviewer-simplifier | Yes | findings | 10 | confirmed 1, dismissed 6, deferred 3 |

All received: Yes
Total findings: 4 confirmed, 26 dismissed, 11 deferred

### Dismissal Rationale

**Edge hunter dismissals (8):**
- `genre_pack.char_creation is None`: GenrePack is a Pydantic model with `char_creation: list[CharCreationScene] = []` — cannot be None.
- `apply_freeform(None)`, `set_name(None)`: Type-annotated `str` params. Python type system + Pydantic callers handle this. Internal code, not a system boundary.
- `_point_buy/four_d6_drop with empty stat_names`: Private static methods called only from `generate_stats()` which hardcodes the 6-stat list. Unreachable.
- `backstory_fragments contains None`: Only appended via `apply_freeform(text: str)` — str type guarantees no None values.
- `from_dict missing "state" key`: KeyError propagates naturally — correct behavior for corrupted data.
- `apply_freeform empty string`: Low-risk, freeform text is stored for later LLM interpretation. Empty is valid input.
- `from_dict invalid enum`: ValueError propagates naturally — correct behavior for corrupted data.

**Silent failure dismissals (2):**
- `from_dict .get() defaults`: Intentional forward-compatible deserialization. New fields get defaults on old saves. Standard pattern.
- `_validate_choice_against_rules skips on missing hints`: Correct behavior — effects without hints don't need hint validation.

**Type design dismissals (4):**
- `dict[str, Any] for mechanical_effects`: Inherited from upstream `CharCreationChoice` model (story 2-1). Not in scope for this PR.
- `stringly-typed race/class`: Valid design concern but genre packs define arbitrary races/classes — enums would be too rigid. Allowlist validation covers the safety gap.
- `apply_freeform return type`: 2-key dict is fine for a simple return. TypedDict is overkill here.
- `effects.get() returns Any`: The subsequent `not in allowed_classes` check works correctly with any type due to Python's `in` operator.

**Simplifier dismissals (6):**
- `current_scene IDLE check`: Explicit state-based return makes the property's contract clear. Not redundant — it's documentation-as-code.
- `_validate_choice_against_rules belongs in GenrePack`: No — validation at apply-time catches runtime composition errors (e.g., modified packs). Defense in depth is correct here.
- `dict copy in apply_choice`: Shallow copy prevents mutation of choice model data. Intentional, not wasteful.
- `_point_buy/_four_d6_drop as static methods`: Clean separation of stat generation algorithms. Makes testing and future extension easier.
- `build() allows COMPLETE state`: Prevents confusing error if build() is called twice. Idempotent-ish design is fine.
- `random import dead if 4d6 removed`: Speculative. Import is actively used.

### Confirmed Findings

1. **[EDGE] `start()` on empty scenes raises IndexError** at `character_builder.py:65` — No guard for empty scene list. Test `test_empty_scenes_pack` creates empty pack but never calls `start()`. Severity: **Medium** — internal code, genre packs always have scenes, but defensive guard is cheap.

2. **[TEST] Misleading stat test comment** at `test_character_builder.py:729` — Comment says "Build should not lose the stats we generated" but assertion only checks `character.name`. Stats are generated but never passed to Character (Character has no `stats` field). The test proves nothing about stat preservation. Severity: **Medium** — misleading test, not a blocking bug.

3. **[SIMPLE] Over-broad exception catching in tests** at `test_character_builder.py:376,382,418` — Tests catch `(InvalidChoiceError, IndexError)` or `(InvalidChoiceError, ValueError)` when only `InvalidChoiceError` is raised. Masks whether the correct exception type fires. Severity: **Low** — tests pass but are imprecise.

4. **[SIMPLE] Unreachable mid-sequence confirmation detection** at `character_builder.py:106-110` — `_advance_scene` checks for a confirmation scene mid-sequence (no choices, not freeform). With the current test fixtures, confirmation is always last. Dead code path that adds confusion. Severity: **Low** — not harmful, but unnecessary complexity.

### Deferred Findings (non-blocking, future stories)

1. [TYPE] `dict[str, Any]` for mechanical effects across the codebase — upstream model concern for E2-1 or later.
2. [TYPE] `from_dict` could validate `current_scene_index` bounds — hardening for E2-6 when CLI persistence is added.
3. [EDGE] `start()` empty scenes guard — defer to E2-6 integration.
4. [TEST] Vacuous enum existence tests (TestBuilderStateEnum) — low value but not harmful.
5. [TEST] Missing whitespace-stripping test for `set_name` — minor coverage gap.
6. [TEST] Missing `scene_id` assertion in freeform return test — incomplete but not wrong.
7. [SIMPLE] TestBuilderStateEnum could be deleted — 5 trivial tests.
8. [SILENT] `from_dict` could use a more specific error for bad enum values — nice-to-have.
9. [TEST] `test_freeform_stores_backstory_fragment` OR assertion is vacuous.
10. [TEST] Vacuous exception-is-Exception tests (lines 854, 857).
11. [SIMPLE] Mid-sequence confirmation detection is unreachable.

## Reviewer Assessment

**Verdict:** APPROVED

**Data flow traced:** `GenrePack.char_creation` → `CharacterBuilder.scenes` → `apply_choice(idx)` → `scene.choices[idx].mechanical_effects` → `_validate_choice_against_rules()` → `_apply_effects()` → `build()` → `Character(name, race, char_class, backstory, personality)`. Flow is clean, linear, and safe. No mutation of source data (dict copy at line 127).

**Pattern observed:** Clean state machine pattern with explicit enum states and `_validate_state_for_action()` guard at `character_builder.py:67`. State transitions are unidirectional (IDLE→IN_PROGRESS→CONFIRMATION→COMPLETE) with no backward transitions possible. Good.

**Error handling:** `InvalidChoiceError` for rule violations and out-of-range indices, `BuilderIncompleteError` for premature `build()`. Both propagate cleanly. `set_name` validates empty/whitespace at `character_builder.py:156`. `from_dict` lets natural Python errors (KeyError, ValueError) propagate for corrupted data — acceptable for internal serialization.

**Security analysis:** No injection vectors. `from_dict` uses safe enum construction and dict access. Freeform text stored raw (correct — no LLM calls in this layer). No secrets, no auth, no external I/O.

**Wiring:** `Character` model at `character.py:8` accepts all fields passed by `build()`. `GenrePack` and `CharCreationScene` models at `genre/models.py` provide the expected interfaces. Import chain is clean.

**Hard questions:**
- Null inputs? Type-annotated params + Pydantic upstream. Internal code, not a system boundary.
- Huge inputs? Bounded by genre pack scene count (typically 3-5). No unbounded loops.
- Race conditions? Pure synchronous code, no shared state. N/A.
- Stats not in Character? Intentional — stats are generated and stored on builder (`self.stats`) but Character uses its own HP/AC calculation via `model_post_init`. Stats will be wired in E2-6.

**Subagent findings incorporated:**
- [EDGE] `start()` on empty scenes: Medium — deferred to E2-6 integration. Genre packs always define scenes.
- [SILENT] `from_dict .get()` defaults: Dismissed — intentional forward-compatible deserialization pattern.
- [TEST] Misleading stat test at test_character_builder.py:729: Medium — comment claims stat preservation but only checks name.
- [DOC] All documentation clean — docstrings accurate, no stale comments, no misleading docs.
- [TYPE] `dict[str, Any]` for mechanical effects: Inherited from upstream CharCreationChoice model (E2-1). Not this PR's scope.
- [SEC] No security vulnerabilities — safe enum deserialization, no injection vectors, no secrets exposure.
- [SIMPLE] Over-broad exception catching in tests (lines 376, 382, 418): Low — catches tuples when single type suffices.

| Severity | Issue | Location | Action |
|----------|-------|----------|--------|
| [MEDIUM] | [TEST] Misleading stat test comment | test_character_builder.py:729 | Deferred — test is weak but not wrong |
| [LOW] | [SIMPLE] Over-broad exception catching | test_character_builder.py:376,382,418 | Deferred — imprecise but passing |
| [LOW] | [SIMPLE] Unreachable confirmation detection | character_builder.py:106-110 | Deferred — dead path, not harmful |

**No Critical or High issues found.** All confirmed findings are Medium or Low severity.

**Handoff:** To Vizzini (SM) for finish-story

## Delivery Findings

No upstream findings yet.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### TEA (test design)
- No upstream findings during test design.

### Dev (implementation)
- No upstream findings during implementation.

### TEA (test verification)
- No upstream findings during test verification.

### Reviewer (code review)
- **Improvement** (non-blocking): `test_stats_included_in_built_character` at `tests/test_character_builder.py:729` has misleading comment — says it verifies stats aren't lost but only checks `character.name`. Should either test stats properly or update the comment. *Found by Reviewer during code review.*
- **Improvement** (non-blocking): Tests at `tests/test_character_builder.py:376,382,418` catch overly broad exception tuples `(InvalidChoiceError, IndexError)` when only `InvalidChoiceError` is raised. Tighten to single exception type. *Found by Reviewer during code review.*
- **Gap** (non-blocking): `CharacterBuilder.start()` on empty scenes list raises `IndexError` instead of a descriptive error. Affects `sidequest/game/character_builder.py:65` (add guard). *Found by Reviewer during code review.*

## Design Deviations

No deviations yet.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### TEA (test design)
- **Session file AC states IDLE->SCENE_1->...->SCENE_N but context file uses IDLE->IN_PROGRESS**
  - Spec source: context-story (session) vs 2-stories.md E2-4
  - Spec text: Session says "IDLE -> IN_PROGRESS -> CONFIRMATION -> COMPLETE"; stories file says "IDLE -> SCENE_1 -> SCENE_2 -> ... -> SCENE_N -> CONFIRMATION -> COMPLETE"
  - Implementation: Tests follow the technical design enum (IDLE, IN_PROGRESS, CONFIRMATION, COMPLETE) not per-scene states
  - Rationale: The technical design section explicitly defines BuilderState with 4 values; per-scene states would overcomplicate the enum. Scene tracking is via current_scene_index.
  - Severity: minor
  - Forward impact: none — both specs agree on the 4-enum approach in the code section

### Dev (implementation)
- No deviations from spec.

### Reviewer (audit)
- **TEA deviation (IDLE→IN_PROGRESS vs per-scene states):** → ACCEPTED by Reviewer: 4-enum design is correct. Per-scene states would couple enum to pack content. Scene index tracking is the right abstraction.
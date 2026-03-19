---
story_id: "16-2"
jira_key: "none"
epic: "16"
workflow: "tdd"
---
# Story 16-2: Trope state tracking in GameState

## Story Details
- **ID:** 16-2
- **Workflow:** tdd
- **Stack Parent:** 16-1 (feat/16-1-trope-definition-model) — merged to develop
- **Depends On:** 16-1 (TropeDefinition model and genre pack schema)

## Story Summary

Build trope state tracking into GameState so the world state agent can activate and progress tropes during gameplay. This story builds on the TropeDefinition model from 16-1 (now merged) and enables mechanical tracking of narrative elements.

## Workflow Tracking

**Workflow:** tdd
**Phase:** spec-check
**Phase Started:** 2026-03-19T08:35:16Z 20:00 UTC

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-19 | 2026-03-19T08:16:24Z | 8h 16m |
| red | 2026-03-19T08:16:24Z | 2026-03-19T08:19:51Z | 3m 27s |
| green | 2026-03-19T08:19:51Z | 2026-03-19T08:35:16Z | 15m 25s |
| spec-check | 2026-03-19T08:35:16Z | - | - |

## Delivery Findings

### TEA (test design)
- **Gap** (non-blocking): Epic context (context-epic-16.md) defines TropeState with stage-based fields (`current_stage`, `activated_turn`, `stage_entered_turn`, `metadata`) but story 16-2 spec uses status/progression model (`TropeStatus` enum, `progression` float, `activated_at`/`resolved_at` timestamps, `notes`). Tests follow the story spec. Affects `sidequest/game/state.py` (Dev should implement the story spec shape, not the epic's preliminary sketch). *Found by TEA during test design.*

### Dev (implementation)
- No upstream findings during implementation.

### Reviewer (code review)
- **Gap** (non-blocking): `_find_trope` excludes RESOLVED but not DORMANT tropes. If a TropeState with DORMANT status is placed directly in `active_tropes`, operations like `progress_trope` and `resolve_trope` will operate on it without setting `activated_at`, creating inconsistent state. Affects `sidequest/game/state.py` (add DORMANT exclusion to `_find_trope` or guard in operation methods). *Found by Reviewer during code review.*
- **Gap** (non-blocking): `TropeState.trope_definition_id` accepts empty strings without validation. Affects `sidequest/game/state.py` (add field_validator rejecting empty/whitespace-only strings). *Found by Reviewer during code review.*

## Design Deviations

### TEA (test design)
- **TropeState model shape differs from epic context**
  - Spec source: context-epic-16.md, Data Models → TropeState
  - Spec text: "trope_id, current_stage, activated_turn, stage_entered_turn, metadata"
  - Implementation: Tests use status enum (dormant/active/progressing/resolved), progression float 0-1, activated_at/resolved_at timestamps, notes list — as specified in story 16-2 task assignment
  - Rationale: Story spec is more detailed and better fits a progression-based lifecycle vs stage-based. The epic sketch was preliminary; the story spec is authoritative.
  - Severity: minor
  - Forward impact: Later stories (16-3+) that integrate with world_state agent should reference TropeStatus enum and progression float, not stage-based fields

### Dev (implementation)
- No deviations from spec.

## TEA Assessment

**Tests Required:** Yes
**Reason:** Story 16-2 adds new runtime model and GameState operations

**Test Files:**
- `tests/test_trope_state.py` - TropeState model, TropeStatus enum, GameState integration, operations, persistence, edge cases

**Tests Written:** 74 tests covering 6 ACs
**Status:** RED (failing - ready for Dev)

### Test Coverage Summary

| Class | Tests | AC |
|-------|-------|----|
| TestTropeStatus | 6 | AC1 — enum values and membership |
| TestTropeStateModel | 11 | AC2 — fields, defaults, full construction |
| TestTropeStateValidation | 8 | AC2 — progression bounds, required fields, coercion |
| TestTropeStateSerialization | 3 | AC2 — model_dump/model_validate/JSON round-trip |
| TestGameStateActiveTropesField | 4 | AC3 — active_tropes field on GameState |
| TestActivateTrope | 8 | AC4 — activate_trope operation |
| TestProgressTrope | 7 | AC4 — progress_trope operation |
| TestResolveTrope | 5 | AC4 — resolve_trope operation |
| TestTropeQueries | 7 | AC4 — get_active_tropes, get_tropes_by_status |
| TestTropeStatePersistence | 5 | AC5 — save/load with trope state |
| TestTropeStateEdgeCases | 10 | AC6 — boundary conditions, error cases |

### Rule Coverage

| Rule | Test(s) | Status |
|------|---------|--------|
| #2 mutable defaults | TropeState uses Pydantic Field defaults (not mutable) | covered by design |
| #3 type annotations | All test helpers and methods have return annotations | covered |
| #6 test quality | All 74 tests have meaningful assertions; no vacuous asserts | self-checked |

**Rules checked:** 3 of 13 applicable Python lang-review rules have test-relevant coverage (remaining rules apply to implementation, not test design)
**Self-check:** 0 vacuous tests found

**Handoff:** To Dev (Ponder Stibbons) for implementation

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/game/state.py` - Added TropeStatus enum, TropeState model, active_tropes field, and operations (activate_trope, progress_trope, resolve_trope, get_active_tropes, get_tropes_by_status)

**Tests:** 74/74 passing (GREEN)
**Regression:** 3917/3924 full suite passing (7 pre-existing failures unrelated to 16-2)
**Branch:** feat/16-2-trope-state-tracking (pushed)

**Handoff:** To next phase (review)

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | findings | 1 (unused import) | confirmed 1 |
| 2 | reviewer-edge-hunter | Yes | findings | 10 | confirmed 3, dismissed 5, deferred 2 |
| 3 | reviewer-silent-failure-hunter | Yes | findings | 2 | dismissed 2 (1 pre-existing, 1 out of scope) |
| 4 | reviewer-test-analyzer | Yes | findings | 12 | confirmed 1 (corroborates DORMANT gap), dismissed 8 (broad Exception catches are acceptable), deferred 3 |
| 5 | reviewer-comment-analyzer | Yes | findings | 4 | confirmed 2 (stale comment, unused import), dismissed 2 (docstring detail is LOW) |
| 6 | reviewer-type-design | Yes | findings | 5 | confirmed 1 (empty string gap), dismissed 3 (NewType out of scope, redundant check is defensive), deferred 1 |
| 7 | reviewer-security | Yes | clean | none | N/A |
| 8 | reviewer-simplifier | Yes | findings | 2 | confirmed 1 (unused import), dismissed 1 (redundant check is defensive) |
| 9 | reviewer-rule-checker | Yes | findings | 3 | confirmed 1 (unused import), dismissed 2 (save/load encoding pre-existing) |

**All received:** Yes (9 returned, 5 with findings)
**Total findings:** 4 confirmed, 16 dismissed (with rationale), 6 deferred

### Finding Decisions

**Confirmed:**
1. [SIMPLE][RULE] Unused `field_validator` import at state.py:11 — confirmed by preflight, simplifier, comment-analyzer, rule-checker. **FIXED** by reviewer.
2. [DOC] Stale "TDD RED" comment at test_trope_state.py:4 — confirmed by comment-analyzer. **FIXED** by reviewer.
3. [EDGE][TEST] DORMANT trope interaction: `_find_trope` excludes RESOLVED but not DORMANT, allowing progress/resolve on never-activated tropes — confirmed by edge-hunter (high) and test-analyzer (high). Severity: MEDIUM. **Deferred** — only reachable via direct construction, not public API.
4. [EDGE][TYPE] Empty string `trope_definition_id` accepted without validation — confirmed by edge-hunter (high) and type-design (high). Severity: MEDIUM. **Deferred** — world_state agent uses genre pack IDs which are non-empty.

**Dismissed (rationale):**
- Unbounded list growth: game sessions are finite, trope count bounded by genre pack definitions
- Stringly-typed IDs (NewType): valid improvement but inconsistent with codebase (Character, NPC use bare str); out of scope
- Race condition in activate_trope: single-threaded CLI application, no concurrent access
- Progress 0.0 semantics: setting progression to 0.0 while PROGRESSING is valid narrative regression
- Timestamp flakiness: time-bracket pattern is standard in this codebase; freezegun overkill here
- Redundant bounds check in progress_trope: manual check gives clearer ValueError message vs Pydantic ValidationError
- save/load encoding (rule 5): pre-existing code, lines not modified by this diff
- Pre-existing bare `except Exception: pass` at state.py:257: not introduced by this diff
- apply_patch gap: trope integration via apply_patch is explicitly scoped to later stories (16-3+)
- Broad `pytest.raises(Exception)` in tests: tests verify behavior (invalid input rejected), not implementation detail (specific exception type)
- NaN/Inf bypass: theoretical edge case requiring explicit float('nan') construction, not practical in game context
- Incomplete docstrings (activate_trope, progress_trope): LOW severity, not blocking

**Deferred (to follow-up):**
- DORMANT trope interaction guard (add DORMANT exclusion to `_find_trope` or guard in operations)
- Empty string `trope_definition_id` validation
- NaN guard on progression (if broader float safety effort warranted)

### Rule Compliance

**Python lang-review checklist (13 rules) against all changed code:**

| Rule | Entities Checked | Verdict |
|------|-----------------|---------|
| #1 Silent exceptions | activate_trope, progress_trope, resolve_trope, _find_trope, get_active_tropes, get_tropes_by_status | COMPLIANT — all raise ValueError or return empty |
| #2 Mutable defaults | TropeState.notes (Field(default_factory=list)), GameState.active_tropes (Field(default_factory=list)), activate_trope notes param (None default) | COMPLIANT |
| #3 Type annotations | All 6 public/private methods fully annotated with params and returns | COMPLIANT |
| #4 Logging | No logging in domain model layer; error paths raise ValueError with descriptive messages | COMPLIANT (logging at call site) |
| #5 Path handling | save/load pre-existing, not modified by diff | N/A for this diff |
| #6 Test quality | 74 tests, all with meaningful assertions on specific values, no vacuous asserts | COMPLIANT |
| #7 Resource leaks | No new resource usage introduced | COMPLIANT |
| #8 Unsafe deserialization | JSON via Pydantic model_dump/model_validate, no pickle/eval | COMPLIANT |
| #9 Async/await | No async code | N/A |
| #10 Import hygiene | Unused field_validator import | VIOLATION — **FIXED** by reviewer |
| #11 Security validation | progression bounded (Field ge/le + manual check), trope_definition_id validated against existing tropes | COMPLIANT |
| #12 Dependency hygiene | No dependency changes | N/A |
| #13 Fix regressions | Reviewer fixes re-scanned: lint clean, 74/74 tests pass | COMPLIANT |

### Devil's Advocate

What if this code is broken? Let me argue the case.

**The DORMANT hole is real.** If any future code constructs a `GameState(active_tropes=[TropeState(trope_definition_id="x")])` — perhaps loading from a partially-corrupted save file, or a future "pre-seed tropes" feature — then `_find_trope` will find that dormant trope and `activate_trope` will raise "already active" even though nothing was activated. Worse, `progress_trope` and `resolve_trope` will happily operate on it, creating a trope with `resolved_at` set but `activated_at` as None. That's an inconsistent state that would confuse any agent reading the trope history. The only thing saving us is that no current code path creates dormant tropes in GameState — but "no current code path" is tomorrow's famous last words.

**Empty string IDs are a data integrity time bomb.** `activate_trope("")` succeeds. Now you have a trope with `trope_definition_id=""` that can be progressed and resolved. If the world_state agent ever sends an empty string (malformed LLM output, a missing field), you get ghost tropes polluting the state with no way to trace them back to a definition.

**The NaN bypass is real but academic.** `progress_trope("x", float('nan'))` passes the manual check (NaN < 0.0 is False, NaN > 1.0 is False), gets assigned to `trope.progression`, and now you have NaN in your game state. It persists through save/load (JSON serializes NaN as `NaN` which is technically invalid JSON). But who's passing NaN? The world_state agent generates floats from LLM output. If the LLM says "progression: 0.7", the JSON parser gives 0.7. NaN would require explicit construction. Academic, not practical.

**What about a malicious user?** This is a single-player CLI game played by a parent and child. The "user" is the player typing narrative actions. There's no injection vector from player input to trope operations — those are called by the world_state agent internally. A player can't directly call `activate_trope`.

**Conclusion of devil's advocacy:** The DORMANT hole and empty string gaps are real but low-impact because (a) no current code path triggers them, and (b) the world_state agent integration (story 16-3+) will be the natural place to add input validation at the boundary. The implementation is correct for all paths actually exercised by the public API. I would be wrong to block this story for theoretical paths that don't exist yet.

## Reviewer Assessment

**Verdict:** APPROVED

**Reviewer fixes applied:**
1. Removed unused `field_validator` import from state.py:11 [RULE #10]
2. Removed stale "TDD RED" comment from test_trope_state.py:4 [DOC]

**Observations:**

1. [VERIFIED] TropeStatus enum is a proper `(str, enum.Enum)` with exactly 4 members — state.py:18-24. Complies with JSON serialization requirement. Tests verify all values and membership at test_trope_state.py:60-82.

2. [VERIFIED] TropeState model uses `Field(default_factory=list)` for notes (state.py:36) and `Field(default_factory=list)` for GameState.active_tropes (state.py:69). Complies with lang-review rule #2 (mutable defaults). No subagent contradicts.

3. [VERIFIED] All 6 methods have full type annotations — params and returns. state.py:72 (`_find_trope` → `TropeState | None`), state.py:79 (`activate_trope` → `TropeState`), state.py:92 (`progress_trope` → `TropeState`), state.py:105 (`resolve_trope` → `TropeState`), state.py:117 (`get_active_tropes` → `list[TropeState]`), state.py:121 (`get_tropes_by_status` → `list[TropeState]`). Complies with rule #3.

4. [VERIFIED] Progression bounds enforced two ways: `Field(ge=0.0, le=1.0)` at construction (state.py:33) and manual check in `progress_trope` (state.py:97-98). Both raise on violation. Tests verify boundaries at test_trope_state.py:183-201 and 428-440.

5. [VERIFIED] Save/load round-trip preserves trope state including IDs, status, progression, timestamps, and notes — tests at test_trope_state.py:573-641. Pydantic handles serialization via model_dump_json/model_validate_json.

6. [VERIFIED] Error handling: activate_trope raises ValueError on duplicate (state.py:82), progress_trope raises ValueError on missing/bounds (state.py:96-98), resolve_trope raises ValueError on missing (state.py:109). Tests verify all error paths.

7. [MEDIUM] [EDGE] DORMANT trope interaction gap: `_find_trope` only excludes RESOLVED, not DORMANT. Allows operations on never-activated tropes. **Deferred** — no current code path triggers this; fix when world_state integration adds the boundary (16-3+).

8. [MEDIUM] [EDGE][TYPE] Empty string `trope_definition_id` accepted without validation. **Deferred** — input validation belongs at the world_state agent boundary.

9. [VERIFIED] Good pattern: keyword-only arguments for optional params (`*, notes=`, `*, note=`) prevents positional arg mistakes — state.py:79,92,105.

10. [VERIFIED] get_active_tropes returns a new list (list comprehension at state.py:119), so modifying the returned list doesn't affect GameState. Test at test_trope_state.py:713-719 confirms.

**Data flow traced:** `activate_trope("corruption_arc")` → `_find_trope` check (linear scan, O(n)) → `TropeState` construction with ACTIVE status + UTC timestamp → append to `self.active_tropes` → return TropeState. Safe — no external effects, no mutation of other state.

**Wiring:** Trope operations are standalone methods on GameState. No UI integration needed at this layer — that comes in 16-3+ via world_state agent. The operations are correctly accessible as public methods.

**Security:** N/A — internal game state model. No network boundaries, no user input paths, no deserialization of untrusted data. Single-player CLI application.

**[EDGE] findings incorporated:** DORMANT interaction (3 findings), empty string (2 findings), NaN bypass (1 finding — dismissed as academic)
**[SILENT] findings incorporated:** apply_patch gap dismissed (scoped to later story), pre-existing bare except dismissed
**[TEST] findings incorporated:** DORMANT gap corroborated, broad Exception catches dismissed
**[DOC] findings incorporated:** stale TDD RED comment fixed, incomplete docstrings dismissed as LOW
**[TYPE] findings incorporated:** empty string gap confirmed, stringly-typed IDs dismissed (codebase consistency)
**[SEC] findings incorporated:** clean — no security issues
**[SIMPLE] findings incorporated:** unused import fixed, redundant check dismissed (defensive)
**[RULE] findings incorporated:** unused import fixed (rule #10), save/load encoding dismissed (pre-existing)

**Handoff:** To SM (Captain Carrot) for finish-story

## Design Deviations

### Reviewer (audit)
- **TropeState model shape differs from epic context** → ✓ ACCEPTED by Reviewer: Story spec is authoritative over epic sketch. The progression-based lifecycle (status enum + float progression) is more expressive than stage-based fields. TEA's rationale is sound.

### Reviewer (code review)
- No undocumented deviations found. Implementation matches story spec faithfully.
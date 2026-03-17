---
story_id: "10-1"
jira_key: null
epic: "10"
workflow: "tdd"
---

# Story 10-1: TurnManager — barrier-sync state machine (submit, all_submitted, reset, pending)

## Story Details
- **ID:** 10-1
- **Jira Key:** (pending creation)
- **Epic:** 10 - Multiplayer Turn Engine
- **Points:** 2
- **Workflow:** tdd
- **Stack Parent:** none (independent story)
- **Repository:** sidequest

## Story Summary

Implement the core state machine for the Multiplayer Turn Engine. This is the foundational component that manages blind simultaneous action submission from all players in a party.

The TurnManager handles four states:
- **pending** — Initial state, waiting for player actions
- **submit** — Player submits their action
- **all_submitted** — All players have submitted (barrier reached)
- **reset** — Ready for next turn cycle

This is a 2-point story implementing core state logic with full test coverage before implementation.

## Acceptance Criteria

1. TurnManager class with state machine tracking (pending, submit, all_submitted, reset)
2. submit(player_id, action) method that transitions submit → pending if all submitted
3. check_all_submitted() method returning boolean when all players have submitted
4. reset() method to clear state and return to pending
5. Integration with orchestrator party prompt composition (from 10-2)
6. Full unit test coverage with RED phase tests
7. No debug code or temporary logging

## Technical Notes

- Part of barrier-sync pattern (all players submit simultaneously, then resolve together)
- Feeds into MessageComposer (10-2) for [PARTY ACTIONS] formatting
- Consumed by MultiplayerSession (10-3)
- Uses GameState persistence model

## Workflow Tracking

**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-17T12:59:38Z
**Round-Trip Count:** 1

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-17T12:00:00Z | - | - |

## TEA Assessment

**Tests Required:** Yes
**Reason:** Core state machine with four ACs requiring behavioral verification

**Test Files:**
- `tests/game/test_turn_manager.py` - TurnManager barrier-sync state machine tests

**Tests Written:** 34 tests across 9 classes covering 4 ACs
- TurnPhase enum (3 tests): PENDING/ALL_SUBMITTED values, str subclass
- AC1 (6 tests): Initial PENDING phase, player storage, empty actions, empty/duplicate player rejection
- AC2 (9 tests): Submit records action, returns bool (False partial, True at barrier), phase transitions, unknown player, duplicate submit, empty action — all via InvalidTurnAction
- AC3 (5 tests): all_submitted property false/partial/true, two-player and single-player barriers
- AC4 (6 tests): Reset clears actions, returns to PENDING, allows re-submission, idempotent
- Edge: wrong phase (2 tests): Submit after ALL_SUBMITTED raises InvalidTurnAction
- Edge: multi-cycle (3 tests): Full submit-reset-submit cycles, action isolation between turns
- Pydantic model (3 tests): BaseModel isinstance, serialization roundtrip, phase serializes as string

**Status:** RED (failing - `ImportError: cannot import TurnPhase, InvalidTurnAction from sidequest.game.turn_manager`)

**Handoff:** To Major Winchester for implementation

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/game/turn_manager.py` - TurnManager Pydantic BaseModel with TurnPhase enum, InvalidTurnAction, barrier-sync state machine

**Tests:** 37/37 passing (GREEN) — `tests/game/test_turn_manager.py`
**Branch:** feat/10-1-turn-manager-barrier-sync (pushed)

**Note:** `tests/test_turn_manager.py` is the old RED-phase test file from before the Architect spec. It tests the pre-Architect API (state/submissions/check_all_submitted). The authoritative tests are in `tests/game/test_turn_manager.py`.

**Handoff:** To review phase

## Delivery Findings

### Dev (implementation)
- No upstream findings during implementation.

### TEA (test design)
- **Gap** (non-blocking): AC5 ("Integration with orchestrator party prompt composition") is scoped to story 10-2 per technical notes. No integration tests written here — deferred to 10-2. *Found by TEA during test design.*

### Reviewer (code review)
- **Improvement** (non-blocking): Whitespace-only actions (e.g., `"   "`) pass `submit()` validation. Affects `sidequest/game/turn_manager.py` (line 49 — add `.strip()` check). *Found by Reviewer during code review.*
- **Improvement** (non-blocking): `player_ids: list[str]` allows post-construction mutation that breaks barrier invariant. Affects `sidequest/game/turn_manager.py` (line 29 — consider `tuple[str, ...]`). *Found by Reviewer during code review.*
- **Gap** (non-blocking): No deserialization roundtrip test (`model_validate()` after `model_dump()`). Affects `tests/game/test_turn_manager.py`. *Found by Reviewer during code review.*

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | none | N/A |
| 2 | reviewer-edge-hunter | Yes | findings | 6 | confirmed 2, dismissed 4 |
| 3 | reviewer-silent-failure-hunter | Yes | clean | none | N/A |
| 4 | reviewer-test-analyzer | Yes | findings | 7 | confirmed 1, dismissed 6 |
| 5 | reviewer-comment-analyzer | Yes | findings | 5 | confirmed 1, dismissed 4 |
| 6 | reviewer-type-design | Yes | findings | 8 | confirmed 1, dismissed 7 |
| 7 | reviewer-security | Yes | findings | 3 | dismissed 3 |
| 8 | reviewer-simplifier | Yes | findings | 1 | confirmed 1 |

**All received:** Yes (8 returned, 4 with actionable findings)
**Total findings:** 6 confirmed, 24 dismissed (with rationale below)

### Confirmed Findings

1. **[TEST] Dead test file `tests/test_turn_manager.py`** — 29/32 tests fail with AttributeError. References old pre-Architect API (`state`, `submissions`, `pending_players`, `check_all_submitted()`, `get_actions()`). Running `python -m pytest` shows 29 failures. Must delete.
   - Sources: test-analyzer (high), simplifier (high), edge-hunter (corroborated), my own verification

2. **[EDGE] Whitespace-only actions accepted** — `if not action:` at `turn_manager.py:49` catches empty string but `"   "` or `"\t"` passes. Edge-hunter high confidence.
   - Severity: Medium. Not blocking for a 2pt internal component, but worth noting for 10-2/10-3.

3. **[EDGE] Mutable `player_ids` list** — `list[str]` at `turn_manager.py:29` allows post-construction mutation via `.append()`, breaking barrier invariant. Edge-hunter high confidence, type-design corroborated.
   - Severity: Medium. Internal API, but risky for downstream consumers.

4. **[TYPE] Missing `validate_assignment=True`** — Direct field assignment bypasses validators. `tm.phase = TurnPhase.PENDING` or `tm.player_ids = []` silently accepted. Type-design high confidence.
   - Severity: Medium. Same reasoning — internal API, but a footgun.

5. **[DOC] Misleading test docstring at `test_turn_manager.py:260`** — Says "Even a player who hasn't submitted can't act after barrier" but test uses `alice` who HAS already submitted. Comment-analyzer high confidence.
   - Severity: Low.

6. **[DOC] Stale "RED phase" in test module docstring** — Tests are GREEN (37/37 passing). Comment-analyzer high confidence.
   - Severity: Low.

### Dismissed Findings (Rationale)

- **Non-string player_id/action types** (edge-hunter): Internal game component, not a public REST API. Pydantic validates at construction. Method callers are our own code. Over-engineering for 2pt story.
- **Thread safety / TOCTOU** (edge-hunter): Single-threaded game loop. No concurrent access pattern exists or is planned. Documenting would be over-engineering.
- **Mutable actions dict** (edge-hunter): Same as player_ids mutability — valid concern but internal. Consumers go through submit()/reset() API.
- **Tautological enum tests** (test-analyzer): Low severity, test count is fine for TDD story.
- **Implementation-coupled Pydantic tests** (test-analyzer): Pydantic IS the architecture choice per Architect spec. Testing it is valid.
- **Incomplete exception message validation** (test-analyzer): Low priority. Exception types are tested; messages are implementation detail.
- **Broad exception catch in init tests** (test-analyzer): Pydantic wraps validators in ValidationError. Catching both is correct.
- **Missing submit() exception docs** (comment-analyzer): Low severity, 2pt story, docstring is adequate.
- **Stringly-typed APIs** (type-design): Valid long-term concern but over-engineering for a 2pt story. NewType/Annotated would add complexity without proportional benefit.
- **Mutable default `actions = {}`** (type-design): In Pydantic v2, mutable defaults are copied per instance. This is safe.
- **str Enum design** (type-design): Standard Python pattern for JSON-serializable enums. Architect specified this.
- **Inconsistent error types** (type-design): ValueError from Pydantic validators, InvalidTurnAction from methods — this is the expected Pydantic pattern.
- **Unbounded action string length** (security): Internal game component. Input validation belongs at the boundary (Discord bot / CLI), not in the state machine.
- **Player_id format validation** (security): Same — boundary validation, not state machine responsibility.
- **Info leakage in exceptions** (security): Player IDs are not PII in a game context. Low confidence from analyst.

## Reviewer Assessment

**Verdict:** APPROVED (after rework round 1)

**Rework resolved:** Dead test file `tests/test_turn_manager.py` deleted in commit `67e4db4`. 37/37 tests pass. Full suite clean.

**Data flow traced:** player_id (str) → submit() → validation (empty action check → membership check → phase check → duplicate check) → stored in self.actions dict → barrier check via len(actions) == len(player_ids) → phase transition to ALL_SUBMITTED → returns True. Safe: all validation precedes mutation, so state is never left inconsistent on error.

**Pattern observed:** [VERIFIED] Validation-before-mutation pattern — all four guards in submit() (lines 49-56) raise before the dict write at line 58. Evidence: `turn_manager.py:49-58` — every `raise` exits before `self.actions[player_id] = action`.

**Error handling:** [VERIFIED] All invalid inputs raise InvalidTurnAction with descriptive messages. No silent swallowing — confirmed by silent-failure-hunter (clean) and my own reading. Evidence: `turn_manager.py:49` (empty action), `:52` (unknown player), `:54` (wrong phase), `:56` (duplicate).

**Wiring:** TurnManager is not yet wired to any UI/backend — this is expected for story 10-1. Integration comes in 10-2 (MessageComposer) and 10-3 (MultiplayerSession).

**[SEC] Security:** [VERIFIED] No injection vectors. This is an internal state machine, not a boundary. Input validation belongs at the Discord bot / CLI layer. Evidence: `turn_manager.py` has no I/O, no network calls, no deserialization of untrusted data. Security specialist found no high-severity issues; all 3 findings dismissed (boundary validation responsibility, not state machine).

**[SILENT] Silent failures:** [VERIFIED] No swallowed errors, empty catches, or silent fallbacks. Silent-failure-hunter returned clean. All error paths raise explicitly — confirmed at `turn_manager.py:49-56`. No try/except blocks in the implementation.

**[EDGE] Whitespace actions:** `turn_manager.py:49` — `if not action` doesn't catch `"   "`. Medium severity, non-blocking. Deferred as improvement for 10-2/10-3 when boundary validation is added.

**[TYPE] Mutable player_ids:** `turn_manager.py:29` — `list[str]` allows post-construction mutation. Medium, non-blocking. Could use `tuple[str, ...]` but over-engineering for 2pt story.

**[DOC] Stale test docstring:** `tests/game/test_turn_manager.py:5` says "RED phase" but tests are GREEN. Low, non-blocking.

**[DOC] Misleading test docstring:** `tests/game/test_turn_manager.py:260` claims untested player scenario but tests alice (already submitted). Low, non-blocking.

**[TEST] [SIMPLE] Dead test file:** `tests/test_turn_manager.py` — 29/32 tests fail. HIGH, blocking. ~~Must delete.~~ RESOLVED: Deleted in commit `67e4db4`.

### Devil's Advocate

Let me argue this code is broken. The most dangerous issue is the dead test file — not because it's conceptually complex, but because it creates a false signal. A developer running `python -m pytest` on this branch sees 29 failures and has to figure out which failures are "expected" vs real. That's exactly the kind of noise that causes real regressions to hide. In CI, this would either block the build entirely (if CI runs the full suite) or — worse — someone configures CI to skip the old file, establishing a pattern of ignoring test failures.

Beyond the dead file, consider what happens when 10-2 (MessageComposer) or 10-3 (MultiplayerSession) consumes TurnManager. They'll receive a `TurnManager` instance and might reasonably do `tm.player_ids.append(new_player)` to handle a player joining mid-turn. The barrier count silently changes, and now the turn resolves with the wrong number of players. No error, no warning — just wrong behavior. The `list[str]` type actively invites this misuse. A `tuple[str, ...]` would raise `AttributeError` on `.append()` immediately.

Similarly, whitespace actions: a player submitting `"   "` (maybe they hit enter with spaces) gets their action recorded as whitespace. The MessageComposer in 10-2 would then format `[PARTY ACTIONS]\nalice: "   "` into the prompt, which the AI narrator receives as a blank action. The narrator might interpret this as "alice does nothing" or might hallucinate an action. Neither is correct — the system should have rejected the input.

The mutable default `actions: dict[str, str] = {}` — I said Pydantic v2 copies this per instance, and that's true. But what if someone refactors away from Pydantic? The `= {}` becomes a shared mutable default. It's a latent bug waiting for a refactor. `Field(default_factory=dict)` would be explicit and safe regardless of framework.

Thread safety: yes, this is a single-threaded game today. But the technical notes say "Consumed by MultiplayerSession (10-3)" — multiplayer implies multiple players submitting concurrently. If the architecture ever moves to async handlers per player connection, the TOCTOU in submit() becomes a real race condition. Not blocking today, but the architecture is walking toward it.

None of these devil's advocate concerns change my verdict — only the dead test file is HIGH. But the whitespace and mutability issues should be addressed before 10-3 (MultiplayerSession) ships.

**Handoff:** To Hawkeye (SM) for finish-story.

## Design Deviations

### Dev (implementation)
- No deviations from spec.

### TEA (test design)
- **Aligned tests to Architect spec over session AC wording**
  - Spec source: Architect design (team-lead relay)
  - Spec text: Session AC3 says "check_all_submitted() method returning boolean"
  - Implementation: Tests use `all_submitted` as a property per Architect spec, not a method
  - Rationale: Architect spec takes precedence over story summary wording; property is more Pythonic for a read-only boolean
  - Severity: minor
  - Forward impact: none — Architect and tests are aligned
- **submit() returns bool per Architect spec**
  - Spec source: Architect design (team-lead relay)
  - Spec text: Session AC2 says "transitions submit → pending if all submitted"
  - Implementation: Tests assert submit() returns True when barrier hit, False otherwise
  - Rationale: Return value eliminates need to check all_submitted after every submit — caller knows immediately
  - Severity: minor
  - Forward impact: none — matches Architect intent

### Reviewer (audit)
- **Aligned tests to Architect spec over session AC wording** → ✓ ACCEPTED by Reviewer: Architect spec is authoritative; property is more Pythonic than method for read-only boolean. Agrees with TEA reasoning.
- **submit() returns bool per Architect spec** → ✓ ACCEPTED by Reviewer: Return value is a clean API improvement. Caller gets immediate feedback without polling. Agrees with TEA reasoning.
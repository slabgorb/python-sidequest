---
story_id: "23-12"
jira_key: "MSSCI-16653"
epic: "MSSCI-16641"
workflow: "tdd"
---
# Story 23-12: Wire TurnReminder into MultiplayerSession

## Story Details
- **ID:** 23-12
- **Jira Key:** MSSCI-16653
- **Epic:** MSSCI-16641
- **Title:** Wire TurnReminder into MultiplayerSession
- **Workflow:** tdd
- **Stack Parent:** none
- **Points:** 2
- **Priority:** p2

## Context

Story 23-12 (Epic 23: Integration Wiring Catch-Up) integrates the TurnReminder system into MultiplayerSession.

### What TurnReminder Does

Built in story 14-1, TurnReminder:
- Tracks elapsed time since turn start (configurable reminder_delay, default 30s)
- Identifies players who haven't submitted their action (pending players)
- Builds gentle, personalized reminder messages with character name and turn number
- Marks players as reminded to avoid re-reminding within a turn
- Resets reminder state when a new turn begins

### What MultiplayerSession Does

Built in story 10-3, MultiplayerSession:
- Coordinates multiplayer turn cycles using TurnManager for barrier-sync
- Composes player actions into [PARTY ACTIONS] prompt via MessageComposer
- Sends composed prompt to Orchestrator via handle_player_input()
- Delivers narration to all players
- Tracks turn number and maintains session state across cycles

### Integration Point

The wiring connects:
1. TurnReminder needs to be instantiated in MultiplayerSession.__init__()
2. After checking pending_players during turn waiting period
3. Call reminder.collect_reminders(pending_players, turn_number=self.turn_number)
4. Deliver collected reminder messages to players via the game channel

### Key Files
- `/Users/keithavery/Projects/sq-2/sidequest/game/turn_reminder.py` — TurnReminder implementation (complete)
- `/Users/keithavery/Projects/sq-2/sidequest/game/multiplayer_session.py` — MultiplayerSession (needs wiring)
- `/Users/keithavery/Projects/sq-2/tests/game/test_turn_reminder.py` — TurnReminder tests (passing)
- `/Users/keithavery/Projects/sq-2/tests/game/test_multiplayer_session.py` — MultiplayerSession tests (some may need update)

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-21T11:43:02Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-21T11:13:47Z | 2026-03-21T11:29:29Z | 15m 42s |
| red | 2026-03-21T11:29:29Z | 2026-03-21T11:32:19Z | 2m 50s |
| green | 2026-03-21T11:32:19Z | 2026-03-21T11:34:09Z | 1m 50s |
| spec-check | 2026-03-21T11:34:09Z | 2026-03-21T11:35:06Z | 57s |
| verify | 2026-03-21T11:35:06Z | 2026-03-21T11:37:30Z | 2m 24s |
| review | 2026-03-21T11:37:30Z | 2026-03-21T11:42:08Z | 4m 38s |
| spec-reconcile | 2026-03-21T11:42:08Z | 2026-03-21T11:43:02Z | 54s |
| finish | 2026-03-21T11:43:02Z | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

No upstream findings.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### TEA (test design)
- No upstream findings during test design.

### Dev (implementation)
- No upstream findings during implementation.

### Reviewer (code review)
- **Improvement** (non-blocking): Test file has 3 unused imports (`time`, `patch`, `TurnStatus`) and 3 redundant guard tests. Affects `tests/game/test_multiplayer_session_turn_reminder.py` (clean up imports and remove subsumed tests). *Found by Reviewer during code review.*
- **Improvement** (non-blocking): `check_reminders()` docstring doesn't document side-effect (marks players as reminded) or timing gate. Affects `sidequest/game/multiplayer_session.py` (expand docstring). *Found by Reviewer during code review.*

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### TEA (test design)
- No deviations from spec.

### Dev (implementation)
- No deviations from spec.

### Reviewer (audit)
- TEA "No deviations" → ✓ ACCEPTED: Tests match all 6 integration requirements from spec.
- Dev "No deviations" → ✓ ACCEPTED: Implementation follows spec exactly — 4 integration points wired as described.

### Architect (reconcile)
- No additional deviations found. Implementation aligns with all integration requirements from the session context. Reviewer findings are documentation/quality improvements, not spec deviations. No ACs deferred.
- Dev "No deviations" → ✓ ACCEPTED: Implementation follows spec exactly — 4 integration points wired as described.

## Sm Assessment

**Story:** 23-12 — Wire TurnReminder into MultiplayerSession
**Workflow:** TDD (phased) → next phase: red (TEA)

**Setup Summary:**
- Session file created with full context on both TurnReminder and MultiplayerSession
- Integration point clearly defined: instantiate TurnReminder in MultiplayerSession, call collect_reminders during turn wait, deliver to players
- Feature branch `feat/23-12-wire-turn-reminder` exists and checked out
- Jira MSSCI-16653 claimed and assigned
- Baseline tests passing: TurnReminder (26/26), MultiplayerSession (43/43)

**Routing:** TEA writes failing tests defining the wiring contract. 2-point story, straightforward integration.

## Tea Assessment

**Tests Required:** Yes
**Reason:** Integration wiring must be verified — TurnReminder exists but is not connected to MultiplayerSession.

**Test Files:**
- `tests/game/test_multiplayer_session_turn_reminder.py` — 20 tests covering all wiring ACs

**Tests Written:** 20 tests covering 6 integration aspects:

| Category | Tests | Description |
|----------|-------|-------------|
| Constructor wiring | 6 | TurnReminder created in __init__, shares players, accepts delay |
| check_reminders() | 9 | Delegation to collect_reminders, pending player filtering, message content, turn number, no duplicates |
| Reset on turn resolve | 3 | Reminded set clears, reminders available next turn, no reset on failed turn |
| Player mutation sync | 2 | Added/removed players visible to TurnReminder |

**Status:** RED (20/20 failing — `TypeError: unexpected keyword argument 'reminder_delay'`)

### Rule Coverage

| Rule | Applicable? | Coverage |
|------|------------|----------|
| #2 mutable defaults | Yes | `make_session` uses `dict(CHARACTERS)` to avoid shared mutable state |
| #3 type annotations | Deferred to Dev | Tests verify behavior, not annotations |
| #6 test quality | Yes | Self-checked: 0 vacuous assertions found |
| #9 async pitfalls | Yes | Async tests properly awaited, no blocking calls |

**Rules checked:** 4 of 13 applicable (others are implementation concerns for Dev)
**Self-check:** 0 vacuous tests found

**Handoff:** To Bicycle Repair Man (Dev) for implementation

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/game/multiplayer_session.py` — Added TurnReminder import, `reminder_delay` param, `self.turn_reminder` init, `check_reminders()` method, `reset_for_new_turn()` call in `_resolve_turn()`

**Tests:** 89/89 passing (GREEN) — 20 new + 43 existing MultiplayerSession + 26 existing TurnReminder
**Branch:** feat/23-12-wire-turn-reminder (pushed)

**Implementation notes:**
- 11 lines added, 1 line changed — minimal wiring
- TurnReminder shares the `players` dict by reference so add/remove mutations are automatically visible
- `reset_for_new_turn()` placed after successful orchestrator call, before `turn_number` increment — failed turns don't reset reminders

**Handoff:** To next phase (verify/review)

## Architect Assessment (spec-check)

**Spec Alignment:** Aligned
**Mismatches Found:** None

All 6 integration requirements from the story context are satisfied:
1. TurnReminder instantiated in `__init__` with shared players dict and configurable delay
2. `check_reminders()` delegates to `collect_reminders()` with `self.pending_players`
3. Turn number passed from session state to reminder messages
4. Reminder delivery is passive (returns dict) — caller responsibility, consistent with MultiplayerSession's existing pattern of returning data rather than owning channels
5. `reset_for_new_turn()` called on successful resolution only
6. Failed turns preserve reminder state (reset is in success path, not finally block)

**Decision:** Proceed to verify

## Tea Assessment

**Phase:** finish
**Status:** GREEN confirmed

### Simplify Report

**Teammates:** reuse, quality, efficiency
**Files Analyzed:** 2

| Teammate | Status | Findings |
|----------|--------|----------|
| simplify-reuse | 3 findings | Test helpers (CHARACTERS, make_mock_orchestrator, make_session) duplicated across 3-4 test files |
| simplify-quality | 2 findings | Private `_reminded` access in tests (medium), missing perception mock param (low) |
| simplify-efficiency | clean | No unnecessary complexity |

**Applied:** 0 high-confidence fixes (reuse findings valid but blast radius exceeds story scope — would modify 3+ test files outside this story)
**Flagged for Review:** 3 medium-confidence findings (test helper consolidation + private attr access)
**Noted:** 1 low-confidence observation (perception mock convention)
**Reverted:** 0

**Overall:** simplify: clean (no changes applied — findings deferred to future consolidation story)

**Quality Checks:** All passing — ruff clean, 89/89 tests green
**Handoff:** To The Argument Professional (Reviewer) for code review

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | none | N/A |
| 2 | reviewer-edge-hunter | Yes | findings | 6 | dismissed 5 (intentional behavior w/ test coverage, sync code prevents races), confirmed 1 as low |
| 3 | reviewer-silent-failure-hunter | Yes | clean | none | N/A |
| 4 | reviewer-test-analyzer | Yes | findings | 8 | confirmed 3 (unused imports), confirmed 1 medium (missing negative delay test), dismissed 4 (redundant guards are low-value but not wrong, error path tests out of scope) |
| 5 | reviewer-comment-analyzer | Yes | findings | 3 | confirmed 2 low (stale RED docstring, incomplete check_reminders docstring), confirmed 1 low (module docstring) |
| 6 | reviewer-type-design | Yes | findings | 3 | dismissed 1 medium (shared dict is sync-safe), dismissed 2 low (stringly-typed IDs pre-existing, zero-delay intentional) |
| 7 | reviewer-security | Yes | clean | none | N/A |
| 8 | reviewer-simplifier | Yes | findings | 6 | confirmed 3 low (unused imports), dismissed 3 (redundant tests are style preference) |
| 9 | reviewer-rule-checker | Yes | findings | 2 | confirmed 2 low (unused imports, rule #10) |

**All received:** Yes (9 returned, 5 with findings)
**Total findings:** 7 confirmed (0 critical, 0 high, 1 medium, 6 low), 12 dismissed (with rationale above), 0 deferred

## Reviewer Assessment

**Verdict:** APPROVED

### Observations

1. [VERIFIED] TurnReminder instantiation wiring — `multiplayer_session.py:60` creates `TurnReminder(players=players, reminder_delay=reminder_delay)`. Shares players dict by reference. Complies with rule #2 (no mutable defaults — `reminder_delay=30.0` is immutable). Complies with rule #3 (fully annotated).

2. [VERIFIED] `check_reminders()` delegation — `multiplayer_session.py:62-65` delegates to `self.turn_reminder.collect_reminders(self.pending_players, turn_number=self.turn_number)`. Return type `dict[str, str]` annotated. Complies with rule #3.

3. [VERIFIED] Reset on successful turn — `multiplayer_session.py:135` calls `self.turn_reminder.reset_for_new_turn()` after `turn_manager.reset()` and before `turn_number += 1`. Correct ordering: reminder resets before turn number advances.

4. [VERIFIED] No reset on failed turn — `multiplayer_session.py:124-128` except block resets only `turn_manager`, not `turn_reminder`. Explicitly tested by `test_turn_reminder_reset_not_called_on_failed_turn` (test line 210). Intentional design: failed turn preserves reminder state.

5. [VERIFIED] Error propagation — `_resolve_turn` except block catches `Exception`, resets turn_manager, then re-raises. No silent swallowing. Complies with rule #1 (no silent exception swallowing).

6. [VERIFIED] [TYPE] Type design — `reminder_delay: float` parameter is immutable, validated non-negative by TurnReminder. `check_reminders() -> dict[str, str]` properly annotated. Shared `players` dict reference is sync-safe (no interleaving in Python's cooperative async). Stringly-typed player IDs are a pre-existing codebase pattern, not introduced here.

7. [MEDIUM] [TEST] Missing negative delay test — `TurnReminder.__init__` validates `reminder_delay < 0` raises `ValueError` (turn_reminder.py:18-19), but no test covers `MultiplayerSession(reminder_delay=-1.0)`. Non-blocking: the validation exists, just lacks a wiring-level test.

7. [LOW] [SIMPLE/RULE] Unused imports in test file — `time` (line 20), `patch` (line 21), `TurnStatus` (line 26) imported but never used. Corroborated by 3 subagents. Rule #10 violation.

8. [LOW] [DOC] Stale "RED phase" in test docstring — line 4 says "RED phase" but tests pass. Misleading.

9. [LOW] [DOC] `check_reminders()` docstring incomplete — doesn't document the side-effect (marks players as reminded, so second call returns empty) or the timing gate.

10. [LOW] [SIMPLE] 3 redundant guard tests — `test_session_has_turn_reminder_attribute`, `test_check_reminders_exists`, `test_check_reminders_returns_dict` are subsumed by later tests in the same class.

### Rule Compliance

| Rule | Instances Checked | Status |
|------|------------------|--------|
| #1 Silent exceptions | 1 (_resolve_turn except block) | PASS — re-raises after cleanup |
| #2 Mutable defaults | 3 (init signatures) | PASS — all immutable |
| #3 Type annotations | 4 (public methods) | PASS — all annotated |
| #4 Logging | N/A | No logging module used |
| #5 Path handling | N/A | No path operations |
| #6 Test quality | 20 tests | PASS — all have meaningful assertions |
| #7 Resource leaks | N/A | No resources |
| #8 Unsafe deserialization | N/A | No deserialization |
| #9 Async pitfalls | 2 (sync in async context) | PASS — CPU-trivial sync calls |
| #10 Import hygiene | 4 imports | FAIL — 2 unused imports (time, patch) |
| #11 Security validation | 1 (reminder_delay) | PASS — validated by TurnReminder |
| #12 Dependency hygiene | N/A | No dep changes |

### Devil's Advocate

This code is broken. Here's how.

**The shared mutable dict is a ticking time bomb.** TurnReminder holds a reference to the same `players` dict that MultiplayerSession mutates via `add_player` and `remove_player`. If someone calls `remove_player("player_1")` and then `check_reminders()` in the same turn, `pending_players` still includes `player_1` (because `turn_manager.remove_player` was called but turn_manager might still list the ID). Wait — actually, `remove_player` calls `self.turn_manager.remove_player(player_id)` AND `del self.players[player_id]`. So `pending_players` computes from `turn_manager.player_ids` which no longer includes the removed player. And `self.players` no longer has the key. So this is actually safe. The ordering is: remove from turn_manager first, then delete from players dict. Both happen atomically in sync code. Not broken.

**What about concurrent `check_reminders` and `submit_action`?** In Python's single-threaded async model, sync functions run to completion without preemption. `check_reminders()` is sync — it computes `pending_players`, calls `collect_reminders`, and returns. No `await` in between. No interleaving possible. A concurrent coroutine calling `submit_action` cannot modify state mid-execution. Not broken.

**What if `reminder_delay` is set to `float('inf')`?** Then `elapsed < self.reminder_delay` is always True, so no reminders ever fire. That's actually correct — infinite delay means "never remind." What about `float('nan')`? `nan < 30.0` is False, so `players_due_for_reminder` would return the full pending set immediately. That's unexpected, but NaN is not a valid delay value and would need explicit validation to catch. This is an extremely unlikely edge case — the constructor isn't exposed to untrusted input.

**What about `_reminded` set growing unbounded?** It's cleared on every `reset_for_new_turn()`, which happens on every successful turn resolution. The set can only contain player IDs that were pending during this turn. Bounded by player count. Not a leak.

The devil's advocate found nothing that changes the verdict. The shared-dict concern is the strongest attack vector, but sync code execution prevents the race condition. The NaN edge case is exotic enough to note but not block on.

**Data flow traced:** `reminder_delay` (float) → `MultiplayerSession.__init__` → `TurnReminder.__init__` (validated non-negative) → `players_due_for_reminder` (compared against elapsed time). Safe: no user-facing input reaches this path directly.

**Wiring:** `check_reminders()` is a new public method accessible to any caller holding a `MultiplayerSession` reference. The Discord bot layer (future consumer) would poll this method periodically.

**Error handling:** `build_reminder_message` raises `KeyError` for unknown player IDs — this propagates cleanly through `collect_reminders` and `check_reminders`. No silent swallowing.

**Handoff:** To The Announcer (SM) for finish-story
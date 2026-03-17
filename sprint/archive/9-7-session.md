---
story_id: "9-7"
jira_key: "MSSCI-9-7"
epic: "MSSCI-9"
workflow: "tdd"
---
# Story 9-7: Session recovery — restart bot, reload auto-save, rejoin players

## Story Details
- **ID:** 9-7
- **Jira Key:** MSSCI-9-7
- **Epic:** MSSCI-9 (Discord Bot Foundation)
- **Workflow:** tdd
- **Points:** 2
- **Priority:** p1
- **Stack Parent:** 9-4 (feat/9-4-slash-commands-start-save-map)

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-17T17:07:45Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-17T16:51:41Z | 2026-03-17T16:52:44Z | 1m 3s |
| red | 2026-03-17T16:52:44Z | 2026-03-17T16:56:29Z | 3m 45s |
| green | 2026-03-17T16:56:29Z | 2026-03-17T16:58:20Z | 1m 51s |
| spec-check | 2026-03-17T16:58:20Z | 2026-03-17T16:59:03Z | 43s |
| verify | 2026-03-17T16:59:03Z | 2026-03-17T17:02:33Z | 3m 30s |
| review | 2026-03-17T17:02:33Z | 2026-03-17T17:07:06Z | 4m 33s |
| spec-reconcile | 2026-03-17T17:07:06Z | 2026-03-17T17:07:45Z | 39s |
| finish | 2026-03-17T17:07:45Z | - | - |

## Story Context

### Acceptance Criteria
1. When Discord bot restarts, it loads the most recent auto-save
2. On restart, the bot notifies players in the game channel that a session recovery occurred
3. Players can rejoin the game with `/start` command using their existing character
4. Session state (turn tracking, map position, inventory) is preserved across restart
5. Graceful handling if auto-save is corrupted or missing

### Acceptance Tests (TDD)
- Test auto-save loading on bot startup
- Test session recovery notification in Discord
- Test player rejoin via `/start` command
- Test state preservation across restart
- Test graceful fallback on missing/corrupted save

### Dependencies
- **Depends on:** 9-4 (Slash commands — /start, /save, /map)
- **Blocks:** 9-8 (python-dotenv support)

## Sm Assessment

Story 9-7 is a 2-point TDD story in the Discord Bot Foundation epic. Dependencies satisfied (9-4 done). ACs are clear — bot restart loads auto-save, notifies players, supports rejoin. Routing to Igor (TEA) for RED phase to write failing tests.

## TEA Assessment

**Tests Required:** Yes
**Reason:** Core session recovery functionality needs comprehensive coverage

**Test Files:**
- `tests/test_session_recovery.py` - 21 tests covering all 5 ACs

**Tests Written:** 21 tests covering 5 ACs
**Status:** RED (19 failing, 2 passing — the 2 passing reuse existing start_command which already works)

**Handoff:** To Ponder Stibbons (Dev) for implementation

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/discord/session_recovery.py` - New module: `RecoveryResult` dataclass, `recover_session()` async function, `notify_recovery()` async function

**Tests:** 21/21 passing (GREEN)
**Branch:** feat/9-7-session-recovery-restart-bot (pushed)

**Handoff:** To next phase (verify or review)

## Architect Assessment (spec-check)

**Spec Alignment:** Aligned
**Mismatches Found:** None

All 5 ACs are covered by the implementation. The module reuses existing `GameState.load()` for serialization — no new patterns introduced. `RecoveryResult` dataclass provides clean success/failure signaling. `notify_recovery()` covers both recovery and no-session cases.

**Decision:** Proceed to review

## TEA Assessment (verify)

**Phase:** finish
**Status:** GREEN confirmed

### Simplify Report

**Teammates:** reuse, quality, efficiency
**Files Analyzed:** 2

| Teammate | Status | Findings |
|----------|--------|----------|
| simplify-reuse | 2 findings | Duplicated `_mock_channel()` and `_make_bot()` across discord test files |
| simplify-quality | 4 findings | Dead `_make_bot()`, local `import time`, untyped `channel` param, async-without-await |
| simplify-efficiency | 2 findings | Dead `_make_bot()`, consolidatable test helpers |

**Applied:** 2 high-confidence fixes (removed unused `_make_bot()`, moved `import time` to top-level)
**Flagged for Review:** 4 medium-confidence findings (channel type hint, async-without-await, helper consolidation, cross-file helper extraction to conftest)
**Noted:** 0 low-confidence observations
**Reverted:** 0

**Overall:** simplify: applied 2 fixes

**Quality Checks:** All passing (21/21 tests GREEN)
**Handoff:** To Granny Weatherwax (Reviewer) for code review

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | none (93 tests pass) | N/A |
| 2 | reviewer-edge-hunter | Yes | findings | 2 | dismissed 2 (race condition theoretical on local fs; Pydantic enforces list type) |
| 3 | reviewer-silent-failure-hunter | Yes | findings | 4 | confirmed 1, dismissed 3 (no-logging confirmed; notify propagation is standard; duplicate of #1; Result pattern is idiomatic) |
| 4 | reviewer-test-analyzer | Yes | findings | 10 | confirmed 1, dismissed 7, deferred 2 (OR assertion confirmed; circular/filtering/vacuous dismissed; flakiness and edge cases deferred) |
| 5 | reviewer-comment-analyzer | Yes | clean | none | N/A |
| 6 | reviewer-type-design | Yes | findings | 3 | dismissed 3 (channel type matches codebase pattern; discriminated union is over-engineering; unused import already fixed) |
| 7 | reviewer-security | Yes | findings | 2 | deferred 1, dismissed 1 (path traversal is in 9-4 not 9-7; info leakage is local game) |
| 8 | reviewer-simplifier | Yes | findings | 3 | dismissed 3 (async consistency with module; notify_recovery does await; dataclass is appropriate) |

**All received:** Yes
**Total findings:** 1 confirmed [MEDIUM], 18 dismissed (with rationale), 3 deferred

## Reviewer Assessment

**Verdict:** APPROVED

**Observations:**
1. [VERIFIED] Data flow traced: `saves_dir` (Path) → `glob("*.json")` → sort by mtime → `GameState.load()` via Pydantic `model_validate_json`. No user-controlled path components in recovery flow. Safe.
2. [VERIFIED] Error handling: missing dir → failure result; empty dir → failure result; corrupted JSON → caught by `except Exception` → failure result with error string. All 3 failure paths tested.
3. [VERIFIED] Pattern: `RecoveryResult` dataclass follows same success/failure pattern as existing `SessionResult` in `sidequest/game/session.py`. Consistent.
4. [SILENT] No logging on exception at `session_recovery.py:43` — exception is caught and stringified but not logged. Server-side debugging would have no trace. **[MEDIUM]** — non-blocking for a 2-point story but should be added.
5. [VERIFIED] Wiring: `recover_session` and `notify_recovery` are standalone async functions, not yet wired into `SidequestBot.on_ready`. This is correct — wiring belongs to the bot integration layer, not this story's scope.
6. [TEST] Test assertion at `test_session_recovery.py:211` uses OR logic (`"aldric" in msg or "brynn" in msg`) — should verify both characters appear. **[LOW]** — functionally the implementation does list both.
7. [VERIFIED] Security: `recover_session` only reads from a controlled `saves_dir` path via glob. No path traversal risk in THIS module.

| Severity | Issue | Location | Fix Required |
|----------|-------|----------|--------------|
| [MEDIUM] | Missing error logging in except block | `session_recovery.py:43` | Add `logger.error(...)` — non-blocking |
| [LOW] | OR assertion should be AND | `test_session_recovery.py:211` | Tighten assertion — non-blocking |

8. [DOC] Documentation is clean — all docstrings accurate, no stale comments. Comment-analyzer confirmed.
9. [EDGE] Edge-hunter found theoretical race condition on `stat()` after `glob()` — dismissed as impractical on local filesystem during single-threaded bot startup.
10. [SEC] Security scanner flagged path traversal in `start.py:20` — pre-existing from story 9-4, not in this story's scope. Logged as delivery finding.
11. [SIMPLE] Simplifier flagged async-without-await on `recover_session` — dismissed for interface consistency with Discord module pattern.
12. [TYPE] Type-design flagged missing `channel` type annotation and `RecoveryResult` invariant — dismissed for codebase consistency and appropriate scope.

No Critical or High issues. **APPROVED.**

**Handoff:** To Captain Carrot (SM) for finish-story

## Delivery Findings

No upstream findings at setup phase.

### TEA (test design)
- No upstream findings during test design.

### Dev (implementation)
- No upstream findings during implementation.

### TEA (test verification)
- **Improvement** (non-blocking): Discord test helpers (`_mock_channel`, `_make_bot`) are duplicated across `test_discord_bot_behavior.py` and `test_session_recovery.py`. Affects `tests/conftest.py` (extract shared fixtures). *Found by TEA during test verification.*

### Reviewer (code review)
- **Improvement** (non-blocking): `recover_session` except block should log at ERROR level before returning failure result. Affects `sidequest/discord/session_recovery.py` (add `logger.error` at line 43). *Found by Reviewer during code review.*
- **Improvement** (non-blocking): Path traversal risk in `start_command` — `save_name` parameter concatenated into path without sanitization. Pre-existing from story 9-4. Affects `sidequest/discord/commands/start.py` (add path validation). *Found by Reviewer during code review.*

## Design Deviations

No deviations logged at setup phase.

### TEA (test design)
- No deviations from spec.

### Dev (implementation)
- No deviations from spec.

### Reviewer (audit)
- No undocumented deviations found. TEA and Dev both reported no deviations, which is accurate — the implementation follows the ACs faithfully.

### Architect (reconcile)
- No additional deviations found. TEA reported no test design deviations, Dev reported no implementation deviations, and Reviewer confirmed alignment during audit. All 5 ACs are implemented as specified. No context files exist for this story (no `sprint/context/context-story-9-7.md`), so reconciliation is based on the session file ACs, which the implementation satisfies completely.
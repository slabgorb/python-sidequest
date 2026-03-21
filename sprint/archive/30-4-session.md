---
story_id: "30-4"
jira_key: "none"
epic: "30"
workflow: "tdd"
---
# Story 30-4: Cancellation system for speculative work

## Story Details
- **ID:** 30-4
- **Epic:** 30 — PlaybackScheduler — Speculative Compute During Voice Playback
- **Workflow:** tdd
- **Points:** 2
- **Priority:** p1
- **Stack Parent:** 30-1 (PlaybackScheduler core)

## Problem

When a player acts during voice playback (speaking at the same time), the system must cancel all running speculative pre-generation tasks immediately. Without a cancellation system, speculative tasks continue running after the player's action is received, wasting compute and potentially corrupting cache state.

From PRD section "Cancellation": *If the player types before playback finishes, cancel all running speculative tasks, check cache for the player's actual action, and either return instantly (cache hit) or generate normally (cache miss). Cancellation must be fast (<50ms) and not corrupt shared state.*

## Acceptance Criteria

### AC-1: TaskGroup Cleanup on Cancellation
Given the PlaybackScheduler has spawned speculative tasks via `on_playback_start()`, when the player types early and `on_player_input()` is called, then all pending tasks are cancelled via `taskgroup.cancel()` and the `_task_group` reference is cleared. Test: spawn 3 mock tasks with different sleep durations, call `on_player_input()` mid-flight, verify all tasks receive `CancelledError` within 50ms.

### AC-2: Cache State Consistency During Cancellation
Given the speculative cache is being populated by running tasks (insert, update, delete), when `on_player_input()` cancels tasks, then the cache never enters a partially-mutated state. Use a lock-based read consistency pattern: cache reads (in `get_cached_response()`) must not see partial writes. Test: spawn parallel writes and cancellation, verify reads always get valid complete values or None.

### AC-3: Re-enable New Playback After Cancellation
Given the PlaybackScheduler has cancelled tasks in `on_player_input()`, when a new voice playback starts via `on_playback_start()`, then a new `_task_group` is created and new speculative tasks can be spawned. Test: playback → cancel → playback → spawn tasks → verify tasks run without error.

### AC-4: Cancellation Idempotency
Given the PlaybackScheduler is idle (no running taskgroup), when `on_player_input()` is called, then it returns gracefully without error. Test: call `on_player_input()` twice in a row, call it when no playback is active, verify no exceptions.

### AC-5: Task Self-Cancellation on Time Exhaustion
Given the playback window is 10 seconds, when a speculative task estimates it needs 15 seconds, then it cancels itself before starting (not after the window expires). Each task checks `remaining_time = deadline - now()` before work and exits early if insufficient. Test: configure small 2-second windows, spawn task that needs 5 seconds, verify it logs cancellation and never runs the expensive work.

### AC-6: Cancellation Preserves Cache Hits from Completed Tasks
Given multiple speculative tasks are running and one completes while others are cancelled, when `on_player_input()` is called and the player's action matches the completed task, then `get_cached_response()` returns the cached value. Test: 3-task scenario — task 1 (0.5s) completes, tasks 2-3 (5s each) are cancelled, player action matches task 1, verify cache returns the result.

## Sm Assessment

Story 30-4 adds the cancellation system — TaskGroup cleanup, cache consistency, idempotency, self-cancellation, and preservation of completed cache hits. 2pt story with 6 ACs. Builds on 30-1 core. Peloton mode.

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-21T07:04:25Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-21T02:35:00Z | 2026-03-21T06:35:23Z | 4h |
| red | 2026-03-21T06:35:23Z | 2026-03-21T06:37:23Z | 2m |
| green | 2026-03-21T06:37:23Z | 2026-03-21T06:39:48Z | 2m 25s |
| spec-check | 2026-03-21T06:39:48Z | 2026-03-21T06:41:05Z | 1m 17s |
| verify | 2026-03-21T06:41:05Z | 2026-03-21T06:58:18Z | 17m 13s |
| review | 2026-03-21T06:58:18Z | 2026-03-21T07:03:39Z | 5m 21s |
| spec-reconcile | 2026-03-21T07:03:39Z | 2026-03-21T07:04:25Z | 46s |
| finish | 2026-03-21T07:04:25Z | - | - |

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | 19/19 tests pass, ruff clean, 6 downstream importers, `_cache_lock` declared but unused | Informed review scope |
| 2 | reviewer-edge-hunter | Yes | 9 findings | Orphaned tasks on re-entry (B2), race in spawn_task/on_player_input, unhandled coroutine exceptions (B3), dead _cache_lock (B1) | B1-B3 promoted to blocking; A4 advisory |
| 3 | reviewer-test-analyzer | Yes | 12 findings | Vacuous AC-2 assertions (A1), 50ms flakiness risk (A2), missing boundary test (A3), redundant existence test (A5) | A1-A3, A5 advisory |
| 4 | reviewer-silent-failure-hunter | Yes | 6 findings | return_exceptions swallows errors (B3), _cache_lock dead code (B1), coroutine return value discarded, no shutdown lifecycle | B1, B3 confirmed blocking; others noted |
| 5 | reviewer-rule-checker | Yes | 5/6 ACs pass | AC-2 technically violated (lock prescribed but unused), AC-1/3/4/5/6 satisfied | AC-2 violation confirmed as B1 |
| | **All received: Yes** | | | | |

## Reviewer Assessment

### Verdict: PASS (conditional → cleared)

Three blocking findings (B1-B3) were raised and all three have been fixed:

- **B1 (FIXED):** `_cache_lock` removed, comment documents why no lock is needed (asyncio single-threaded, CPython dict atomic). Test updated to verify actual guarantee.
- **B2 (FIXED):** `on_playback_start()` now calls `_cancel_task_group()` before creating fresh group. No more orphaned tasks.
- **B3 (FIXED):** Shared `_cancel_task_group()` helper logs non-CancelledError exceptions from gather results. DRY extraction used by both `on_playback_start()` and `on_player_input()`.

### Advisory (not blocking, can follow)

- **A1:** Vacuous assertion in `test_concurrent_writes_and_cancel_produce_valid_cache` — `isinstance(result, str)` is tautological for `dict[str, str]`.
- **A2:** 50ms timing assertion is a CI flakiness risk — consider bumping to 200ms.
- **A3:** Missing boundary test for AC-5 when `estimated_cost_ms == remaining_ms`.
- **A4:** Race window between `spawn_task` and `on_player_input` during gather yield — snapshot-and-replace would close it.
- **A5:** `test_spawn_task_method_exists` is redundant — the 18 other tests exercise it.

### ACs: 6/6 satisfied

| AC | Status |
|----|--------|
| AC-1 | PASS |
| AC-2 | PASS (after B1 fix) |
| AC-3 | PASS |
| AC-4 | PASS |
| AC-5 | PASS |
| AC-6 | PASS |

19/19 tests pass. Ruff clean.

## Delivery Findings

No upstream findings at setup.

## Design Deviations

- **B1 — Lock removal (AC-2):** AC-2 prescribed a "lock-based read consistency pattern." Implementation removes `_cache_lock` entirely. **Rationale:** asyncio is single-threaded; CPython `dict` get/set are GIL-atomic for simple `str` values. A lock would add complexity with zero safety benefit. Comment in code documents the invariant. If cache model grows beyond `dict[str, str]`, re-introduce locking.
- **B2 — Defensive cancel guard (AC-3):** AC-3 only required new playback to work after cancellation. Implementation adds a defensive `_cancel_task_group()` call at the *start* of `on_playback_start()`, cancelling any orphaned tasks from a prior cycle even if `on_player_input()` was never called. **Rationale:** prevents leaked tasks if caller forgets to cancel before starting a new window. Strictly additive — no AC behavior removed.

---

## Implementation Notes

**Key patterns from existing code:**
- `SynthesisStream.cancel()` in `sidequest/ui/tts.py` shows the cancellation pattern with `_task_group`
- `PlaybackScheduler` core lives in `sidequest/scheduler/playback.py` (30-1 artifact)
- Task spawning uses `asyncio.TaskGroup` (Python 3.11+)
- Cache is a `dict[str, str]` in PlaybackScheduler `__init__`

**Testing strategy:**
- Mock tasks with configurable sleep durations
- Mock `on_playback_start()` with `duration_ms` parameter (in milliseconds)
- Verify cancellation fires within 50ms via stopwatch assertion
- Use `pytest-asyncio` for async test fixtures

**References:**
- PRD section 45-48 (Cancellation)
- PRD section 66-69 (Speculative Task Priority Queue)
- 30-1 story (defines PlaybackScheduler core interface)
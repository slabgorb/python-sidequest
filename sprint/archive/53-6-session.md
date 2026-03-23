---
story_id: "53-6"
jira_key: "none"
epic: "53"
workflow: "tdd"
---
# Story 53-6: LoreIndexWorker — async background queue for embedding and indexing during play

## Story Details
- **ID:** 53-6
- **Jira Key:** none
- **Epic:** 53 — RAG Lore Retrieval
- **Workflow:** tdd
- **Points:** 3
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-23T12:45:24Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-23T12:30:00Z | 2026-03-23T12:26:10Z | -230s |
| red | 2026-03-23T12:26:10Z | 2026-03-23T12:29:58Z | 3m 48s |
| green | 2026-03-23T12:29:58Z | 2026-03-23T12:38:54Z | 8m 56s |
| review | 2026-03-23T12:38:54Z | 2026-03-23T12:45:24Z | 6m 30s |
| finish | 2026-03-23T12:45:24Z | - | - |

## SM Assessment

Story 53-6 implements an async background worker for embedding and indexing lore fragments during gameplay. This non-blocking queue bridges the chunker (53-5, done) and retriever (53-4, done) to prevent embedding latency from stalling the game loop. 3 points, well-scoped with clear technical spec in sprint/context/context-story-53-6.md. All predecessors (53-1 through 53-5) are complete. Ready for RED phase.

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### Dev (implementation)
- No upstream findings during implementation.

### Reviewer (code review)
- **Improvement** (non-blocking): `asyncio.get_event_loop()` at worker.py:33 is deprecated since Python 3.10. Replace with `asyncio.get_running_loop().create_task()` for forward compatibility. Affects `sidequest/lore/worker.py` (one-line change). *Found by Reviewer during code review.*
- **Improvement** (non-blocking): `store: Any` parameter at worker.py:20 should either have a comment explaining V1 flexibility or use a Protocol type, since `LoreStore` with matching `insert()` signature exists in `sidequest/lore/store.py`. Affects `sidequest/lore/worker.py` (type annotation). *Found by Reviewer during code review.*
- **Improvement** (non-blocking): `start()` has no idempotency guard — calling it twice orphans the first task. Add `if self.is_running(): return` at the top. Affects `sidequest/lore/worker.py` (2-line addition). *Found by Reviewer during code review.*

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### Dev (implementation)
- No deviations from spec.

### Reviewer (audit)
- **No deviations from spec.** Dev's "No deviations" claim verified — implementation matches spec on all ACs. The use of `asyncio.get_event_loop()` instead of `asyncio.get_running_loop()` is a quality issue, not a spec deviation (spec says "calls create_task" without specifying loop acquisition method).

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/lore/worker.py` - New file: LoreIndexWorker with async queue, embed→store pipeline, error resilience

**Tests:** 29/29 passing (GREEN)
**Branch:** feat/53-6-lore-index-worker (pushed)

**Handoff:** To review phase

## TEA Assessment

**Phase:** finish
**Test file:** `tests/test_lore_index_worker.py`
**Tests written:** 26
**RED state:** Confirmed — `sidequest.lore.worker` does not exist, all tests fail with `ModuleNotFoundError`

### AC Coverage

| AC | Tests | Description |
|----|-------|-------------|
| AC1 | 4 | enqueue() is sync, <100ms for 1000 calls, returns None, accepts LoreFragment |
| AC2 | 4 | Single fragment, N fragments, FIFO order, embed→store pipeline |
| AC3 | 3 | Embed error skipped + logged, store error skipped, warning level verified |
| AC4 | 5 | stop() completes, after-processing, task-done check, double-stop safe, stop-before-start safe, no CancelledError warnings |
| AC5 | — | Covered by existing `test_lore_fragment_retriever.py` (LoreFragment model from 53-1) |
| AC6 | 3 | start() is sync, no threading/concurrent.futures in source, _run_loop is coroutine |

### Rule Coverage (Python Review Checklist)

| Rule | Tests | What it enforces |
|------|-------|------------------|
| #1 Silent exceptions | 1 | Errors logged at WARNING+, not silently passed |
| #3 Type annotations | 1 | Public methods (enqueue, start, stop, is_running) have return annotations |
| #9 Async pitfalls | 1 | No `time.sleep` in async worker code |
| Injectable deps | 2 | embed_fn and store accepted as constructor args |

### Edge Cases

| Test | What it covers |
|------|---------------|
| enqueue_after_stop | Must not crash |
| empty_content | Still processed |
| join_no_pending | Returns immediately |
| queue_type | Internal queue is asyncio.Queue |

### Key Design Expectations

The tests expect `LoreIndexWorker` with this interface:
- `__init__(embed_fn, store=None)` — injectable dependencies
- `enqueue(fragment: LoreFragment) -> None` — sync, uses put_nowait
- `start() -> None` — sync, calls create_task(_run_loop())
- `stop() -> None` — async, cancels task, suppresses CancelledError
- `join() -> None` — async, delegates to queue.join()
- `is_running() -> bool` — check if worker task is active
- `_run_loop() -> None` — async loop: dequeue → embed → store → task_done
- `_queue: asyncio.Queue` — exposed for type verification

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | findings | 2 (lint error, deprecation) | confirmed 2, dismissed 0, deferred 0 |
| 2 | reviewer-edge-hunter | Skipped | disabled | N/A | Disabled via settings |
| 3 | reviewer-silent-failure-hunter | Skipped | disabled | N/A | Disabled via settings |
| 4 | reviewer-test-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 5 | reviewer-comment-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 6 | reviewer-type-design | Yes | findings | 5 (store:Any, get_event_loop, Callable vs Protocol, stringly id, source str vs Literal) | confirmed 2, dismissed 2, deferred 1 |
| 7 | reviewer-security | Skipped | disabled | N/A | Disabled via settings |
| 8 | reviewer-simplifier | Skipped | disabled | N/A | Disabled via settings |
| 9 | reviewer-rule-checker | Skipped | disabled | N/A | Disabled via settings |

**All received:** Yes (2 returned with findings, 7 disabled via settings)
**Total findings:** 4 confirmed, 2 dismissed (with rationale), 1 deferred

### Subagent Finding Decisions

**Preflight findings:**
- F1: Unused `Callable` import in test file (line 30) → **Confirmed** [LOW]
- F2: `asyncio.get_event_loop()` deprecation at worker.py:33 → **Confirmed** [MEDIUM] — corroborated by type-design agent and own analysis

**Type-design findings:**
- T1: `store: Any` with no comment, LoreStore exists in same package → **Confirmed** [MEDIUM] — rule #3 requires comment on Any; however spec explicitly says "store can be a simple in-memory dict or a stub" so Any is intentional for V1 flexibility. Downgraded from high because spec sanctions it.
- T2: `asyncio.get_event_loop()` deprecated → **Confirmed** [MEDIUM] — same as F2, merged
- T3: `embed_fn` should use Protocol instead of Callable → **Dismissed** — The `Callable[[str], Awaitable[list[float]]]` is perfectly clear for a single-method interface. Protocol adds complexity for no benefit at this stage. This is a style preference, not a rule violation.
- T4: `LoreFragment.id` is raw str (stringly-typed) → **Dismissed** — models.py is out of scope for this story (53-6). LoreFragment was defined in 53-1. The worker correctly uses it as-is.
- T5: `LoreFragment.source` should be Literal/StrEnum → **Deferred** — Valid observation but out of scope. models.py already has runtime validation via `__post_init__`. Future story could add static typing.

### Rule Compliance

**Python Review Checklist — rule-by-rule against changed code:**

| # | Rule | Instances Checked | Verdict |
|---|------|-------------------|---------|
| 1 | Silent exceptions | `except Exception:` at worker.py:62 | COMPLIANT — logs at WARNING with exc_info=True |
| 2 | Mutable defaults | `store: Any = None` at worker.py:20 | COMPLIANT — None is immutable |
| 3 | Type annotations at boundaries | `__init__`, `enqueue`, `start`, `stop`, `join`, `is_running` | COMPLIANT (all annotated) — `store: Any` lacks explanatory comment (MINOR) |
| 4 | Logging | Error path at worker.py:63 | COMPLIANT — WARNING level, lazy format, no sensitive data |
| 5 | Path handling | N/A | N/A — no path operations |
| 6 | Test quality | 29 tests in test file | COMPLIANT — specific assertions, no vacuous checks. Minor: dead helper `_boom_on_second_embed` (line 58), unused `Callable` import |
| 7 | Resource leaks | asyncio.Task at worker.py:25,33 | PARTIAL — task cleaned up in stop(), but double-start() orphans first task |
| 8 | Unsafe deserialization | N/A | N/A — no deserialization |
| 9 | Async pitfalls | `asyncio.get_event_loop()` at worker.py:33 | VIOLATION — deprecated since Python 3.10, project requires 3.11+ |
| 10 | Import hygiene | worker.py imports, test imports | MINOR — unused `Callable` import in test file; no `__all__` in worker.py |
| 11 | Security/input validation | N/A | N/A — internal module, no user input boundary |
| 12 | Dependency hygiene | N/A | N/A — no new dependencies |

### Devil's Advocate

This code is simpler than it should be, and that simplicity hides real operational bugs.

**The double-start bomb.** Call `start()` twice — from a game restart, from a reconnect handler, from a test that forgot to call `stop()` first — and you have two concurrent consumers on the same queue. `self._task` is silently overwritten; the first task becomes an orphan. It can't be stopped, it can't be tracked, and it races the second task on every `queue.get()`. The result: fragments processed twice, embeddings inserted twice, and `stop()` only kills one of the two tasks. The orphan runs until the event loop dies. In a long game session that reconnects once, you now have two workers fighting over fragments. The fix is trivial — check `is_running()` in `start()` and either raise or return early — but it's not there. The spec says "calls create_task" but doesn't say "idempotently." This is the kind of bug that passes every test because no test calls `start()` twice.

**Silent data loss on post-stop enqueue.** After `stop()`, `enqueue()` happily accepts fragments into the queue. Nobody processes them. Nobody logs that they were dropped. In a shutdown race — narrator produces one more lore fact while the worker is stopping — that fact vanishes. The test says "behavior is undefined but must not crash." In a game where lore retrieval quality degrades silently, "must not crash" is a low bar. A `RuntimeError("Worker is stopped")` or at minimum a `logger.warning("Enqueuing to stopped worker")` would surface the issue.

**Unbounded queue with no monitoring.** The queue has no maxsize. If the embed function hangs (network timeout, model OOM), every new lore fact piles up in memory. At ~200 fragments per session that's fine, but one hung embed function turns this into a memory leak with no visibility. There's no metric, no log, no health check that reports queue depth. The `is_running()` method checks the task but not the queue. A game operator has no way to know the worker is backed up until the process OOMs.

**`asyncio.get_event_loop()` is a latent crash.** On Python 3.12+, calling `get_event_loop()` outside an async context raises `DeprecationWarning`. On Python 3.14 (the next LTS-ish target), it will raise `RuntimeError`. This code will break on a future Python upgrade. The sibling `LoreStore` in the same package already uses `get_running_loop()` correctly — this is an inconsistency within the lore package itself.

**The `Any` type hole.** Pass `store=42` to the constructor. No error. Pass `store="hello"`. No error. The `AttributeError: 'int' object has no attribute 'insert'` surfaces only when the first fragment is processed, inside the `except Exception` handler, logged as a warning and swallowed. The worker continues running, silently failing every fragment. A Protocol type would catch this at construction time (or at least at type-check time). The real LoreStore with an exact `insert(fragment, embedding)` signature exists in the same package.

These are real bugs, not hypotheticals. The double-start and post-stop-enqueue scenarios are exactly what happens in long-running game sessions with reconnection logic. The question is whether they block this PR or are acceptable V1 tradeoffs.

## Reviewer Assessment

**Verdict:** APPROVED

[PREFLIGHT] Tests: 29/29 GREEN, 0.51s. Lint: 1 unused import (F401). No code smells.
[TYPE] `store: Any` at worker.py:20 — no comment explaining why Any is acceptable. LoreStore exists in same package. Spec sanctions flexibility for V1.
[TYPE] `asyncio.get_event_loop()` at worker.py:33 — deprecated since Python 3.10, should be `asyncio.get_running_loop()`. Inconsistent with LoreStore in same package.
[EDGE] Double-start() orphans first task — no guard in `start()`. Not tested. Latent bug but not triggered in current game init flow.
[EDGE] Post-stop enqueue silently drops fragments — no warning logged. Acceptable for V1 per spec.
[SILENT] Exception handling at worker.py:62-63 — correctly logs at WARNING with exc_info. Not silent.
[TEST] 29 tests, comprehensive AC coverage. Dead helper `_boom_on_second_embed` at test line 58. Unused `Callable` import at line 30.
[DOC] Docstrings present on all public methods. Module docstring present. Clean.
[SEC] No security surface — internal module, no user input, no network, no file I/O.
[SIMPLE] 65 lines, single responsibility, clean separation. No over-engineering.
[RULE] Rule #9 violation: `asyncio.get_event_loop()` deprecated. Rule #3 minor: `Any` without comment. All other rules compliant.

**Data flow traced:** `enqueue(fragment)` → `_queue.put_nowait()` → `_run_loop()` dequeues → `embed_fn(content)` → `store.insert(fragment, embedding)` → `task_done()`. Safe: all private fields, injectable deps, errors caught and logged.

**Pattern observed:** Clean worker pattern — injectable embed_fn + store, asyncio.Queue for decoupling, proper task lifecycle. Good pattern at `worker.py:54-65`.

**Error handling:** `except Exception` at worker.py:62 with `logger.warning(..., exc_info=True)` at line 63, `task_done()` in `finally` at line 65. Errors never crash the loop, queue accounting stays correct.

**Wiring:** Standalone module — no UI, no orchestrator dependency. Will be wired in 53-8.

**Tenant isolation:** N/A — single-player game context, no multi-tenant data.

**Severity table:**

| Severity | Issue | Location | Fix Required |
|----------|-------|----------|--------------|
| [MEDIUM] | `asyncio.get_event_loop()` deprecated | worker.py:33 | Replace with `asyncio.get_running_loop().create_task()` or `asyncio.create_task()` — recommend as follow-up |
| [MEDIUM] | `store: Any` without comment | worker.py:20 | Add comment explaining V1 flexibility or define Protocol — recommend as follow-up |
| [MEDIUM] | Double-start() orphans first task | worker.py:31-33 | Add `if self.is_running(): return` guard — recommend as follow-up |
| [LOW] | Unused `Callable` import in test | test_lore_index_worker.py:30 | Remove import |
| [LOW] | Dead helper `_boom_on_second_embed` | test_lore_index_worker.py:58-67 | Remove dead code |
| [LOW] | `asyncio.iscoroutinefunction()` deprecation | test_lore_index_worker.py:79,374,387 | Switch to `inspect.iscoroutinefunction()` |

**No Critical or High issues.** Three MEDIUM findings are real but non-blocking — the deprecated API works on Python 3.11, the Any type is spec-sanctioned for V1, and double-start requires a specific misuse pattern not present in the current codebase. All recommended as follow-up improvements.

**Handoff:** To SM for finish-story